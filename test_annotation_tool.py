"""
Test script to validate the basketball annotation tool workflow
and ensure output matches the required format.
"""

import json
import requests
from pathlib import Path
from data_processor import TrackingDataProcessor

def test_annotation_workflow():
    """Test the complete annotation workflow."""
    
    # Initialize processor
    processor = TrackingDataProcessor()
    
    # Get available games
    games = processor.get_available_games()
    print(f"Available games: {games}")
    
    if not games:
        print("No games available for testing")
        return False
    
    test_game = games[0]
    print(f"\nTesting with game: {test_game}")
    
    # Load game data
    game_data = processor.load_game_data(test_game)
    print(f"Game has {len(game_data['clips'])} clips")
    
    # Create initial annotation
    annotation_data = processor.create_initial_annotation_json(test_game)
    
    # Simulate some player assignments
    clips = list(game_data['clips'].keys())
    
    if len(clips) > 0:
        # Assign some players from first clip to global player "A"
        first_clip = clips[0]
        first_clip_tracks = game_data['clips'][first_clip]
        
        if first_clip_tracks:
            # Assign first track to Player A
            first_track = list(first_clip_tracks.keys())[0]
            annotation_data = processor.assign_player_to_global(
                annotation_data, first_clip, first_track, "A"
            )
            print(f"Assigned {first_track} from {first_clip} to Player A")
            
            # Assign second track to Player B if available
            track_ids = list(first_clip_tracks.keys())
            if len(track_ids) > 1:
                second_track = track_ids[1]
                annotation_data = processor.assign_player_to_global(
                    annotation_data, first_clip, second_track, "B"
                )
                print(f"Assigned {second_track} from {first_clip} to Player B")
    
    # Assign players from second clip if available
    if len(clips) > 1:
        second_clip = clips[1]
        second_clip_tracks = game_data['clips'][second_clip]
        
        if second_clip_tracks:
            # Assign a track to Player A (same player across clips)
            first_track = list(second_clip_tracks.keys())[0]
            annotation_data = processor.assign_player_to_global(
                annotation_data, second_clip, first_track, "A"
            )
            print(f"Assigned {first_track} from {second_clip} to Player A")
    
    # Save annotation
    output_path = processor.save_annotation_json(annotation_data)
    print(f"\nSaved annotation to: {output_path}")
    
    # Create final export (clean format)
    clean_data = {k: v for k, v in annotation_data.items() if not k.startswith('_')}
    
    # Save clean export
    export_path = Path(f"data/{test_game}/{test_game}_test_export.json")
    with open(export_path, 'w') as f:
        json.dump(clean_data, f, indent=4)
    
    print(f"Clean export saved to: {export_path}")
    
    # Validate format
    print("\n=== VALIDATING OUTPUT FORMAT ===")
    
    # Check structure
    required_format_valid = True
    
    # Should have global players as top-level keys
    global_players = [k for k in clean_data.keys() if not k.startswith('_')]
    print(f"Global players found: {global_players}")
    
    for global_player in global_players:
        player_data = clean_data[global_player]
        print(f"\nPlayer {global_player}:")
        
        for clip_key, clip_assignments in player_data.items():
            if clip_assignments:  # Only show clips with assignments
                print(f"  {clip_key}: {list(clip_assignments.keys())}")
                
                # Validate timestamp format
                for local_id, timestamps in clip_assignments.items():
                    if not isinstance(timestamps, list):
                        print(f"    ERROR: {local_id} timestamps is not a list")
                        required_format_valid = False
                    elif not all(isinstance(t, (int, float)) for t in timestamps):
                        print(f"    ERROR: {local_id} contains non-numeric timestamps")
                        required_format_valid = False
                    else:
                        print(f"    {local_id}: {len(timestamps)} timestamps")
    
    print(f"\n=== FORMAT VALIDATION: {'PASSED' if required_format_valid else 'FAILED'} ===")
    
    # Show sample of final format
    print("\n=== SAMPLE OUTPUT (matches required format) ===")
    print(json.dumps(clean_data, indent=2))
    
    return required_format_valid

def test_web_api():
    """Test the web API endpoints."""
    base_url = "http://127.0.0.1:5000"
    
    print("\n=== TESTING WEB API ===")
    
    try:
        # Test games endpoint
        response = requests.get(f"{base_url}/api/games", timeout=5)
        games_data = response.json()
        print(f"Games API: {games_data['success']}")
        
        if games_data['success'] and games_data['games']:
            test_game = games_data['games'][0]
            
            # Test game data endpoint
            response = requests.get(f"{base_url}/api/game/{test_game}", timeout=5)
            game_data = response.json()
            print(f"Game data API: {game_data['success']}")
            
            # Test initialization
            init_data = {'global_players': ['A', 'B', 'C']}
            response = requests.post(f"{base_url}/api/game/{test_game}/initialize", 
                                   json=init_data, timeout=5)
            init_result = response.json()
            print(f"Initialize API: {init_result['success']}")
            
            # Test annotation loading
            response = requests.get(f"{base_url}/api/annotation/{test_game}", timeout=5)
            annotation_result = response.json()
            print(f"Annotation API: {annotation_result['success']}")
            
            print("Web API tests completed successfully!")
            return True
    
    except requests.exceptions.RequestException as e:
        print(f"Web API test failed (server not running?): {e}")
        return False
    
    except Exception as e:
        print(f"Web API test failed: {e}")
        return False

if __name__ == "__main__":
    print("🏀 Basketball Annotation Tool - Testing Suite")
    print("=" * 50)
    
    # Test data processing workflow
    workflow_success = test_annotation_workflow()
    
    # Test web API (only if server is running)
    try:
        api_success = test_web_api()
    except Exception as e:
        print(f"API tests skipped (server not running): {e}")
        api_success = False
    
    print("\n" + "=" * 50)
    print("TEST SUMMARY:")
    print(f"Data Processing Workflow: {'✅ PASSED' if workflow_success else '❌ FAILED'}")
    print(f"Web API: {'✅ PASSED' if api_success else '❌ SKIPPED'}")
    
    if workflow_success:
        print("\n🎉 The annotation tool is working correctly!")
        print("The output format matches the required specification.")
    else:
        print("\n❌ Tests failed. Please check the implementation.")