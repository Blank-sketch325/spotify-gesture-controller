# Gesture Spotify Controller

A complete, production-ready Python desktop application that lets you control your Spotify Desktop application using real-time webcam hand gestures. 

No Android Studio, Spotify Developer API, or Spotify Client IDs are required. It operates entirely locally on Windows 10/11 by mapping camera landmarks to keyboard shortcuts using OpenCV, MediaPipe, and PyAutoGUI.

---

## Features

1. **Live Webcam Feed**: Responsive camera view showing real-time feedback.
2. **Landmark Overlay**: Draws skeletal lines and joints on the tracked hand.
3. **Glassmorphism HUD**: Premium translucent cards displaying status indicators (FPS, Hand Tracked status, Active Gesture name).
4. **Action Toasts**: Smooth bottom banner that pops up and fades away to show triggered commands (e.g. `PLAY / PAUSE`, `NEXT TRACK`).
5. **Debouncing & Confidence Rules**:
   - Confidence threshold is set to `0.75` to filter out noisy movements.
   - Play/Pause and Swipes have a debouncing mechanism to trigger once every `1.0`-`1.2` seconds.
   - Closed Palm (Play/Pause) triggers only once per hand session to prevent infinite loops of play-pause toggles.
   - Thumb Up/Down (Volume) can repeat slightly faster (`0.35`s) to make volume adjustments smooth.

---

## Gesture Mappings

| Hand Gesture | Control Action | Target Key / Shortcut |
| :--- | :--- | :--- |
| **Closed Palm** (Fist / Fingers Closed) | Play / Pause | `Space` / `Play-Pause Key` |
| **Swipe Right** (Left-to-Right) | Next Track | `Ctrl + Right Arrow` |
| **Swipe Left** (Right-to-Left) | Previous Track | `Ctrl + Left Arrow` |
| **Thumb Up** (Fist with thumb up) | Volume Up | `Ctrl + Up Arrow` (Spotify Internal Volume) |
| **Thumb Down** (Fist with thumb down) | Volume Down | `Ctrl + Down Arrow` (Spotify Internal Volume) |

---

## Project Structure

```
gesture_spotify_controller/
│
├── main.py                 # Application entry point, OpenCV loop, and HUD overlay
├── gesture_detector.py     # MediaPipe Hands integration & rule-based classification
├── spotify_controller.py   # PyAutoGUI integration for keyboard simulations
├── requirements.txt        # Package dependencies
└── README.md               # Setup and usage guide (this file)
```

---

## Installation Instructions

### Prerequisites
* **Python 3.10+** (Ensure you check "Add Python to PATH" during installation).
* **Spotify Desktop app** installed and running on your system.

### Step 1: Clone or Open Project Folder
Open a terminal (Command Prompt or PowerShell) inside the directory containing the project:
```bash
cd "c:\ALL PROJECTS\New folder\gesture_spotify_controller"
```

### Step 2: Create a Virtual Environment (Recommended)
Creating a virtual environment ensures clean dependency management:
```powershell
python -m venv venv
```

Activate the virtual environment:
* **PowerShell**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
* **Command Prompt**:
  ```cmd
  .\venv\Scripts\activate.bat
  ```

### Step 3: Install Dependencies
Install the required packages using pip:
```bash
pip install -r requirements.txt
```

---

## Running the Application

1. Make sure **Spotify Desktop** is open and playing some music.
2. In your terminal (with the virtual environment activated), start the script:
   ```bash
   python main.py
   ```
3. A window titled **"Gesture Spotify Controller"** will open showing your webcam feed.
4. Put your hand in front of the camera to start controlling!
5. To close the application, press **`Q`** or **`ESC`** while the camera window is active, or close the terminal window.

---

## Explanation of Gesture Detection Logic

### 1. Distance-Invariant Normalization (Hand Scale)
To avoid false classifications when moving closer or further away from the camera, we calculate a dynamic **hand scale**:
* Distance is calculated between **Wrist** (landmark 0) and the **Middle Finger MCP** (landmark 9).
* All subsequent distance checks (like measuring thumb extension) are relative to this scale factor.

### 2. Finger Extension Rules
* **Index, Middle, Ring, Pinky**: Each finger is classified as "extended" if its TIP landmark `y`-coordinate is less than its PIP landmark `y`-coordinate (meaning it's higher on the screen).
* **Thumb**: The thumb is considered extended if the Euclidean distance between **Thumb Tip** (landmark 4) and **Index MCP** (landmark 5) exceeds `0.55 * hand_scale`.

### 3. Gesture Classification
* **Closed Palm**: Triggered when all 5 fingers are curled/closed (a fist) and the thumb is not extended pointing vertically up or down.
* **Thumb Up / Down**: Triggered when index, middle, ring, and pinky fingers are curled (not extended) and the thumb points vertically up or down. A height check ensures the thumb tip is in the correct vertical position relative to the index MCP.
* **Swipe Left / Swipe Right**:
  * We record the horizontal `x` and vertical `y` coordinates of the palm center (Middle MCP) in a rolling deque buffer for up to `0.4` seconds.
  * If the horizontal delta $\Delta X$ is greater than the swipe threshold (`0.20` of screen width) and the vertical drift $\Delta Y$ is small, a swipe is registered.
  * Clearing the buffer immediately after detection prevents multiple swipe triggers from a single stroke.

---

## Advanced Configurations (Optional)

In `spotify_controller.py`, you can modify configuration variables:

* **`GLOBAL_MEDIA_KEYS`** (Default: `False`):
  * Set to `True` to use system media keys (`playpause`, `nexttrack`, `prevtrack`, `volumeup`, `volumedown`). This controls Spotify in the background without focusing the application, but it affects global system volume rather than Spotify's internal volume.
* **`AUTO_FOCUS_SPOTIFY`** (Default: `True`):
  * Automatically brings Spotify to the foreground before issuing Spotify-specific hotkeys (like space or Ctrl+Arrows) to ensure keystrokes hit the correct target app.

---

## Troubleshooting

### Error: "Could not open webcam."
* Double-check that another program (like Zoom, Teams, or Discord) is not using your camera.
* Check Windows Settings: `Settings > Privacy & security > Camera` and ensure that "Let desktop apps access your camera" is toggled **On**.

### Command is not executing on Spotify
* Make sure Spotify Desktop is open and logged in.
* Note that web browsers running Spotify Web Player are *not* supported by default unless `GLOBAL_MEDIA_KEYS` is set to `True`.
* If Spotify is run with administrator privileges, Python must also be run in an Administrator command prompt to send keystrokes.

### PyAutoGUI Fail-Safe Triggered
* PyAutoGUI is equipped with a fail-safe. If you run into issues and lose control of your cursor, shove your mouse cursor into any of the four corners of the screen. This will crash the PyAutoGUI script immediately and return control.
