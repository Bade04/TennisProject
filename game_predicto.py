# game_predictor.py - Predicts next game winner
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import json


class NextGamePredictor:
    """Predicts winner of the next game using machine learning"""

    def __init__(self, use_ml=True):
        self.use_ml = use_ml
        self.scaler = StandardScaler()

        if use_ml:
            self.model = self.create_model()
            self.feature_names = self.get_feature_names()
        else:
            self.model = None

        # Historical win probabilities for different game states
        self.win_probabilities = self.load_win_probabilities()

    def create_model(self):
        """Create ML model for prediction"""
        return RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1
        )

    def get_feature_names(self):
        """Get feature names for ML model"""
        return [
            # Game state features
            'server_points', 'receiver_points', 'server_advantage',

            # Serve statistics
            'server_first_serve_pct', 'server_first_serve_won_pct',
            'server_ace_rate', 'server_double_fault_rate',

            # Match context
            'set_difference', 'game_difference_current_set',
            'is_break_point', 'is_set_point',

            # Momentum
            'server_point_win_rate_last_5', 'server_point_win_rate_last_10',
            'current_streak_length',

            # Pressure
            'pressure_score', 'tournament_importance',

            # Fatigue
            'match_duration_hours', 'server_fatigue_score',

            # Surface
            'surface_speed', 'surface_bounce',

            # Player quality
            'server_ranking_advantage', 'server_overall_rating'
        ]

    def load_win_probabilities(self):
        """Load historical win probabilities"""
        # Based on tennis statistics research
        return {
            # Format: (server_points, receiver_points): probability
            (0, 0): 0.65,  # Start of game
            (1, 0): 0.72,  # 15-0
            (2, 0): 0.80,  # 30-0
            (3, 0): 0.92,  # 40-0 (triple game point)
            (0, 1): 0.50,  # 0-15
            (1, 1): 0.62,  # 15-15
            (2, 1): 0.70,  # 30-15
            (3, 1): 0.85,  # 40-15
            (0, 2): 0.35,  # 0-30
            (1, 2): 0.45,  # 15-30
            (2, 2): 0.55,  # 30-30
            (3, 2): 0.75,  # 40-30
            (0, 3): 0.15,  # 0-40 (triple break point)
            (1, 3): 0.25,  # 15-40 (double break point)
            (2, 3): 0.35,  # 30-40 (break point)
            (3, 3): 0.50,  # Deuce
            (4, 3): 0.65,  # Advantage server
            (3, 4): 0.35  # Advantage receiver
        }

    def predict_next_game(self, match_analysis: Dict) -> Dict:
        """
        Predict who will win the next game

        Parameters:
        -----------
        match_analysis: Dictionary with match analysis from data_analyzer

        Returns:
        --------
        Dictionary with prediction results
        """

        # Extract features from match analysis
        features = self.extract_features(match_analysis)

        if self.use_ml and self.model is not None and features:
            # Use ML prediction
            return self.predict_with_ml(features, match_analysis)
        else:
            # Use rule-based prediction
            return self.predict_with_rules(features, match_analysis)

    def extract_features(self, match_analysis: Dict) -> Dict:
        """Extract features for prediction"""
        current_state = match_analysis.get('current_state', {})
        player_stats = match_analysis.get('player_stats', {})
        momentum = match_analysis.get('momentum', {})
        pressure = match_analysis.get('pressure_situation', {})
        fatigue = match_analysis.get('fatigue_analysis', {})
        match_info = match_analysis.get('match_info', {})

        features = {}

        # Game state features
        features['server_points'] = current_state.get('server_score', 0)
        features['receiver_points'] = current_state.get('receiver_score', 0)
        features['server_advantage'] = current_state.get('server_advantage', 0.65)
        features['is_break_point'] = 1.0 if current_state.get('is_break_point') else 0.0
        features['is_set_point'] = 1.0 if current_state.get('is_set_point') else 0.0

        # Serve statistics (for server)
        server_key = current_state.get('server', 'player1')
        server_stats = player_stats.get(server_key, {}).get('serve', {})

        features['server_first_serve_pct'] = server_stats.get('first_serve_percentage', 0.65)
        features['server_first_serve_won_pct'] = server_stats.get('first_serve_points_won', 0.72)
        features['server_ace_rate'] = server_stats.get('ace_count', 0) / max(match_info.get('total_points', 1), 1)
        features['server_double_fault_rate'] = server_stats.get('double_faults', 0) / max(
            match_info.get('total_points', 1), 1)

        # Match context
        set_score = match_info.get('set_score', (0, 0))
        features['set_difference'] = set_score[0] - set_score[1]

        # Game difference in current set
        set_details = match_info.get('set_details', [])
        if set_details:
            current_set = set_details[-1]
            features['game_difference_current_set'] = (
                    current_set.get('player1_games', 0) - current_set.get('player2_games', 0)
            )
        else:
            features['game_difference_current_set'] = 0

        # Momentum
        point_win_rates = momentum.get('point_win_rates', {'player1': 0.5, 'player2': 0.5})
        features['server_point_win_rate_last_5'] = point_win_rates.get(server_key, 0.5)
        features['server_point_win_rate_last_10'] = point_win_rates.get(server_key, 0.5)

        current_streak = momentum.get('current_streak', {})
        if current_streak.get('player') == server_key:
            features['current_streak_length'] = current_streak.get('length', 0)
        else:
            features['current_streak_length'] = 0

        # Pressure
        features['pressure_score'] = pressure.get('pressure_score', 0.5)

        # Tournament importance
        tournament = match_info.get('tournament', '').lower()
        if any(x in tournament for x in ['grand slam', 'final']):
            features['tournament_importance'] = 1.0
        elif any(x in tournament for x in ['masters', '1000']):
            features['tournament_importance'] = 0.8
        else:
            features['tournament_importance'] = 0.5

        # Fatigue
        match_duration = match_analysis.get('match_info', {}).get('match_duration', 0)
        features['match_duration_hours'] = match_duration / 60

        server_fatigue = fatigue.get(server_key, {'score': 0.3})
        features['server_fatigue_score'] = server_fatigue.get('score', 0.3)

        # Surface
        surface = match_info.get('surface', 'hard')
        if surface == 'grass':
            features['surface_speed'] = 0.9
            features['surface_bounce'] = 0.4
        elif surface == 'clay':
            features['surface_speed'] = 0.4
            features['surface_bounce'] = 0.8
        else:  # hard
            features['surface_speed'] = 0.7
            features['surface_bounce'] = 0.6

        # Player quality (simplified)
        features['server_ranking_advantage'] = 0.0  # Would need ranking data
        features['server_overall_rating'] = player_stats.get(server_key, {}).get('overall_rating', 0.5)

        return features

    def predict_with_ml(self, features: Dict, match_analysis: Dict) -> Dict:
        """Predict using machine learning model"""

        # Convert features to array in correct order
        feature_array = []
        for feature_name in self.feature_names:
            feature_array.append(features.get(feature_name, 0))

        feature_array = np.array([feature_array])

        # Scale features
        feature_scaled = self.scaler.transform(feature_array)

        # Get prediction probability
        probability = self.model.predict_proba(feature_scaled)[0]

        # Server win probability (assuming class 1 is server win)
        server_win_prob = float(probability[1])

        return self.create_prediction_result(server_win_prob, features, match_analysis, method='ml')

    def predict_with_rules(self, features: Dict, match_analysis: Dict) -> Dict:
        """Predict using rule-based system"""

        # Start with base probability from game state
        server_points = features.get('server_points', 0)
        receiver_points = features.get('receiver_points', 0)

        base_prob = self.win_probabilities.get(
            (server_points, receiver_points),
            0.65  # Default to start of game
        )

        # Adjust based on serve statistics
        serve_adjustment = self.calculate_serve_adjustment(features)
        base_prob += serve_adjustment

        # Adjust for pressure
        pressure_adjustment = self.calculate_pressure_adjustment(features)
        base_prob += pressure_adjustment

        # Adjust for momentum
        momentum_adjustment = self.calculate_momentum_adjustment(features)
        base_prob += momentum_adjustment

        # Adjust for fatigue
        fatigue_adjustment = self.calculate_fatigue_adjustment(features)
        base_prob += fatigue_adjustment

        # Adjust for surface
        surface_adjustment = self.calculate_surface_adjustment(features)
        base_prob += surface_adjustment

        # Add random factor for real-world uncertainty
        random_factor = np.random.uniform(-0.05, 0.05)
        base_prob += random_factor

        # Ensure probability stays within reasonable bounds
        server_win_prob = max(0.05, min(0.95, base_prob))

        return self.create_prediction_result(server_win_prob, features, match_analysis, method='rules')

    def calculate_serve_adjustment(self, features: Dict) -> float:
        """Calculate adjustment based on serve statistics"""
        adjustment = 0.0

        # First serve percentage
        fs_pct = features.get('server_first_serve_pct', 0.65)
        adjustment += (fs_pct - 0.65) * 0.3  # 30% impact

        # First serve points won
        fs_won = features.get('server_first_serve_won_pct', 0.72)
        adjustment += (fs_won - 0.72) * 0.25  # 25% impact

        # Ace rate
        ace_rate = features.get('server_ace_rate', 0.03)
        avg_ace_rate = 0.04 if features.get('surface_speed', 0.7) > 0.8 else 0.03
        adjustment += (ace_rate - avg_ace_rate) * 2.0  # Strong impact

        # Double fault rate
        df_rate = features.get('server_double_fault_rate', 0.02)
        adjustment -= df_rate * 1.5  # Negative impact

        return adjustment

    def calculate_pressure_adjustment(self, features: Dict) -> float:
        """Calculate adjustment for pressure situations"""
        adjustment = 0.0

        # Break point pressure
        if features.get('is_break_point', 0) > 0.5:
            adjustment -= 0.15  # Server under pressure

        # Set point pressure
        if features.get('is_set_point', 0) > 0.5:
            adjustment -= 0.10

        # Tournament importance
        importance = features.get('tournament_importance', 0.5)
        # Higher importance = more pressure
        adjustment -= (importance - 0.5) * 0.1

        # Pressure score from analysis
        pressure_score = features.get('pressure_score', 0.5)
        adjustment -= (pressure_score - 0.5) * 0.2

        return adjustment

    def calculate_momentum_adjustment(self, features: Dict) -> float:
        """Calculate adjustment for momentum"""
        adjustment = 0.0

        # Recent point win rate
        win_rate = features.get('server_point_win_rate_last_5', 0.5)
        adjustment += (win_rate - 0.5) * 0.2

        # Current streak
        streak_length = features.get('current_streak_length', 0)
        if streak_length >= 3:
            adjustment += 0.08
        elif streak_length >= 5:
            adjustment += 0.12

        return adjustment

    def calculate_fatigue_adjustment(self, features: Dict) -> float:
        """Calculate adjustment for fatigue"""
        adjustment = 0.0

        # Match duration
        duration_hours = features.get('match_duration_hours', 0)
        if duration_hours > 2:
            # Fatigue increases after 2 hours
            fatigue = (duration_hours - 2) * 0.05
            adjustment -= min(0.2, fatigue)  # Max 20% penalty

        # Fatigue score
        fatigue_score = features.get('server_fatigue_score', 0.3)
        adjustment -= (fatigue_score - 0.3) * 0.15

        return adjustment

    def calculate_surface_adjustment(self, features: Dict) -> float:
        """Calculate adjustment for surface"""
        adjustment = 0.0

        surface_speed = features.get('surface_speed', 0.7)

        # Faster surfaces favor servers
        if surface_speed > 0.8:  # Grass
            adjustment += 0.08
        elif surface_speed < 0.5:  # Clay
            adjustment -= 0.05

        # Surface bounce (high bounce favors certain players)
        surface_bounce = features.get('surface_bounce', 0.6)
        # Could add player-specific adjustments here

        return adjustment

    def create_prediction_result(self, server_win_prob: float, features: Dict,
                                 match_analysis: Dict, method: str) -> Dict:
        """Create prediction result dictionary"""

        match_info = match_analysis.get('match_info', {})
        current_state = match_analysis.get('current_state', {})

        server_key = current_state.get('server', 'player1')
        receiver_key = 'player2' if server_key == 'player1' else 'player1'

        server_name = match_info.get(server_key, 'Server')
        receiver_name = match_info.get(receiver_key, 'Receiver')

        # Calculate confidence
        confidence = self.calculate_confidence(server_win_prob, features)

        # Determine predicted winner
        if server_win_prob > 0.5:
            predicted_winner = server_name
            predicted_winner_key = server_key
        else:
            predicted_winner = receiver_name
            predicted_winner_key = receiver_key

        # Identify key factors
        key_factors = self.identify_key_factors(features, server_win_prob)

        # Get recommendation
        recommendation = self.get_recommendation(server_win_prob, confidence, predicted_winner_key)

        # Create result
        result = {
            'timestamp': datetime.now().isoformat(),
            'match_id': match_info.get('match_id', 'unknown'),
            'server': server_name,
            'receiver': receiver_name,
            'server_win_probability': server_win_prob,
            'receiver_win_probability': 1 - server_win_prob,
            'predicted_winner': predicted_winner,
            'confidence': confidence,
            'prediction_method': method,
            'current_game_state': {
                'score': current_state.get('score_string', '0-0'),
                'server_points': current_state.get('server_score', 0),
                'receiver_points': current_state.get('receiver_score', 0),
                'is_break_point': current_state.get('is_break_point', False),
                'is_set_point': current_state.get('is_set_point', False)
            },
            'key_factors': key_factors,
            'recommendation': recommendation,
            'risk_assessment': self.assess_risk(server_win_prob, confidence, features)
        }

        return result

    def calculate_confidence(self, probability: float, features: Dict) -> float:
        """Calculate confidence in prediction"""

        confidence = 0.5  # Base confidence

        # Higher confidence for extreme probabilities
        if probability > 0.8 or probability < 0.2:
            confidence += 0.3
        elif probability > 0.7 or probability < 0.3:
            confidence += 0.2
        elif probability > 0.6 or probability < 0.4:
            confidence += 0.1

        # Confidence based on data quality
        data_quality = 0.5

        # Check if we have good serve statistics
        if features.get('server_first_serve_pct', 0) > 0:
            data_quality += 0.2

        # Check if we have momentum data
        if features.get('server_point_win_rate_last_5', 0) > 0:
            data_quality += 0.1

        # Check if we have pressure data
        if features.get('pressure_score', 0) > 0:
            data_quality += 0.1

        confidence = confidence * 0.7 + data_quality * 0.3

        return max(0.1, min(0.95, confidence))

    def identify_key_factors(self, features: Dict, probability: float) -> List[str]:
        """Identify key factors influencing the prediction"""
        factors = []

        # Serve quality
        fs_pct = features.get('server_first_serve_pct', 0.65)
        if fs_pct > 0.7:
            factors.append(f"Strong first serve ({fs_pct * 100:.1f}%)")
        elif fs_pct < 0.6:
            factors.append(f"Weak first serve ({fs_pct * 100:.1f}%)")

        # Pressure situation
        if features.get('is_break_point', 0) > 0.5:
            factors.append("Break point situation")

        if features.get('is_set_point', 0) > 0.5:
            factors.append("Set point situation")

        # Momentum
        win_rate = features.get('server_point_win_rate_last_5', 0.5)
        if win_rate > 0.7:
            factors.append(f"Strong recent form ({win_rate * 100:.1f}% points won)")
        elif win_rate < 0.4:
            factors.append(f"Poor recent form ({win_rate * 100:.1f}% points won)")

        # Fatigue
        fatigue_score = features.get('server_fatigue_score', 0.3)
        if fatigue_score > 0.6:
            factors.append("Significant fatigue")

        # Surface
        surface_speed = features.get('surface_speed', 0.7)
        if surface_speed > 0.8:
            factors.append("Fast surface favors server")
        elif surface_speed < 0.5:
            factors.append("Slow surface favors receiver")

        # Probability level
        if probability > 0.7:
            factors.append("Strong server advantage")
        elif probability < 0.3:
            factors.append("Server struggling")

        return factors if factors else ["Balanced factors - close game expected"]

    def get_recommendation(self, probability: float, confidence: float, predicted_winner: str) -> str:
        """Get betting/tactical recommendation"""

        if probability > 0.7 and confidence > 0.7:
            return f"Strong bet: {predicted_winner} to win the game"
        elif probability > 0.6 and confidence > 0.6:
            return f"Good chance: {predicted_winner} to win"
        elif probability > 0.55:
            return f"Leaning: {predicted_winner} but could be close"
        elif probability > 0.45:
            return "Too close to call - consider in-play betting"
        elif probability > 0.4:
            return f"Potential upset: {predicted_winner} has a chance"
        else:
            return f"High risk: {predicted_winner} is the underdog"

    def assess_risk(self, probability: float, confidence: float, features: Dict) -> Dict:
        """Assess risk level of the prediction"""

        risk_score = 0

        # Low confidence = high risk
        if confidence < 0.6:
            risk_score += 40
        elif confidence < 0.7:
            risk_score += 20

        # Close probability = high risk
        if 0.45 <= probability <= 0.55:
            risk_score += 30
        elif 0.4 <= probability <= 0.6:
            risk_score += 20

        # Break point situation = high risk
        if features.get('is_break_point', 0) > 0.5:
            risk_score += 25

        # High fatigue = high risk
        if features.get('server_fatigue_score', 0.3) > 0.6:
            risk_score += 15

        # Determine risk level
        if risk_score > 70:
            risk_level = "Very High"
        elif risk_score > 50:
            risk_level = "High"
        elif risk_score > 30:
            risk_level = "Medium"
        elif risk_score > 15:
            risk_level = "Low"
        else:
            risk_level = "Very Low"

        return {
            'score': risk_score,
            'level': risk_level,
            'factors': self.get_risk_factors(features)
        }

    def get_risk_factors(self, features: Dict) -> List[str]:
        """Identify risk factors"""
        risk_factors = []

        if features.get('is_break_point', 0) > 0.5:
            risk_factors.append("Break point situation - high pressure")

        if features.get('server_fatigue_score', 0.3) > 0.6:
            risk_factors.append("Server fatigue")

        if features.get('server_first_serve_pct', 0.65) < 0.6:
            risk_factors.append("Low first serve percentage")

        if features.get('pressure_score', 0.5) > 0.7:
            risk_factors.append("High pressure situation")

        return risk_factors if risk_factors else ["Standard match conditions"]

    def train_model(self, training_data, labels):
        """Train the ML model"""
        if self.use_ml and self.model is not None:
            # Scale features
            training_data_scaled = self.scaler.fit_transform(training_data)

            # Train model
            self.model.fit(training_data_scaled, labels)

            # Save model
            self.save_model('models/game_predictor_model.joblib')

            return True
        return False

    def save_model(self, filepath: str):
        """Save model to file"""
        if self.model is not None:
            joblib.dump({
                'model': self.model,
                'scaler': self.scaler,
                'feature_names': self.feature_names
            }, filepath)

    def load_model(self, filepath: str):
        """Load model from file"""
        try:
            data = joblib.load(filepath)
            self.model = data['model']
            self.scaler = data['scaler']
            self.feature_names = data['feature_names']
            return True
        except:
            return False


