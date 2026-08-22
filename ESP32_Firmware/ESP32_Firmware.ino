// =============================================================================
// ESP32_Firmware.ino - Main Firmware Buddy Robot
// Nhóm: Lazy Guys
//
// Mô tả tổng quát:
//   ESP32 hoạt động như một TCP Server nhận lệnh ký tự từ Laptop (Python AI).
//   Dựa trên lệnh nhận được, điều phối: Motor, Màn hình LCD, Âm thanh, LED.
//
// Thư viện cần cài (Arduino IDE Library Manager):
//   1. Adafruit ST7735 and ST7789 Library  (by Adafruit)
//   2. Adafruit GFX Library                (by Adafruit)
//   3. ESP8266Audio                        (by Earle F. Philhower - hoạt động với ESP32)
//
// Board: ESP32 Dev Module (Arduino IDE -> Tools -> Board -> ESP32 Arduino -> ESP32 Dev Module)
// Upload Speed: 921600
// Flash Size: 4MB (with spiffs)  <- BẮT BUỘC để dùng SPIFFS
//
// Quy trình nạp:
//   Bước 1: Nạp SPIFFS data: Sketch -> "ESP32 Sketch Data Upload"
//            (cài plugin: https://github.com/me-no-dev/arduino-esp32fs-plugin)
//   Bước 2: Nạp sketch thông thường: Sketch -> Upload
//
// Nhóm: Lazy Guys | 2024
// =============================================================================

#include "config.h"
#include "display_controller.h"
#include "audio_controller.h"
#include "motor_controller.h"
#include "network_handler.h"
#include <Arduino.h>
#include <WiFi.h>

// --- Forward declarations ---
void handle_command(char cmd);
void update_pomodoro(unsigned long now);

// =============================================================================
// Biến trạng thái hệ thống
// =============================================================================


// Chế độ hoạt động của Robot
typedef enum {
  MODE_IDLE,         // Chờ đợi
  MODE_FACE_TRACKING, // Đang theo dõi khuôn mặt
  MODE_FOCUS,        // Chế độ Pomodoro Focus
  MODE_ALERT         // Cảnh báo điện thoại
} RobotMode;

static RobotMode currentMode = MODE_IDLE;

// Pomodoro timer
static bool pomodoroActive     = false;
static unsigned long pomodoroStartTime = 0;
static const unsigned long POMODORO_DURATION_MS = 30UL * 60UL * 1000UL; // 30 phút

// LED cảnh báo
static bool alertActive       = false;
static bool ledState          = false;
static unsigned long lastLedToggle = 0;
static const unsigned long LED_BLINK_INTERVAL = 300; // ms

// Motor auto-stop sau khi xoay
static bool motorRunning      = false;
static unsigned long motorStartTime = 0;
static const unsigned long MOTOR_PULSE_MS = 350; // Xoay 350ms mỗi lệnh (tăng từ 150ms)

// Heartbeat connection check
static unsigned long lastHeartbeat = 0;
static const unsigned long HEARTBEAT_INTERVAL = 5000; // 5 giây

// Non-blocking Pomodoro Done display timer
// Thay thế cho delay(3000) để ESP32 vẫn đọc lệnh TCP trong khi hiển thị DONE
static bool pomodoroCompleteDisplaying = false;
static unsigned long pomodoroCompleteShowTime = 0;
static const unsigned long POMODORO_DONE_DISPLAY_MS = 3000; // 3 giây hiển thị DONE

// =============================================================================
// setup() - Chạy 1 lần khi khởi động
// =============================================================================
void setup() {
  Serial.begin(SERIAL_BAUD_RATE);
  delay(500);

  Serial.println("===========================================");
  Serial.println("  BUDDY ROBOT - Lazy Guys Firmware v1.0   ");
  Serial.println("===========================================");

  // 1. Khởi tạo LED cảnh báo
  pinMode(LED_WARNING_PIN, OUTPUT);
  digitalWrite(LED_WARNING_PIN, LOW);
  Serial.println("[Init] LED Warning pin configured.");

  // 2. Khởi tạo màn hình LCD
  display_init();
  delay(100);

  // 3. Khởi tạo Motor
  motor_init();
  motor_stop_all();

  // 4. Khởi tạo Audio (I2S + SPIFFS)
  audio_init();

  // 5. Kết nối Wi-Fi
  display_show_status("Connecting...", WIFI_SSID);
  bool wifiOk = network_wifi_connect();

  if (!wifiOk) {
    // Không kết nối được WiFi -> hiện lỗi và thử lại vô tận
    display_show_status("WiFi FAILED!", "Check config.h");
    Serial.println("[Init] FATAL: WiFi failed. Restarting in 5s...");
    delay(5000);
    ESP.restart();
  }

  // 6. Khởi động TCP Server
  network_server_start();

  // 7. Hiển thị IP lên màn hình và ở trạng thái ngủ đến khi laptop gửi Ready
  String ip = WiFi.localIP().toString();
  display_set_face(FACE_SLEEPING);
  display_show_status(("IP:" + ip).c_str(), "Sleeping");

  Serial.println("[Init] Buddy Robot sleeping. Waiting for laptop Ready command.");
  lastHeartbeat = millis();
}

