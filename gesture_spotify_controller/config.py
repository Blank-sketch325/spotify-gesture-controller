"""
Configuration and Constants for Gesture Spotify Controller
"""

# Window / GUI Settings
WINDOW_NAME = "Gesture Spotify Controller"
CAMERA_WIDTH = 960
CAMERA_HEIGHT = 540
TOAST_DURATION = 2.0  # Duration (seconds) for feedback toast

# MediaPipe Detector Settings
MIN_DETECTION_CONFIDENCE = 0.75
MIN_TRACKING_CONFIDENCE = 0.75

# Swipe Gesture Parameters
SWIPE_THRESHOLD_X = 0.12     # Min horizontal movement (normalized width 0.0 - 1.0)
SWIPE_MAX_Y = 0.22           # Max vertical drift allowed (normalized height)
SWIPE_MAX_DURATION = 0.6     # Max duration (seconds) to complete a swipe
MIN_SWIPE_FRAMES = 3         # Min frames required to detect a swipe

# Gesture Debounce Limits (seconds)
DEBOUNCE_DURATIONS = {
    "Play/Pause": 1.0,
    "Swipe Right": 0.55,
    "Swipe Left": 0.55,
    "Thumb Up": 0.35,
    "Thumb Down": 0.35
}

# Keystroke Simulation Delays (seconds)
PYAUTOGUI_PAUSE = 0.01
KEY_PRESS_SLEEP = 0.05       # Delay held for modifier keys (Ctrl)
FOCUS_SAFETY_SLEEP = 0.15    # Safety delay for OS focus transition
