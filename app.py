"""
Flask web application for basketball player tracking annotation tool.
"""

from flask import Flask, render_template, request, jsonify, send_from_directory
from pathlib import Path
import json
import os
from data_processor import TrackingDataProcessor

app = Flask(__name__)
app.config['SECRET_KEY'] = 'basketball-annotation-tool-secret-key'

# Initialize data processor
processor = TrackingDataProcessor()

@app.route('/')
def index():
    """Main annotation interface."""
    return render_template('index.html')

@app.route('/api/games')
def get_games():
    """Get list of available games."""
    try:
        games = processor.get_available_games()
        return jsonify({'success': True, 'games': games})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/game/<game_name>')
def get_game_data(game_name):
    """Get data for a specific game."""
    try:
        game_data = processor.load_game_data(game_name)
        return jsonify({'success': True, 'data': game_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/game/<game_name>/initialize', methods=['POST'])
def initialize_game_annotation(game_name):
    """Initialize annotation JSON for a game."""
    try:
        data = request.get_json() or {}
        global_players = data.get('global_players', ['A', 'B', 'C', 'D', 'E'])
        
        annotation_data = processor.create_initial_annotation_json(game_name, global_players)
        output_path = processor.save_annotation_json(annotation_data)
        
        return jsonify({
            'success': True, 
            'annotation_data': annotation_data,
            'file_path': output_path
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>')
def get_annotation_data(game_name):
    """Get existing annotation data for a game."""
    try:
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        
        if annotation_file.exists():
            annotation_data = processor.load_annotation_json(str(annotation_file))
            return jsonify({'success': True, 'data': annotation_data, 'exists': True})
        else:
            return jsonify({'success': True, 'data': None, 'exists': False})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>/assign', methods=['POST'])
def assign_player(game_name):
    """Assign a local player ID to a global player."""
    try:
        data = request.get_json()
        clip_key = data['clip_key']
        local_player_id = data['local_player_id']
        global_player = data['global_player']
        
        # Load current annotation data
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        annotation_data = processor.load_annotation_json(str(annotation_file))
        
        # Make assignment
        annotation_data = processor.assign_player_to_global(
            annotation_data, clip_key, local_player_id, global_player
        )
        
        # Save updated data
        processor.save_annotation_json(annotation_data, str(annotation_file))
        
        return jsonify({'success': True, 'data': annotation_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>/unassign', methods=['POST'])
def unassign_player(game_name):
    """Remove a player assignment."""
    try:
        data = request.get_json()
        global_player = data['global_player']
        clip_key = data['clip_key']
        local_player_id = data['local_player_id']
        
        # Load current annotation data
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        annotation_data = processor.load_annotation_json(str(annotation_file))
        
        # Remove assignment
        annotation_data = processor.remove_player_assignment(
            annotation_data, global_player, clip_key, local_player_id
        )
        
        # Save updated data
        processor.save_annotation_json(annotation_data, str(annotation_file))
        
        return jsonify({'success': True, 'data': annotation_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>/delete-player', methods=['POST'])
def delete_unassigned_player(game_name):
    """Delete an unassigned player completely."""
    try:
        data = request.get_json()
        clip_key = data['clip_key']
        local_player_id = data['local_player_id']
        
        # Load current annotation data
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        annotation_data = processor.load_annotation_json(str(annotation_file))
        
        # Remove from unassigned players
        metadata = annotation_data['_metadata']
        if (clip_key in metadata['unassigned_players'] and 
            local_player_id in metadata['unassigned_players'][clip_key]):
            
            del metadata['unassigned_players'][clip_key][local_player_id]
        
        # Save updated data
        processor.save_annotation_json(annotation_data, str(annotation_file))
        
        return jsonify({'success': True, 'data': annotation_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>/save', methods=['POST'])
def save_annotation(game_name):
    """Save annotation data."""
    try:
        data = request.get_json()
        annotation_data = data['annotation_data']
        
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        processor.save_annotation_json(annotation_data, str(annotation_file))
        
        return jsonify({'success': True, 'message': 'Annotation saved successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/annotation/<game_name>/export')
def export_final_annotation(game_name):
    """Export final annotation in the required format (without metadata)."""
    try:
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        annotation_data = processor.load_annotation_json(str(annotation_file))
        
        # Remove metadata for clean export
        clean_data = {k: v for k, v in annotation_data.items() if not k.startswith('_')}
        
        # Save clean export
        export_file = Path(f"data/{game_name}/{game_name}_final_export.json")
        with open(export_file, 'w') as f:
            json.dump(clean_data, f, indent=4)
        
        return jsonify({
            'success': True, 
            'data': clean_data, 
            'export_path': str(export_file)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/videos/<path:filename>')
def serve_video(filename):
    """Serve video files."""
    try:
        # Extract game name and clip info from filename
        # Expected format: Game123_456/clip_with_tracks_0.mp4
        parts = filename.split('/')
        if len(parts) >= 2:
            game_name = parts[0]
            video_name = parts[1]
            video_path = Path(f"data/{game_name}")
            
            if video_path.exists():
                return send_from_directory(str(video_path), video_name)
        
        return "Video not found", 404
    except Exception as e:
        return str(e), 500

@app.route('/api/clip/<game_name>/<clip_key>/timeline')
def get_clip_timeline(game_name, clip_key):
    """Get timeline data for a specific clip (timestamps and bounding boxes)."""
    try:
        # Load annotation data to get timestamps
        annotation_file = Path(f"data/{game_name}/{game_name}_annotations.json")
        
        if annotation_file.exists():
            annotation_data = processor.load_annotation_json(str(annotation_file))
            metadata = annotation_data.get('_metadata', {})
            
            # Get all player data for this clip (assigned and unassigned)
            clip_timeline = {}
            
            # Add assigned players
            for global_player, clips in annotation_data.items():
                if not global_player.startswith('_') and clip_key in clips:
                    for local_id, timestamps in clips[clip_key].items():
                        clip_timeline[local_id] = {
                            'timestamps': timestamps,
                            'global_player': global_player,
                            'assigned': True
                        }
            
            # Add unassigned players
            unassigned = metadata.get('unassigned_players', {}).get(clip_key, {})
            for local_id, timestamps in unassigned.items():
                clip_timeline[local_id] = {
                    'timestamps': timestamps,
                    'global_player': None,
                    'assigned': False
                }
            
            return jsonify({'success': True, 'timeline': clip_timeline})
        else:
            return jsonify({'success': False, 'error': 'Annotation file not found'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    app.run(host='0.0.0.0', port=5000, debug=True)