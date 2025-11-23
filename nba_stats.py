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
        'FGM', 'FGA', 'FG3M', 'FG3A', 'FTM', 'FTA', 'PLUS_MINUS'
    ]
    
    game_stats = combined_df[stats_columns].copy()
    
    # Organize by opponent
    stats_by_opponent = {}
    
    for opponent in game_stats['OPP_TEAM'].unique():
        if opponent:
            opp_games = game_stats[game_stats['OPP_TEAM'] == opponent].copy()
            
            # Calculate fantasy score (standard formula: PTS + 1.2*REB + 1.5*AST + 3*STL + 3*BLK - TOV)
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
    
    # Calculate fantasy score for ALL games too
    game_stats['FANTASY_SCORE'] = (
        game_stats['PTS'] + 
        1.2 * game_stats['REB'] + 
        1.5 * game_stats['AST'] + 
        3 * game_stats['STL'] + 
        3 * game_stats['BLK'] - 
        game_stats['TOV']
    )
    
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
    
    print(f"\n{'='*95}")
    print(f"PLAYER: {stats_dict['player_name']}")
    print(f"SEASONS: {', '.join(stats_dict['seasons'])}")
    print(f"TOTAL GAMES: {stats_dict['total_games']}")
    print(f"{'='*95}\n")
    
    # Last 5 games section
    print("LAST 5 GAMES")
    print('-' * 95)
    print(f"{'DATE':<12} {'MATCHUP':<20} {'W/L':<5} {'MIN':<5} {'PTS':<5} {'REB':<5} {'AST':<5} {'FG':<8} {'3PT':<8} {'FPTS':<6}")
    print('-' * 95)
    
    # Sort all games by date (most recent first) and take top 5
    all_games_sorted = sorted(stats_dict['all_games'], key=lambda x: x['GAME_DATE'], reverse=True)
    last_5 = all_games_sorted[:5]
    
    for game in last_5:
        fg_str = f"{game['FGM']}/{game['FGA']}"
        three_str = f"{game['FG3M']}/{game['FG3A']}"
        fantasy = round(game['FANTASY_SCORE'], 1)
        print(f"{game['GAME_DATE']:<12} {game['MATCHUP']:<20} {game['WL']:<5} "
              f"{game['MIN']:<5} {game['PTS']:<5} {game['REB']:<5} {game['AST']:<5} "
              f"{fg_str:<8} {three_str:<8} {fantasy:<6}")
    
    # Stats by opponent section
    print(f"\n{'='*95}")
    print("STATS VS EACH OPPONENT (CAREER)")
    print('-' * 95)
    print(f"{'OPPONENT':<10} {'GP':<5} {'W-L':<8} {'MIN':<6} {'PPG':<6} {'RPG':<6} {'APG':<6} {'FG':<8} {'3PT':<8} {'FPTS':<6}")
    print('-' * 95)
    
    # Sort by games played (most common opponents first)
    sorted_opponents = sorted(
        stats_dict['stats_by_opponent'].items(),
        key=lambda x: x[1]['games_played'],
        reverse=True
    )
    
    for opponent, stats in sorted_opponents:
        record = f"{stats['wins']}-{stats['losses']}"
        fg_str = f"{stats['avg_fgm']}/{stats['avg_fga']}"
        three_str = f"{stats['avg_3pm']}/{stats['avg_3pa']}"
        print(f"{opponent:<10} {stats['games_played']:<5} {record:<8} "
              f"{stats['avg_min']:<6} {stats['avg_pts']:<6} {stats['avg_reb']:<6} {stats['avg_ast']:<6} "
              f"{fg_str:<8} {three_str:<8} {stats['avg_fantasy']:<6}")

# Example usage
if __name__ == "__main__":
    print("=" * 80)
    print("NBA PLAYER STATS VS TEAMS ANALYZER")
    print("=" * 80)
    print("\nThis tool fetches player stats vs specific opponents")
    print("Seasons covered: 2023-24, 2024-25, 2025-26\n")
    
    # Get player name from user
    player_name = input("Enter player name (e.g., 'Tyrese Maxey'): ").strip()
    
    if not player_name:
        print("No player name entered. Exiting...")
        exit()
    
    # Fetch player stats
    print(f"\nFetching stats for {player_name}...")
    player_stats = get_player_stats_vs_teams(player_name, seasons=['2023-24', '2024-25', '2025-26'])
    
    if not player_stats:
        print(f"\nCouldn't find stats for '{player_name}'. Please check the spelling and try again.")
        exit()
    
    # Display overall summary
    print_player_summary(player_stats)
    
    # Ask if user wants to see specific matchup
    print("\n" + "=" * 80)
    view_matchup = input("\nWould you like to see game-by-game stats vs a specific team? (yes/no): ").strip().lower()
    
    if view_matchup in ['yes', 'y']:
        # Show available opponents
        opponents = list(player_stats['stats_by_opponent'].keys())
        print(f"\nAvailable opponents: {', '.join(sorted(opponents))}")
        
        team_abbr = input("\nEnter team abbreviation (e.g., 'MIA', 'BOS'): ").strip().upper()
        
        if team_abbr in player_stats['stats_by_opponent']:
            print("\n" + "=" * 80)
            print(f"{player_stats['player_name'].upper()} vs {team_abbr} - Game by Game")
            print("=" * 80)
            
            team_games = player_stats['stats_by_opponent'][team_abbr]['games']
            
            print(f"\n{'DATE':<12} {'MATCHUP':<20} {'W/L':<5} {'MIN':<5} {'PTS':<5} {'REB':<5} {'AST':<5} {'FG':<8} {'3PT':<8} {'FPTS':<6}")
            print('-' * 95)
            for game in team_games:
                fg_str = f"{game['FGM']}/{game['FGA']}"
                three_str = f"{game['FG3M']}/{game['FG3A']}"
                fantasy = round(game['FANTASY_SCORE'], 1)
                print(f"{game['GAME_DATE']:<12} {game['MATCHUP']:<20} {game['WL']:<5} "
                      f"{game['MIN']:<5} {game['PTS']:<5} {game['REB']:<5} {game['AST']:<5} {fg_str:<8} {three_str:<8} {fantasy:<6}")
        else:
            print(f"\n'{team_abbr}' not found in opponent list.")
    
    print("\n" + "=" * 80)
    print("Analysis complete!")
    print("=" * 80)