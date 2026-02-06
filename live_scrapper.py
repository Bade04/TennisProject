# live_scraper.py - Scrapes live tennis data from FlashScore
import requests
from bs4 import BeautifulSoup
import json
import time
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LiveTennisScraper:
    """Scrapes live tennis data from FlashScore and other sources"""

    def __init__(self, use_selenium=True):
        self.use_selenium = use_selenium
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        if use_selenium:
            self.init_selenium()

        self.cache = {}
        self.last_update = {}

    def init_selenium(self):
        """Initialize Selenium driver for JavaScript-heavy sites"""
        chrome_options = Options()
        chrome_options.add_argument('--headless')  # Run in background
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')

        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(30)
            logger.info("Selenium WebDriver initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Selenium: {e}")
            self.use_selenium = False

    def get_live_matches(self) -> List[Dict]:
        """Get list of all live tennis matches"""
        try:
            url = "https://www.flashscore.com/tennis/"

            if self.use_selenium:
                return self.get_live_matches_selenium(url)
            else:
                return self.get_live_matches_requests(url)

        except Exception as e:
            logger.error(f"Error getting live matches: {e}")
            return []

    def get_live_matches_requests(self, url: str) -> List[Dict]:
        """Get live matches using requests"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')

            matches = []

            # Find live match sections
            live_sections = soup.find_all('div', class_=re.compile(r'event__match--live'))

            for match_div in live_sections:
                try:
                    match_id = match_div.get('id', '').replace('g_1_', '')

                    # Extract team names
                    home_team = match_div.find('div', class_='event__participant--home')
                    away_team = match_div.find('div', class_='event__participant--away')

                    # Extract score
                    home_score = match_div.find('div', class_='event__score--home')
                    away_score = match_div.find('div', class_='event__score--away')

                    # Extract match status
                    status = match_div.find('div', class_='event__stage')

                    if home_team and away_team:
                        match_data = {
                            'match_id': match_id,
                            'player1': home_team.text.strip(),
                            'player2': away_team.text.strip(),
                            'score': f"{home_score.text.strip() if home_score else '0'}-{away_score.text.strip() if away_score else '0'}",
                            'status': status.text.strip() if status else 'Live',
                            'tournament': self.extract_tournament(match_div),
                            'timestamp': datetime.now().isoformat()
                        }
                        matches.append(match_data)

                except Exception as e:
                    logger.debug(f"Error parsing match: {e}")
                    continue

            logger.info(f"Found {len(matches)} live matches")
            return matches

        except Exception as e:
            logger.error(f"Error in get_live_matches_requests: {e}")
            return []

    def get_live_matches_selenium(self, url: str) -> List[Dict]:
        """Get live matches using Selenium (more reliable)"""
        try:
            self.driver.get(url)
            time.sleep(3)  # Wait for page to load

            # Wait for matches to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "event__match"))
            )

            # Get page source and parse with BeautifulSoup
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')

            matches = []
            match_elements = soup.find_all('div', class_=re.compile(r'event__match'))

            for elem in match_elements:
                try:
                    # Check if match is live
                    if 'event__match--live' in elem.get('class', []):
                        match_data = self.parse_match_element(elem)
                        if match_data:
                            matches.append(match_data)

                except Exception as e:
                    logger.debug(f"Error parsing match element: {e}")
                    continue

            logger.info(f"Found {len(matches)} live matches via Selenium")
            return matches

        except Exception as e:
            logger.error(f"Error in get_live_matches_selenium: {e}")
            return []

    def parse_match_element(self, elem) -> Optional[Dict]:
        """Parse individual match element"""
        try:
            match_id = elem.get('id', '').replace('g_1_', '')

            # Extract player names
            home_elem = elem.find('div', class_='event__participant--home')
            away_elem = elem.find('div', class_='event__participant--away')

            # Extract scores
            home_score = elem.find('div', class_=re.compile(r'event__score--home'))
            away_score = elem.find('div', class_=re.compile(r'event__score--away'))

            # Extract set scores
            set_scores = []
            score_elems = elem.find_all('div', class_=re.compile(r'event__part'))
            for score_elem in score_elems:
                score_text = score_elem.text.strip()
                if '-' in score_text:
                    set_scores.append(score_text)

            # Extract tournament
            tournament_elem = elem.find_parent('div', class_=re.compile(r'event__titleBox'))
            tournament = tournament_elem.text.strip() if tournament_elem else "Unknown"

            if home_elem and away_elem:
                return {
                    'match_id': match_id,
                    'player1': home_elem.text.strip(),
                    'player2': away_elem.text.strip(),
                    'score': f"{home_score.text.strip() if home_score else '0'}-{away_score.text.strip() if away_score else '0'}",
                    'set_scores': set_scores,
                    'tournament': tournament,
                    'status': 'Live',
                    'timestamp': datetime.now().isoformat(),
                    'surface': self.detect_surface(tournament),
                    'match_type': self.detect_match_type(tournament)
                }

        except Exception as e:
            logger.debug(f"Error in parse_match_element: {e}")

        return None

    def get_match_details(self, match_id: str) -> Dict:
        """Get detailed statistics for a specific match"""
        try:
            url = f"https://www.flashscore.com/match/{match_id}/"

            if self.use_selenium:
                return self.get_match_details_selenium(url, match_id)
            else:
                return self.get_match_details_requests(url, match_id)

        except Exception as e:
            logger.error(f"Error getting match details for {match_id}: {e}")
            return {}

    def get_match_details_selenium(self, url: str, match_id: str) -> Dict:
        """Get match details using Selenium"""
        try:
            self.driver.get(url)
            time.sleep(4)  # Wait for page to load

            # Click on statistics tab
            try:
                stats_tab = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'Statistics')]"))
                )
                stats_tab.click()
                time.sleep(2)
            except:
                logger.debug("Statistics tab not found")

            # Parse the page
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')

            match_details = {
                'match_id': match_id,
                'timestamp': datetime.now().isoformat(),
                'current_game': self.extract_current_game(soup),
                'match_stats': self.extract_match_stats(soup),
                'player_stats': self.extract_player_stats(soup),
                'point_by_point': self.extract_point_history(soup),
                'serve_stats': self.extract_serve_stats(soup),
                'break_points': self.extract_break_points(soup)
            }

            return match_details

        except Exception as e:
            logger.error(f"Error in get_match_details_selenium: {e}")
            return {}

    def extract_current_game(self, soup) -> Dict:
        """Extract current game state"""
        try:
            # Look for current game score
            game_score_elem = soup.find('div', class_=re.compile(r'currentGame'))
            if game_score_elem:
                score_text = game_score_elem.text.strip()
                if ':' in score_text:
                    server_score, receiver_score = score_text.split(':')
                    return {
                        'server_score': int(server_score.strip()),
                        'receiver_score': int(receiver_score.strip()),
                        'score_string': score_text
                    }

            # Alternative method: look for live score
            score_elems = soup.find_all('div', class_=re.compile(r'scoreboard'))
            for elem in score_elems:
                score_text = elem.text.strip()
                if any(x in score_text for x in ['15', '30', '40', 'AD', 'Love']):
                    return {
                        'score_string': score_text,
                        'server_score': self.parse_tennis_score(score_text, 'server'),
                        'receiver_score': self.parse_tennis_score(score_text, 'receiver')
                    }

        except Exception as e:
            logger.debug(f"Error extracting current game: {e}")

        return {'server_score': 0, 'receiver_score': 0, 'score_string': '0-0'}

    def parse_tennis_score(self, score_text: str, player: str) -> int:
        """Parse tennis score string to point count"""
        score_map = {'0': 0, '15': 1, '30': 2, '40': 3, 'AD': 4}

        try:
            if '-' in score_text:
                parts = score_text.split('-')
                if player == 'server':
                    return score_map.get(parts[0].strip(), 0)
                else:
                    return score_map.get(parts[1].strip(), 0)
        except:
            pass

        return 0

    def extract_match_stats(self, soup) -> Dict:
        """Extract match statistics"""
        stats = {}
        try:
            # Look for statistics table
            stats_table = soup.find('div', class_=re.compile(r'statistics'))
            if stats_table:
                rows = stats_table.find_all('div', class_=re.compile(r'stat__row'))

                for row in rows:
                    try:
                        category_elem = row.find('div', class_=re.compile(r'stat__category'))
                        home_elem = row.find('div', class_=re.compile(r'stat__homeValue'))
                        away_elem = row.find('div', class_=re.compile(r'stat__awayValue'))

                        if category_elem and home_elem and away_elem:
                            category = category_elem.text.strip()
                            home_value = self.parse_stat_value(home_elem.text.strip())
                            away_value = self.parse_stat_value(away_elem.text.strip())

                            stats[category] = {
                                'player1': home_value,
                                'player2': away_value
                            }
                    except:
                        continue

        except Exception as e:
            logger.debug(f"Error extracting match stats: {e}")

        return stats

    def parse_stat_value(self, value_str: str):
        """Parse statistic value (could be number, percentage, or ratio)"""
        try:
            # Remove percentage sign
            if '%' in value_str:
                return float(value_str.replace('%', '').strip()) / 100

            # Check for ratio (e.g., "3/5")
            if '/' in value_str:
                num, denom = value_str.split('/')
                try:
                    num_f = float(num.strip())
                    denom_f = float(denom.strip())
                    return num_f / denom_f if denom_f > 0 else 0
                except:
                    return value_str

            # Try to convert to float
            return float(value_str.strip())
        except:
            return value_str

    def extract_player_stats(self, soup) -> Dict:
        """Extract player-specific statistics"""
        player_stats = {'player1': {}, 'player2': {}}

        try:
            # Look for player stats sections
            player_sections = soup.find_all('div', class_=re.compile(r'playerStats'))

            for i, section in enumerate(player_sections[:2]):
                player_key = f'player{i + 1}'
                stats = {}

                # Extract various stats
                stat_items = section.find_all('div', class_=re.compile(r'statItem'))
                for item in stat_items:
                    try:
                        label_elem = item.find('div', class_=re.compile(r'statLabel'))
                        value_elem = item.find('div', class_=re.compile(r'statValue'))

                        if label_elem and value_elem:
                            label = label_elem.text.strip().lower().replace(' ', '_')
                            value = self.parse_stat_value(value_elem.text.strip())
                            stats[label] = value
                    except:
                        continue

                player_stats[player_key] = stats

        except Exception as e:
            logger.debug(f"Error extracting player stats: {e}")

        return player_stats

    def extract_point_history(self, soup) -> List[Dict]:
        """Extract point-by-point history if available"""
        point_history = []

        try:
            # Look for point history section
            point_section = soup.find('div', class_=re.compile(r'pointHistory'))
            if point_section:
                points = point_section.find_all('div', class_=re.compile(r'point'))

                for point in points:
                    try:
                        point_data = {
                            'point_number': len(point_history) + 1,
                            'winner': point.get('data-winner', 'unknown'),
                            'server': point.get('data-server', 'unknown'),
                            'rally_length': int(point.get('data-rally', 0)),
                            'shot_type': point.get('data-shot', 'unknown')
                        }
                        point_history.append(point_data)
                    except:
                        continue

        except Exception as e:
            logger.debug(f"Error extracting point history: {e}")

        return point_history

    def extract_serve_stats(self, soup) -> Dict:
        """Extract serve statistics"""
        serve_stats = {'player1': {}, 'player2': {}}

        try:
            # Look for serve stats
            serve_section = soup.find('div', class_=re.compile(r'serveStats'))
            if serve_section:
                # Parse serve data
                serve_data = serve_section.find_all('div', class_=re.compile(r'serveData'))

                for i, data in enumerate(serve_data[:2]):
                    player_key = f'player{i + 1}'
                    stats = {}

                    # Extract serve metrics
                    metrics = data.find_all('div', class_=re.compile(r'metric'))
                    for metric in metrics:
                        try:
                            label = metric.find('div', class_=re.compile(r'label'))
                            value = metric.find('div', class_=re.compile(r'value'))

                            if label and value:
                                stat_name = label.text.strip().lower().replace(' ', '_')
                                stats[stat_name] = self.parse_stat_value(value.text.strip())
                        except:
                            continue

                    serve_stats[player_key] = stats

        except Exception as e:
            logger.debug(f"Error extracting serve stats: {e}")

        return serve_stats

    def extract_break_points(self, soup) -> Dict:
        """Extract break point statistics"""
        break_points = {'player1': {'faced': 0, 'saved': 0}, 'player2': {'faced': 0, 'saved': 0}}

        try:
            # Look for break point stats
            bp_section = soup.find('div', class_=re.compile(r'breakPoints'))
            if bp_section:
                bp_items = bp_section.find_all('div', class_=re.compile(r'bpItem'))

                for item in bp_items:
                    try:
                        player_elem = item.find('div', class_=re.compile(r'player'))
                        faced_elem = item.find('div', class_=re.compile(r'faced'))
                        saved_elem = item.find('div', class_=re.compile(r'saved'))

                        if player_elem and faced_elem and saved_elem:
                            player_text = player_elem.text.strip().lower()
                            player_key = 'player1' if '1' in player_text else 'player2'

                            faced = self.parse_stat_value(faced_elem.text.strip())
                            saved = self.parse_stat_value(saved_elem.text.strip())

                            if isinstance(faced, (int, float)) and isinstance(saved, (int, float)):
                                break_points[player_key]['faced'] = faced
                                break_points[player_key]['saved'] = saved
                    except:
                        continue

        except Exception as e:
            logger.debug(f"Error extracting break points: {e}")

        return break_points

    def detect_surface(self, tournament: str) -> str:
        """Detect surface from tournament name"""
        tournament_lower = tournament.lower()

        if any(x in tournament_lower for x in ['wimbledon', 'queens', 'halle', 's-hertogenbosch']):
            return 'grass'
        elif any(x in tournament_lower for x in
                 ['french', 'roland', 'rome', 'monte carlo', 'madrid', 'barcelona', 'clay']):
            return 'clay'
        elif any(x in tournament_lower for x in ['indoor', 'carpet']):
            return 'carpet'
        else:
            return 'hard'  # Default

    def detect_match_type(self, tournament: str) -> str:
        """Detect if match is ATP or WTA"""
        tournament_lower = tournament.lower()

        if any(x in tournament_lower for x in ['wta', 'women', 'ladies']):
            return 'wta'
        else:
            return 'atp'  # Default

    def get_player_info(self, player_name: str) -> Dict:
        """Get additional player information"""
        # This could be extended to query player database
        return {
            'name': player_name,
            'rank': 100,  # Default
            'country': 'Unknown',
            'age': 25,
            'height': 180,
            'plays': 'right-handed'
        }

    def close(self):
        """Close resources"""
        if hasattr(self, 'driver'):
            self.driver.quit()


# Test the scraper
if __name__ == "__main__":
    print("Testing Live Tennis Scraper...")
    scraper = LiveTennisScraper(use_selenium=False)  # Start without Selenium

    # Get live matches
    print("\nFetching live matches...")
    matches = scraper.get_live_matches()

    if matches:
        print(f"\nFound {len(matches)} live matches:")
        for match in matches[:5]:  # Show first 5
            print(f"  {match['player1']} vs {match['player2']} - {match['score']}")

        # Get details for first match
        print(f"\nGetting details for match: {matches[0]['match_id']}")
        details = scraper.get_match_details(matches[0]['match_id'])

        if details:
            print(f"\nMatch Details:")
            print(f"  Current Game: {details.get('current_game', {})}")
            print(f"  Statistics available: {len(details.get('match_stats', {}))} categories")
    else:
        print("No live matches found")

    scraper.close()