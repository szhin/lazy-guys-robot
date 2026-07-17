// =============================================================================
// network_handler.cpp - Wi-Fi kết nối và TCP Socket Server
// ESP32 hoạt động như Server, Laptop (Python) là Client kết nối vào.
// Nhóm: Lazy Guys
// =============================================================================
#include "network_handler.h"
#include "config.h"
#include <WiFi.h>

// --- Server và Client objects ---
static WiFiServer tcpServer(TCP_SERVER_PORT);
static WiFiClient tcpClient;

// =============================================================================
// Kết nối Wi-Fi
// Trả về true nếu kết nối thành công, false nếu timeout
// =============================================================================
bool network_wifi_connect() {
  Serial.printf("[Network] Connecting to Wi-Fi: %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startTime = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - startTime > WIFI_CONNECT_TIMEOUT_MS) {
      Serial.println("[Network] Wi-Fi connection TIMEOUT!");
      return false;
    }
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("[Network] Wi-Fi connected!");
  Serial.printf("[Network] IP Address: %s\n", WiFi.localIP().toString().c_str());
  Serial.printf("[Network] Signal RSSI: %d dBm\n", WiFi.RSSI());
  return true;
}

// =============================================================================
// Khởi động TCP Server
// =============================================================================
void network_server_start() {
  tcpServer.begin();
  tcpServer.setNoDelay(true);  // Tắt Nagle algorithm -> giảm độ trễ
  Serial.printf("[Network] TCP Server started on port %d\n", TCP_SERVER_PORT);
  Serial.printf("[Network] Laptop connect to: %s:%d\n",
                WiFi.localIP().toString().c_str(), TCP_SERVER_PORT);
}

// =============================================================================
// Đọc lệnh từ Laptop (gọi trong loop())
// Xử lý kết nối mới, nhận ký tự lệnh
// =============================================================================
char network_read_command() {
  // Kiểm tra kết nối mới
  if (!tcpClient || !tcpClient.connected()) {
    // Dọn client cũ nếu đã ngắt
    if (tcpClient) {
      tcpClient.stop();
      Serial.println("[Network] Client disconnected.");
    }
    // Chờ client mới
    WiFiClient newClient = tcpServer.available();
    if (newClient) {
      tcpClient = newClient;
      tcpClient.setNoDelay(true);
      Serial.printf("[Network] New client connected: %s\n",
                    tcpClient.remoteIP().toString().c_str());
      // Gửi tín hiệu chào hỏi
      tcpClient.println("BUDDY_OK");
    }
    return '\0';
  }

  // Đọc dữ liệu nếu có
  if (tcpClient.available() > 0) {
    char cmd = (char)tcpClient.read();
    // Bỏ qua ký tự xuống dòng, carriage return
    if (cmd == '\n' || cmd == '\r' || cmd == ' ') {
      return '\0';
    }
    Serial.printf("[Network] Received command: '%c' (0x%02X)\n", cmd, (uint8_t)cmd);
    return cmd;
  }

  return '\0';
}

// =============================================================================
// Gửi phản hồi về Laptop
// =============================================================================
void network_send_response(const char* response) {
  if (tcpClient && tcpClient.connected()) {
    tcpClient.println(response);
    Serial.printf("[Network] Sent: %s\n", response);
  }
}

// =============================================================================
// Kiểm tra client đang kết nối
// =============================================================================
bool network_is_client_connected() {
  return (tcpClient && tcpClient.connected());
}

// =============================================================================
// In địa chỉ IP
// =============================================================================
void network_print_ip() {
  Serial.printf("[Network] Current IP: %s\n", WiFi.localIP().toString().c_str());
}

// =============================================================================
// Ngắt kết nối client
// =============================================================================
void network_disconnect_client() {
  if (tcpClient) {
    tcpClient.stop();
    Serial.println("[Network] Client force-disconnected.");
  }
}