// =============================================================================
// loop() - Vòng lặp chính
// =============================================================================
void loop() {
  unsigned long now = millis();

  // --- 1. Đọc lệnh từ Laptop ---
  char cmd = network_read_command();
  if (cmd != '\0') {
    handle_command(cmd);
  }

  // --- 2. Tự động dừng motor sau MOTOR_PULSE_MS ---
  if (motorRunning && (now - motorStartTime >= MOTOR_PULSE_MS)) {
    motor_stop_all();
    motorRunning = false;
  }

  // --- 3. Non-blocking: Chuyển về IDLE sau khi hiển thị POMODORO DONE 3 giây ---
  if (pomodoroCompleteDisplaying && (now - pomodoroCompleteShowTime >= POMODORO_DONE_DISPLAY_MS)) {
    pomodoroCompleteDisplaying = false;
    display_set_face(FACE_IDLE);  // Chính thức về Ready
    Serial.println("[Pomodoro] Display back to IDLE.");
  }

  // --- 4. Cập nhật Pomodoro Timer ---
  if (pomodoroActive) {
    update_pomodoro(now);
  }

  // --- 4. Nhấp nháy LED khi alert ---
  if (alertActive) {
    if (now - lastLedToggle >= LED_BLINK_INTERVAL) {
      lastLedToggle = now;
      ledState = !ledState;
      digitalWrite(LED_WARNING_PIN, ledState ? HIGH : LOW);
    }
    display_blink_warning();
  }

  // --- 5. Heartbeat: Kiểm tra kết nối và in status định kỳ ---
  if (now - lastHeartbeat >= HEARTBEAT_INTERVAL) {
    lastHeartbeat = now;
    if (network_is_client_connected()) {
      network_send_response("HB_OK");  // Heartbeat response
    }
  }

  // Cho phép ESP32 xử lý các tác vụ nền (Wi-Fi stack, v.v.)
  yield();
}

