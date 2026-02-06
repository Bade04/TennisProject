# main.py - Main application for live tennis prediction
import time
import schedule
import threading
from datetime import datetime
import logging
from typing import Dict, List
import json
from colorama import init, Fore, Style

# Initialize colorama for colored console output
init(autoreset=True)

# Import our modules
from live_scraper import LiveTennisScraper
from data_analyzer import TennisDataAnalyzer
from game_predictor import NextGamePredictor
from database import TennisDatabase
from config import PREDICTION_CONFIG

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/tennis_predictor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TennisLivePredictor:
    """Main class for live tennis prediction system"""

    def __init__(self):
        self.scraper = LiveTennisScraper(use_selenium=True)
        self.analyzer = TennisDataAnalyzer()
        self.predictor = NextGamePredictor(use_ml=False)  # Start with rule-based
        self.database = TennisDatabase()

        self.active_matches = {}
        self.predictions_history = []

        # Load ML model if available
        self.load_ml_model()

        logger.info("Tennis Live Predictor initialized")

    def load_ml_model(self):
        """Load trained ML model if available"""
        try:
            if self.predictor.load_model('models/game_predictor_model.joblib'):
                logger.info("ML model loaded successfully")
                self.predictor.use_ml = True
            else:
                logger.info("Using rule-based predictor (no ML model found)")
        except Exception as e:
            logger.warning(f"Could not load ML model: {e}")

    def discover_live_matches(self) -> List[Dict]:
        """Discover live tennis matches"""
        logger.info("Discovering live matches...")

        try:
            matches = self.scraper.get_live_matches()

            if matches:
                logger.info(f"Found {len(matches)} live matches")

                # Save new matches to database
                for match in matches:
                    self.database.save_match(match)

                    # Add to active matches if not already there
                    match_id = match['match_id']
                    if match_id not in self.active_matches:
                        self.active_matches[match_id] = {
                            'match_data': match,
                            'last_update': datetime.now(),
                            'prediction_count': 0
                        }
                        logger.info(f"New match detected: {match['player1']} vs {match['player2']}")

            return matches

        except Exception as e:
            logger.error(f"Error discovering matches: {e}")
            return []

    def process_match(self, match_id: str):
        """Process a single match and make predictions"""
        try:
            if match_id not in self.active_matches:
                logger.warning(f"Match {match_id} not in active matches")
                return

            match_info = self.active_matches[match_id]

            # Check if we need to update (every 30 seconds)
            last_update = match_info['last_update']
            time_since_update = (datetime.now() - last_update).total_seconds()

            if time_since_update < PREDICTION_CONFIG['update_interval']:
                return  # Too soon to update

            logger.info(f"Processing match: {match_id}")

            # Get updated match details
            match_details = self.scraper.get_match_details(match_id)

            if not match_details:
                logger.warning(f"No details for match {match_id}")
                return

            # Update match info
            match_info['match_data'].update(match_details)
            match_info['last_update'] = datetime.now()

            # Analyze match data
            match_analysis = self.analyzer.analyze_match_data(match_info['match_data'])

            # Check if we have enough data for prediction
            current_state = match_analysis.get('current_state', {})
            points_played = current_state.get('points_played', 0)

            if points_played < PREDICTION_CONFIG['min_points_for_prediction']:
                logger.debug(f"Not enough points played for prediction: {points_played}")
                return

            # Make prediction
            prediction = self.predictor.predict_next_game(match_analysis)

            # Add match info to prediction
            prediction['match_id'] = match_id
            prediction['player1'] = match_info['match_data'].get('player1', 'Unknown')
            prediction['player2'] = match_info['match_data'].get('player2', 'Unknown')
            prediction['tournament'] = match_info['match_data'].get('tournament', 'Unknown')

            # Save prediction to database
            pred_id = self.database.save_prediction(prediction)

            if pred_id > 0:
                match_info['prediction_count'] += 1
                self.predictions_history.append(prediction)

                # Display prediction
                self.display_prediction(prediction, match_info)

                logger.info(f"Prediction saved: {prediction['predicted_winner']} to win next game")

        except Exception as e:
            logger.error(f"Error processing match {match_id}: {e}")

    def display_prediction(self, prediction: Dict, match_info: Dict):
        """Display prediction in console with colors"""

        match_data = match_info['match_data']

        print("\n" + "=" * 80)
        print(Fore.CYAN + f"🎾 TENNIS PREDICTION #{match_info['prediction_count']}")
        print("=" * 80)

        print(Fore.WHITE + f"\nMatch: {match_data['player1']} vs {match_data['player2']}")
        print(Fore.YELLOW + f"Tournament: {match_data.get('tournament', 'Unknown')}")
        print(Fore.YELLOW + f"Surface: {match_data.get('surface', 'hard').title()}")

        print(Fore.WHITE + "\n" + "-" * 40)

        # Current game state
        current_game = prediction.get('current_game_state', {})
        print(Fore.GREEN + f"Current Game: {current_game.get('score', '0-0')}")

        if current_game.get('is_break_point'):
            print(Fore.RED + "⚠️  BREAK POINT SITUATION")
        elif current_game.get('is_set_point'):
            print(Fore.RED + "⚠️  SET POINT SITUATION")

        print(Fore.WHITE + "\n" + "-" * 40)

        # Prediction results
        server_prob = prediction['server_win_probability'] * 100
        receiver_prob = prediction['receiver_win_probability'] * 100

        print(Fore.CYAN + "WIN PROBABILITIES:")

        # Server probability bar
        server_bar = "█" * int(server_prob / 2)
        print(Fore.GREEN + f"  Server ({prediction['server']}): {server_prob:5.1f}% {server_bar}")

        # Receiver probability bar
        receiver_bar = "█" * int(receiver_prob / 2)
        print(Fore.RED + f"  Receiver ({prediction['receiver']}): {receiver_prob:5.1f}% {receiver_bar}")

        print(Fore.WHITE + "\n" + "-" * 40)

        # Predicted winner
        predicted_winner = prediction['predicted_winner']
        confidence = prediction['confidence'] * 100

        if confidence > 70:
            confidence_color = Fore.GREEN
        elif confidence > 50:
            confidence_color = Fore.YELLOW
        else:
            confidence_color = Fore.RED

        print(Fore.CYAN + "PREDICTION:")
        print(Fore.WHITE + f"  Winner: {Fore.MAGENTA}{predicted_winner}")
        print(f"  Confidence: {confidence_color}{confidence:5.1f}%")
        print(f"  Method: {prediction.get('prediction_method', 'unknown').upper()}")

        # Key factors
        print(Fore.CYAN + "\nKEY FACTORS:")
        key_factors = prediction.get('key_factors', [])
        for factor in key_factors[:3]:  # Show top 3
            print(Fore.WHITE + f"  • {factor}")

        # Risk assessment
        risk = prediction.get('risk_assessment', {})
        print(Fore.CYAN + "\nRISK ASSESSMENT:")
        print(Fore.WHITE + f"  Level: {risk.get('level', 'Unknown')}")
        print(f"  Score: {risk.get('score', 0)}/100")

        # Recommendation
        print(Fore.CYAN + "\nRECOMMENDATION:")
        print(Fore.GREEN + f"  {prediction.get('recommendation', '')}")

        print(Fore.WHITE + "\n" + "=" * 80)
        print(Fore.YELLOW + f"Time: {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 80 + "\n")

    def cleanup_old_matches(self):
        """Remove matches that are no longer live"""
        try:
            current_matches = self.scraper.get_live_matches()
            current_match_ids = {m['match_id'] for m in current_matches}

            matches_to_remove = []
            for match_id in list(self.active_matches.keys()):
                if match_id not in current_match_ids:
                    matches_to_remove.append(match_id)

            for match_id in matches_to_remove:
                match_info = self.active_matches.pop(match_id, None)
                if match_info:
                    logger.info(
                        f"Removed completed match: {match_info['match_data'].get('player1')} vs {match_info['match_data'].get('player2')}")

        except Exception as e:
            logger.error(f"Error cleaning up matches: {e}")

    def run_continuous(self):
        """Run the predictor continuously"""
        logger.info("Starting continuous prediction mode...")

        try:
            # Initial discovery
            self.discover_live_matches()

            # Schedule tasks
            schedule.every(30).seconds.do(self.discover_live_matches)
            schedule.every(10).seconds.do(self.cleanup_old_matches)

            print(Fore.CYAN + "\n" + "=" * 80)
            print(Fore.CYAN + "🎾 TENNIS LIVE PREDICTOR - RUNNING")
            print(Fore.CYAN + "=" * 80)
            print(Fore.YELLOW + "\nPress Ctrl+C to stop\n")

            # Main loop
            while True:
                # Process all active matches
                for match_id in list(self.active_matches.keys()):
                    self.process_match(match_id)

                # Run scheduled tasks
                schedule.run_pending()

                # Sleep to prevent excessive CPU usage
                time.sleep(5)

        except KeyboardInterrupt:
            logger.info("Stopping predictor...")
            print(Fore.RED + "\n\nStopping predictor... Goodbye!")
        except Exception as e:
            logger.error(f"Error in continuous run: {e}")

    def run_single_match(self, match_url: str = None):
        """Run predictor for a single match (for testing)"""
        print(Fore.CYAN + "\nSingle Match Mode")
        print("=" * 40)

        if match_url:
            # Extract match ID from URL
            match_id = match_url.split('/')[-2]
        else:
            # Get live matches and let user choose
            matches = self.discover_live_matches()

            if not matches:
                print(Fore.RED + "No live matches found!")
                return

            print(Fore.GREEN + "\nAvailable matches:")
            for i, match in enumerate(matches[:5], 1):
                print(Fore.WHITE + f"{i}. {match['player1']} vs {match['player2']} - {match['score']}")

            try:
                choice = int(input(Fore.YELLOW + "\nSelect match (1-5): "))
                if 1 <= choice <= len(matches):
                    match_id = matches[choice - 1]['match_id']
                else:
                    print(Fore.RED + "Invalid choice!")
                    return
            except:
                print(Fore.RED + "Invalid input!")
                return

        # Process the selected match
        print(Fore.GREEN + f"\nProcessing match {match_id}...")

        for i in range(5):  # Make 5 predictions
            self.process_match(match_id)
            time.sleep(10)  # Wait 10 seconds between predictions

    def run_demo_mode(self):
        """Run in demo mode with simulated data"""
        print(Fore.CYAN + "\nDemo Mode - Simulated Predictions")
        print("=" * 40)

        # Create simulated match
        simulated_match = {
            'match_id': 'demo_match_001',
            'player1': 'Novak Djokovic',
            'player2': 'Carlos Alcaraz',
            'tournament': 'Wimbledon Final (Demo)',
            'surface': 'grass',
            'match_type': 'atp',
            'score': '2-1',
            'set_scores': ['6-4', '3-6', '5-4'],
            'current_game': {
                'server_score': 2,
                'receiver_score': 1,
                'score_string': '30-15'
            },
            'player_stats': {
                'player1': {
                    'first_serve_in': 35,
                    'first_serve_total': 50,
                    'first_serve_won': 28,
                    'second_serve_won': 10,
                    'second_serve_total': 15,
                    'aces': 8,
                    'double_faults': 2,
                    'break_points_saved': 3,
                    'break_points_faced': 5
                },
                'player2': {
                    'first_serve_in': 32,
                    'first_serve_total': 48,
                    'first_serve_won': 24,
                    'second_serve_won': 8,
                    'second_serve_total': 16,
                    'aces': 5,
                    'double_faults': 4,
                    'break_points_saved': 2,
                    'break_points_faced': 4
                }
            },
            'match_duration': 158
        }

        # Save to active matches
        self.active_matches['demo_match_001'] = {
            'match_data': simulated_match,
            'last_update': datetime.now(),
            'prediction_count': 0
        }

        # Make multiple predictions
        for i in range(5):
            print(Fore.YELLOW + f"\nPrediction #{i + 1}")
            self.process_match('demo_match_001')
            time.sleep(3)

    def show_statistics(self):
        """Show prediction statistics"""
        print(Fore.CYAN + "\nPrediction Statistics")
        print("=" * 40)

        # Get recent predictions
        predictions = self.database.get_recent_predictions(50)

        if not predictions:
            print(Fore.YELLOW + "No predictions recorded yet")
            return

        # Calculate statistics
        total_predictions = len(predictions)
        unique_matches = len(set(p['match_id'] for p in predictions))

        # Count correct predictions
        correct_predictions = sum(1 for p in predictions if p.get('correct', False))
        accuracy = (correct_predictions / total_predictions * 100) if total_predictions > 0 else 0

        # Average confidence
        avg_confidence = sum(p.get('confidence', 0) for p in predictions) / total_predictions * 100

        print(Fore.WHITE + f"Total Predictions: {total_predictions}")
        print(f"Unique Matches: {unique_matches}")
        print(Fore.GREEN + f"Accuracy: {accuracy:.1f}%")
        print(f"Average Confidence: {avg_confidence:.1f}%")

        # Show recent predictions
        print(Fore.CYAN + "\nRecent Predictions:")
        for pred in predictions[:5]:
            print(Fore.WHITE + f"  {pred['server']} vs {pred['receiver']}: ", end="")
            print(Fore.GREEN if pred.get('predicted_winner') == pred.get('server') else Fore.RED, end="")
            print(f"{pred['predicted_winner']} ({pred['server_win_probability'] * 100:.1f}%)")


def main():
    """Main entry point"""
    print(Fore.CYAN + """
    ╔══════════════════════════════════════════════════════════════╗
    ║                🎾 TENNIS LIVE PREDICTOR 🎾                  ║
    ║       Real-time game winner prediction for ANY match         ║
    ╚══════════════════════════════════════════════════════════════╝
    """)

    predictor = TennisLivePredictor()

    while True:
        print(Fore.WHITE + "\n" + "=" * 60)
        print(Fore.CYAN + "MAIN MENU")
        print("=" * 60)
        print(Fore.WHITE + "1. Continuous Mode (Monitor all live matches)")
        print("2. Single Match Mode (Choose one match)")
        print("3. Demo Mode (Simulated predictions)")
        print("4. View Statistics")
        print("5. Launch Web Dashboard")
        print("6. Exit")
        print("=" * 60)

        choice = input(Fore.YELLOW + "\nSelect option (1-6): ").strip()

        if choice == '1':
            predictor.run_continuous()
        elif choice == '2':
            match_url = input(Fore.YELLOW + "Enter match URL (or press Enter to browse): ").strip()
            predictor.run_single_match(match_url if match_url else None)
        elif choice == '3':
            predictor.run_demo_mode()
        elif choice == '4':
            predictor.show_statistics()
        elif choice == '5':
            print(Fore.GREEN + "\nStarting web dashboard...")
            print(Fore.YELLOW + "Open your browser and go to: http://localhost:8501")
            print(Fore.RED + "Note: Make sure to install streamlit first: pip install streamlit")
            print(Fore.YELLOW + "Then run: streamlit run dashboard.py")
        elif choice == '6':
            print(Fore.GREEN + "\nGoodbye! 🎾")
            break
        else:
            print(Fore.RED + "Invalid choice!")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(Fore.RED + "\n\nProgram terminated by user. Goodbye!")
    except Exception as e:
        print(Fore.RED + f"\nFatal error: {e}")
        logger.error(f"Fatal error: {e}", exc_info=True)