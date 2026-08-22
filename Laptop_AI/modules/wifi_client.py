# =============================================================================
# wifi_client.py - Module giao tiếp TCP Socket với ESP32
# Nhóm: Lazy Guys
#
# Mô tả:
#   Laptop đóng vai trò TCP Client, kết nối tới ESP32 Server.
#   Gửi lệnh ký tự đơn: 'L', 'R', 'S', 'F', 'B', 'A', 'N', 'P', 'E', 'G', 'H', 'Z'
#   Nhận phản hồi text từ ESP32.
# =============================================================================

import socket
import threading
import time
import logging

logger = logging.getLogger(__name__)


class WiFiClient:
    """
    Quản lý kết nối TCP Socket tới ESP32 Buddy Robot.
    Thread-safe, tự động reconnect khi mất kết nối.
    """

    # Định nghĩa các lệnh (phải khớp với config.h trên ESP32)
    CMD_TURN_LEFT    = b'L'
    CMD_TURN_RIGHT   = b'R'
    CMD_MOVE_STOP    = b'S'
    CMD_MOVE_FORWARD = b'F'
    CMD_MOVE_BACKWARD = b'B'
    CMD_ALERT_ON     = b'A'
    CMD_ALERT_OFF    = b'N'
    CMD_FOCUS_START  = b'P'
    CMD_FOCUS_END    = b'E'
    CMD_SEAT_WARNING = b'W'
    CMD_GREET        = b'G'
    CMD_HAPPY        = b'H'
    CMD_SLEEP        = b'Z'

    def __init__(self, esp32_ip: str, port: int = 8266, timeout: float = 2.0):
        """
        Args:
            esp32_ip: Địa chỉ IP của ESP32 (xem trên Serial Monitor khi khởi động)
            port:     Cổng TCP (mặc định 8266, khớp với config.h)
            timeout:  Timeout socket (giây)
        """
        self.esp32_ip  = esp32_ip
        self.port      = port
        self.timeout   = timeout
        self._socket   = None
        self._lock     = threading.Lock()
        self._connected = False
        self._response_buffer = []

        # Nhận phản hồi bất đồng bộ
        self._recv_thread = None
        self._stop_recv   = threading.Event()

    # =========================================================================
    # Kết nối tới ESP32
    # =========================================================================
    def connect(self) -> bool:
        """
        Thực hiện kết nối TCP tới ESP32.
        Returns: True nếu thành công, False nếu thất bại.
        """
        try:
            logger.info(f"[WiFi] Connecting to ESP32 at {self.esp32_ip}:{self.port}...")
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.settimeout(self.timeout)
            self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Tắt Nagle
            self._socket.connect((self.esp32_ip, self.port))
            self._connected = True

            # Đọc handshake từ ESP32 ("BUDDY_OK\r\n")
            try:
                greeting = self._socket.recv(64).decode('utf-8', errors='ignore').strip()
                logger.info(f"[WiFi] ESP32 says: {greeting}")
            except socket.timeout:
                pass  # Handshake timeout OK, vẫn tiếp tục

            # Khởi động thread đọc phản hồi
            self._stop_recv.clear()
            self._recv_thread = threading.Thread(
                target=self._receive_loop,
                daemon=True,
                name="ESP32-RecvThread"
            )
            self._recv_thread.start()

            logger.info(f"[WiFi] Connected! Ready to send commands.")
            return True

        except (socket.timeout, ConnectionRefusedError, OSError) as e:
            logger.error(f"[WiFi] Connection FAILED: {e}")
            self._connected = False
            self._socket = None
            return False

    # =========================================================================
    # Thread nhận phản hồi bất đồng bộ
    # =========================================================================
    def _receive_loop(self):
        """Chạy trong thread riêng, liên tục đọc phản hồi từ ESP32."""
        while not self._stop_recv.is_set():
            if not self._connected or self._socket is None:
                time.sleep(0.1)
                continue
            try:
                data = self._socket.recv(128)
                if data:
                    response = data.decode('utf-8', errors='ignore').strip()
                    if response and response != "HB_OK":
                        logger.info(f"[WiFi] ESP32 response: {response}")
                        self._response_buffer.append(response)
                        # Giới hạn buffer
                        if len(self._response_buffer) > 20:
                            self._response_buffer.pop(0)
                else:
                    # ESP32 đóng kết nối
                    logger.warning("[WiFi] ESP32 closed connection.")
                    self._connected = False
                    break
            except socket.timeout:
                continue  # Bình thường, không có dữ liệu trong timeout
            except OSError:
                if not self._stop_recv.is_set():
                    logger.warning("[WiFi] Socket error in receive loop.")
                self._connected = False
                break

    # =========================================================================
    # Gửi lệnh tới ESP32
    # =========================================================================
    def send_command(self, command: bytes) -> bool:
        """
        Gửi 1 byte lệnh tới ESP32.
        Args:
            command: 1 byte, ví dụ WiFiClient.CMD_TURN_LEFT
        Returns: True nếu gửi thành công
        """
        if not self._connected or self._socket is None:
            logger.debug("[WiFi] Not connected, skipping command.")
            return False

        with self._lock:
            try:
                self._socket.sendall(command)
                return True
            except (BrokenPipeError, OSError) as e:
                logger.error(f"[WiFi] Send failed: {e}")
                self._connected = False
                return False

    # =========================================================================
    # Lấy phản hồi mới nhất từ buffer
    # =========================================================================
    def get_latest_response(self) -> str | None:
        """Trả về phản hồi mới nhất từ ESP32, hoặc None nếu không có."""
        if self._response_buffer:
            return self._response_buffer.pop(0)
        return None

    # =========================================================================
    # Auto-reconnect
    # =========================================================================
    def ensure_connected(self) -> bool:
        """Kiểm tra và tự động kết nối lại nếu mất kết nối."""
        if not self._connected:
            logger.info("[WiFi] Attempting to reconnect...")
            time.sleep(1.0)
            return self.connect()
        return True

    # =========================================================================
    # Ngắt kết nối
    # =========================================================================
    def disconnect(self):
        """Đóng kết nối an toàn."""
        self._stop_recv.set()
        self._connected = False
        if self._socket:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None
        logger.info("[WiFi] Disconnected from ESP32.")

    # =========================================================================
    # Context Manager hỗ trợ `with` statement
    # =========================================================================
    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    @property
    def is_connected(self) -> bool:
        return self._connected
