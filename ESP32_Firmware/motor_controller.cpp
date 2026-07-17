// =============================================================================
// motor_controller.cpp - Điều khiển 2 động cơ DC qua PWM
// Tương thích: L298N Mini, MX1508, TB6612FNG (dual H-bridge)
//
// Sơ đồ kết nối L298N Mini / MX1508:
//   IN1 (MOTOR_L_IN1) = GPIO32  -> Motor Trái
//   IN2 (MOTOR_L_IN2) = GPIO33  -> Motor Trái
//   IN3 (MOTOR_R_IN1) = GPIO27  -> Motor Phải
//   IN4 (MOTOR_R_IN2) = GPIO14  -> Motor Phải
//
// Logic điều khiển:
//   Tiến: IN1=PWM, IN2=0  (hoặc IN1=HIGH, IN2=LOW nếu không PWM)
//   Lùi:  IN1=0, IN2=PWM
//   Dừng: IN1=0, IN2=0
//
// ESP32 dùng ledc thay cho analogWrite()
// Nhóm: Lazy Guys
// =============================================================================
#include "motor_controller.h"
#include "config.h"

// =============================================================================
// Khởi tạo PWM channels cho ESP32 (ledc API)
// =============================================================================
void motor_init() {
  // Kích hoạt chân ENABLE của L298N (ENA và ENB phải HIGH thì motor mới chạy được)
  // Nếu mạch L298N của bạn có jumper sẵn trên ENA/ENB thì dòng này không làm hại gì
  // Nếu bạn đã tháo jumper và nối dây ENA->GPIO15, ENB->GPIO16 thì cần dòng này
  pinMode(MOTOR_L_EN, OUTPUT);
  pinMode(MOTOR_R_EN, OUTPUT);
  digitalWrite(MOTOR_L_EN, HIGH);  // ENA = HIGH -> Motor Trái được kích hoạt
  digitalWrite(MOTOR_R_EN, HIGH);  // ENB = HIGH -> Motor Phải được kích hoạt

  // Gắn chân GPIO, cấu hình tần số và độ phân giải PWM (ESP32 Core 3.x API)
  ledcAttach(MOTOR_L_IN1, PWM_FREQ, PWM_RESOLUTION);
  ledcAttach(MOTOR_L_IN2, PWM_FREQ, PWM_RESOLUTION);
  ledcAttach(MOTOR_R_IN1, PWM_FREQ, PWM_RESOLUTION);
  ledcAttach(MOTOR_R_IN2, PWM_FREQ, PWM_RESOLUTION);

  // Đặt tốc độ ban đầu = 0 (dừng)
  ledcWrite(MOTOR_L_IN1, 0);
  ledcWrite(MOTOR_L_IN2, 0);
  ledcWrite(MOTOR_R_IN1, 0);
  ledcWrite(MOTOR_R_IN2, 0);

  Serial.println("[Motor] Motor controller initialized (ESP32 Core 3.x ledc API).");
}

// =============================================================================
// Điều khiển Motor TRÁI
// =============================================================================
void motor_left_set(MotorDirection dir, uint8_t speed) {
  switch (dir) {
    case MOTOR_FORWARD:
      ledcWrite(MOTOR_L_IN1, speed);
      ledcWrite(MOTOR_L_IN2, 0);
      break;
    case MOTOR_BACKWARD:
      ledcWrite(MOTOR_L_IN1, 0);
      ledcWrite(MOTOR_L_IN2, speed);
      break;
    case MOTOR_STOP:
    default:
      ledcWrite(MOTOR_L_IN1, 0);
      ledcWrite(MOTOR_L_IN2, 0);
      break;
  }
}

// =============================================================================
// Điều khiển Motor PHẢI
// =============================================================================
void motor_right_set(MotorDirection dir, uint8_t speed) {
  switch (dir) {
    case MOTOR_FORWARD:
      ledcWrite(MOTOR_R_IN1, speed);
      ledcWrite(MOTOR_R_IN2, 0);
      break;
    case MOTOR_BACKWARD:
      ledcWrite(MOTOR_R_IN1, 0);
      ledcWrite(MOTOR_R_IN2, speed);
      break;
    case MOTOR_STOP:
    default:
      ledcWrite(MOTOR_R_IN1, 0);
      ledcWrite(MOTOR_R_IN2, 0);
      break;
  }
}

// =============================================================================
// Xoay tại chỗ sang TRÁI:
//   Motor Trái -> Lùi, Motor Phải -> Tiến
// =============================================================================
void motor_turn_left(uint8_t speed) {
  Serial.printf("[Motor] Turn LEFT, speed=%d\n", speed);
  motor_left_set(MOTOR_BACKWARD, speed);
  motor_right_set(MOTOR_FORWARD,  speed);
}

// =============================================================================
// Xoay tại chỗ sang PHẢI:
//   Motor Trái -> Tiến, Motor Phải -> Lùi
// =============================================================================
void motor_turn_right(uint8_t speed) {
  Serial.printf("[Motor] Turn RIGHT, speed=%d\n", speed);
  motor_left_set(MOTOR_FORWARD,  speed);
  motor_right_set(MOTOR_BACKWARD, speed);
}

// =============================================================================
// Tiến thẳng: cả hai motor cùng Tiến
// =============================================================================
void motor_move_forward(uint8_t speed) {
  Serial.printf("[Motor] Move FORWARD, speed=%d\n", speed);
  motor_left_set(MOTOR_FORWARD, speed);
  motor_right_set(MOTOR_FORWARD, speed);
}

// =============================================================================
// Lùi thẳng: cả hai motor cùng Lùi
// =============================================================================
void motor_move_backward(uint8_t speed) {
  Serial.printf("[Motor] Move BACKWARD, speed=%d\n", speed);
  motor_left_set(MOTOR_BACKWARD, speed);
  motor_right_set(MOTOR_BACKWARD, speed);
}

// =============================================================================
// Dừng tất cả (brake mode)
// =============================================================================
void motor_stop_all() {
  Serial.println("[Motor] STOP ALL");
  ledcWrite(MOTOR_L_IN1, 0);
  ledcWrite(MOTOR_L_IN2, 0);
  ledcWrite(MOTOR_R_IN1, 0);
  ledcWrite(MOTOR_R_IN2, 0);
}
