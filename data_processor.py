"""
Data processing module for basketball player tracking annotation tool.
Handles loading game data, processing track_boxes.pkl files, and generating JSON structures.
"""

import json
import pickle
from pathlib import Path
from typing import Dict, List, Any, Optional
import re


class TrackingDataProcessor:
    """Processes basketball tracking data for annotation."""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        
    def get_available_games(self) -> List[str]:
        """Get list of available game folders."""
        if not self.data_dir.exists():
            return []
        
        game_folders = [f.name for f in self.data_dir.glob("Game*") if f.is_dir()]
        return sorted(game_folders)
    
    def load_game_data(self, game_name: str) -> Dict[str, Any]:
        """Load all tracking data for a specific game."""
        game_path = self.data_dir / game_name
        
        if not game_path.exists():
            raise FileNotFoundError(f"Game folder not found: {game_path}")
        
        # Find all track_boxes pickle files
        pkl_files = sorted(game_path.glob("track_boxes_*.pkl"))
        
        game_data = {
            'game_name': game_name,
            'clips': {},
            'video_files': {}
        }
        
        for pkl_file in pkl_files:
            # Extract clip number from filename
            match = re.search(r'track_boxes_(\d+)\.pkl', pkl_file.name)
            if not match:
                continue
                
            clip_num = int(match.group(1))
            clip_key = f"clip_{clip_num}"
            
            # Load tracking data
            with open(pkl_file, 'rb') as f:
                tracks = pickle.load(f)
            
            # Process tracks for this clip
            clip_data = self._process_clip_tracks(tracks)
            game_data['clips'][clip_key] = clip_data
            
            # Find corresponding video files
            video_files = {
                'original': game_path / f"original_clip_{clip_num}.mp4",
                'with_tracks': game_path / f"clip_with_tracks_{clip_num}.mp4"
            }
            
            # Only include existing video files
            existing_videos = {}
            for video_type, video_path in video_files.items():
                if video_path.exists():
                    existing_videos[video_type] = str(video_path)
            
            if existing_videos:
                game_data['video_files'][clip_key] = existing_videos
        
        return game_data
    
    def _process_clip_tracks(self, tracks: List[Dict]) -> Dict[str, List[float]]:
        """Process tracks for a single clip into timestamp format."""
        clip_data = {}
        
        for track in tracks:
            track_id = track.get('track_id')
            times = track.get('times', [])
            
            if track_id and times:
                # Round timestamps to 3 decimal places and sort
                timestamps = sorted([round(t, 3) for t in times])
                clip_data[track_id] = timestamps
        
        return clip_data
    
    def create_initial_annotation_json(self, game_name: str, global_players: List[str] = None) -> Dict[str, Any]:
        """Create initial JSON structure for annotation with empty global player assignments."""
        if global_players is None:
            global_players = ["A", "B", "C", "D", "E"]  # Default global player names
        
        game_data = self.load_game_data(game_name)
        
        # Create structure with global players
        annotation_data = {}
        
        for global_player in global_players:
            annotation_data[global_player] = {}
            
            # Initialize empty structure for each clip
            for clip_key in game_data['clips'].keys():
                annotation_data[global_player][clip_key] = {}
        
        # Store metadata
        annotation_data['_metadata'] = {
            'game_name': game_name,
            'clips_data': game_data['clips'],
            'video_files': game_data['video_files'],
            'global_players': global_players,
            'unassigned_players': {}  # Store original track IDs that haven't been assigned
        }
        
        # Add unassigned players (original track IDs)
        for clip_key, clip_tracks in game_data['clips'].items():
            annotation_data['_metadata']['unassigned_players'][clip_key] = {
                track_id: timestamps for track_id, timestamps in clip_tracks.items()
            }
        
        return annotation_data
    
    def save_annotation_json(self, annotation_data: Dict[str, Any], output_path: str = None) -> str:
        """Save annotation data to JSON file with pretty formatting."""
        if output_path is None:
            game_name = annotation_data.get('_metadata', {}).get('game_name', 'unknown')
            output_path = self.data_dir / game_name / f"{game_name}_annotations.json"
        else:
            output_path = Path(output_path)
        
        # Create directory if it doesn't exist
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Format JSON with inline arrays for timestamps
        json_str = json.dumps(annotation_data, indent=4)
        
        # Collapse timestamp arrays into single lines for better readability
        def inline_timestamp_arrays(match):
            content = match.group(1)
            # Remove newlines and extra spaces from timestamp arrays
            if re.search(r'^\s*[\d\.,\s]+\s*$', content):
                items = [item.strip().rstrip(',') for item in content.split('\n') if item.strip()]
                return '[' + ', '.join(items) + ']'
            return match.group(0)
        
        json_str = re.sub(r'\[\s*\n\s*(.*?)\s*\]', inline_timestamp_arrays, json_str, flags=re.S)
        
        with open(output_path, 'w') as f:
            f.write(json_str)
        
        return str(output_path)
    
    def load_annotation_json(self, file_path: str) -> Dict[str, Any]:
        """Load existing annotation JSON file."""
        with open(file_path, 'r') as f:
            return json.load(f)
    
    def assign_player_to_global(self, annotation_data: Dict[str, Any], 
                               clip_key: str, local_player_id: str, 
                               global_player: str) -> Dict[str, Any]:
        """Assign a local player ID to a global player."""
        metadata = annotation_data['_metadata']
        
        # Check if the local player exists in unassigned
        if (clip_key in metadata['unassigned_players'] and 
            local_player_id in metadata['unassigned_players'][clip_key]):
            
            timestamps = metadata['unassigned_players'][clip_key][local_player_id]
            
            # Add to global player
            if global_player not in annotation_data:
                annotation_data[global_player] = {}
            
            if clip_key not in annotation_data[global_player]:
                annotation_data[global_player][clip_key] = {}
            
            annotation_data[global_player][clip_key][local_player_id] = timestamps
            
            # Remove from unassigned
            del metadata['unassigned_players'][clip_key][local_player_id]
        
        return annotation_data
    
    def remove_player_assignment(self, annotation_data: Dict[str, Any], 
                                global_player: str, clip_key: str, 
                                local_player_id: str) -> Dict[str, Any]:
        """Remove a player assignment and return to unassigned."""
        if (global_player in annotation_data and 
            clip_key in annotation_data[global_player] and 
            local_player_id in annotation_data[global_player][clip_key]):
            
            timestamps = annotation_data[global_player][clip_key][local_player_id]
            
            # Move back to unassigned
            metadata = annotation_data['_metadata']
            if clip_key not in metadata['unassigned_players']:
                metadata['unassigned_players'][clip_key] = {}
            
            metadata['unassigned_players'][clip_key][local_player_id] = timestamps
            
            # Remove from global player
            del annotation_data[global_player][clip_key][local_player_id]
            
            # Clean up empty structures
            if not annotation_data[global_player][clip_key]:
                del annotation_data[global_player][clip_key]
            
            if not annotation_data[global_player]:
                del annotation_data[global_player]
        
        return annotation_data
    
    def delete_unassigned_player(self, annotation_data: Dict[str, Any], 
                                clip_key: str, local_player_id: str) -> Dict[str, Any]:
        """Permanently delete an unassigned player."""
        metadata = annotation_data['_metadata']
        
        if (clip_key in metadata['unassigned_players'] and 
            local_player_id in metadata['unassigned_players'][clip_key]):
            
            del metadata['unassigned_players'][clip_key][local_player_id]
        
        return annotation_data


# Example usage and testing
if __name__ == "__main__":
    processor = TrackingDataProcessor()
    
    # Get available games
    games = processor.get_available_games()
    print("Available games:", games)
    
    if games:
        # Load data for first game
        game_data = processor.load_game_data(games[0])
        print(f"\nLoaded game: {game_data['game_name']}")
        print(f"Number of clips: {len(game_data['clips'])}")
        
        # Create initial annotation structure
        annotation_data = processor.create_initial_annotation_json(games[0])
        
        # Save to file
        output_path = processor.save_annotation_json(annotation_data)
        print(f"Saved annotation file to: {output_path}")
        
        # Example of assigning a player
        if game_data['clips']:
            first_clip = list(game_data['clips'].keys())[0]
            first_clip_tracks = game_data['clips'][first_clip]
            if first_clip_tracks:
                first_track_id = list(first_clip_tracks.keys())[0]
                
                # Assign first track to global player "A"
                annotation_data = processor.assign_player_to_global(
                    annotation_data, first_clip, first_track_id, "A"
                )
                
                print(f"\nAssigned {first_track_id} from {first_clip} to global player A")
                print("Player A assignments:", annotation_data.get("A", {}))