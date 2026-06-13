"""
Gesture Spotify Controller - Main Application
Initializes the webcam, runs the main gesture detection loop,
renders a premium glassmorphic HUD, and forwards commands to the Spotify controller.
"""

import time
import sys
import cv2
from gesture_detector import GestureDetector
import spotify_controller
import config

def draw_glass_panel(img, pt1, pt2, color=(20, 20, 30), alpha=0.65):
    """
    Draws a beautiful semi-transparent translucent panel (glassmorphism effect) on the frame.
    """
    x1, y1 = pt1
    x2, y2 = pt2
    
    # Crop the area
    overlay = img.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
    
    # Apply alpha blending
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)
    
    # Draw a thin stylish border
    cv2.rectangle(img, (x1, y1), (x2, y2), (100, 100, 120), 1, lineType=cv2.LINE_AA)


def main():
    print("==============================================")
    print("      Gesture Spotify Controller Starting     ")
    print("==============================================")
    
    # Check if Spotify is running
    spotify_running = spotify_controller.is_spotify_running()
    if not spotify_running:
        print("\n[Notice] Spotify Desktop was not detected as running.")
        print("         The application will still run and track gestures,")
        print("         but Spotify control actions require Spotify Desktop to be open.\n")
    else:
        print("[Status] Spotify Desktop is running. Ready to control.")

    # Initialize Gesture Detector
    detector = GestureDetector()

    # Initialize Webcam
    print("[Camera] Opening webcam...")
    cap = cv2.VideoCapture(0)
    
    # Check if webcam opened successfully
    if not cap.isOpened():
        print("\n[ERROR] Could not open webcam.")
        print("        Please ensure:")
        print("        1. A webcam is connected to your computer.")
        print("        2. No other program is currently using the camera.")
        print("        3. Camera privacy settings on Windows allow apps to access the camera.")
        print("\nPress Enter to exit...")
        input()
        sys.exit(1)

    # Set camera dimensions for optimal performance & clarity
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)

    # Variables for FPS calculation
    prev_time = time.time()
    fps = 0.0

    # Variables for Action Toast feedback
    last_action = "None"
    action_trigger_time = 0.0

    # Keyboard shortcut instructions
    print("\n----------------------------------------------")
    print("Controls:")
    print("  - Open/Closed   -> Play / Pause (Open Palm or Fist)")
    print("  - Swipe Right   -> Next Track")
    print("  - Swipe Left    -> Previous Track")
    print("  - Thumb Up      -> Volume Up")
    print("  - Thumb Down    -> Volume Down")
    print("  - Press 'Q' or 'ESC' in the window to Quit.")
    print("----------------------------------------------\n")

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("[Camera Error] Failed to read frame from webcam. Checking connection...")
            # Wait a moment and try to read again
            time.sleep(0.2)
            continue

        # Flip the frame horizontally to create a mirror effect
        # This makes hand gestures intuitive for the user
        frame = cv2.flip(frame, 1)

        # Process frame to detect gestures
        gesture, hand_landmarks = detector.process_frame(frame)

        # Draw hand landmarks on frame
        frame = detector.draw_landmarks(frame, hand_landmarks)

        # Handle detected gestures and trigger Spotify commands
        if gesture != "None":
            print(f"[Gesture Detected] {gesture}")
            last_action = gesture
            action_trigger_time = time.time()
            
            # Map gesture names to controller functions
            if gesture == "Play/Pause":
                spotify_controller.play_pause()
            elif gesture == "Swipe Right":
                spotify_controller.next_track()
            elif gesture == "Swipe Left":
                spotify_controller.prev_track()
            elif gesture == "Thumb Up":
                spotify_controller.volume_up()
            elif gesture == "Thumb Down":
                spotify_controller.volume_down()

        # Calculate FPS with a simple rolling average for stability
        curr_time = time.time()
        time_delta = curr_time - prev_time
        prev_time = curr_time
        if time_delta > 0:
            current_fps = 1.0 / time_delta
            fps = 0.9 * fps + 0.1 * current_fps  # smoothed FPS

        # --- DRAWING THE HUD ---

        # 1. Top-Left HUD Panel (App info & Active gesture tracking)
        # Background panel
        draw_glass_panel(frame, (15, 15), (320, 115))
        # Text details
        cv2.putText(frame, "GESTURE SPOTIFY CTRL", (25, 38), 
                    cv2.FONT_HERSHEY_DUPLEX, 0.6, (0, 255, 127), 2, cv2.LINE_AA)
        
        # Determine the current static gesture or swipe
        current_gesture_display = detector.prev_static_gesture
        if gesture != "None":
            current_gesture_display = gesture

        cv2.putText(frame, f"Hand Tracked: {'Yes' if hand_landmarks else 'No'}", (25, 65), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1, cv2.LINE_AA)
        
        gesture_color = (0, 200, 255) if current_gesture_display != "None" else (160, 160, 160)
        cv2.putText(frame, f"Gesture: {current_gesture_display}", (25, 95), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, gesture_color, 1, cv2.LINE_AA)

        # 2. Top-Right FPS Indicator
        # Glass panel
        draw_glass_panel(frame, (config.CAMERA_WIDTH - 120, 15), (config.CAMERA_WIDTH - 15, 55))
        # FPS text
        cv2.putText(frame, f"FPS: {fps:.1f}", (config.CAMERA_WIDTH - 105, 40), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        # 3. Bottom Action Toast (Floating feedback banner)
        time_since_trigger = curr_time - action_trigger_time
        if last_action != "None" and time_since_trigger < config.TOAST_DURATION:
            # Calculate fade factor (goes from 1.0 down to 0.0)
            fade_factor = 1.0 - (time_since_trigger / config.TOAST_DURATION)
            
            # Map actions to readable display text and customized colors
            action_text = ""
            text_color = (0, 255, 0)  # Neon Green default
            
            if last_action == "Play/Pause":
                action_text = "PLAY / PAUSE"
                text_color = (0, 255, 127) # Spring Green
            elif last_action == "Swipe Right":
                action_text = "NEXT TRACK >>"
                text_color = (255, 128, 0) # Electric Blue
            elif last_action == "Swipe Left":
                action_text = "<< PREVIOUS TRACK"
                text_color = (0, 165, 255) # Orange-Yellow
            elif last_action == "Thumb Up":
                action_text = "VOLUME UP +"
                text_color = (50, 205, 50) # Lime Green
            elif last_action == "Thumb Down":
                action_text = "VOLUME DOWN -"
                text_color = (0, 0, 255) # Red (BGR order: Blue, Green, Red -> so Red is (0,0,255))

            # Glass banner dimensions
            banner_w = 400
            banner_h = 60
            b_x1 = int((config.CAMERA_WIDTH - banner_w) / 2)
            b_y1 = config.CAMERA_HEIGHT - 90
            b_x2 = b_x1 + banner_w
            b_y2 = b_y1 + banner_h

            # Draw translucent toast card
            draw_glass_panel(frame, (b_x1, b_y1), (b_x2, b_y2), color=(10, 10, 15), alpha=0.75 * fade_factor)

            # Center text in the banner
            text_size = cv2.getTextSize(action_text, cv2.FONT_HERSHEY_DUPLEX, 0.7, 2)[0]
            text_x = b_x1 + int((banner_w - text_size[0]) / 2)
            text_y = b_y1 + int((banner_h + text_size[1]) / 2)

            # Convert BGR text color components to float, scale by fade factor, and back to int
            faded_color = tuple(int(c * fade_factor) for c in text_color)
            
            cv2.putText(frame, action_text, (text_x, text_y), 
                        cv2.FONT_HERSHEY_DUPLEX, 0.7, faded_color, 2, cv2.LINE_AA)

        # Show the processed frame in the window
        cv2.imshow(config.WINDOW_NAME, frame)

        # Listen for exit keys (Q or Escape)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:  # 27 is ESC key
            print("[Status] Exiting application...")
            break

    # Clean cleanup
    cap.release()
    cv2.destroyAllWindows()
    print("[Status] Resources released. Goodbye!")

if __name__ == "__main__":
    main()
