// =============================================================================
// display_controller.h - Header điều khiển màn hình LCD ST7735
// Nhóm: Lazy Guys
// =============================================================================
#ifndef DISPLAY_CONTROLLER_H
#define DISPLAY_CONTROLLER_H

#include <Arduino.h>

// --- Enum trạng thái khuôn mặt robot ---
typedef enum {
  FACE_IDLE,        // Mặt trung tính / chờ
  FACE_HAPPY,       // Mặt vui (Pomodoro bắt đầu)
  FACE_ANGRY,       // Mặt tức giận (phát hiện điện thoại)
  FACE_SLEEPING,    // Mặt ngủ / không có người
  FACE_THINKING     // Mặt đang suy nghĩ (AI đang xử lý)
} FaceExpression;

// --- Khởi tạo màn hình ---
void display_init();

// --- Vẽ biểu cảm khuôn mặt lên màn hình ---
void display_set_face(FaceExpression expression);

// --- Hiển thị văn bản thông tin ---
void display_show_status(const char* line1, const char* line2);

// --- Hiển thị đếm ngược Pomodoro ---
void display_show_pomodoro(int minutes, int seconds);

// --- Xóa màn hình ---
void display_clear();

// --- Animation chớp nháy (gọi từ loop khi alert) ---
void display_blink_warning();

#endif // DISPLAY_CONTROLLER_H
