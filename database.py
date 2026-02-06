# database.py - Database for storing predictions and match data
import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
from contextlib import contextmanager
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TennisDatabase:
    """Database for storing tennis predictions and match data"""

    def __init__(self, db_path='tennis_predictions.db'):
        self.db_path = db_path
        self.init_database()

    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()

    def init_database(self):
        """Initialize database tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Matches table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS matches (
                    match_id TEXT PRIMARY KEY,
                    player1 TEXT NOT NULL,
                    player2 TEXT NOT NULL,
                    tournament TEXT,
                    surface TEXT,
                    match_type TEXT,
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    status TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Games table (individual games within matches)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS games (
                    game_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_id TEXT NOT NULL,
                    set_number INTEGER,
                    game_number INTEGER,
                    server TEXT,
                    receiver TEXT,
                    game_score TEXT,
                    winner TEXT,
                    duration_seconds INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (match_id) REFERENCES matches (match_id)
                )
            ''')

            # Predictions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS predictions (
                    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_id TEXT NOT NULL,
                    game_id INTEGER,
                    timestamp TIMESTAMP,
                    server TEXT NOT NULL,
                    receiver TEXT NOT NULL,
                    server_win_probability REAL,
                    receiver_win_probability REAL,
                    predicted_winner TEXT,
                    confidence REAL,
                    prediction_method TEXT,
                    actual_winner TEXT,
                    correct BOOLEAN,
                    key_factors TEXT,
                    recommendation TEXT,
                    risk_score INTEGER,
                    risk_level TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (match_id) REFERENCES matches (match_id),
                    FOREIGN KEY (game_id) REFERENCES games (game_id)
                )
            ''')

            # Player statistics table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS player_stats (
                    stat_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    player_name TEXT NOT NULL,
                    match_id TEXT NOT NULL,
                    first_serve_percentage REAL,
                    first_serve_points_won REAL,
                    second_serve_points_won REAL,
                    aces INTEGER,
                    double_faults INTEGER,
                    break_points_saved INTEGER,
                    break_points_faced INTEGER,
                    winners INTEGER,
                    unforced_errors INTEGER,
                    net_points_won INTEGER,
                    total_points_won INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (match_id) REFERENCES matches (match_id)
                )
            ''')

            # Match statistics table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS match_stats (
                    stat_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    player1_value REAL,
                    player2_value REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (match_id) REFERENCES matches (match_id)
                )
            ''')

            # Prediction accuracy tracking
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS prediction_accuracy (
                    accuracy_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prediction_method TEXT NOT NULL,
                    total_predictions INTEGER DEFAULT 0,
                    correct_predictions INTEGER DEFAULT 0,
                    accuracy REAL DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            conn.commit()
            logger.info("Database tables initialized")

    def save_match(self, match_data: Dict) -> bool:
        """Save match information to database"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT OR REPLACE INTO matches 
                    (match_id, player1, player2, tournament, surface, match_type, status, start_time)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    match_data.get('match_id'),
                    match_data.get('player1'),
                    match_data.get('player2'),
                    match_data.get('tournament', 'Unknown'),
                    match_data.get('surface', 'hard'),
                    match_data.get('match_type', 'atp'),
                    match_data.get('status', 'live'),
                    match_data.get('timestamp', datetime.now().isoformat())
                ))

                conn.commit()
                return True

        except Exception as e:
            logger.error(f"Error saving match: {e}")
            return False

    def save_prediction(self, prediction: Dict) -> int:
        """Save prediction to database"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Convert key_factors list to JSON string
                key_factors = json.dumps(prediction.get('key_factors', []))

                cursor.execute('''
                    INSERT INTO predictions 
                    (match_id, timestamp, server, receiver, 
                     server_win_probability, receiver_win_probability,
                     predicted_winner, confidence, prediction_method,
                     key_factors, recommendation, risk_score, risk_level)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    prediction.get('match_id'),
                    prediction.get('timestamp', datetime.now().isoformat()),
                    prediction.get('server'),
                    prediction.get('receiver'),
                    prediction.get('server_win_probability'),
                    prediction.get('receiver_win_probability'),
                    prediction.get('predicted_winner'),
                    prediction.get('confidence'),
                    prediction.get('prediction_method', 'rule_based'),
                    key_factors,
                    prediction.get('recommendation', ''),
                    prediction.get('risk_assessment', {}).get('score', 0),
                    prediction.get('risk_assessment', {}).get('level', 'Unknown')
                ))

                prediction_id = cursor.lastrowid
                conn.commit()

                # Update accuracy tracking
                self.update_accuracy_tracking(prediction.get('prediction_method', 'rule_based'))

                return prediction_id

        except Exception as e:
            logger.error(f"Error saving prediction: {e}")
            return -1

    def update_prediction_result(self, prediction_id: int, actual_winner: str) -> bool:
        """Update prediction with actual result"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get the prediction
                cursor.execute(
                    'SELECT predicted_winner FROM predictions WHERE prediction_id = ?',
                    (prediction_id,)
                )
                result = cursor.fetchone()

                if result:
                    predicted_winner = result[0]
                    correct = predicted_winner == actual_winner

                    cursor.execute('''
                        UPDATE predictions 
                        SET actual_winner = ?, correct = ?
                        WHERE prediction_id = ?
                    ''', (actual_winner, correct, prediction_id))

                    conn.commit()

                    # Update accuracy statistics
                    if correct:
                        self.increment_correct_prediction(predicted_winner)

                    return True

        except Exception as e:
            logger.error(f"Error updating prediction result: {e}")

        return False

    def update_accuracy_tracking(self, method: str):
        """Update accuracy tracking for prediction method"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Check if method exists
                cursor.execute(
                    'SELECT accuracy_id FROM prediction_accuracy WHERE prediction_method = ?',
                    (method,)
                )

                if cursor.fetchone():
                    # Update existing
                    cursor.execute('''
                        UPDATE prediction_accuracy 
                        SET total_predictions = total_predictions + 1,
                            last_updated = CURRENT_TIMESTAMP
                        WHERE prediction_method = ?
                    ''', (method,))
                else:
                    # Insert new
                    cursor.execute('''
                        INSERT INTO prediction_accuracy 
                        (prediction_method, total_predictions)
                        VALUES (?, 1)
                    ''', (method,))

                conn.commit()

        except Exception as e:
            logger.error(f"Error updating accuracy tracking: {e}")

    def increment_correct_prediction(self, method: str):
        """Increment correct prediction count"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    UPDATE prediction_accuracy 
                    SET correct_predictions = correct_predictions + 1,
                        accuracy = CAST(correct_predictions + 1 AS REAL) / total_predictions,
                        last_updated = CURRENT_TIMESTAMP
                    WHERE prediction_method = ?
                ''', (method,))

                conn.commit()

        except Exception as e:
            logger.error(f"Error incrementing correct prediction: {e}")

    def save_game_result(self, game_data: Dict) -> int:
        """Save completed game result"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO games 
                    (match_id, set_number, game_number, server, receiver, 
                     game_score, winner, duration_seconds)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    game_data.get('match_id'),
                    game_data.get('set_number'),
                    game_data.get('game_number'),
                    game_data.get('server'),
                    game_data.get('receiver'),
                    game_data.get('score'),
                    game_data.get('winner'),
                    game_data.get('duration_seconds', 0)
                ))

                game_id = cursor.lastrowid
                conn.commit()
                return game_id

        except Exception as e:
            logger.error(f"Error saving game result: {e}")
            return -1

    def save_player_stats(self, match_id: str, player_name: str, stats: Dict) -> bool:
        """Save player statistics for a match"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO player_stats 
                    (player_name, match_id, first_serve_percentage, 
                     first_serve_points_won, second_serve_points_won,
                     aces, double_faults, break_points_saved, 
                     break_points_faced, winners, unforced_errors,
                     net_points_won, total_points_won)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    player_name,
                    match_id,
                    stats.get('first_serve_percentage'),
                    stats.get('first_serve_points_won'),
                    stats.get('second_serve_points_won'),
                    stats.get('aces', 0),
                    stats.get('double_faults', 0),
                    stats.get('break_points_saved', 0),
                    stats.get('break_points_faced', 0),
                    stats.get('winners', 0),
                    stats.get('unforced_errors', 0),
                    stats.get('net_points_won', 0),
                    stats.get('total_points_won', 0)
                ))

                conn.commit()
                return True

        except Exception as e:
            logger.error(f"Error saving player stats: {e}")
            return False

    def save_match_stats(self, match_id: str, stats: Dict) -> bool:
        """Save match statistics"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                for category, values in stats.items():
                    cursor.execute('''
                        INSERT INTO match_stats 
                        (match_id, category, player1_value, player2_value)
                        VALUES (?, ?, ?, ?)
                    ''', (
                        match_id,
                        category,
                        values.get('player1', 0),
                        values.get('player2', 0)
                    ))

                conn.commit()
                return True

        except Exception as e:
            logger.error(f"Error saving match stats: {e}")
            return False

    def get_recent_predictions(self, limit: int = 20) -> List[Dict]:
        """Get recent predictions"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT p.*, m.player1, m.player2, m.tournament
                    FROM predictions p
                    JOIN matches m ON p.match_id = m.match_id
                    ORDER BY p.timestamp DESC
                    LIMIT ?
                '''

                df = pd.read_sql_query(query, conn, params=(limit,))
                return df.to_dict('records')

        except Exception as e:
            logger.error(f"Error getting recent predictions: {e}")
            return []

    def get_prediction_accuracy(self) -> Dict:
        """Get prediction accuracy statistics"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT prediction_method, total_predictions, 
                           correct_predictions, accuracy, last_updated
                    FROM prediction_accuracy
                    ORDER BY accuracy DESC
                '''

                df = pd.read_sql_query(query, conn)
                return df.to_dict('records')

        except Exception as e:
            logger.error(f"Error getting prediction accuracy: {e}")
            return {}

    def get_player_history(self, player_name: str, limit: int = 10) -> List[Dict]:
        """Get player's recent match history"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT m.match_id, m.player1, m.player2, m.tournament,
                           m.surface, m.start_time, m.status,
                           ps.first_serve_percentage, ps.aces, ps.double_faults
                    FROM matches m
                    JOIN player_stats ps ON m.match_id = ps.match_id
                    WHERE ps.player_name = ?
                    ORDER BY m.start_time DESC
                    LIMIT ?
                '''

                df = pd.read_sql_query(query, conn, params=(player_name, limit))
                return df.to_dict('records')

        except Exception as e:
            logger.error(f"Error getting player history: {e}")
            return []

    def get_match_predictions(self, match_id: str) -> List[Dict]:
        """Get all predictions for a specific match"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT * FROM predictions 
                    WHERE match_id = ?
                    ORDER BY timestamp DESC
                '''

                df = pd.read_sql_query(query, conn, params=(match_id,))
                return df.to_dict('records')

        except Exception as e:
            logger.error(f"Error getting match predictions: {e}")
            return []

    def get_prediction_trend(self, match_id: str) -> Dict:
        """Get prediction trend for a match"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT timestamp, server_win_probability, 
                           confidence, predicted_winner
                    FROM predictions
                    WHERE match_id = ?
                    ORDER BY timestamp
                '''

                df = pd.read_sql_query(query, conn, params=(match_id,))

                if len(df) > 0:
                    trend = {
                        'timestamps': df['timestamp'].tolist(),
                        'probabilities': df['server_win_probability'].tolist(),
                        'confidence': df['confidence'].tolist(),
                        'predictions': df['predicted_winner'].tolist()
                    }
                    return trend

        except Exception as e:
            logger.error(f"Error getting prediction trend: {e}")

        return {}

    def clear_old_data(self, days: int = 30):
        """Clear data older than specified days"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                cutoff_date = datetime.now().isoformat()  # Simplified

                # Clear old predictions
                cursor.execute('''
                    DELETE FROM predictions 
                    WHERE date(timestamp) < date('now', ?)
                ''', (f'-{days} days',))

                # Clear old matches
                cursor.execute('''
                    DELETE FROM matches 
                    WHERE date(start_time) < date('now', ?)
                ''', (f'-{days} days',))

                conn.commit()
                logger.info(f"Cleared data older than {days} days")

        except Exception as e:
            logger.error(f"Error clearing old data: {e}")


