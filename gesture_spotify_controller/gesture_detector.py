"""
Gesture Detector Module
Integrates MediaPipe Hands to detect hand landmarks and classify gestures.
Uses scale-invariant rules for static gestures and temporal buffers for swiping.
"""

import time
import math
from collections import deque
import cv2
import mediapipe as mp
import config

class GestureDetector:
    def __init__(self, min_detection_confidence=config.MIN_DETECTION_CONFIDENCE, min_tracking_confidence=config.MIN_TRACKING_CONFIDENCE):
        """
        Initializes the MediaPipe Hands model and internal gesture variables.
        """
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,  # Track up to 2 hands simultaneously
            model_complexity=1,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence
        )
        self.mp_draw = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles

        # Swipe tracking: stores tuples of (x, y, timestamp) of landmark 9 (Middle MCP)
        self.swipe_buffer = deque(maxlen=15)
        
        # Swipe thresholds (in normalized coordinates, 0.0 to 1.0)
        self.swipe_threshold_x = config.SWIPE_THRESHOLD_X
        self.swipe_max_y = config.SWIPE_MAX_Y
        self.swipe_max_duration = config.SWIPE_MAX_DURATION
        self.min_swipe_frames = config.MIN_SWIPE_FRAMES

        # Previous static gesture to track transitions (for Play/Pause trigger-on-change)
        self.prev_static_gesture = "None"
        self.last_play_pause_shape = "None"  # Can be "Open", "Closed", or "None"
        self.no_hand_frame_count = 0
        
        # Last execution timestamps for debouncing
        self.last_action_times = {
            "Play/Pause": 0.0,
            "Swipe Right": 0.0,
            "Swipe Left": 0.0,
            "Thumb Up": 0.0,
            "Thumb Down": 0.0
        }
        
        # Debounce durations (seconds)
        self.debounce_durations = config.DEBOUNCE_DURATIONS

    def _get_distance(self, p1, p2) -> float:
        """Calculates Euclidean distance between two MediaPipe landmark points."""
        return math.sqrt((p1.x - p2.x) ** 2 + (p1.y - p2.y) ** 2)

    def detect_swipe(self, current_time) -> str:
        """
        Analyzes the swipe_buffer to detect if a Swipe Left or Swipe Right has occurred.
        Scans backward through the buffer to detect horizontal movement relative to any starting point.
        Returns: "Swipe Left", "Swipe Right", or "None"
        """
        # Clear points older than swipe_max_duration
        while self.swipe_buffer and (current_time - self.swipe_buffer[0][2] > self.swipe_max_duration):
            self.swipe_buffer.popleft()

        if len(self.swipe_buffer) < self.min_swipe_frames:
            return "None"

        # Current position (the most recent point)
        curr_x, curr_y, curr_t = self.swipe_buffer[-1]

        # Scan backwards through the buffer to see if any starting point in the buffer
        # satisfies the horizontal translation threshold with minimal vertical drift.
        for i in range(len(self.swipe_buffer) - 2, -1, -1):
            start_x, start_y, start_t = self.swipe_buffer[i]
            
            dx = curr_x - start_x
            dy = curr_y - start_y

            # Check if it was predominantly horizontal and of sufficient distance
            if abs(dy) < self.swipe_max_y:
                # We flip the frame, so:
                # - dx > 0: Hand moved screen-left to screen-right -> Swipe Right (Next Track)
                # - dx < 0: Hand moved screen-right to screen-left -> Swipe Left (Previous Track)
                if dx > self.swipe_threshold_x:
                    self.swipe_buffer.clear()  # Clear to prevent double trigger
                    return "Swipe Right"
                elif dx < -self.swipe_threshold_x:
                    self.swipe_buffer.clear()  # Clear to prevent double trigger
                    return "Swipe Left"

        return "None"

    def _is_open_palm(self, landmarks, hand_scale, thumb_distance) -> bool:
        index_extended = landmarks[8].y < landmarks[6].y
        middle_extended = landmarks[12].y < landmarks[10].y
        ring_extended = landmarks[16].y < landmarks[14].y
        pinky_extended = landmarks[20].y < landmarks[18].y
        return (
            index_extended and 
            middle_extended and 
            ring_extended and 
            pinky_extended and 
            thumb_distance > (0.55 * hand_scale)
        )

    def _is_closed_palm(self, landmarks, hand_scale, thumb_distance) -> bool:
        index_extended = landmarks[8].y < landmarks[6].y
        middle_extended = landmarks[12].y < landmarks[10].y
        ring_extended = landmarks[16].y < landmarks[14].y
        pinky_extended = landmarks[20].y < landmarks[18].y
        return (
            not index_extended and 
            not middle_extended and 
            not ring_extended and 
            not pinky_extended and 
            thumb_distance <= (0.42 * hand_scale)
        )

    def _is_thumb_up(self, landmarks, hand_scale, thumb_distance) -> bool:
        index_extended = landmarks[8].y < landmarks[6].y
        middle_extended = landmarks[12].y < landmarks[10].y
        ring_extended = landmarks[16].y < landmarks[14].y
        pinky_extended = landmarks[20].y < landmarks[18].y
        return (
            not index_extended and
            not middle_extended and
            not ring_extended and
            not pinky_extended and
            thumb_distance > (0.42 * hand_scale) and
            landmarks[4].y < landmarks[3].y and
            landmarks[3].y < landmarks[2].y and
            landmarks[4].y < landmarks[5].y
        )

    def _is_thumb_down(self, landmarks, hand_scale, thumb_distance) -> bool:
        index_extended = landmarks[8].y < landmarks[6].y
        middle_extended = landmarks[12].y < landmarks[10].y
        ring_extended = landmarks[16].y < landmarks[14].y
        pinky_extended = landmarks[20].y < landmarks[18].y
        return (
            not index_extended and
            not middle_extended and
            not ring_extended and
            not pinky_extended and
            thumb_distance > (0.42 * hand_scale) and
            landmarks[4].y > landmarks[3].y and
            landmarks[3].y > landmarks[2].y and
            landmarks[4].y > landmarks[5].y
        )

    def process_frame(self, frame):
        """
        Processes a single BGR camera frame.
        Flipped frame is expected (mirrored).
        Returns: (detected_gesture, multi_hand_landmarks_list)
        """
        current_time = time.time()
        
        # Convert BGR frame to RGB for MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_frame)

        detected_gesture = "None"
        multi_hand_landmarks = results.multi_hand_landmarks

        if multi_hand_landmarks:
            num_hands = len(multi_hand_landmarks)
            self.no_hand_frame_count = 0

            # Helper variables for each hand
            hand_states = []
            
            for hand_landmarks in multi_hand_landmarks:
                landmarks = hand_landmarks.landmark
                
                # Calculate scale
                wrist = landmarks[0]
                middle_mcp = landmarks[9]
                hand_scale = self._get_distance(wrist, middle_mcp)
                if hand_scale <= 0:
                    hand_scale = 0.0001
                    
                thumb_distance = self._get_distance(landmarks[4], landmarks[5])
                
                is_open = self._is_open_palm(landmarks, hand_scale, thumb_distance)
                is_closed = self._is_closed_palm(landmarks, hand_scale, thumb_distance)
                is_tup = self._is_thumb_up(landmarks, hand_scale, thumb_distance)
                is_tdown = self._is_thumb_down(landmarks, hand_scale, thumb_distance)
                
                hand_states.append({
                    "is_open": is_open,
                    "is_closed": is_closed,
                    "is_tup": is_tup,
                    "is_tdown": is_tdown,
                    "middle_mcp": middle_mcp
                })

            # --- CASE 1: BOTH HANDS DETECTED (Requires both hands for Play/Pause) ---
            if num_hands >= 2:
                # Clear swipe buffer (swipes are disabled when 2 hands are active)
                self.swipe_buffer.clear()
                
                # Check if BOTH Hand 0 and Hand 1 are either Open or Closed (for Play/Pause)
                h0_ok = hand_states[0]["is_open"] or hand_states[0]["is_closed"]
                h1_ok = hand_states[1]["is_open"] or hand_states[1]["is_closed"]
                
                static_gesture = "None"
                if h0_ok and h1_ok:
                    static_gesture = "Play/Pause"
                    
                # Reset play/pause transition if another gesture is detected (though unlikely with 2 hands)
                if static_gesture != "None" and static_gesture != "Play/Pause":
                    self.last_play_pause_shape = "None"
                    
                # Apply transition latch and debounce logic
                if static_gesture == "Play/Pause":
                    time_elapsed = current_time - self.last_action_times[static_gesture]
                    debounce_limit = self.debounce_durations[static_gesture]
                    
                    # Create a composite shape descriptor (e.g. "Open_Closed")
                    h0_shape = "Open" if hand_states[0]["is_open"] else "Closed"
                    h1_shape = "Open" if hand_states[1]["is_open"] else "Closed"
                    current_double_shape = f"{h0_shape}_{h1_shape}"
                    
                    if self.last_play_pause_shape != current_double_shape and time_elapsed > debounce_limit:
                        detected_gesture = static_gesture
                        self.last_action_times[static_gesture] = current_time
                        self.last_play_pause_shape = current_double_shape

            # --- CASE 2: SINGLE HAND DETECTED (Processes Swipes & Volume) ---
            elif num_hands == 1:
                # Age out the play/pause shape latch if only 1 hand is present
                self.no_hand_frame_count += 1
                if self.no_hand_frame_count > 12:
                    self.last_play_pause_shape = "None"

                # Use Hand 0
                h0 = hand_states[0]
                m_mcp = h0["middle_mcp"]
                
                # Append center for swipe tracking
                self.swipe_buffer.append((m_mcp.x, m_mcp.y, current_time))
                
                # Check for Swipe first
                swipe_gesture = self.detect_swipe(current_time)
                if swipe_gesture != "None":
                    if current_time - self.last_action_times[swipe_gesture] > self.debounce_durations[swipe_gesture]:
                        detected_gesture = swipe_gesture
                        self.last_action_times[swipe_gesture] = current_time
                        return detected_gesture, multi_hand_landmarks
                    else:
                        return "None", multi_hand_landmarks
                        
                # Check for Volume (Thumb Up / Thumb Down)
                static_gesture = "None"
                if h0["is_tup"]:
                    static_gesture = "Thumb Up"
                elif h0["is_tdown"]:
                    static_gesture = "Thumb Down"
                    
                if static_gesture != "None":
                    time_elapsed = current_time - self.last_action_times[static_gesture]
                    debounce_limit = self.debounce_durations[static_gesture]
                    
                    if time_elapsed > debounce_limit:
                        detected_gesture = static_gesture
                        self.last_action_times[static_gesture] = current_time

        # --- CASE 3: NO HANDS DETECTED ---
        else:
            self.no_hand_frame_count += 1
            if self.no_hand_frame_count > 12:
                self.last_play_pause_shape = "None"
                
            # Clear points older than swipe_max_duration
            current_time = time.time()
            while self.swipe_buffer and (current_time - self.swipe_buffer[0][2] > self.swipe_max_duration):
                self.swipe_buffer.popleft()
            self.prev_static_gesture = "None"

        return detected_gesture, multi_hand_landmarks

    def draw_landmarks(self, frame, multi_hand_landmarks):
        """Draws all detected hand landmarks and connecting lines on the frame."""
        if multi_hand_landmarks:
            for hand_landmarks in multi_hand_landmarks:
                self.mp_draw.draw_landmarks(
                    frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS,
                    self.mp_drawing_styles.get_default_hand_landmarks_style(),
                    self.mp_drawing_styles.get_default_hand_connections_style()
                )
        return frame
