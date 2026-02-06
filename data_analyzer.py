# data_analyzer.py - Analyzes live tennis data
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple
import pandas as pd
from collections import deque
import json


class TennisDataAnalyzer:
    """Analyzes live tennis data for prediction"""

    def __init__(self):
        self.point_history = {}
        self.game_history = {}
        self.player_profiles = {}

    def analyze_match_data(self, match_data: Dict) -> Dict:
        """Analyze match data and extract features for prediction"""

        analysis = {
            'match_info': self.extract_match_info(match_data),
            'current_state': self.analyze_current_state(match_data),
            'player_stats': self.analyze_player_stats(match_data),
            'momentum': self.calculate_momentum(match_data),
            'pressure_situation': self.assess_pressure(match_data),
            'fatigue_analysis': self.analyze_fatigue(match_data),
            'key_metrics': self.calculate_key_metrics(match_data)
        }

        return analysis

    def extract_match_info(self, match_data: Dict) -> Dict:
        """Extract basic match information"""
        info = {
            'match_id': match_data.get('match_id', 'unknown'),
            'player1': match_data.get('player1', 'Player 1'),
            'player2': match_data.get('player2', 'Player 2'),
            'tournament': match_data.get('tournament', 'Unknown'),
            'surface': match_data.get('surface', 'hard'),
            'match_type': match_data.get('match_type', 'atp'),
            'timestamp': match_data.get('timestamp', datetime.now().isoformat())
        }

        # Parse score
        score = match_data.get('score', '0-0')
        if '-' in score:
            try:
                p1_sets, p2_sets = score.split('-')
                info['set_score'] = (int(p1_sets), int(p2_sets))
            except:
                info['set_score'] = (0, 0)

        # Parse set scores
        set_scores = match_data.get('set_scores', [])
        info['set_details'] = []
        for i, set_score in enumerate(set_scores):
            if '-' in set_score:
                try:
                    p1_games, p2_games = set_score.split('-')
                    info['set_details'].append({
                        'set_number': i + 1,
                        'player1_games': int(p1_games),
                        'player2_games': int(p2_games)
                    })
                except:
                    continue

        return info

    def analyze_current_state(self, match_data: Dict) -> Dict:
        """Analyze current game state"""
        current_game = match_data.get('current_game', {})

        state = {
            'server_score': current_game.get('server_score', 0),
            'receiver_score': current_game.get('receiver_score', 0),
            'score_string': current_game.get('score_string', '0-0'),
            'is_break_point': self.is_break_point(current_game),
            'is_set_point': self.is_set_point(current_game, match_data),
            'is_game_point': self.is_game_point(current_game),
            'server_advantage': self.calculate_server_advantage(current_game),
            'points_played': current_game.get('server_score', 0) + current_game.get('receiver_score', 0)
        }

        # Determine who is serving (simplified logic)
        state['server'] = 'player1'  # Default, should be determined from data
        state['receiver'] = 'player2'

        return state

    def is_break_point(self, current_game: Dict) -> bool:
        """Check if current point is a break point"""
        server_score = current_game.get('server_score', 0)
        receiver_score = current_game.get('receiver_score', 0)

        # Break point: receiver needs 1 point to win game
        if receiver_score >= 3 and receiver_score > server_score:
            return True

        # Multiple break points
        if receiver_score >= 3 and server_score == 0:
            return True

        return False

    def is_set_point(self, current_game: Dict, match_data: Dict) -> bool:
        """Check if current point is a set point"""
        # Simplified logic - in real system, would check game score
        return False

    def is_game_point(self, current_game: Dict) -> bool:
        """Check if current point is a game point"""
        server_score = current_game.get('server_score', 0)
        receiver_score = current_game.get('receiver_score', 0)

        # Server game point
        if server_score >= 3 and server_score > receiver_score:
            return True

        # Receiver game point (break point)
        if receiver_score >= 3 and receiver_score > server_score:
            return True

        return False

    def calculate_server_advantage(self, current_game: Dict) -> float:
        """Calculate server advantage based on current score"""
        server_score = current_game.get('server_score', 0)
        receiver_score = current_game.get('receiver_score', 0)

        # Tennis scoring advantage
        score_advantage = {
            (0, 0): 0.65,  # Start of game
            (1, 0): 0.72,  # 15-0
            (2, 0): 0.80,  # 30-0
            (3, 0): 0.92,  # 40-0
            (0, 1): 0.50,  # 0-15
            (1, 1): 0.62,  # 15-15
            (2, 1): 0.70,  # 30-15
            (3, 1): 0.85,  # 40-15
            (0, 2): 0.35,  # 0-30
            (1, 2): 0.45,  # 15-30
            (2, 2): 0.55,  # 30-30
            (3, 2): 0.75,  # 40-30
            (0, 3): 0.15,  # 0-40
            (1, 3): 0.25,  # 15-40
            (2, 3): 0.35,  # 30-40
            (3, 3): 0.50,  # Deuce
            (4, 3): 0.65,  # Advantage server
            (3, 4): 0.35  # Advantage receiver
        }

        return score_advantage.get((server_score, receiver_score), 0.5)

    def analyze_player_stats(self, match_data: Dict) -> Dict:
        """Analyze player statistics"""
        player_stats = match_data.get('player_stats', {'player1': {}, 'player2': {}})
        match_stats = match_data.get('match_stats', {})

        analysis = {'player1': {}, 'player2': {}}

        for player_key in ['player1', 'player2']:
            stats = player_stats.get(player_key, {})

            # Serve analysis
            serve_analysis = {
                'first_serve_percentage': stats.get('first_serve_in', 0) / max(stats.get('first_serve_total', 1), 1),
                'first_serve_points_won': stats.get('first_serve_won', 0) / max(stats.get('first_serve_in', 1), 1),
                'second_serve_points_won': stats.get('second_serve_won', 0) / max(stats.get('second_serve_total', 1),
                                                                                  1),
                'ace_count': stats.get('aces', 0),
                'double_faults': stats.get('double_faults', 0),
                'break_points_saved': stats.get('break_points_saved', 0) / max(stats.get('break_points_faced', 1), 1)
            }

            # Match statistics
            match_analysis = {}
            for category, values in match_stats.items():
                if player_key in values:
                    match_analysis[category] = values[player_key]

            analysis[player_key] = {
                'serve': serve_analysis,
                'match': match_analysis,
                'overall_rating': self.calculate_player_rating(serve_analysis, match_analysis)
            }

        return analysis

    def calculate_player_rating(self, serve_stats: Dict, match_stats: Dict) -> float:
        """Calculate overall player rating from stats"""
        rating = 0.5  # Base rating

        # Serve quality (40% weight)
        if 'first_serve_percentage' in serve_stats:
            fs_pct = serve_stats['first_serve_percentage']
            rating += (fs_pct - 0.65) * 0.4

        if 'first_serve_points_won' in serve_stats:
            fs_won = serve_stats['first_serve_points_won']
            rating += (fs_won - 0.72) * 0.3

        # Break point saving (30% weight)
        if 'break_points_saved' in serve_stats:
            bp_saved = serve_stats['break_points_saved']
            rating += (bp_saved - 0.62) * 0.3

        return max(0.1, min(0.9, rating))

    def calculate_momentum(self, match_data: Dict) -> Dict:
        """Calculate match momentum"""
        point_history = match_data.get('point_by_point', [])

        momentum = {
            'last_5_points': [],
            'last_10_points': [],
            'current_streak': {'player': None, 'length': 0},
            'point_win_rates': {'player1': 0.5, 'player2': 0.5},
            'game_win_rates': {'player1': 0.5, 'player2': 0.5}
        }

        if point_history:
            # Analyze last points
            recent_points = point_history[-10:] if len(point_history) >= 10 else point_history

            player1_wins = sum(1 for p in recent_points if p.get('winner') == 'player1')
            player2_wins = sum(1 for p in recent_points if p.get('winner') == 'player2')
            total_points = len(recent_points)

            if total_points > 0:
                momentum['point_win_rates']['player1'] = player1_wins / total_points
                momentum['point_win_rates']['player2'] = player2_wins / total_points

                # Last 5 points
                last_5 = recent_points[-5:] if len(recent_points) >= 5 else recent_points
                momentum['last_5_points'] = [p.get('winner', 'unknown') for p in last_5]

                # Last 10 points
                momentum['last_10_points'] = [p.get('winner', 'unknown') for p in recent_points]

                # Current streak
                if recent_points:
                    last_winner = recent_points[-1].get('winner')
                    streak_length = 0
                    for point in reversed(recent_points):
                        if point.get('winner') == last_winner:
                            streak_length += 1
                        else:
                            break

                    momentum['current_streak'] = {
                        'player': last_winner,
                        'length': streak_length
                    }

        # Analyze game history from set scores
        set_details = match_data.get('set_details', [])
        if set_details:
            total_games = sum(s['player1_games'] + s['player2_games'] for s in set_details)
            if total_games > 0:
                player1_games = sum(s['player1_games'] for s in set_details)
                momentum['game_win_rates']['player1'] = player1_games / total_games
                momentum['game_win_rates']['player2'] = 1 - momentum['game_win_rates']['player1']

        # Calculate momentum score (0-1)
        momentum_score = 0.5

        # Recent points momentum
        if momentum['current_streak']['length'] >= 3:
            if momentum['current_streak']['player'] == 'player1':
                momentum_score += 0.15
            else:
                momentum_score -= 0.15

        # Point win rate momentum
        point_diff = momentum['point_win_rates']['player1'] - momentum['point_win_rates']['player2']
        momentum_score += point_diff * 0.2

        momentum['momentum_score'] = max(0, min(1, momentum_score))
        momentum[
            'momentum_player'] = 'player1' if momentum_score > 0.55 else 'player2' if momentum_score < 0.45 else 'balanced'

        return momentum

    def assess_pressure(self, match_data: Dict) -> Dict:
        """Assess pressure situation"""
        current_state = self.analyze_current_state(match_data)
        match_info = self.extract_match_info(match_data)

        pressure = {
            'level': 'low',  # low, medium, high, extreme
            'situations': [],
            'player1_pressure': 0.5,
            'player2_pressure': 0.5
        }

        # Check for break point
        if current_state.get('is_break_point'):
            pressure['situations'].append('break_point')
            pressure['level'] = 'high'
            # Server under more pressure on break point
            pressure['player1_pressure'] = 0.7 if current_state.get('server') == 'player1' else 0.3

        # Check for set point
        if current_state.get('is_set_point'):
            pressure['situations'].append('set_point')
            pressure['level'] = 'high'

        # Check for match point
        if current_state.get('is_match_point'):
            pressure['situations'].append('match_point')
            pressure['level'] = 'extreme'

        # Tournament importance
        tournament = match_info.get('tournament', '').lower()
        if any(x in tournament for x in ['grand slam', 'final', 'masters']):
            pressure['situations'].append('important_tournament')
            pressure['level'] = max(pressure['level'], 'medium')

        # Deciding set
        set_score = match_info.get('set_score', (0, 0))
        if set_score[0] == 2 and set_score[1] == 2:  # Best of 5, deciding set
            pressure['situations'].append('deciding_set')
            pressure['level'] = 'extreme'
        elif set_score[0] == 1 and set_score[1] == 1:  # Best of 3, deciding set
            pressure['situations'].append('deciding_set')
            pressure['level'] = 'high'

        # Close score in set
        set_details = match_info.get('set_details', [])
        if set_details:
            current_set = set_details[-1] if set_details else None
            if current_set:
                game_diff = abs(current_set['player1_games'] - current_set['player2_games'])
                if game_diff <= 1 and current_set['player1_games'] >= 5:
                    pressure['situations'].append('close_set')
                    pressure['level'] = max(pressure['level'], 'medium')

        # Calculate pressure scores
        pressure_score = 0.5
        if 'break_point' in pressure['situations']:
            pressure_score += 0.2
        if 'set_point' in pressure['situations']:
            pressure_score += 0.3
        if 'match_point' in pressure['situations']:
            pressure_score += 0.4
        if 'deciding_set' in pressure['situations']:
            pressure_score += 0.25
        if 'important_tournament' in pressure['situations']:
            pressure_score += 0.15

        pressure['pressure_score'] = min(1.0, pressure_score)

        return pressure

    def analyze_fatigue(self, match_data: Dict) -> Dict:
        """Analyze player fatigue"""
        fatigue = {
            'player1': {'level': 'low', 'score': 0.3},
            'player2': {'level': 'low', 'score': 0.3},
            'factors': []
        }

        # Match duration
        match_duration = match_data.get('match_duration', 0)  # In minutes
        if match_duration > 180:  # Over 3 hours
            fatigue['factors'].append('long_match')
            fatigue['player1']['score'] += 0.3
            fatigue['player2']['score'] += 0.3
        elif match_duration > 120:  # 2-3 hours
            fatigue['factors'].append('moderate_duration')
            fatigue['player1']['score'] += 0.2
            fatigue['player2']['score'] += 0.2

        # Recent long rallies
        point_history = match_data.get('point_by_point', [])
        if point_history:
            recent_rallies = [p.get('rally_length', 0) for p in point_history[-10:]]
            avg_recent_rally = sum(recent_rallies) / len(recent_rallies) if recent_rallies else 0

            if avg_recent_rally > 8:
                fatigue['factors'].append('long_rallies')
                fatigue['player1']['score'] += 0.15
                fatigue['player2']['score'] += 0.15

        # Surface impact (clay is more tiring)
        surface = match_data.get('surface', 'hard')
        if surface == 'clay':
            fatigue['factors'].append('clay_surface')
            fatigue['player1']['score'] += 0.1
            fatigue['player2']['score'] += 0.1

        # Weather conditions (if available)
        weather = match_data.get('weather', {})
        temperature = weather.get('temperature', 22)
        humidity = weather.get('humidity', 50)

        if temperature > 30:
            fatigue['factors'].append('high_temperature')
            fatigue['player1']['score'] += 0.2
            fatigue['player2']['score'] += 0.2

        if humidity > 70:
            fatigue['factors'].append('high_humidity')
            fatigue['player1']['score'] += 0.15
            fatigue['player2']['score'] += 0.15

        # Determine fatigue level
        for player in ['player1', 'player2']:
            score = fatigue[player]['score']
            if score > 0.7:
                fatigue[player]['level'] = 'high'
            elif score > 0.5:
                fatigue[player]['level'] = 'medium'
            elif score > 0.3:
                fatigue[player]['level'] = 'low'
            else:
                fatigue[player]['level'] = 'fresh'

        return fatigue

    def calculate_key_metrics(self, match_data: Dict) -> Dict:
        """Calculate key prediction metrics"""
        metrics = {}

        # Serve dominance metric
        serve_stats = match_data.get('serve_stats', {})
        if serve_stats:
            for player in ['player1', 'player2']:
                stats = serve_stats.get(player, {})
                if stats:
                    # Calculate serve dominance
                    first_serve_pct = stats.get('first_serve_percentage', 0.65)
                    first_serve_won = stats.get('first_serve_points_won', 0.72)
                    ace_rate = stats.get('aces_per_game', 0.3)

                    serve_dominance = (first_serve_pct * 0.4 + first_serve_won * 0.4 + ace_rate * 0.2)
                    metrics[f'{player}_serve_dominance'] = serve_dominance

        # Return effectiveness metric
        match_stats = match_data.get('match_stats', {})
        if 'return_points_won' in match_stats:
            for player in ['player1', 'player2']:
                return_won = match_stats['return_points_won'].get(player, 0.4)
                metrics[f'{player}_return_effectiveness'] = return_won

        # Break point conversion
        break_points = match_data.get('break_points', {})
        if break_points:
            for player in ['player1', 'player2']:
                bp_data = break_points.get(player, {})
                faced = bp_data.get('faced', 0)
                saved = bp_data.get('saved', 0)

                if faced > 0:
                    save_rate = saved / faced
                    metrics[f'{player}_break_point_save_rate'] = save_rate

        # Clutch performance (points won at important moments)
        # Simplified - in real system would analyze specific pressure points
        metrics['clutch_performance'] = {'player1': 0.5, 'player2': 0.5}

        return metrics


