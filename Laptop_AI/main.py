#!/usr/bin/env python3
# =============================================================================
# main.py - Script điều phối chính Buddy Robot AI (Laptop side)
# Nhóm: Lazy Guys
#
# Mô tả:
#   Script này là "não bộ" của hệ thống, chạy trên Laptop.
#   Kết nối webcam, chạy các module AI, gửi lệnh tới ESP32 qua TCP Socket.
#
# Cách chạy:
#   1. Đảm bảo ESP32 đang chạy và kết nối cùng mạng Wi-Fi
#   2. Mở terminal trong thư mục Laptop_AI/
#   3. Chạy: python main.py --esp32-ip <IP_CUA_ESP32>
#      Ví dụ: python main.py --esp32-ip 192.168.1.100
#
#   Để chạy không có ESP32 (test camera only):
#      python main.py --no-robot
#
# Phím tắt khi đang chạy (cửa sổ OpenCV):
#   Q / ESC : Thoát
#   F       : Toggle Face Tracking
#   P       : Bật Pomodoro thủ công
#   E       : Tắt Pomodoro thủ công
#   R       : Reset cảnh báo
#   H       : Toggle hiển thị Help
#   1       : Chỉ hiện cửa sổ Camera
#   2       : Hiện đầy đủ các cửa sổ
# =============================================================================

import cv2
import time
import argparse
import logging
import sys
import os
import threading

# Thêm thư mục hiện tại vào path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.wifi_client       import WiFiClient
from modules.face_tracking     import FaceTracker
from modules.speech_command    import SpeechCommandDetector
from modules.anti_distraction  import AntiDistractionDetector

# =============================================================================
# Cấu hình Logging
# =============================================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)-20s] %(levelname)-8s %(message)s',
    datefmt='%H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("buddy_robot.log", mode='w', encoding='utf-8')
    ]
)
logger = logging.getLogger("Main")

# Tắt log thừa từ ultralytics và mediapipe
logging.getLogger("ultralytics").setLevel(logging.WARNING)
logging.getLogger("mediapipe").setLevel(logging.WARNING)


