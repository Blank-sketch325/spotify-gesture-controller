"""
Spotify Controller Module
Handles sending keyboard shortcuts to Spotify Desktop using PyAutoGUI.
Includes ctypes-based Windows integration to detect and focus Spotify.
"""

import sys
import time
from collections import deque
import pyautogui
import config

# Disable PyAutoGUI fail-safe pause to ensure responsiveness (or keep it at a low value)
pyautogui.PAUSE = config.PYAUTOGUI_PAUSE
# Fail-safe triggers if you move the mouse to any corner of the screen
pyautogui.FAILSAFE = True

# Windows-specific API imports
IS_WINDOWS = sys.platform.startswith("win")
if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes
else:
    ctypes = None

# Configuration
# If True, uses global media keys (works in background).
# If False, uses Spotify-specific hotkeys (requires Spotify to be active/focused).
GLOBAL_MEDIA_KEYS = True
AUTO_FOCUS_SPOTIFY = False


def get_spotify_window_handle():
    """
    Finds the window handle (HWND) for Spotify Desktop.
    Spotify uses the window class 'SpotifyMainWindow'.
    """
    if not IS_WINDOWS or not ctypes:
        return None
    
    # Find window by class name
    hwnd = ctypes.windll.user32.FindWindowW("SpotifyMainWindow", None)
    if hwnd != 0:
        return hwnd
    
    # Fallback: Search by window titles containing "Spotify"
    # (Sometimes class names change or aren't registered yet)
    EnumWindows = ctypes.windll.user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    GetWindowText = ctypes.windll.user32.GetWindowTextW
    GetWindowTextLength = ctypes.windll.user32.GetWindowTextLengthW
    
    spotify_hwnd = []
    
    def foreach_window(hwnd, lParam):
        length = GetWindowTextLength(hwnd)
        if length > 0:
            buff = ctypes.create_unicode_buffer(length + 1)
            GetWindowText(hwnd, buff, length + 1)
            title = buff.value
            # Check if Spotify is in the title, and it is a visible window
            if "Spotify" in title and ctypes.windll.user32.IsWindowVisible(hwnd):
                spotify_hwnd.append(hwnd)
                return False  # Stop enumeration
        return True
    
    EnumWindows(EnumWindowsProc(foreach_window), 0)
    return spotify_hwnd[0] if spotify_hwnd else None


def is_spotify_running() -> bool:
    """Checks if Spotify Desktop is currently running on Windows."""
    if not IS_WINDOWS:
        # Fallback for non-Windows systems (just check if window handle is found)
        return True
    return get_spotify_window_handle() is not None


def is_spotify_focused() -> bool:
    """Checks if Spotify Desktop is currently the active foreground window."""
    if not IS_WINDOWS or not ctypes:
        return True  # Fallback to avoid spamming focus on other platforms
        
    hwnd_spotify = get_spotify_window_handle()
    if not hwnd_spotify:
        return False
        
    hwnd_foreground = ctypes.windll.user32.GetForegroundWindow()
    return hwnd_spotify == hwnd_foreground


def focus_spotify() -> bool:
    """Brings the Spotify Desktop window to the foreground."""
    if not IS_WINDOWS or not ctypes:
        return False
        
    hwnd = get_spotify_window_handle()
    if hwnd:
        # Check if Spotify is minimized (Iconic)
        if ctypes.windll.user32.IsIconic(hwnd):
            # Show window (SW_RESTORE = 9)
            ctypes.windll.user32.ShowWindow(hwnd, 9)
            time.sleep(0.1)
            
        # Bring window to foreground
        ctypes.windll.user32.SetForegroundWindow(hwnd)
        return True
    return False


import queue
import threading

# Queue to hold pending keyboard automation actions
_action_queue = queue.Queue()


def _worker():
    """Daemon thread worker to process key simulations sequentially in the background."""
    while True:
        task = _action_queue.get()
        if task is None:
            break
        action_func, args, kwargs = task
        try:
            action_func(*args, **kwargs)
        except Exception as e:
            print(f"[Spotify Controller Worker] Error executing background task: {e}")
        finally:
            _action_queue.task_done()


# Start background automation worker thread
_worker_thread = threading.Thread(target=_worker, daemon=True)
_worker_thread.start()


def _execute_key_press(key_or_hotkey, is_hotkey, description):
    """Executes the actual keystroke simulation (runs in background thread)."""
    # If we are using Spotify-specific hotkeys (is_hotkey=True), we need to focus Spotify first
    if is_hotkey:
        if is_spotify_running():
            # Only focus and delay if Spotify is not already the active window
            if not is_spotify_focused():
                focus_spotify()
                # Give a safe transition delay for the OS window switch to complete
                time.sleep(config.FOCUS_SAFETY_SLEEP)
        else:
            print("[Spotify Controller] WARNING: Spotify is not running. Launch Spotify first.")
            return

    try:
        if is_hotkey:
            # Manual modifier hold sequence is much more reliable for desktop apps
            modifier, key = key_or_hotkey
            pyautogui.keyDown(modifier)
            time.sleep(config.KEY_PRESS_SLEEP)
            pyautogui.press(key)
            time.sleep(config.KEY_PRESS_SLEEP)
            pyautogui.keyUp(modifier)
        else:
            pyautogui.press(key_or_hotkey)
    except Exception as e:
        print(f"[Spotify Controller] Error executing key press: {e}")


def _clear_volume_actions():
    """Removes all pending volume adjustment actions from the queue to prioritize navigation/playback."""
    with _action_queue.mutex:
        new_queue = deque()
        for task in _action_queue.queue:
            # Each task is: (action_func, args, kwargs)
            # args is: (key_or_hotkey, is_hotkey, description)
            if len(task) > 1 and len(task[1]) > 2:
                description = task[1][2]
                if "Volume" in description:
                    continue  # Skip/discard this task
            new_queue.append(task)
        _action_queue.queue = new_queue
        print("[Spotify Controller] Cleared all pending volume actions from queue.")


def _send_action(key_or_hotkey, is_hotkey=False, description=""):
    """
    Internal helper that pushes the keyboard simulation to the background thread queue
    so the main OpenCV loop never lags or freezes.
    """
    if "Volume" not in description:
        _clear_volume_actions()

    print(f"[Spotify Controller] Queuing action: {description}")
    _action_queue.put((_execute_key_press, (key_or_hotkey, is_hotkey, description), {}))
    return True


def play_pause():
    """Toggles play/pause state in Spotify (Global media key - works in background)."""
    return _send_action("playpause", is_hotkey=False, description="Global Play/Pause")


def next_track():
    """Skips to the next track (Global media key - works in background)."""
    return _send_action("nexttrack", is_hotkey=False, description="Global Next Track")


def prev_track():
    """Skips to the previous track (Global media key - works in background)."""
    return _send_action("prevtrack", is_hotkey=False, description="Global Previous Track")


def volume_up():
    """Increases overall system volume (Global media key - works in background)."""
    return _send_action("volumeup", is_hotkey=False, description="System Volume Up")


def volume_down():
    """Decreases overall system volume (Global media key - works in background)."""
    return _send_action("volumedown", is_hotkey=False, description="System Volume Down")


# Simple self-test code when run directly
if __name__ == "__main__":
    print("Testing Spotify Controller...")
    print(f"Is Spotify running? {is_spotify_running()}")
    if is_spotify_running():
        print("Focusing Spotify...")
        focus_spotify()
        time.sleep(1)
        print("Toggling Play/Pause...")
        play_pause()
    else:
        print("Spotify is not running, please start Spotify to test.")
