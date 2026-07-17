# =============================================================================
# face_tracking.py - Nhận diện và bám theo khuôn mặt bằng MediaPipe
# Nhóm: Lazy Guys
#
# Mô tả:
#   Sử dụng MediaPipe Face Detection để tìm khuôn mặt trong frame webcam.
#   Tính toán vị trí khuôn mặt so với tâm frame -> ra lệnh L/R/S cho ESP32.
#
# Logic:
#   - DEAD_ZONE: Vùng trung tâm mà robot không cần xoay (± DEAD_ZONE_RATIO)
#   - Nếu mặt lệch phải (x > center + dead_zone) -> lệnh 'R' (Robot xoay phải)
#   - Nếu mặt lệch trái (x < center - dead_zone) -> lệnh 'L' (Robot xoay trái)
#   - Nếu trong dead zone -> lệnh 'S' (Dừng)
# =============================================================================

import mediapipe as mp
import logging
import time

logger = logging.getLogger(__name__)


class FaceTracker:
    """
    Nhận diện khuôn mặt bằng MediaPipe Face Detection.
    Trả về lệnh điều khiển motor để robot bám mặt.
    """

    # Ngưỡng dead zone (% chiều rộng frame), robot không xoay nếu mặt trong vùng này
    DEAD_ZONE_RATIO = 0.12  # ±12% từ tâm

    # Giới hạn tần suất gửi lệnh (tránh spam ESP32)
    MIN_CMD_INTERVAL_S = 0.08  # Tối thiểu 80ms giữa các lệnh

    def __init__(self):
        self.mp_face_detection = mp.solutions.face_detection
        self.mp_draw = mp.solutions.drawing_utils

        # Khởi tạo detector với model_selection=0 (gần, <2m)
        self.detector = self.mp_face_detection.FaceDetection(
            model_selection=0,
            min_detection_confidence=0.65
        )

        self._last_cmd       = None
        self._last_cmd_time  = 0.0
        self._no_face_frames = 0  # Đếm frame không có mặt liên tiếp

        logger.info("[FaceTracker] MediaPipe Face Detection initialized.")

    def process_frame(self, frame):
        """
        Xử lý 1 frame, trả về:
          - command (str|None): 'L', 'R', 'S', hoặc None nếu không cần gửi lệnh
          - annotated_frame: frame đã vẽ bounding box
          - face_found (bool): có tìm thấy mặt không
        """
        import cv2
        height, width = frame.shape[:2]
        center_x = width // 2
        dead_zone = int(width * self.DEAD_ZONE_RATIO)

        # Chuyển BGR -> RGB cho MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        results = self.detector.process(rgb_frame)
        rgb_frame.flags.writeable = True

        annotated_frame = frame.copy()
        command = None
        face_found = False

        if results.detections:
            self._no_face_frames = 0
            face_found = True

            # Lấy mặt đầu tiên (gần nhất / rõ nhất)
            detection = results.detections[0]

            # Lấy bounding box (tọa độ normalized 0-1)
            bbox = detection.location_data.relative_bounding_box
            face_cx = int((bbox.xmin + bbox.width / 2) * width)
            face_cy = int((bbox.ymin + bbox.height / 2) * height)
            face_w  = int(bbox.width  * width)
            face_h  = int(bbox.height * height)

            # Vẽ bounding box xanh lá
            x1 = int(bbox.xmin * width)
            y1 = int(bbox.ymin * height)
            cv2.rectangle(annotated_frame, (x1, y1), (x1 + face_w, y1 + face_h),
                          (0, 255, 0), 2)

            # Vẽ điểm tâm mặt
            cv2.circle(annotated_frame, (face_cx, face_cy), 5, (0, 255, 0), -1)

            # Vẽ điểm tâm frame (màu đỏ)
            cv2.circle(annotated_frame, (center_x, face_cy), 5, (0, 0, 255), -1)

            # Vẽ dead zone
            cv2.rectangle(annotated_frame,
                          (center_x - dead_zone, 10),
                          (center_x + dead_zone, height - 10),
                          (255, 255, 0), 1)

            # Tính lệnh dựa trên vị trí mặt
            offset = face_cx - center_x
            if offset > dead_zone:
                new_cmd = 'R'   # Mặt lệch PHẢI -> Robot xoay PHẢI
            elif offset < -dead_zone:
                new_cmd = 'L'   # Mặt lệch TRÁI -> Robot xoay TRÁI
            else:
                new_cmd = 'S'   # Trong dead zone -> Dừng

            # Vẽ text offset
            cv2.putText(annotated_frame, f"Offset: {offset:+d}px | Cmd: {new_cmd}",
                        (10, height - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 255, 255), 1)

            # Vẽ confidence
            score = detection.score[0] if detection.score else 0
            cv2.putText(annotated_frame, f"Face: {score:.2f}",
                        (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 0), 1)

            # Chỉ gửi lệnh nếu lệnh thay đổi HOẶC đủ thời gian tối thiểu
            now = time.monotonic()
            if (new_cmd != self._last_cmd or
                    (now - self._last_cmd_time) >= self.MIN_CMD_INTERVAL_S):
                command = new_cmd
                self._last_cmd = new_cmd
                self._last_cmd_time = now

        else:
            # Không có mặt
            self._no_face_frames += 1

            # Sau 10 frame không có mặt -> gửi lệnh dừng (nếu trước đó đang quay)
            if self._no_face_frames == 10:
                command = 'S'
                self._last_cmd = 'S'

            cv2.putText(annotated_frame, "No face detected",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # Vẽ đường tâm dọc
        cv2.line(annotated_frame, (center_x, 0), (center_x, height), (100, 100, 100), 1)

        return command, annotated_frame, face_found

    def reset(self):
        """Reset trạng thái tracker."""
        self._last_cmd = None
        self._last_cmd_time = 0.0
        self._no_face_frames = 0

    def close(self):
        """Giải phóng tài nguyên MediaPipe."""
        self.detector.close()
        logger.info("[FaceTracker] Closed.")
