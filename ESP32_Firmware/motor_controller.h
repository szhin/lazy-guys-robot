// =============================================================================
// motor_controller.h - Header điều khiển 2 động cơ DC
// Hỗ trợ L298N Mini / MX1508 qua PWM
// Nhóm: Lazy Guys
// =============================================================================
#ifndef MOTOR_CONTROLLER_H
#define MOTOR_CONTROLLER_H

#include <Arduino.h>

// --- Hướng quay ---
typedef enum {
  MOTOR_FORWARD,
  MOTOR_BACKWARD,
  MOTOR_STOP
} MotorDirection;

// --- Khởi tạo động cơ (setup PWM channels) ---
void motor_init();

// --- Điều khiển từng motor riêng lẻ ---
// speed: 0-255, direction: MOTOR_FORWARD / MOTOR_BACKWARD / MOTOR_STOP
void motor_left_set(MotorDirection dir, uint8_t speed);
void motor_right_set(MotorDirection dir, uint8_t speed);

// --- Các lệnh di chuyển tổng hợp ---
void motor_turn_left(uint8_t speed);    // Xoay tại chỗ sang trái
void motor_turn_right(uint8_t speed);   // Xoay tại chỗ sang phải
void motor_move_forward(uint8_t speed); // Tiến thẳng
void motor_move_backward(uint8_t speed); // Lùi thẳng
void motor_stop_all();                  // Dừng tất cả

#endif // MOTOR_CONTROLLER_H
