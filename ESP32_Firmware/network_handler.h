// =============================================================================
// network_handler.h - Header xử lý Wi-Fi và TCP Socket Server
// Nhóm: Lazy Guys
// =============================================================================
#ifndef NETWORK_HANDLER_H
#define NETWORK_HANDLER_H

#include <Arduino.h>

// --- Kết nối Wi-Fi ---
bool network_wifi_connect();

// --- Khởi động TCP Server ---
void network_server_start();

// --- Đọc lệnh từ client (gọi trong loop()) ---
// Trả về ký tự lệnh nếu nhận được, hoặc '\0' nếu không có
char network_read_command();

// --- Gửi phản hồi về cho Laptop ---
void network_send_response(const char* response);

// --- Kiểm tra client có kết nối không ---
bool network_is_client_connected();

// --- In địa chỉ IP hiện tại ra Serial ---
void network_print_ip();

// --- Ngắt kết nối client ---
void network_disconnect_client();

#endif // NETWORK_HANDLER_H