// =============================================================================
// handle_command() - Phân tích và xử lý lệnh nhận được
// =============================================================================
void handle_command(char cmd) {
  switch (cmd) {

    // ------------------------------------------------
    // MOTOR: Face Tracking
    // ------------------------------------------------
    case CMD_TURN_LEFT:
      // Laptop phát hiện mặt lệch PHẢI -> Robot xoay TRÁI để bám
      motor_turn_left(MOTOR_SPEED_DEFAULT);
      motorRunning = true;
      motorStartTime = millis();
      // Chỉ set face nếu chưa ở mode alert/focus
      if (currentMode == MODE_IDLE) {
        currentMode = MODE_FACE_TRACKING;
      }
      break;

    case CMD_TURN_RIGHT:
      // Laptop phát hiện mặt lệch TRÁI -> Robot xoay PHẢI
      motor_turn_right(MOTOR_SPEED_DEFAULT);
      motorRunning = true;
      motorStartTime = millis();
      if (currentMode == MODE_IDLE) {
        currentMode = MODE_FACE_TRACKING;
      }
      break;

    case CMD_MOVE_STOP:
      motor_stop_all();
      motorRunning = false;
      // Quay về idle nếu đang tracking
      if (currentMode == MODE_FACE_TRACKING) {
        currentMode = MODE_IDLE;
        display_set_face(FACE_IDLE);
      }
      break;

    case CMD_MOVE_FORWARD:
      motor_move_forward(MOTOR_SPEED_DEFAULT);
      motorRunning = true;
      motorStartTime = millis();
      break;

    case CMD_MOVE_BACKWARD:
      motor_move_backward(MOTOR_SPEED_DEFAULT);
      motorRunning = true;
      motorStartTime = millis();
      break;

    // ------------------------------------------------
    // ALERT: Phát hiện điện thoại
    // ------------------------------------------------
    case CMD_ALERT_ON:
      if (!alertActive) {
        alertActive = true;
        currentMode = MODE_ALERT;
        ledState = true;
        digitalWrite(LED_WARNING_PIN, HIGH);
        lastLedToggle = millis();
        display_set_face(FACE_ANGRY);
        Serial.println("[System] ALERT ON! Phone detected!");
        // Phát âm thanh cảnh báo
        audio_play(AUDIO_WARNING);
        network_send_response("ALERT_CONFIRMED");
      }
      break;

    case CMD_ALERT_OFF:
      if (alertActive) {
        alertActive = false;
        ledState = false;
        digitalWrite(LED_WARNING_PIN, LOW);
        // Quay về mode trước đó
        if (pomodoroActive) {
          currentMode = MODE_FOCUS;
          display_set_face(FACE_HAPPY);
        } else {
          currentMode = MODE_IDLE;
          display_set_face(FACE_IDLE);
        }
        Serial.println("[System] Alert cleared.");
        network_send_response("ALERT_OFF_OK");
      }
      break;

    // ------------------------------------------------
    // POMODORO FOCUS
    // ------------------------------------------------
    case CMD_FOCUS_START:
      if (!pomodoroActive) {
        pomodoroCompleteDisplaying = false;
        pomodoroActive = true;
        pomodoroStartTime = millis();
        currentMode = MODE_FOCUS;
        display_set_face(FACE_HAPPY);
        Serial.println("[System] POMODORO START! 30 minutes.");
        audio_play(AUDIO_FOCUS_START);
        network_send_response("FOCUS_STARTED");
      } else {
        // Re-anchor a stale ESP32 session after the laptop reconnects.
        // Do not replay the start audio for this synchronization path.
        pomodoroStartTime = millis();
        currentMode = MODE_FOCUS;
        display_set_face(FACE_HAPPY);
        network_send_response("FOCUS_STARTED");
      }
      break;

    case CMD_FOCUS_END:
      if (pomodoroActive) {
        pomodoroActive = false;
        currentMode = MODE_IDLE;
        Serial.println("[System] Pomodoro ended.");
        // Beep 3 lần để thông báo kết thúc
        audio_beep(880, 300);
        delay(100);
        audio_beep(880, 300);
        delay(100);
        audio_beep(1047, 600);
        pomodoroCompleteDisplaying = false;
        display_set_face(FACE_IDLE);
        network_send_response("FOCUS_ENDED");
      }
      break;

    case CMD_SEAT_WARNING:
      if (pomodoroActive && !alertActive) {
        audio_play(AUDIO_SEAT_WARNING);
        network_send_response("SEAT_WARNING_PLAYED");
      }
      break;

    // ------------------------------------------------
    // GREET: Chào mừng khi kết nối lần đầu
    // ------------------------------------------------
    case CMD_GREET:
      display_set_face(FACE_HAPPY);
      audio_play(AUDIO_GREET);
      delay(2000);
      display_set_face(FACE_IDLE);
      network_send_response("GREETED");
      break;

    // ------------------------------------------------
    // HAPPY: Hiện mặt vui
    // ------------------------------------------------
    case CMD_HAPPY:
      display_set_face(FACE_HAPPY);
      network_send_response("HAPPY_SET");
      break;

    case CMD_SLEEP:
      motor_stop_all();
      motorRunning = false;
      alertActive = false;
      pomodoroActive = false;
      ledState = false;
      digitalWrite(LED_WARNING_PIN, LOW);
      currentMode = MODE_IDLE;
      display_set_face(FACE_SLEEPING);
      network_send_response("SLEEP_SET");
      break;

    // ------------------------------------------------
    // Lệnh không xác định
    // ------------------------------------------------
    default:
      Serial.printf("[System] Unknown command: '%c' (0x%02X)\n", cmd, (uint8_t)cmd);
      network_send_response("CMD_UNKNOWN");
      break;
  }
}

// =============================================================================
// update_pomodoro() - Cập nhật đồng hồ Pomodoro
// =============================================================================
void update_pomodoro(unsigned long now) {
  unsigned long elapsed = now - pomodoroStartTime;

  if (elapsed >= POMODORO_DURATION_MS) {
    // Pomodoro hoàn thành!
    pomodoroActive = false;
    currentMode    = MODE_IDLE;
    display_set_face(FACE_HAPPY);
    display_show_status("POMODORO DONE!", "Take a break!");
    Serial.println("[Pomodoro] 30-minute session COMPLETE!");

    // Chuỗi beep hoàn thành (không blocking - chỉ delay nghiếng giữa beeps)
    audio_beep(1047, 300); delay(100);
    audio_beep(1047, 300); delay(100);
    audio_beep(1047, 300);

    network_send_response("POMODORO_COMPLETE");

    // Bắt đầu non-blocking timer để chuyển về IDLE sau 3 giây
    // (thay thế delay(3000) bị blocking)
    pomodoroCompleteDisplaying = true;
    pomodoroCompleteShowTime   = millis();
    return;
  }

  // Tính thời gian còn lại
  unsigned long remaining = POMODORO_DURATION_MS - elapsed;
  int minutes = (int)(remaining / 60000);
  int seconds = (int)((remaining % 60000) / 1000);

  // Cập nhật màn hình mỗi giây (tránh vẽ quá nhiều)
  static int lastSecond = -1;
  if (seconds != lastSecond) {
    lastSecond = seconds;
    display_show_pomodoro(minutes, seconds);

    // Cảnh báo 1 phút cuối
    if (minutes == 0 && seconds == 60) {
      audio_beep(660, 200);
    }
    // Cảnh báo 5 phút cuối
    if (minutes == 5 && seconds == 0) {
      audio_beep(440, 200);
      network_send_response("POMODORO_5MIN_LEFT");
    }
  }
}
