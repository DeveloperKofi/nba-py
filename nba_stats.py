"""
NBA Player Stats vs Specific Teams
Pulls game-by-game stats for players against opponents
"""

from nba_api.stats.endpoints import playergamelog
from nba_api.stats.static import players, teams
import pandas as pd
import time

def get_player_id(player_name):
    """Get player ID from player name"""
    all_players = players.get_players()
    player = [p for p in all_players if p['full_name'].lower() == player_name.lower()]
    if player:
        return player[0]['id']
    return None

def get_team_abbreviation(team_id):
    """Get team abbreviation from team ID"""
    all_teams = teams.get_teams()
    team = [t for t in all_teams if t['id'] == team_id]
    if team:
        return team[0]['abbreviation']
    return None

def get_player_stats_vs_teams(player_name, seasons=['2023-24', '2024-25']):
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
        print(f"Player '{player_name}' not found!")
        return None
    
    print(f"Found {player_name} (ID: {player_id})")
    
    all_games = []
    
    # Fetch game logs for each season
    for season in seasons:
        print(f"Fetching {season} season data...")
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
        print("No game data found!")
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
        'FG_PCT', 'FG3_PCT', 'FT_PCT', 'PLUS_MINUS'
    ]
    
    game_stats = combined_df[stats_columns].copy()
    
    # Organize by opponent
    stats_by_opponent = {}
    
    for opponent in game_stats['OPP_TEAM'].unique():
        if opponent:
            opp_games = game_stats[game_stats['OPP_TEAM'] == opponent].copy()
            
            # Calculate averages
            avg_stats = {
                'games_played': len(opp_games),
                'avg_pts': round(opp_games['PTS'].mean(), 1),
                'avg_reb': round(opp_games['REB'].mean(), 1),
                'avg_ast': round(opp_games['AST'].mean(), 1),
                'avg_stl': round(opp_games['STL'].mean(), 1),
                'avg_blk': round(opp_games['BLK'].mean(), 1),
                'avg_tov': round(opp_games['TOV'].mean(), 1),
                'avg_fg_pct': round(opp_games['FG_PCT'].mean() * 100, 1),
                'avg_3pt_pct': round(opp_games['FG3_PCT'].mean() * 100, 1),
                'avg_ft_pct': round(opp_games['FT_PCT'].mean() * 100, 1),
                'wins': len(opp_games[opp_games['WL'] == 'W']),
                'losses': len(opp_games[opp_games['WL'] == 'L']),
                'games': opp_games.to_dict('records')
            }
            
            stats_by_opponent[opponent] = avg_stats
    
    return {
        'player_name': player_name,
        'player_id': player_id,
        'seasons': seasons,
        'total_games': len(game_stats),
        'stats_by_opponent': stats_by_opponent,
        'all_games': game_stats.to_dict('records')
    }

def print_player_summary(stats_dict):
    """Pretty print player stats summary"""
    if not stats_dict:
        return
    
    print(f"\n{'='*80}")
    print(f"PLAYER: {stats_dict['player_name']}")
    print(f"SEASONS: {', '.join(stats_dict['seasons'])}")
    print(f"TOTAL GAMES: {stats_dict['total_games']}")
    print(f"{'='*80}\n")
    
    print(f"{'OPPONENT':<10} {'GP':<5} {'W-L':<8} {'PPG':<6} {'RPG':<6} {'APG':<6} {'FG%':<6} {'3P%':<6}")
    print('-' * 80)
    
    # Sort by games played (most common opponents first)
    sorted_opponents = sorted(
        stats_dict['stats_by_opponent'].items(),
        key=lambda x: x[1]['games_played'],
        reverse=True
    )
    
    for opponent, stats in sorted_opponents:
        record = f"{stats['wins']}-{stats['losses']}"
        print(f"{opponent:<10} {stats['games_played']:<5} {record:<8} "
              f"{stats['avg_pts']:<6} {stats['avg_reb']:<6} {stats['avg_ast']:<6} "
              f"{stats['avg_fg_pct']:<6} {stats['avg_3pt_pct']:<6}")

# Example usage
if __name__ == "__main__":
    print("Fetching NBA Player Stats vs Teams\n")
    
    # Example 1: Tyrese Maxey
    maxey_stats = get_player_stats_vs_teams("Tyrese Maxey", seasons=['2023-24', '2024-25'])
    if maxey_stats:
        print_player_summary(maxey_stats)
    
    print("\n" + "="*80 + "\n")
    
    # Example 2: Bam Adebayo
    bam_stats = get_player_stats_vs_teams("Bam Adebayo", seasons=['2023-24', '2024-25'])
    if bam_stats:
        print_player_summary(bam_stats)
    
    # Example: Get specific opponent data
    if maxey_stats:
        print("\n" + "="*80)
        print("TYRESE MAXEY vs MIAMI HEAT - Game by Game")
        print("="*80)
        
        heat_games = maxey_stats['stats_by_opponent'].get('MIA', {}).get('games', [])
        
        if heat_games:
            print(f"\n{'DATE':<12} {'MATCHUP':<20} {'W/L':<5} {'PTS':<5} {'REB':<5} {'AST':<5} {'FG%':<6}")
            print('-' * 80)
            for game in heat_games:
                fg_pct = f"{game['FG_PCT']*100:.1f}" if game['FG_PCT'] else "0.0"
                print(f"{game['GAME_DATE']:<12} {game['MATCHUP']:<20} {game['WL']:<5} "
                      f"{game['PTS']:<5} {game['REB']:<5} {game['AST']:<5} {fg_pct:<6}")