# Test the database
if __name__ == "__main__":
    print("Testing Tennis Database...")

    db = TennisDatabase('test.db')

    # Test saving a match
    test_match = {
        'match_id': 'test_match_001',
        'player1': 'Novak Djokovic',
        'player2': 'Carlos Alcaraz',
        'tournament': 'Wimbledon Final',
        'surface': 'grass',
        'match_type': 'atp',
        'status': 'live',
        'timestamp': datetime.now().isoformat()
    }

    print("\nSaving match...")
    if db.save_match(test_match):
        print("Match saved successfully")

    # Test saving a prediction
    test_prediction = {
        'match_id': 'test_match_001',
        'server': 'Novak Djokovic',
        'receiver': 'Carlos Alcaraz',
        'server_win_probability': 0.72,
        'receiver_win_probability': 0.28,
        'predicted_winner': 'Novak Djokovic',
        'confidence': 0.78,
        'prediction_method': 'rule_based',
        'key_factors': ['Strong first serve', 'Break point saved'],
        'recommendation': 'Server favored to win',
        'risk_assessment': {'score': 35, 'level': 'Medium'}
    }

    print("\nSaving prediction...")
    pred_id = db.save_prediction(test_prediction)
    if pred_id > 0:
        print(f"Prediction saved with ID: {pred_id}")

    # Test getting recent predictions
    print("\nGetting recent predictions...")
    predictions = db.get_recent_predictions(5)
    print(f"Retrieved {len(predictions)} predictions")

    if predictions:
        print(f"Latest prediction: {predictions[0]['server']} vs {predictions[0]['receiver']}")
        print(f"Probability: {predictions[0]['server_win_probability'] * 100:.1f}%")

    # Test accuracy tracking
    print("\nGetting accuracy statistics...")
    accuracy = db.get_prediction_accuracy()
    for acc in accuracy:
        print(f"Method: {acc['prediction_method']}, Accuracy: {acc.get('accuracy', 0) * 100:.1f}%")

    print("\nTest completed successfully!")