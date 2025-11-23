"""
Flask API for NBA Player Stats
Provides endpoints to fetch player stats vs teams
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from flasgger import Swagger, swag_from
from nba_api.stats.endpoints import playergamelog
from nba_api.stats.static import players, teams
import pandas as pd
import time

app = Flask(__name__)
CORS(app)  # Enable CORS for React to communicate with Flask

# Configure Swagger
swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec',
            "route": '/apispec.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/"
}

swagger_template = {
    "info": {
        "title": "NBA Player Stats API",
        "description": "API for fetching NBA player statistics vs specific opponents",
        "version": "1.0.0"
    },
    "basePath": "/",
    "schemes": ["http"]
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)

def get_player_id(player_name):
    """Get player ID from player name"""
    all_players = players.get_players()
    player = [p for p in all_players if p['full_name'].lower() == player_name.lower()]
    if player:
        return player[0]['id']
    return None

def get_player_stats_vs_teams(player_name, seasons=['2023-24', '2024-25', '2025-26']):
    """
    Get player's game-by-game stats organized by opponent
    
    Args:
        player_name: Full name of player (e.g., "Tyrese Maxey")
        seasons: List of seasons to pull (e.g., ['2023-24', '2024-25'])
    
    Returns:
        Dictionary with stats organized by opponent team
    """
    
    # Get player ID
    player_id = get_player_id(player_name)
    if not player_id:
        return None
    
    all_games = []
    
    # Fetch game logs for each season
    for season in seasons:
        try:
            gamelog = playergamelog.PlayerGameLog(
                player_id=player_id,
                season=season,
                season_type_all_star='Regular Season'
            )
            
            df = gamelog.get_data_frames()[0]
            all_games.append(df)
            
            # Be nice to the API - small delay between requests
            time.sleep(0.6)
            
        except Exception as e:
            print(f"Error fetching {season}: {e}")
            continue
    
    if not all_games:
        return None
    
    # Combine all seasons
    combined_df = pd.concat(all_games, ignore_index=True)
    
    # Get team abbreviations for matchups
    combined_df['OPP_TEAM'] = combined_df['MATCHUP'].apply(
        lambda x: x.split()[-1] if '@' in x or 'vs.' in x else None
    )
    
    # Select relevant columns
    stats_columns = [
        'GAME_DATE', 'MATCHUP', 'OPP_TEAM', 'WL',
        'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV',
        'FGM', 'FGA', 'FG3M', 'FG3A', 'FTM', 'FTA', 'PLUS_MINUS'
    ]
    
    game_stats = combined_df[stats_columns].copy()
    
    # Organize by opponent
    stats_by_opponent = {}
    
    for opponent in game_stats['OPP_TEAM'].unique():
        if opponent:
            opp_games = game_stats[game_stats['OPP_TEAM'] == opponent].copy()
            
            # Calculate fantasy score
            opp_games['FANTASY_SCORE'] = (
                opp_games['PTS'] + 
                1.2 * opp_games['REB'] + 
                1.5 * opp_games['AST'] + 
                3 * opp_games['STL'] + 
                3 * opp_games['BLK'] - 
                opp_games['TOV']
            )
            
            # Calculate averages
            avg_stats = {
                'games_played': len(opp_games),
                'avg_min': round(opp_games['MIN'].mean(), 1),
                'avg_pts': round(opp_games['PTS'].mean(), 1),
                'avg_reb': round(opp_games['REB'].mean(), 1),
                'avg_ast': round(opp_games['AST'].mean(), 1),
                'avg_stl': round(opp_games['STL'].mean(), 1),
                'avg_blk': round(opp_games['BLK'].mean(), 1),
                'avg_tov': round(opp_games['TOV'].mean(), 1),
                'avg_fgm': round(opp_games['FGM'].mean(), 1),
                'avg_fga': round(opp_games['FGA'].mean(), 1),
                'avg_3pm': round(opp_games['FG3M'].mean(), 1),
                'avg_3pa': round(opp_games['FG3A'].mean(), 1),
                'avg_ftm': round(opp_games['FTM'].mean(), 1),
                'avg_fta': round(opp_games['FTA'].mean(), 1),
                'avg_fantasy': round(opp_games['FANTASY_SCORE'].mean(), 1),
                'wins': len(opp_games[opp_games['WL'] == 'W']),
                'losses': len(opp_games[opp_games['WL'] == 'L']),
                'games': opp_games.to_dict('records')
            }
            
            stats_by_opponent[opponent] = avg_stats
    
    # Calculate fantasy score for ALL games
    game_stats['FANTASY_SCORE'] = (
        game_stats['PTS'] + 
        1.2 * game_stats['REB'] + 
        1.5 * game_stats['AST'] + 
        3 * game_stats['STL'] + 
        3 * game_stats['BLK'] - 
        game_stats['TOV']
    )
    
    # Get last 5 games
    all_games_sorted = game_stats.sort_values('GAME_DATE', ascending=False)
    last_5_games = all_games_sorted.head(5).to_dict('records')
    
    return {
        'player_name': player_name,
        'player_id': player_id,
        'seasons': seasons,
        'total_games': len(game_stats),
        'last_5_games': last_5_games,
        'stats_by_opponent': stats_by_opponent,
        'all_games': game_stats.to_dict('records')
    }

# API ENDPOINTS

@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Health Check Endpoint
    ---
    tags:
      - Health
    responses:
      200:
        description: API is running successfully
        schema:
          properties:
            status:
              type: string
              example: ok
            message:
              type: string
              example: NBA Stats API is running
    """
    return jsonify({'status': 'ok', 'message': 'NBA Stats API is running'}), 200

