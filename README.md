# Player Tracking Annotation Tool

## 🚀 Quick Start

### 1. Setup Environment
```bash
# Create .env file
python3 -m venv .venv
# Edit .env with your configurations
```

### 2. Add Game Data
```bash
# Add your game folders to the data directory
# Example structure:
# data/
#   ├── Game362_0816/
#   ├── Game369_0826/
#   └── Game371_0827/
```

### 3. Run the Application
```bash
source venv/bin/activate && python app.py
```

The app will be available at `http://localhost:5000`

## 📁 Project Structure
```
street/
├── app.py              # Main Flask application
├── data_processor.py   # Data processing utilities
├── data/              # Game data folders (add your data here)
├── static/            # CSS, JS, images
├── templates/         # HTML templates
└── venv/             # Virtual environment
```
