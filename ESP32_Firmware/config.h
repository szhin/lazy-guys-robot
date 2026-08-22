// =============================================================================
// config.h - Cấu hình toàn cục cho Buddy Robot ESP32 Firmware
// Nhóm: Lazy Guys
// =============================================================================
#ifndef CONFIG_H
#define CONFIG_H

// --- Wi-Fi Credentials ---
// Thay đổi SSID và PASSWORD theo mạng Wi-Fi nội bộ của bạn
#define WIFI_SSID     "FanMU20Nam"
#define WIFI_PASSWORD "2215139514"

// --- Network: TCP Socket Server ---
// ESP32 sẽ chạy như một TCP Server, Laptop sẽ kết nối vào
#define TCP_SERVER_PORT 8266

// --- Màn hình LCD ST7735 (SPI) ---
// Kết nối phần cứng: SPI mặc định của ESP32
#define TFT_CS    5   // Chip Select
#define TFT_DC    2   // Data/Command
#define TFT_RST   4   // Reset
#define TFT_MOSI  23  // SPI MOSI
#define TFT_SCLK  18  // SPI Clock
// TFT_MISO không cần cho màn hình LCD đơn hướng

// Kích thước màn hình ST7735 128x160 (hoặc 128x128)
#define TFT_WIDTH  128
#define TFT_HEIGHT 160

// --- Module âm thanh I2S MAX98357A ---
#define I2S_BCLK  26  // Bit Clock
#define I2S_LRC   25  // Left/Right Clock (Word Select)
#define I2S_DOUT  22  // Data Out từ ESP32 tới MAX98357A

// --- Điều khiển động cơ DC (L298N Mini / MX1508) ---
// Motor TRÁI (LEFT)
#define MOTOR_L_IN1  32
#define MOTOR_L_IN2  33
// Motor PHẢI (RIGHT)
#define MOTOR_R_IN1  27
#define MOTOR_R_IN2  14

// PWM Channels (ESP32 sử dụng ledc thay cho analogWrite)
// Note: ESP32 Core 3.x dùng ledcAttach(pin, freq, res) thay vì ledcSetup + ledcAttachPin
#define PWM_CHANNEL_L1  0
#define PWM_CHANNEL_L2  1
#define PWM_CHANNEL_R1  2
#define PWM_CHANNEL_R2  3
#define PWM_FREQ        5000   // Tần số PWM: 5kHz
#define PWM_RESOLUTION  8      // Độ phân giải 8-bit (0-255)

// --- Chân Enable của mạch cầu H (L298N) ---
// Cần nối ESP32 GPIO này vào chân ENA (Motor Trái) và ENB (Motor Phải)
// trên mạch L298N. Nếu mạch có jumper mặc định thì không cần nối dây ENA/ENB
// mà chỉ cần giữ nguyên jumper. Nếu không có jumper: Nối GPIO này vào chân ENA/ENB.
#define MOTOR_L_EN  15  // GPIO15 -> ENA (Enable Motor Trái)
#define MOTOR_R_EN  16  // GPIO16 -> ENB (Enable Motor Phải)

// Tốc độ mặc định cho Face Tracking (0-255)
// Tăng lên 255 để động cơ có đủ mô-men xắn khởi động
#define MOTOR_SPEED_DEFAULT  220
#define MOTOR_SPEED_FAST     255

// --- LED Cảnh báo ---
#define LED_WARNING_PIN 13  // LED đỏ chớp khi phát hiện điện thoại

// --- Serial Debug ---
#define SERIAL_BAUD_RATE 115200

// --- Thời gian chờ (ms) ---
#define WIFI_CONNECT_TIMEOUT_MS   15000
#define CLIENT_RECV_TIMEOUT_MS    100

// --- Định nghĩa lệnh nhận từ Laptop ---
// Motor commands
#define CMD_TURN_LEFT   'L'   // Xoay trái (Face Tracking)
#define CMD_TURN_RIGHT  'R'   // Xoay phải (Face Tracking)
#define CMD_MOVE_STOP   'S'   // Dừng động cơ
#define CMD_MOVE_FORWARD 'F'  // Tiến thẳng (nếu cần)
#define CMD_MOVE_BACKWARD 'B' // Lùi thẳng một đoạn ngắn

// Status / Mode commands
#define CMD_ALERT_ON    'A'   // Bật cảnh báo (phát hiện điện thoại)
#define CMD_ALERT_OFF   'N'   // Tắt cảnh báo
#define CMD_FOCUS_START 'P'   // Bắt đầu Pomodoro Focus
#define CMD_FOCUS_END   'E'   // Kết thúc Pomodoro Focus
#define CMD_SEAT_WARNING 'W'  // Nhắc người dùng quay lại ghế
#define CMD_HAPPY       'H'   // Hiện mặt vui
#define CMD_GREET       'G'   // Chào mừng (âm thanh + mặt cười)
#define CMD_SLEEP       'Z'   // Về mặt ngủ/nghỉ

// --- SPIFFS Audio File Paths ---
#define AUDIO_GREET       "/xin_chao.wav"
#define AUDIO_FOCUS_START "/focus_start.wav"
#define AUDIO_WARNING     "/canh_bao.wav"
#define AUDIO_SEAT_WARNING "/hay_tro_lai_ghe_ngoi.wav"

#endif // CONFIG_H