# =============================================================================
# Hàm vẽ overlay thông tin lên frame
# =============================================================================
def draw_info_overlay(frame, state: dict, show_help: bool) -> None:
    """Vẽ thông tin trạng thái hệ thống lên góc phải trên."""
    h, w = frame.shape[:2]

    # Panel nền bên phải
    panel_w = 230
    overlay = frame.copy()
    cv2.rectangle(overlay, (w - panel_w, 0), (w, 190), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    x = w - panel_w + 8
    y = 20
    font = cv2.FONT_HERSHEY_SIMPLEX

    def put(text, color=(200, 200, 200), size=0.45, bold=1):
        nonlocal y
        cv2.putText(frame, text, (x, y), font, size, color, bold)
        y += 22

    put("=== BUDDY ROBOT ===", (255, 220, 0), 0.5, 2)
    put(f"Mode: {state['mode']}", (100, 255, 100) if state['mode'] == 'IDLE' else (255, 180, 0))
    put(f"Robot: {'AWAKE' if state['awake'] else 'SLEEP'}",
        (100, 255, 100) if state['awake'] else (150, 150, 150))
    put(f"ESP32: {'Connected' if state['connected'] else 'OFFLINE'}",
        (100, 255, 100) if state['connected'] else (0, 80, 255))
    put(f"FaceTrack: {'ON' if state['face_tracking'] else 'OFF'}",
        (100, 255, 100) if state['face_tracking'] else (150, 150, 150))
    put(f"Pomodoro: {'ACTIVE' if state['pomodoro'] else 'OFF'}",
        (255, 100, 100) if state['pomodoro'] else (150, 150, 150))
    if state['pomodoro']:
        elapsed = time.time() - state.get('pomo_start', time.time())
        remain  = max(0, 30 * 60 - elapsed)
        mm = int(remain // 60)
        ss = int(remain % 60)
        put(f"  Remain: {mm:02d}:{ss:02d}", (255, 100, 100), 0.5)
    put(f"Alert: {'ACTIVE!' if state['alert'] else 'Clear'}",
        (0, 0, 255) if state['alert'] else (150, 150, 150))
    put(f"FPS: {state.get('fps', 0):.1f}", (200, 200, 200))
    put(f"Speech: {'ON' if state['speech'] else 'OFF'}",
        (100, 255, 100) if state['speech'] else (150, 150, 150))

    # Help overlay
    if show_help:
        help_lines = [
            "--- KEYS ---",
            "Q/ESC : Quit",
            "F     : Toggle FaceTrack",
            "P     : Start Pomodoro",
            "E     : End Pomodoro",
            "R     : Reset Alert",
            "H     : Toggle Help",
        ]
        hy = h - len(help_lines) * 22 - 10
        bg_overlay = frame.copy()
        cv2.rectangle(bg_overlay, (0, hy - 10), (200, h), (0, 0, 0), -1)
        cv2.addWeighted(bg_overlay, 0.5, frame, 0.5, 0, frame)
        for line in help_lines:
            cv2.putText(frame, line, (8, hy), font, 0.45, (200, 255, 200), 1)
            hy += 22


# =============================================================================
# BuddyRobotController - Lớp điều phối chính
# =============================================================================
class BuddyRobotController:
    def __init__(self, esp32_ip: str | None, camera_id: int = 0, no_robot: bool = False):
        self.esp32_ip    = esp32_ip
        self.camera_id   = camera_id
        self.no_robot    = no_robot

        # Module instances
        self.wifi        = None
        self.face_tracker    = None
        self.speech_detector = None
        self.anti_distraction = None

        # Trạng thái hệ thống
        self.state = {
            'mode'         : 'SLEEP',
            'awake'        : False,
            'connected'    : False,
            'face_tracking': True,   # Bật face tracking mặc định
            'pomodoro'     : False,
            'pomo_start'   : 0.0,
            'alert'        : False,
            'fps'          : 0.0,
            'speech'       : False,
        }

        self._running    = False
        self._show_help  = True
        self._cap        = None
        # Flag theo dõi trạng thái kết nối trước đó để phát hiện sự kiện reconnect
        self._was_connected = False
        # Heartbeat: định kỳ gửi lại state sang ESP32 để chống lệch pha lâu dài
        self._last_heartbeat_time = 0.0
        self.HEARTBEAT_INTERVAL   = 15.0  # giây
        self._distraction_was_active = False
        self._no_face_focus_frames = 0
        self._seat_warning_active = False
        self.NO_FACE_WARNING_FRAMES = 30
        self._manual_motion_until = 0.0
        self.MANUAL_MOTION_SUPPRESS_S = 0.9

    # =========================================================================
    # Khởi tạo tất cả modules
    # =========================================================================
    def initialize(self) -> bool:
        logger.info("=" * 55)
        logger.info("     BUDDY ROBOT AI - Lazy Guys v1.0")
        logger.info("=" * 55)

        # 1. Khởi tạo Camera
        logger.info(f"[Init] Opening camera ID: {self.camera_id}...")
        self._cap = cv2.VideoCapture(self.camera_id)
        if not self._cap.isOpened():
            logger.error(f"[Init] FAILED to open camera {self.camera_id}!")
            return False
        # Cài đặt camera
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self._cap.set(cv2.CAP_PROP_FPS, 30)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Giảm buffer lag
        logger.info(f"[Init] Camera OK: 640x480@30fps")

        # 2. Khởi tạo WiFi Client
        if not self.no_robot and self.esp32_ip:
            logger.info(f"[Init] Connecting to ESP32 at {self.esp32_ip}...")
            self.wifi = WiFiClient(self.esp32_ip, port=8266, timeout=2.0)
            connected = self.wifi.connect()
            self.state['connected'] = connected
            if connected:
                logger.info("[Init] ESP32 connected. Waiting for Ready/Sẵn sàng before activating.")
                time.sleep(0.5)
                self.wifi.send_command(WiFiClient.CMD_SLEEP)
            else:
                logger.warning("[Init] ESP32 not reachable. Running in camera-only mode.")
        else:
            logger.info("[Init] Running in NO-ROBOT mode (no ESP32).")

        # 3. Khởi tạo Face Tracker
        logger.info("[Init] Initializing Face Tracker (MediaPipe)...")
        self.face_tracker = FaceTracker()

        # 4. Khởi tạo Anti-Distraction
        logger.info("[Init] Initializing Anti-Distraction (YOLOv8)...")
        self.anti_distraction = AntiDistractionDetector(
            model_path="models/yolov8n.pt"
        )

        # 5. Khởi tạo Speech Command
        logger.info("[Init] Initializing Speech Detector...")
        self.speech_detector = SpeechCommandDetector(language="vi-VN")
        try:
            self.speech_detector.start()
            self.state['speech'] = True
        except Exception as e:
            logger.warning(f"[Init] Speech init failed: {e}. Continuing without speech.")
            self.state['speech'] = False

        logger.info("[Init] All modules initialized. Starting main loop...")
        return True

    # =========================================================================
    # Vòng lặp chính
    # =========================================================================
    def run(self):
        if not self.initialize():
            logger.error("[Main] Initialization failed. Exiting.")
            return

        self._running = True
        fps_timer     = time.time()
        fps_frames    = 0
        # Khởi tạo heartbeat timer TẠI ĐÂY (không phải __init__)
        # Để tránh heartbeat bắn ngay khi Pomodoro mới bầu
        self._last_heartbeat_time = time.time()
        self._was_connected = (self.wifi is not None and self.wifi.is_connected)

        # Đọc frame đầu để warmup camera
        for _ in range(5):
            self._cap.read()

        logger.info("[Main] === Main loop started. Press 'Q' to quit. ===")

        try:
            while self._running:
                loop_start = time.time()

                # --- 1. Đọc frame webcam ---
                ret, frame = self._cap.read()
                if not ret or frame is None:
                    logger.warning("[Main] Frame read failed, retrying...")
                    time.sleep(0.05)
                    continue

                # Lật ngang (gương) để UX tự nhiên hơn
                frame = cv2.flip(frame, 1)

                # --- 2. Face Tracking ---
                face_cmd = None
                face_found = False
                if self.state['awake'] and self.state['face_tracking']:
                    face_cmd, frame, face_found = self.face_tracker.process_frame(frame)

                if self.state['awake'] and self.state['pomodoro']:
                    if face_found:
                        self._no_face_focus_frames = 0
                        self._seat_warning_active = False
                    else:
                        self._no_face_focus_frames += 1
                        if (self._no_face_focus_frames >= self.NO_FACE_WARNING_FRAMES
                                and not self._seat_warning_active):
                            self._seat_warning_active = True
                            if self.wifi:
                                self.wifi.send_command(WiFiClient.CMD_SEAT_WARNING)
                            logger.warning("[Main] User absent during FOCUS; requesting seat warning.")
                else:
                    self._no_face_focus_frames = 0
                    self._seat_warning_active = False

                # Apply hardware terminal events before running distraction
                # detection, so a completed session disables it immediately.
                self._process_esp32_responses()

                # --- 3. Anti-Distraction ---
                if self.state['awake'] and self.state['pomodoro']:
                    self._distraction_was_active = True
                    alert_on, alert_off, frame, _ = self.anti_distraction.process_frame(frame)
                else:
                    # Keep the detector completely inactive outside Focus and
                    # discard any streak carried over from the last session.
                    if self._distraction_was_active:
                        self.anti_distraction.reset()
                        self._distraction_was_active = False
                    alert_on, alert_off = False, False

                # --- 4. Speech Commands ---
                speech_cmd = self.speech_detector.get_command() if self.speech_detector else None

                # --- 5. Xử lý và gửi lệnh tới ESP32 ---
                self._process_commands(face_cmd, alert_on, alert_off, speech_cmd)

                # --- 6. Kiểm tra auto-reconnect WiFi + Resync trạng thái ---
                if not self.no_robot and self.wifi:
                    currently_connected = self.wifi.is_connected
                    if not currently_connected:
                        self.state['connected'] = False
                        self._was_connected = False
                        reconnected = self.wifi.ensure_connected()
                        self.state['connected'] = reconnected
                        currently_connected = reconnected

                    # Phát hiện vừa mới kết nối lại thành công sau khi bị đứt
                    if currently_connected and not self._was_connected:
                        self._was_connected = True
                        logger.info("[Main] Reconnected! Resyncing state to ESP32...")
                        # delay_ms=300 chỉ khi reconnect thật sự để ESP32 khởi động lại xong
                        self._resync_state_to_esp32(delay_ms=300)
                    elif currently_connected:
                        self._was_connected = True

                # --- 7. Pomodoro tracking (client-side) ---
                self._update_pomodoro()

                # --- 8. Heartbeat bookkeeping ---
                # Do not replay P/A here. Replaying P restarts the ESP32 timer
                # and plays the focus-start audio again. State is resynced only
                # after a real reconnect, where the ESP32 has lost its state.
                if (not self.no_robot and self.wifi and self.wifi.is_connected
                        and time.time() - self._last_heartbeat_time >= self.HEARTBEAT_INTERVAL):
                    self._last_heartbeat_time = time.time()
                    logger.debug("[Heartbeat] Connection is healthy; keeping ESP32 state unchanged.")

                # --- 8. Tính FPS ---
                fps_frames += 1
                elapsed_fps = time.time() - fps_timer
                if elapsed_fps >= 1.0:
                    self.state['fps'] = fps_frames / elapsed_fps
                    fps_frames = 0
                    fps_timer  = time.time()

                # --- 9. Vẽ overlay và hiển thị ---
                draw_info_overlay(frame, self.state, self._show_help)
                cv2.imshow("Buddy Robot AI", frame)

                # --- 10. Xử lý phím bấm ---
                key = cv2.waitKey(1) & 0xFF
                if not self._handle_keypress(key):
                    break

                # Giới hạn FPS (giảm tải CPU)
                loop_time = time.time() - loop_start
                target_loop = 1.0 / 30.0  # 30 FPS target
                if loop_time < target_loop:
                    time.sleep(target_loop - loop_time)

        except KeyboardInterrupt:
            logger.info("[Main] Keyboard interrupt received.")
        finally:
            self.shutdown()

    # =========================================================================
    # Xử lý và gửi lệnh
    # =========================================================================
    def _process_commands(self, face_cmd, alert_on: bool, alert_off: bool, speech_cmd):
        """Xử lý logic ưu tiên và gửi lệnh tới ESP32."""
        wifi = self.wifi

        # ---- Wake/Sleep: robot mặc định ngủ sau khi cấp nguồn ----
        if speech_cmd == "WAKE":
            self._wake_robot()
            return

        if speech_cmd == "SLEEP":
            self._sleep_robot()
            return

        if not self.state['awake']:
            return

        # ---- Alert: CHỈ hoạt động khi đang trong chế độ Pomodoro Focus ----
        # Nếu không đang học, không cần cảnh báo điện thoại
        if alert_on and not self.state['alert'] and self.state['pomodoro']:
            self.state['alert'] = True
            self.state['mode']  = 'ALERT'
            logger.warning("[Main] Phone detected during FOCUS! Sending ALERT_ON")
            if wifi:
                wifi.send_command(WiFiClient.CMD_ALERT_ON)

        elif alert_off and self.state['alert']:
            self.state['alert'] = False
            # Sau khi hết cảnh báo: trở lại đúng mode
            self.state['mode']  = 'FOCUS' if self.state['pomodoro'] else 'IDLE'
            logger.info("[Main] Phone put down. Sending ALERT_OFF")
            if wifi:
                wifi.send_command(WiFiClient.CMD_ALERT_OFF)

        # ---- Speech commands (Pomodoro) ----
        if speech_cmd == "FOCUS_START" and not self.state['pomodoro']:
            self._start_pomodoro()

        elif speech_cmd == "FOCUS_STOP" and self.state['pomodoro']:
            self._stop_pomodoro()

        # ---- Manual movement speech commands: ưu tiên hơn Face Tracking ----
        if speech_cmd in {"MOVE_FORWARD", "MOVE_BACKWARD", "MOVE_LEFT", "MOVE_RIGHT"}:
            self._handle_manual_motion(speech_cmd)
            return

        # ---- Face Tracking motor commands (chỉ khi không alert/manual motion) ----
        if (face_cmd and not self.state['alert'] and not self.state['pomodoro']
                and time.monotonic() >= self._manual_motion_until):
            if wifi:
                cmd_map = {
                    'L': WiFiClient.CMD_TURN_LEFT,
                    'R': WiFiClient.CMD_TURN_RIGHT,
                    'S': WiFiClient.CMD_MOVE_STOP,
                }
                if face_cmd in cmd_map:
                    wifi.send_command(cmd_map[face_cmd])

    def _wake_robot(self):
        """Đánh thức robot sau câu Ready/Sẵn sàng."""
        if self.state['awake']:
            logger.info("[Main] Robot already awake.")
            return
        logger.info("[Main] WAKE command received. Robot is now active.")
        self.state['awake'] = True
        self.state['mode'] = 'IDLE'
        if self.face_tracker:
            self.face_tracker.reset()
        if self.wifi:
            self.wifi.send_command(WiFiClient.CMD_GREET)

    def _sleep_robot(self):
        """Đưa robot về trạng thái nghỉ, chỉ còn nghe lệnh Ready/Sẵn sàng."""
        logger.info("[Main] SLEEP command received. Robot is resting.")
        if self.state['alert']:
            self.state['alert'] = False
            if self.wifi:
                self.wifi.send_command(WiFiClient.CMD_ALERT_OFF)
                time.sleep(0.1)
        if self.state['pomodoro']:
            self.state['pomodoro'] = False
            if self.wifi:
                self.wifi.send_command(WiFiClient.CMD_FOCUS_END)
                time.sleep(0.1)
        self.state['awake'] = False
        self.state['mode'] = 'SLEEP'
        self._distraction_was_active = False
        self._no_face_focus_frames = 0
        self._seat_warning_active = False
        self._manual_motion_until = 0.0
        if self.anti_distraction:
            self.anti_distraction.reset()
        if self.face_tracker:
            self.face_tracker.reset()
        if self.wifi:
            self.wifi.send_command(WiFiClient.CMD_SLEEP)

    def _handle_manual_motion(self, speech_cmd: str):
        """Gửi lệnh di chuyển giọng nói và tạm ngưng face tracking trong chốc lát."""
        cmd_map = {
            "MOVE_FORWARD": WiFiClient.CMD_MOVE_FORWARD,
            "MOVE_BACKWARD": WiFiClient.CMD_MOVE_BACKWARD,
            "MOVE_LEFT": WiFiClient.CMD_TURN_LEFT,
            "MOVE_RIGHT": WiFiClient.CMD_TURN_RIGHT,
        }
        logger.info(f"[Main] Manual motion command: {speech_cmd}")
        self._manual_motion_until = time.monotonic() + self.MANUAL_MOTION_SUPPRESS_S
        if self.face_tracker:
            self.face_tracker.reset()
        if self.wifi:
            self.wifi.send_command(cmd_map[speech_cmd])

    # =========================================================================
    # Pomodoro management
    # =========================================================================
    def _process_esp32_responses(self):
        """Apply terminal Pomodoro events reported by the ESP32."""
        if not self.wifi:
            return

        response = self.wifi.get_latest_response()
        while response:
            if "POMODORO_COMPLETE" in response:
                # A completion response can be left in the TCP buffer from
                # the previous session. It cannot belong to a new session
                # immediately after P was pressed.
                if (self.state['pomodoro'] and
                        time.time() - self.state['pomo_start'] < 5.0):
                    logger.warning("[Main] Ignoring stale POMODORO_COMPLETE response.")
                else:
                    logger.info("[Main] ESP32 completed Pomodoro; returning laptop state to IDLE.")
                    self.state['pomodoro'] = False
                    self.state['alert'] = False
                    self.state['mode'] = 'IDLE'
            elif "FOCUS_ENDED" in response:
                self.state['pomodoro'] = False
                self.state['alert'] = False
                self.state['mode'] = 'IDLE'
            response = self.wifi.get_latest_response()

    def _start_pomodoro(self):
        """Bắt đầu phiên Pomodoro 30 phút."""
        logger.info("[Main] POMODORO STARTED (30 min)")
        # Drop terminal responses left over from an earlier run before
        # creating the new local Pomodoro state.
        if self.wifi:
            while self.wifi.get_latest_response() is not None:
                pass
        if self.anti_distraction:
            self.anti_distraction.reset()
        self._distraction_was_active = True
        self.state['pomodoro']   = True
        self.state['pomo_start'] = time.time()
        self.state['mode']       = 'FOCUS'
        if self.wifi:
            self.wifi.send_command(WiFiClient.CMD_FOCUS_START)

    def _stop_pomodoro(self):
        """Kết thúc phiên Pomodoro và dọn sạch mọi trạng thái liên quan."""
        logger.info("[Main] POMODORO ENDED")
        # Nếu đang có cảnh báo điện thoại, tắt cảnh báo trước khi thoát focus
        if self.state['alert']:
            logger.info("[Main] Clearing active alert before ending Pomodoro")
            self.state['alert'] = False
            if self.wifi:
                self.wifi.send_command(WiFiClient.CMD_ALERT_OFF)
            time.sleep(0.15)  # Chờ ESP32 xử lý ALERT_OFF trước khi nhận FOCUS_END
        self.state['pomodoro'] = False
        self.state['mode']     = 'IDLE'
        if self.anti_distraction:
            self.anti_distraction.reset()
        self._distraction_was_active = False
        if self.wifi:
            self.wifi.send_command(WiFiClient.CMD_FOCUS_END)

    def _update_pomodoro(self):
        """Tự động kết thúc Pomodoro sau 30 phút."""
        if self.state['pomodoro']:
            elapsed = time.time() - self.state['pomo_start']
            if elapsed >= 30 * 60:  # 30 phút
                logger.info("[Main] Pomodoro complete (30 min)!")
                self._stop_pomodoro()

    def _resync_state_to_esp32(self, delay_ms: int = 0):
        """
        Gửi lại trạng thái hiện tại sang ESP32.
        delay_ms: chờ thêm (ms) trước khi gửi, dùng cho lúc reconnect để ESP32 ổn định.

        Thứ tự gửi quan trọng:
          - Pomodoro + Alert: FOCUS_START trước, ALERT_ON sau.
          - Chỉ Pomodoro: FOCUS_START.
          - Alert không có Pomodoro: tắt alert (lỗi logic).
          - IDLE: GREET.
        """
        if not self.wifi or not self.wifi.is_connected:
            return
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

        if not self.state['awake']:
            logger.info("[Resync] SLEEP -> CMD_SLEEP")
            self.wifi.send_command(WiFiClient.CMD_SLEEP)
        elif self.state['pomodoro'] and self.state['alert']:
            logger.info("[Resync] Pomodoro+Alert -> FOCUS_START then ALERT_ON")
            self.wifi.send_command(WiFiClient.CMD_FOCUS_START)
            time.sleep(0.15)  # Đợi ESP32 set pomodoroActive=true trước
            self.wifi.send_command(WiFiClient.CMD_ALERT_ON)
        elif self.state['pomodoro']:
            logger.info("[Resync] Pomodoro active -> FOCUS_START")
            self.wifi.send_command(WiFiClient.CMD_FOCUS_START)
        elif self.state['alert']:
            logger.info("[Resync] Alert without Pomodoro -> clear stale alert")
            self.state['alert'] = False
            self.wifi.send_command(WiFiClient.CMD_ALERT_OFF)
        else:
            logger.info("[Resync] IDLE -> GREET")
            self.wifi.send_command(WiFiClient.CMD_GREET)

    # =========================================================================
    # Xử lý phím bấm
    # =========================================================================
    def _handle_keypress(self, key: int) -> bool:
        """
        Xử lý phím.
        Returns: False nếu muốn thoát, True để tiếp tục.
        """
        if key == ord('q') or key == 27:  # Q hoặc ESC
            logger.info("[Main] Quit key pressed.")
            return False

        elif key == ord('f') or key == ord('F'):
            self.state['face_tracking'] = not self.state['face_tracking']
            status = "ON" if self.state['face_tracking'] else "OFF"
            logger.info(f"[Main] Face Tracking toggled: {status}")
            if not self.state['face_tracking'] and self.wifi:
                self.wifi.send_command(WiFiClient.CMD_MOVE_STOP)
            if self.face_tracker:
                self.face_tracker.reset()

        elif key == ord('p') or key == ord('P'):
            if not self.state['pomodoro']:
                self._start_pomodoro()
            else:
                logger.info("[Main] Pomodoro already active.")

        elif key == ord('e') or key == ord('E'):
            if self.state['pomodoro']:
                self._stop_pomodoro()

        elif key == ord('r') or key == ord('R'):
            if self.state['alert']:
                self.state['alert'] = False
                self.state['mode']  = 'IDLE'
                if self.anti_distraction:
                    self.anti_distraction.reset()
                if self.wifi:
                    self.wifi.send_command(WiFiClient.CMD_ALERT_OFF)
                logger.info("[Main] Alert manually reset.")

        elif key == ord('h') or key == ord('H'):
            self._show_help = not self._show_help

        return True

    # =========================================================================
    # Dọn dẹp tài nguyên
    # =========================================================================
    def shutdown(self):
        """Tắt tất cả modules an toàn."""
        logger.info("[Main] Shutting down...")
        self._running = False

        if self.wifi and self.wifi.is_connected:
            # Keep ESP32 in sync when the laptop exits with Q/ESC.
            if self.state['pomodoro']:
                self.wifi.send_command(WiFiClient.CMD_FOCUS_END)
                time.sleep(0.15)
            # Dừng motor trước khi thoát
            self.wifi.send_command(WiFiClient.CMD_MOVE_STOP)
            time.sleep(0.1)
            self.wifi.disconnect()

        if self.speech_detector:
            self.speech_detector.stop()

        if self.face_tracker:
            self.face_tracker.close()

        if self.anti_distraction:
            self.anti_distraction.close()

        if self._cap:
            self._cap.release()

        cv2.destroyAllWindows()
        logger.info("[Main] Shutdown complete. Bye!")


# =============================================================================
# Entry Point
# =============================================================================
def parse_args():
    parser = argparse.ArgumentParser(
        description="Buddy Robot AI - Laptop Controller",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--esp32-ip",
        type=str,
        default=None,
        help="IP address of ESP32 (e.g., 192.168.1.100)\n"
             "Find it on ESP32 Serial Monitor when it boots."
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="Camera device ID (default: 0 = built-in laptop webcam)"
    )
    parser.add_argument(
        "--no-robot",
        action="store_true",
        default=False,
        help="Run without ESP32 (camera + AI only, for testing)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        default=False,
        help="Enable DEBUG level logging"
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    if not args.no_robot and args.esp32_ip is None:
        logger.warning("="*55)
        logger.warning("  No --esp32-ip provided!")
        logger.warning("  Running in NO-ROBOT mode automatically.")
        logger.warning("  To connect: python main.py --esp32-ip <IP>")
        logger.warning("="*55)
        args.no_robot = True

    controller = BuddyRobotController(
        esp32_ip  = args.esp32_ip,
        camera_id = args.camera,
        no_robot  = args.no_robot
    )
    controller.run()
