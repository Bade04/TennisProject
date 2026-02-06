# config.py - Configuration for live tennis prediction
import os
from datetime import datetime

# API and scraping configuration
API_CONFIG = {
    'flashscore': {
        'base_url': 'https://www.flashscore.com',
        'tennis_url': 'https://www.flashscore.com/tennis/',
        'match_url': 'https://www.flashscore.com/match/{match_id}/',
        'headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
    },
    'scorestream': {
        'base_url': 'https://scorestream.com',
        'api_url': 'https://scorestream.com/api'
    },
    'sofascore': {
        'api_url': 'https://api.sofascore.com/api/v1',
        'headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    }
}

# Prediction configuration
PREDICTION_CONFIG = {
    'update_interval': 30,  # Update every 30 seconds
    'prediction_history_size': 100,
    'min_points_for_prediction': 3,  # Minimum points played in current game
    'confidence_threshold': 0.65,  # Minimum confidence to show prediction
    'factors': {
        'serve_quality_weight': 0.25,
        'recent_form_weight': 0.15,
        'fatigue_weight': 0.12,
        'pressure_weight': 0.18,
        'momentum_weight': 0.10,
        'surface_weight': 0.08,
        'matchup_weight': 0.07,
        'conditions_weight': 0.05
    }
}

# Database configuration
DB_CONFIG = {
    'predictions_db': 'tennis_predictions.db',
    'matches_db': 'tennis_matches.db',
    'players_db': 'tennis_players.db'
}

# File paths
PATHS = {
    'data_dir': 'data',
    'models_dir': 'models',
    'logs_dir': 'logs',
    'cache_dir': 'cache'
}

# Create directories
for path in PATHS.values():
    os.makedirs(path, exist_ok=True)

# Tournament importance levels
TOURNAMENT_IMPORTANCE = {
    'grand_slam': 1.0,
    'atp_1000': 0.85,
    'atp_500': 0.75,
    'atp_250': 0.65,
    'wta_1000': 0.85,
    'wta_500': 0.75,
    'wta_250': 0.65,
    'challenger': 0.55,
    'itf': 0.45,
    'exhibition': 0.3
}

# Surface characteristics
SURFACE_FACTORS = {
    'hard': {'speed': 0.7, 'bounce': 0.6, 'serve_advantage': 0.65},
    'clay': {'speed': 0.4, 'bounce': 0.8, 'serve_advantage': 0.55},
    'grass': {'speed': 0.9, 'bounce': 0.4, 'serve_advantage': 0.75},
    'carpet': {'speed': 0.8, 'bounce': 0.5, 'serve_advantage': 0.70}
}

# Time zones for tournaments
TOURNAMENT_TIMEZONES = {
    'Australian Open': 'Australia/Sydney',
    'French Open': 'Europe/Paris',
    'Wimbledon': 'Europe/London',
    'US Open': 'America/New_York',
    'Indian Wells': 'America/Los_Angeles',
    'Miami Open': 'America/New_York',
    'Monte Carlo': 'Europe/Monaco',
    'Madrid Open': 'Europe/Madrid',
    'Italian Open': 'Europe/Rome',
    'Canadian Open': 'America/Toronto',
    'Cincinnati Open': 'America/New_York',
    'Shanghai Masters': 'Asia/Shanghai',
    'Paris Masters': 'Europe/Paris',
    'ATP Finals': 'Europe/Turin'
}