@app.route('/api/player/<player_name>', methods=['GET'])
def get_player_stats(player_name):
    """
    Get Player Statistics
    ---
    tags:
      - Player Stats
    parameters:
      - name: player_name
        in: path
        type: string
        required: true
        description: Full name of the NBA player
        example: Tyrese Maxey
      - name: seasons
        in: query
        type: string
        required: false
        description: Comma-separated list of seasons (default 2023-24,2024-25,2025-26)
        example: 2023-24,2024-25
    responses:
      200:
        description: Player statistics retrieved successfully
        schema:
          properties:
            player_name:
              type: string
            player_id:
              type: integer
            seasons:
              type: array
              items:
                type: string
            total_games:
              type: integer
            last_5_games:
              type: array
            stats_by_opponent:
              type: object
      404:
        description: Player not found
    """
    try:
        # Get optional seasons parameter (default to last 3 seasons)
        seasons_param = request.args.get('seasons', '2023-24,2024-25,2025-26')
        seasons = [s.strip() for s in seasons_param.split(',')]
        
        stats = get_player_stats_vs_teams(player_name, seasons)
        
        if stats is None:
            return jsonify({
                'error': f'Player "{player_name}" not found'
            }), 404
        
        return jsonify(stats), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500

@app.route('/api/player/<player_name>/opponent/<opponent>', methods=['GET'])
def get_player_vs_opponent(player_name, opponent):
    """
    Get Player Stats vs Specific Opponent
    ---
    tags:
      - Player Stats
    parameters:
      - name: player_name
        in: path
        type: string
        required: true
        description: Full name of the NBA player
        example: Tyrese Maxey
      - name: opponent
        in: path
        type: string
        required: true
        description: Three-letter team abbreviation
        example: MIA
      - name: seasons
        in: query
        type: string
        required: false
        description: Comma-separated list of seasons
        example: 2023-24,2024-25
    responses:
      200:
        description: Player stats vs opponent retrieved successfully
      404:
        description: Player or opponent not found
    """
    try:
        seasons_param = request.args.get('seasons', '2023-24,2024-25,2025-26')
        seasons = [s.strip() for s in seasons_param.split(',')]
        
        stats = get_player_stats_vs_teams(player_name, seasons)
        
        if stats is None:
            return jsonify({
                'error': f'Player "{player_name}" not found'
            }), 404
        
        opponent_upper = opponent.upper()
        
        if opponent_upper not in stats['stats_by_opponent']:
            return jsonify({
                'error': f'No games found against {opponent_upper}',
                'available_opponents': list(stats['stats_by_opponent'].keys())
            }), 404
        
        return jsonify({
            'player_name': stats['player_name'],
            'opponent': opponent_upper,
            'stats': stats['stats_by_opponent'][opponent_upper]
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500

@app.route('/api/players/search', methods=['GET'])
def search_players():
    """
    Search for NBA Players
    ---
    tags:
      - Player Search
    parameters:
      - name: q
        in: query
        type: string
        required: true
        description: Search query for player name
        example: lebron
    responses:
      200:
        description: List of matching players
        schema:
          properties:
            query:
              type: string
            results:
              type: array
              items:
                type: object
                properties:
                  id:
                    type: integer
                  full_name:
                    type: string
                  is_active:
                    type: boolean
      400:
        description: Missing query parameter
    """
    try:
        query = request.args.get('q', '').lower()
        
        if not query:
            return jsonify({
                'error': 'Query parameter "q" is required'
            }), 400
        
        all_players = players.get_players()
        
        # Filter players by query
        matching_players = [
            {
                'id': p['id'],
                'full_name': p['full_name'],
                'is_active': p['is_active']
            }
            for p in all_players
            if query in p['full_name'].lower()
        ]
        
        # Prioritize active players
        matching_players.sort(key=lambda x: x['is_active'], reverse=True)
        
        return jsonify({
            'query': query,
            'results': matching_players[:10]  # Limit to 10 results
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500

if __name__ == '__main__':
    print("=" * 80)
    print("NBA STATS API SERVER WITH SWAGGER DOCUMENTATION")
    print("=" * 80)
    print("\n📚 Swagger Documentation: http://localhost:5000/")
    print("   (Interactive API docs - test endpoints directly in your browser!)")
    print("\n🏀 API Endpoints:")
    print("  GET /api/health")
    print("  GET /api/player/<player_name>")
    print("  GET /api/player/<player_name>/opponent/<opponent>")
    print("  GET /api/players/search?q=<query>")
    print("\n💡 Examples:")
    print("  http://localhost:5000/api/player/Tyrese%20Maxey")
    print("  http://localhost:5000/api/player/Tyrese%20Maxey/opponent/MIA")
    print("  http://localhost:5000/api/players/search?q=lebron")
    print("\n" + "=" * 80)
    print("\n🚀 Starting server on http://localhost:5000")
    print("Press CTRL+C to stop\n")
    
    app.run(debug=True, port=5000)