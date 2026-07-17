# =============================================================================
# anti_distraction.py - Phát hiện điện thoại và theo dõi hướng mắt
# Nhóm: Lazy Guys
#
# Mô tả:
#   Module 1: YOLOv8 phát hiện điện thoại (cell phone) trong frame webcam.
#   Module 2: MediaPipe Face Mesh theo dõi hướng nhìn (Gaze Tracking).
#             Phát hiện người dùng có đang nhìn xuống điện thoại không.
#
# Logic cảnh báo:
#   - Nếu YOLO detect "cell phone" với confidence > PHONE_CONF_THRESHOLD -> cảnh báo
#   - Cảnh báo có debounce: phải detect liên tục N frame mới trigger
#   - Khi hết cảnh báo: phải KHÔNG detect liên tục M frame mới tắt
# =============================================================================

import numpy as np
import logging
import time
import os

logger = logging.getLogger(__name__)


class AntiDistractionDetector:
    """
    Phát hiện điện thoại bằng YOLOv8 và theo dõi hướng nhìn bằng MediaPipe.
    """

    # Ngưỡng confidence YOLO cho điện thoại
    PHONE_CONF_THRESHOLD = 0.50

    # YOLO class ID cho "cell phone" trong COCO dataset (80 classes)
    COCO_CELL_PHONE_CLASS = 67

    # Debounce: số frame liên tiếp để trigger/untrigger
    FRAMES_TO_ALERT    = 5   # 5 frame detect liên tiếp mới báo động (giảm từ 8 -> nhạy hơn)
    FRAMES_TO_CLEAR    = 25  # 25 frame không detect mới tắt báo động

    def __init__(self, model_path: str = "models/yolov8n.pt"):
        """
        Args:
            model_path: Đường dẫn tới file YOLOv8 weights.
                        Nếu file không tồn tại, tự động tải từ Ultralytics.
        """
        self.model_path    = model_path
        self._yolo_model   = None
        self._mp_face_mesh = None
        self._mp_draw      = None

        # Debounce counters
        self._phone_detect_streak   = 0   # Frame liên tiếp có điện thoại
        self._no_phone_streak       = 0   # Frame liên tiếp không có điện thoại
        self._alert_active          = False

        # Gaze tracking
        self._gaze_down_streak      = 0
        self.GAZE_DOWN_THRESHOLD    = 15  # Frame nhìn xuống liên tiếp -> cảnh báo

        # Throttle YOLOv8 (nặng CPU): chỉ chạy mỗi N frame
        self._frame_counter    = 0
        self.YOLO_SKIP_FRAMES  = 2     # Chạy YOLO 1/3 số frame (tiết kiệm CPU)
        # BUG FIX: Cache kết quả YOLO của frame trước để bù vào các frame bị bỏ qua
        self._last_yolo_result = False

        logger.info("[AntiDistraction] Initializing...")
        self._load_yolo(model_path)
        self._init_gaze_tracking()

    # =========================================================================
    # Tải YOLOv8
    # =========================================================================
    def _load_yolo(self, model_path: str):
        """Tải YOLOv8 model. Tự tải nếu chưa có."""
        try:
            from ultralytics import YOLO

            # Tạo thư mục models nếu chưa có
            os.makedirs(os.path.dirname(model_path) if os.path.dirname(model_path) else ".", exist_ok=True)

            if not os.path.exists(model_path):
                logger.info(f"[AntiDistraction] Model not found. Downloading yolov8n.pt...")
                # YOLO tự tải về khi khởi tạo với tên model
                self._yolo_model = YOLO("yolov8n.pt")
                logger.info(f"[AntiDistraction] Model downloaded and cached.")
            else:
                self._yolo_model = YOLO(model_path)
                logger.info(f"[AntiDistraction] YOLOv8 loaded from: {model_path}")

        except ImportError:
            logger.error("[AntiDistraction] ultralytics not installed! Run: pip install ultralytics")
        except Exception as e:
            logger.error(f"[AntiDistraction] YOLOv8 load error: {e}")

    # =========================================================================
    # Khởi tạo Gaze Tracking bằng MediaPipe Face Mesh
    # =========================================================================
    def _init_gaze_tracking(self):
        """Khởi tạo MediaPipe Face Mesh cho gaze tracking."""
        try:
            import mediapipe as mp
            self._mp_face_mesh = mp.solutions.face_mesh
            self._mp_draw = mp.solutions.drawing_utils

            self._face_mesh = self._mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,   # Bật để có iris landmarks
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            logger.info("[AntiDistraction] MediaPipe Face Mesh initialized for gaze tracking.")
        except Exception as e:
            logger.error(f"[AntiDistraction] Face Mesh init error: {e}")
            self._face_mesh = None

    # =========================================================================
    # Xử lý frame chính
    # =========================================================================
    def process_frame(self, frame):
        """
        Xử lý 1 frame, phát hiện điện thoại và gaze.

        Returns:
            alert_triggered (bool): True nếu cần gửi lệnh cảnh báo MỚI
            alert_cleared   (bool): True nếu cảnh báo vừa được tắt
            annotated_frame:        Frame đã vẽ annotations
            phone_detected  (bool): Có detect điện thoại trong frame này không
        """
        import cv2

        self._frame_counter += 1
        annotated_frame = frame.copy()
        alert_triggered = False
        alert_cleared   = False

        # ---- 1. YOLO Phone Detection (mỗi YOLO_SKIP_FRAMES+1 frame) ----
        # BUG FIX: Chỉ chạy YOLO trên frame được chọn, nhưng GHI NHỚ kết quả
        # vào _last_yolo_result để các frame bị bỏ qua vẫn kế thừa trạng thái đúng.
        if self._yolo_model is not None and (self._frame_counter % (self.YOLO_SKIP_FRAMES + 1) == 0):
            # Frame được quét: cập nhật cache
            self._last_yolo_result = self._run_yolo(frame, annotated_frame)
        elif self._last_yolo_result:
            # Frame bị bỏ qua nhưng lần quét trước thấy điện thoại:
            # vẽ lại nhãn để người dùng vẫn thấy và kế thừa trạng thái True
            import cv2
            cv2.putText(annotated_frame, "PHONE (cached)",
                        (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        phone_in_this_frame = self._last_yolo_result

        # ---- 2. Gaze Tracking ----
        gaze_down = self._run_gaze_tracking(frame, annotated_frame)

        # ---- 3. Debounce logic ----
        # Coi là "distracted" nếu YOLO detect phone HOẶC gaze nhìn xuống lâu
        distracted = phone_in_this_frame or gaze_down

        if distracted:
            self._phone_detect_streak += 1
            self._no_phone_streak = 0
            if not self._alert_active and self._phone_detect_streak >= self.FRAMES_TO_ALERT:
                self._alert_active = True
                alert_triggered = True
                logger.warning(f"[AntiDistraction] ALERT TRIGGERED after {self._phone_detect_streak} frames!")
        else:
            self._no_phone_streak += 1
            self._phone_detect_streak = 0
            if self._alert_active and self._no_phone_streak >= self.FRAMES_TO_CLEAR:
                self._alert_active = False
                alert_cleared = True
                self._last_yolo_result = False  # Reset cache khi clear
                logger.info("[AntiDistraction] Alert CLEARED. Phone put down.")

        # ---- 4. Vẽ HUD status ----
        self._draw_hud(annotated_frame, phone_in_this_frame, gaze_down)

        return alert_triggered, alert_cleared, annotated_frame, phone_in_this_frame

    # =========================================================================
    # Chạy YOLOv8 detection
    # =========================================================================
    def _run_yolo(self, frame, annotated_frame) -> bool:
        """Chạy YOLO, vẽ box nếu detect phone. Returns True nếu có phone."""
        import cv2
        phone_found = False

        try:
            # Giảm kích thước ảnh trước khi đưa vào YOLO (tăng tốc)
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (416, 416))

            results = self._yolo_model(small, verbose=False, conf=self.PHONE_CONF_THRESHOLD)

            scale_x = w / 416
            scale_y = h / 416

            for result in results:
                if result.boxes is None:
                    continue
                for box in result.boxes:
                    cls_id = int(box.cls[0])
                    conf   = float(box.conf[0])

                    if cls_id == self.COCO_CELL_PHONE_CLASS:
                        phone_found = True
                        # Scale bbox về kích thước gốc
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        x1 = int(x1 * scale_x); y1 = int(y1 * scale_y)
                        x2 = int(x2 * scale_x); y2 = int(y2 * scale_y)

                        # Vẽ bounding box đỏ
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
                        label = f"PHONE {conf:.2f}"
                        cv2.putText(annotated_frame, label, (x1, y1 - 10),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

                        # Vẽ icon cảnh báo
                        cv2.putText(annotated_frame, "⚠ PUT DOWN!",
                                    (x1, y2 + 25), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.6, (0, 0, 255), 2)
        except Exception as e:
            logger.debug(f"[AntiDistraction] YOLO error: {e}")

        return phone_found

    # =========================================================================
    # Gaze Tracking: Phát hiện người dùng nhìn xuống
    # =========================================================================
    def _run_gaze_tracking(self, frame, annotated_frame) -> bool:
        """
        Sử dụng Face Mesh landmarks để ước lượng góc đầu (head pose).
        Nếu người dùng cúi đầu xuống đáng kể -> gaze down = True.
        Returns True nếu gaze đang nhìn xuống liên tục.
        """
        import cv2
        if self._face_mesh is None:
            return False

        try:
            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = self._face_mesh.process(rgb)
            rgb.flags.writeable = True

            if not results.multi_face_landmarks:
                self._gaze_down_streak = 0
                return False

            lm = results.multi_face_landmarks[0].landmark

            # Dùng 6 điểm 3D chuẩn để ước tính head pose
            # Các điểm landmark quan trọng:
            # 1: Mũi, 152: Cằm, 226: Mắt trái, 446: Mắt phải
            # 10: Trán, 152: Cằm

            # Tính góc pitch từ tỷ lệ mũi / mắt / cằm
            nose_tip   = lm[4]    # Đầu mũi
            forehead   = lm[10]   # Trán
            chin       = lm[152]  # Cằm

            # Pitch estimate: nếu mũi thấp hơn trán nhiều -> cúi đầu
            nose_y     = nose_tip.y
            forehead_y = forehead.y
            chin_y     = chin.y

            # Tỷ lệ vị trí mũi giữa trán và cằm (0.5 = thẳng, >0.6 = cúi xuống)
            if chin_y - forehead_y > 0:
                pitch_ratio = (nose_y - forehead_y) / (chin_y - forehead_y)
            else:
                pitch_ratio = 0.5

            looking_down = pitch_ratio > 0.62  # Ngưỡng cúi đầu

            if looking_down:
                self._gaze_down_streak += 1
                # Vẽ indicator
                cv2.putText(annotated_frame, f"Gaze DOWN ({self._gaze_down_streak})",
                            (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)
            else:
                self._gaze_down_streak = max(0, self._gaze_down_streak - 1)

            # Chỉ cảnh báo nếu nhìn xuống liên tục đủ frame
            return self._gaze_down_streak >= self.GAZE_DOWN_THRESHOLD

        except Exception as e:
            logger.debug(f"[AntiDistraction] Gaze tracking error: {e}")
            return False

    # =========================================================================
    # Vẽ HUD
    # =========================================================================
    def _draw_hud(self, frame, phone_detected: bool, gaze_down: bool):
        """Vẽ thông tin trạng thái lên góc màn hình."""
        import cv2
        h, w = frame.shape[:2]

        # Background panel
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (220, 90), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.4, frame, 0.6, 0, frame)

        # Status text
        status_color = (0, 0, 255) if self._alert_active else (0, 255, 0)
        status_text  = "ALERT!" if self._alert_active else "OK"
        cv2.putText(frame, f"Anti-Distract: {status_text}",
                    (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, status_color, 2)
        cv2.putText(frame, f"Phone: {'YES ⚠' if phone_detected else 'No'}",
                    (5, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 255) if phone_detected else (200, 200, 200), 1)
        cv2.putText(frame, f"Gaze down: {'YES' if gaze_down else 'No'}",
                    (5, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 165, 255) if gaze_down else (200, 200, 200), 1)
        streak_color = (0, 200, 255) if self._phone_detect_streak > 0 else (150, 150, 150)
        cv2.putText(frame, f"Streak: {self._phone_detect_streak}/{self.FRAMES_TO_ALERT}",
                    (5, 82), cv2.FONT_HERSHEY_SIMPLEX, 0.45, streak_color, 1)

    # =========================================================================
    # Reset / Cleanup
    # =========================================================================
    def reset(self):
        """Reset tất cả counters."""
        self._phone_detect_streak = 0
        self._no_phone_streak     = 0
        self._alert_active        = False
        self._gaze_down_streak    = 0
        logger.info("[AntiDistraction] State reset.")

    def close(self):
        """Giải phóng tài nguyên."""
        if self._face_mesh:
            self._face_mesh.close()
        logger.info("[AntiDistraction] Closed.")

    @property
    def is_alert_active(self) -> bool:
        return self._alert_active