# Test the predictor
if __name__ == "__main__":
    print("Testing Next Game Predictor...")

    # Create sample match analysis
    sample_analysis = {
        'match_info': {
            'match_id': 'test123',
            'player1': 'Novak Djokovic',
            'player2': 'Carlos Alcaraz',
            'surface': 'grass',
            'tournament': 'Wimbledon Final',
            'set_score': (2, 1),
            'set_details': [
                {'set_number': 1, 'player1_games': 6, 'player2_games': 4},
                {'set_number': 2, 'player1_games': 3, 'player2_games': 6},
                {'set_number': 3, 'player1_games': 5, 'player2_games': 4}
            ],
            'match_duration': 158
        },
        'current_state': {
            'server': 'player1',
            'server_score': 2,
            'receiver_score': 1,
            'score_string': '30-15',
            'is_break_point': False,
            'is_set_point': False,
            'server_advantage': 0.70
        },
        'player_stats': {
            'player1': {
                'serve': {
                    'first_serve_percentage': 0.68,
                    'first_serve_points_won': 0.78,
                    'ace_count': 8,
                    'double_faults': 2
                },
                'overall_rating': 0.85
            },
            'player2': {
                'serve': {
                    'first_serve_percentage': 0.65,
                    'first_serve_points_won': 0.75,
                    'ace_count': 5,
                    'double_faults': 4
                },
                'overall_rating': 0.82
            }
        },
        'momentum': {
            'point_win_rates': {'player1': 0.65, 'player2': 0.35},
            'current_streak': {'player': 'player1', 'length': 3}
        },
        'pressure_situation': {
            'pressure_score': 0.6,
            'level': 'medium'
        },
        'fatigue_analysis': {
            'player1': {'score': 0.4, 'level': 'low'},
            'player2': {'score': 0.3, 'level': 'low'}
        }
    }

    # Create predictor
    predictor = NextGamePredictor(use_ml=False)  # Use rule-based for testing

    # Make prediction
    print("\nMaking prediction...")
    prediction = predictor.predict_next_game(sample_analysis)

    print("\nPrediction Results:")
    print(f"Game: {prediction['server']} serving to {prediction['receiver']}")
    print(f"Current Score: {prediction['current_game_state']['score']}")
    print(f"\nWin Probabilities:")
    print(f"  Server: {prediction['server_win_probability'] * 100:.1f}%")
    print(f"  Receiver: {prediction['receiver_win_probability'] * 100:.1f}%")
    print(f"\nPredicted Winner: {prediction['predicted_winner']}")
    print(f"Confidence: {prediction['confidence'] * 100:.1f}%")
    print(f"Method: {prediction['prediction_method']}")
    print(f"\nKey Factors:")
    for factor in prediction['key_factors']:
        print(f"  • {factor}")
    print(f"\nRecommendation: {prediction['recommendation']}")
    print(
        f"\nRisk Assessment: {prediction['risk_assessment']['level']} (Score: {prediction['risk_assessment']['score']})")

    print("\nTest completed successfully!")