# Test the analyzer
if __name__ == "__main__":
    print("Testing Tennis Data Analyzer...")

    # Sample match data
    sample_match = {
        'match_id': 'test123',
        'player1': 'Novak Djokovic',
        'player2': 'Carlos Alcaraz',
        'score': '2-1',
        'set_scores': ['6-4', '3-6', '5-4'],
        'tournament': 'Wimbledon Final',
        'surface': 'grass',
        'match_type': 'atp',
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
        'match_duration': 158,
        'point_by_point': [
            {'winner': 'player1', 'server': 'player1', 'rally_length': 3},
            {'winner': 'player2', 'server': 'player1', 'rally_length': 7},
            {'winner': 'player1', 'server': 'player1', 'rally_length': 5},
            {'winner': 'player1', 'server': 'player1', 'rally_length': 4},
            {'winner': 'player2', 'server': 'player2', 'rally_length': 6}
        ]
    }

    analyzer = TennisDataAnalyzer()
    analysis = analyzer.analyze_match_data(sample_match)

    print("\nAnalysis Results:")
    print(f"Match: {analysis['match_info']['player1']} vs {analysis['match_info']['player2']}")
    print(f"Surface: {analysis['match_info']['surface']}")
    print(f"Current Game Score: {analysis['current_state']['score_string']}")
    print(f"Is Break Point: {analysis['current_state']['is_break_point']}")
    print(f"Server Advantage: {analysis['current_state']['server_advantage']:.2f}")
    print(f"Momentum Score: {analysis['momentum']['momentum_score']:.2f}")
    print(f"Pressure Level: {analysis['pressure_situation']['level']}")
    print(f"Player 1 Fatigue: {analysis['fatigue_analysis']['player1']['level']}")
    print(f"Player 2 Fatigue: {analysis['fatigue_analysis']['player2']['level']}")