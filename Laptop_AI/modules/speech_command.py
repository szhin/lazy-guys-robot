# =============================================================================
# speech_command.py - Nhận diện giọng nói để điều khiển Buddy Robot
# Nhóm: Lazy Guys
#
# Mô tả:
#   Lắng nghe microphone liên tục trong thread riêng.
#   Dùng SpeechRecognition (Google STT) để chuyển giọng nói -> text.
#   Phát hiện các từ khóa cụ thể để đánh thức/ngủ, điều hướng và Pomodoro.
#
# Từ khóa:
#   Đánh thức: "ready", "sẵn sàng"
#   Ngủ: "sleep", "đi ngủ"
#   Điều hướng: "tiến/forward", "lùi/back", "sang trái/left", "sang phải/right"
#   Focus: "bắt đầu học", "focus", "pomodoro", "bắt đầu"
#
# Lưu ý: Cần microphone và kết nối internet (Google STT).
#         Có thể thay bằng Vosk (offline) nếu cần.
# =============================================================================

import speech_recognition as sr
import threading
import logging
import time
from queue import Queue, Empty

logger = logging.getLogger(__name__)


class SpeechCommandDetector:
    """
    Lắng nghe microphone và phát hiện từ khóa điều khiển robot.
    Chạy trong thread nền, callback qua hàng đợi lệnh.
    """

    # Từ khóa kích hoạt (không phân biệt hoa/thường, xử lý cả tiếng Việt)
    KEYWORDS_START = [
        "bắt đầu học", "bắt đầu focus", "focus", "pomodoro",
        "bắt đầu", "học bài", "tập trung", "start focus", "start"
    ]

    KEYWORDS_STOP = [
        "dừng lại", "dừng", "nghỉ", "stop", "kết thúc", "xong rồi",
        "tạm dừng", "end", "finish"
    ]

    KEYWORDS_WAKE = [
        "ready", "sẵn sàng", "san sang"
    ]

    KEYWORDS_SLEEP = [
        "sleep", "đi ngủ", "di ngu", "ngủ đi", "ngu di"
    ]

    KEYWORDS_MOVE_FORWARD = [
        "tiến", "tien", "đi tới", "di toi", "tiến lên", "tien len",
        "forward", "go forward", "move forward", "ahead"
    ]

    KEYWORDS_MOVE_BACKWARD = [
        "lùi", "lui", "lùi lại", "lui lai", "đi lùi", "di lui",
        "back", "backward", "go back", "move back", "move backward", "reverse"
    ]

    KEYWORDS_MOVE_LEFT = [
        "sang trái", "sang trai", "qua trái", "qua trai", "bên trái", "ben trai",
        "left", "go left", "move left", "turn left"
    ]

    KEYWORDS_MOVE_RIGHT = [
        "sang phải", "sang phai", "qua phải", "qua phai", "bên phải", "ben phai",
        "right", "go right", "move right", "turn right"
    ]

    def __init__(self, language: str = "vi-VN"):
        """
        Args:
            language: Ngôn ngữ nhận diện (vi-VN cho tiếng Việt, en-US cho tiếng Anh)
        """
        self.language       = language
        self.recognizer     = sr.Recognizer()
        self.microphone     = None
        self._command_queue = Queue()
        self._listen_thread = None
        self._stop_event    = threading.Event()
        self._is_running    = False

        # Điều chỉnh độ nhạy microphone
        self.recognizer.energy_threshold        = 300
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold          = 0.8   # Thời gian ngừng = kết thúc câu

    # =========================================================================
    # Khởi động lắng nghe
    # =========================================================================
    def start(self):
        """Bắt đầu lắng nghe microphone trong thread nền."""
        if self._is_running:
            logger.warning("[Speech] Already running.")
            return

        try:
            self.microphone = sr.Microphone()
            # Calibrate noise level
            with self.microphone as source:
                logger.info("[Speech] Calibrating microphone for ambient noise (2s)...")
                self.recognizer.adjust_for_ambient_noise(source, duration=2)
            logger.info(f"[Speech] Noise threshold set to: {self.recognizer.energy_threshold:.0f}")
        except Exception as e:
            logger.error(f"[Speech] Microphone init failed: {e}")
            logger.error("[Speech] Check if microphone is connected and PyAudio is installed.")
            return

        self._stop_event.clear()
        self._is_running = True
        self._listen_thread = threading.Thread(
            target=self._listen_loop,
            daemon=True,
            name="SpeechListener"
        )
        self._listen_thread.start()
        logger.info(f"[Speech] Listening started. Language: {self.language}")

    # =========================================================================
    # Vòng lặp lắng nghe liên tục
    # =========================================================================
    def _listen_loop(self):
        """Thread lắng nghe liên tục."""
        while not self._stop_event.is_set():
            try:
                with self.microphone as source:
                    # Lắng nghe với timeout để không block mãi
                    audio = self.recognizer.listen(
                        source,
                        timeout=5,            # Chờ tối đa 5s để bắt đầu nói
                        phrase_time_limit=6   # Tối đa 6s mỗi câu
                    )

                # Gửi audio sang STT engine (chạy trong thread riêng để không block)
                stt_thread = threading.Thread(
                    target=self._recognize_and_parse,
                    args=(audio,),
                    daemon=True
                )
                stt_thread.start()

            except sr.WaitTimeoutError:
                # Không có âm thanh trong 5s, tiếp tục
                continue
            except Exception as e:
                if not self._stop_event.is_set():
                    logger.error(f"[Speech] Listen error: {e}")
                    time.sleep(1)

    # =========================================================================
    # Nhận dạng và phân tích từ khóa
    # =========================================================================
    def _recognize_and_parse(self, audio):
        """Gọi Google STT và phân tích kết quả."""
        try:
            text = self.recognizer.recognize_google(
                audio,
                language=self.language,
                show_all=False
            ).lower().strip()

            logger.info(f"[Speech] Recognized: '{text}'")

            # Các lệnh trạng thái có ưu tiên cao nhất.
            for keyword in self.KEYWORDS_WAKE:
                if keyword in text:
                    logger.info(f"[Speech] WAKE keyword detected: '{keyword}'")
                    self._command_queue.put("WAKE")
                    return

            for keyword in self.KEYWORDS_SLEEP:
                if keyword in text:
                    logger.info(f"[Speech] SLEEP keyword detected: '{keyword}'")
                    self._command_queue.put("SLEEP")
                    return

            # Lệnh điều hướng ưu tiên hơn face tracking.
            direction_keywords = [
                ("MOVE_FORWARD", self.KEYWORDS_MOVE_FORWARD),
                ("MOVE_BACKWARD", self.KEYWORDS_MOVE_BACKWARD),
                ("MOVE_LEFT", self.KEYWORDS_MOVE_LEFT),
                ("MOVE_RIGHT", self.KEYWORDS_MOVE_RIGHT),
            ]
            for command, keywords in direction_keywords:
                for keyword in keywords:
                    if keyword in text:
                        logger.info(f"[Speech] {command} keyword detected: '{keyword}'")
                        self._command_queue.put(command)
                        return

            # Kiểm tra từ khóa START
            for keyword in self.KEYWORDS_START:
                if keyword in text:
                    logger.info(f"[Speech] START keyword detected: '{keyword}'")
                    self._command_queue.put("FOCUS_START")
                    return

            # Kiểm tra từ khóa STOP
            for keyword in self.KEYWORDS_STOP:
                if keyword in text:
                    logger.info(f"[Speech] STOP keyword detected: '{keyword}'")
                    self._command_queue.put("FOCUS_STOP")
                    return

        except sr.UnknownValueError:
            pass  # Không nhận ra giọng nói, bình thường
        except sr.RequestError as e:
            logger.warning(f"[Speech] Google STT request failed: {e}")
            logger.warning("[Speech] Check internet connection.")
        except Exception as e:
            logger.error(f"[Speech] Recognition error: {e}")

    # =========================================================================
    # Lấy lệnh từ hàng đợi (non-blocking)
    # =========================================================================
    def get_command(self) -> str | None:
        """
        Lấy lệnh phát hiện được từ hàng đợi.
        Returns: "FOCUS_START", "FOCUS_STOP", hoặc None
        """
        try:
            return self._command_queue.get_nowait()
        except Empty:
            return None

    # =========================================================================
    # Dừng lắng nghe
    # =========================================================================
    def stop(self):
        """Dừng thread lắng nghe."""
        self._stop_event.set()
        self._is_running = False
        if self._listen_thread and self._listen_thread.is_alive():
            self._listen_thread.join(timeout=3)
        logger.info("[Speech] Stopped.")

    @property
    def is_running(self) -> bool:
        return self._is_running
