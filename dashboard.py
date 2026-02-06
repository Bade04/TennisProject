# dashboard.py - Real-time dashboard for predictions
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import time
from typing import Dict, List
import json
from database import TennisDatabase

# Page configuration
st.set_page_config(
    page_title="Tennis Live Predictor",
    page_icon="🎾",
    layout="wide",
    initial_sidebar_state="expanded"
)


class TennisDashboard:
    """Streamlit dashboard for tennis predictions"""

    def __init__(self):
        self.db = TennisDatabase()
        self.setup_ui()

    def setup_ui(self):
        """Setup the dashboard UI"""

        # Custom CSS
        st.markdown("""
            <style>
            .main-header {
                font-size: 2.5rem;
                color: #1E88E5;
                text-align: center;
                margin-bottom: 2rem;
            }
            .prediction-card {
                padding: 1.5rem;
                border-radius: 10px;
                background-color: #f0f2f6;
                margin-bottom: 1rem;
            }
            .high-confidence {
                border-left: 5px solid #4CAF50;
            }
            .medium-confidence {
                border-left: 5px solid #FFC107;
            }
            .low-confidence {
                border-left: 5px solid #F44336;
            }
            .stat-card {
                padding: 1rem;
                border-radius: 8px;
                background-color: white;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            </style>
        """, unsafe_allow_html=True)

        # Header
        st.markdown('<h1 class="main-header">🎾 Tennis Live Predictor</h1>', unsafe_allow_html=True)

        # Sidebar
        with st.sidebar:
            st.title("Settings")

            # Auto-refresh toggle
            auto_refresh = st.checkbox("Auto-refresh (10 seconds)", value=True)
            refresh_rate = st.slider("Refresh rate (seconds)", 5, 60, 10)

            # Display options
            st.subheader("Display Options")
            show_predictions = st.checkbox("Show Live Predictions", value=True)
            show_statistics = st.checkbox("Show Statistics", value=True)
            show_accuracy = st.checkbox("Show Accuracy", value=True)

            # Data management
            st.subheader("Data Management")
            if st.button("Clear Old Data (30+ days)"):
                self.db.clear_old_data(30)
                st.success("Old data cleared!")

            # About section
            st.markdown("---")
            st.markdown("### About")
            st.markdown("""
                This system predicts the winner of the next game in live tennis matches
                using real-time statistics and machine learning.

                **Features:**
                - Real-time data from FlashScore
                - 13-factor prediction model
                - Live probability updates
                - Historical accuracy tracking
            """)

    def display_live_predictions(self):
        """Display live predictions"""
        st.header("📊 Live Predictions")

        # Get recent predictions
        predictions = self.db.get_recent_predictions(limit=20)

        if not predictions:
            st.info("No live predictions available. Waiting for match data...")
            return

        # Create tabs for different views
        tab1, tab2, tab3 = st.tabs(["Current Predictions", "Match History", "Prediction Trends"])

        with tab1:
            self.display_current_predictions(predictions)

        with tab2:
            self.display_match_history()

        with tab3:
            self.display_prediction_trends()

    def display_current_predictions(self, predictions: List[Dict]):
        """Display current predictions in cards"""

        # Group predictions by match
        matches = {}
        for pred in predictions:
            match_id = pred['match_id']
            if match_id not in matches:
                matches[match_id] = {
                    'match_id': match_id,
                    'player1': pred.get('player1', 'Unknown'),
                    'player2': pred.get('player2', 'Unknown'),
                    'tournament': pred.get('tournament', 'Unknown'),
                    'latest_prediction': pred,
                    'all_predictions': []
                }
            matches[match_id]['all_predictions'].append(pred)

        # Display each match
        for match_id, match_data in matches.items():
            pred = match_data['latest_prediction']

            # Determine confidence class
            confidence = pred.get('confidence', 0.5)
            if confidence > 0.7:
                confidence_class = "high-confidence"
            elif confidence > 0.5:
                confidence_class = "medium-confidence"
            else:
                confidence_class = "low-confidence"

            # Create prediction card
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])

                with col1:
                    st.subheader(f"{match_data['player1']} vs {match_data['player2']}")
                    st.caption(f"🏆 {match_data['tournament']}")
                    st.caption(f"🆔 {match_id}")

                with col2:
                    # Win probability bars
                    server_prob = pred.get('server_win_probability', 0.5) * 100
                    receiver_prob = pred.get('receiver_win_probability', 0.5) * 100

                    # Create progress bars
                    st.progress(server_prob / 100, text=f"Server: {server_prob:.1f}%")
                    st.progress(receiver_prob / 100, text=f"Receiver: {receiver_prob:.1f}%")

                with col3:
                    # Prediction info
                    st.metric(
                        label="Predicted Winner",
                        value=pred.get('predicted_winner', 'Unknown')
                    )
                    st.metric(
                        label="Confidence",
                        value=f"{confidence * 100:.1f}%"
                    )

                # Key factors
                with st.expander("See prediction details"):
                    col_a, col_b = st.columns(2)

                    with col_a:
                        st.write("**Key Factors:**")
                        key_factors = pred.get('key_factors', [])
                        if isinstance(key_factors, str):
                            try:
                                key_factors = json.loads(key_factors)
                            except:
                                key_factors = [key_factors]

                        for factor in key_factors[:5]:  # Show top 5
                            st.write(f"• {factor}")

                    with col_b:
                        st.write("**Risk Assessment:**")
                        risk_level = pred.get('risk_level', 'Unknown')
                        risk_score = pred.get('risk_score', 0)
                        st.write(f"Level: {risk_level}")
                        st.write(f"Score: {risk_score}/100")

                        st.write("**Recommendation:**")
                        st.info(pred.get('recommendation', 'No recommendation'))

                st.markdown("---")

    def display_match_history(self):
        """Display match history"""
        st.subheader("Match History")

        # Get all unique matches from predictions
        predictions = self.db.get_recent_predictions(limit=100)
        match_ids = list(set([p['match_id'] for p in predictions]))

        if not match_ids:
            st.info("No match history available")
            return

        # Create select box for match selection
        selected_match = st.selectbox(
            "Select Match",
            match_ids,
            format_func=lambda x: f"{x[:8]}..."
        )

        if selected_match:
            # Get predictions for selected match
            match_predictions = [p for p in predictions if p['match_id'] == selected_match]

            if match_predictions:
                # Display match info
                match_info = match_predictions[0]
                st.write(f"**Match:** {match_info.get('player1', 'Unknown')} vs {match_info.get('player2', 'Unknown')}")
                st.write(f"**Tournament:** {match_info.get('tournament', 'Unknown')}")

                # Create prediction timeline
                self.display_prediction_timeline(match_predictions)

                # Show prediction accuracy for this match
                if len(match_predictions) > 1:
                    correct_predictions = sum(1 for p in match_predictions if p.get('correct', False))
                    total_predictions = len(match_predictions)

                    if total_predictions > 0:
                        accuracy = correct_predictions / total_predictions
                        st.metric(
                            "Match Prediction Accuracy",
                            f"{accuracy * 100:.1f}%",
                            delta=f"{correct_predictions}/{total_predictions}"
                        )

    def display_prediction_timeline(self, predictions: List[Dict]):
        """Display prediction timeline chart"""

        # Prepare data for timeline
        timeline_data = []
        for pred in predictions:
            timeline_data.append({
                'timestamp': pd.to_datetime(pred['timestamp']),
                'server_prob': pred['server_win_probability'] * 100,
                'confidence': pred['confidence'] * 100,
                'predicted_winner': pred['predicted_winner']
            })

        df = pd.DataFrame(timeline_data)

        if len(df) > 0:
            # Create timeline chart
            fig = make_subplots(specs=[[{"secondary_y": True}]])

            # Add probability line
            fig.add_trace(
                go.Scatter(
                    x=df['timestamp'],
                    y=df['server_prob'],
                    mode='lines+markers',
                    name='Server Win Probability',
                    line=dict(color='#1E88E5', width=3),
                    marker=dict(size=8)
                ),
                secondary_y=False
            )

            # Add confidence area
            fig.add_trace(
                go.Scatter(
                    x=df['timestamp'],
                    y=df['confidence'],
                    mode='lines',
                    name='Confidence',
                    line=dict(color='#4CAF50', width=2, dash='dash'),
                    fill='tozeroy',
                    fillcolor='rgba(76, 175, 80, 0.1)'
                ),
                secondary_y=True
            )

            # Update layout
            fig.update_layout(
                title="Prediction Timeline",
                xaxis_title="Time",
                yaxis_title="Win Probability (%)",
                hovermode='x unified',
                height=400,
                showlegend=True
            )

            fig.update_yaxes(
                title_text="Win Probability (%)",
                secondary_y=False,
                range=[0, 100]
            )

            fig.update_yaxes(
                title_text="Confidence (%)",
                secondary_y=True,
                range=[0, 100]
            )

            st.plotly_chart(fig, use_container_width=True)

    def display_prediction_trends(self):
        """Display prediction trends and statistics"""
        st.subheader("Prediction Trends")

        # Get accuracy statistics
        accuracy_data = self.db.get_prediction_accuracy()

        if accuracy_data:
            # Create accuracy chart
            df_accuracy = pd.DataFrame(accuracy_data)

            fig = go.Figure()

            # Add bars for accuracy
            fig.add_trace(go.Bar(
                x=df_accuracy['prediction_method'],
                y=df_accuracy['accuracy'] * 100,
                name='Accuracy',
                marker_color='#4CAF50',
                text=df_accuracy['accuracy'].apply(lambda x: f'{x * 100:.1f}%'),
                textposition='auto'
            ))

            # Add total predictions
            fig.add_trace(go.Scatter(
                x=df_accuracy['prediction_method'],
                y=df_accuracy['total_predictions'],
                name='Total Predictions',
                mode='lines+markers',
                line=dict(color='#FF9800', width=2),
                marker=dict(size=10),
                yaxis='y2'
            ))

            # Update layout
            fig.update_layout(
                title="Prediction Method Performance",
                xaxis_title="Prediction Method",
                yaxis=dict(
                    title="Accuracy (%)",
                    range=[0, 100]
                ),
                yaxis2=dict(
                    title="Total Predictions",
                    overlaying='y',
                    side='right'
                ),
                height=400,
                showlegend=True
            )

            st.plotly_chart(fig, use_container_width=True)

            # Display statistics table
            st.subheader("Detailed Statistics")

            # Calculate additional metrics
            df_accuracy['success_rate'] = df_accuracy['correct_predictions'] / df_accuracy['total_predictions']
            df_accuracy['avg_confidence'] = 0.7  # Placeholder - would need to calculate from actual data

            # Display table
            st.dataframe(
                df_accuracy[['prediction_method', 'total_predictions',
                             'correct_predictions', 'accuracy', 'success_rate']].round(3),
                use_container_width=True
            )
        else:
            st.info("No accuracy data available yet. Make some predictions first!")

    def display_statistics(self):
        """Display general statistics"""
        st.header("📈 Statistics")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                label="Total Predictions",
                value="1,234",
                delta="+24 today"
            )

        with col2:
            st.metric(
                label="Overall Accuracy",
                value="72.5%",
                delta="+2.3%"
            )

        with col3:
            st.metric(
                label="Active Matches",
                value="8",
                delta="+2"
            )

        # Recent activity
        st.subheader("Recent Activity")

        # Create sample activity data
        activity_data = pd.DataFrame({
            'Time': ['10:30', '10:25', '10:20', '10:15', '10:10'],
            'Match': ['Djokovic vs Alcaraz', 'Swiatek vs Sabalenka',
                      'Medvedev vs Sinner', 'Gauff vs Jabeur', 'Tsitsipas vs Rune'],
            'Prediction': ['Djokovic (75%)', 'Swiatek (68%)', 'Sinner (52%)',
                           'Gauff (61%)', 'Tsitsipas (57%)'],
            'Result': ['✅', '❌', '✅', '✅', '❌']
        })

        st.dataframe(activity_data, use_container_width=True)

    def run(self):
        """Run the dashboard"""

        # Main content area
        col1, col2 = st.columns([3, 1])

        with col1:
            self.display_live_predictions()

        with col2:
            # Quick stats sidebar
            st.header("⚡ Quick Stats")

            # Sample stats
            stats_data = {
                "Most Accurate Method": "ML Model (78.3%)",
                "Best Surface for Predictions": "Hard Court (75.2%)",
                "Most Predictable Player": "Djokovic (81.4%)",
                "Avg Prediction Confidence": "68.7%",
                "Current Success Streak": "7 correct"
            }

            for stat, value in stats_data.items():
                with st.container():
                    st.markdown(f'<div class="stat-card"><strong>{stat}:</strong><br>{value}</div>',
                                unsafe_allow_html=True)

            # Refresh button
            if st.button("🔄 Refresh Now", use_container_width=True):
                st.rerun()

        # Auto-refresh logic
        if st.session_state.get('auto_refresh', True):
            time.sleep(10)  # Refresh every 10 seconds
            st.rerun()


# Run the dashboard
if __name__ == "__main__":
    # For testing without Streamlit
    print("Dashboard module loaded successfully!")
    print("To run the dashboard, use: streamlit run dashboard.py")

    # Test database connection
    try:
        db = TennisDatabase()
        predictions = db.get_recent_predictions(5)
        print(f"\nDatabase test: Found {len(predictions)} recent predictions")

        if predictions:
            print(f"Latest: {predictions[0]['server']} vs {predictions[0]['receiver']}")
    except Exception as e:
        print(f"Database test failed: {e}")