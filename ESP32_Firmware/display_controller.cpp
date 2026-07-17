// =============================================================================
// display_controller.cpp - Điều khiển màn hình LCD ST7735 128x160
// Thư viện: Adafruit ST7735 + Adafruit GFX
// Nhóm: Lazy Guys
// =============================================================================
#include "display_controller.h"
#include "config.h"
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include <SPI.h>

// --- Khởi tạo đối tượng màn hình ---
static Adafruit_ST7735 tft = Adafruit_ST7735(TFT_CS, TFT_DC, TFT_RST);

// --- Màu sắc (16-bit RGB565) ---
#define COLOR_BLACK       0x0000
#define COLOR_WHITE       0xFFFF
#define COLOR_SKIN        0xFD20   // Da mặt - màu cam nhạt
#define COLOR_YELLOW      0xFFE0
#define COLOR_RED         0xF800
#define COLOR_BLUE        0x001F
#define COLOR_DARK_BLUE   0x000F
#define COLOR_GREEN       0x07E0
#define COLOR_DARK        0x18C3   // Nền tối
#define COLOR_PUPIL       0x0010   // Màu đồng tử
#define COLOR_ANGRY_RED   0xF000
#define COLOR_ORANGE      0xFC00

// Trạng thái hiện tại
static FaceExpression currentFace = FACE_IDLE;
static bool blinkState = false;
static unsigned long lastBlinkTime = 0;

// =============================================================================
// Các hàm vẽ nội bộ
// =============================================================================

// Vẽ nền gradient tối
static void _drawBackground(uint16_t bgColor) {
  tft.fillScreen(bgColor);
}

// Vẽ hình tròn mặt robot (phần nền da)
static void _drawFaceBase(uint16_t faceColor) {
  // Mặt hình tròn lớn ở giữa màn hình 128x160
  int cx = TFT_WIDTH / 2;   // 64
  int cy = 80;               // Tâm theo chiều dọc
  int r  = 50;               // Bán kính mặt
  tft.fillCircle(cx, cy, r, faceColor);
  tft.drawCircle(cx, cy, r, COLOR_DARK);
  tft.drawCircle(cx, cy, r + 1, COLOR_DARK);
}

// Vẽ mắt bình thường (vui / idle)
static void _drawNormalEyes() {
  // Mắt trái
  tft.fillCircle(44, 68, 10, COLOR_WHITE);
  tft.fillCircle(44, 68, 6,  COLOR_DARK_BLUE);
  tft.fillCircle(44, 68, 3,  COLOR_PUPIL);
  tft.fillCircle(46, 65, 2,  COLOR_WHITE); // Điểm sáng

  // Mắt phải
  tft.fillCircle(84, 68, 10, COLOR_WHITE);
  tft.fillCircle(84, 68, 6,  COLOR_DARK_BLUE);
  tft.fillCircle(84, 68, 3,  COLOR_PUPIL);
  tft.fillCircle(86, 65, 2,  COLOR_WHITE); // Điểm sáng
}

// Vẽ mắt nhắm (ngủ / sleeping)
static void _drawSleepingEyes() {
  // Mắt trái nhắm - nét cong xuống
  for (int i = -1; i <= 1; i++) {
    tft.drawLine(34, 68 + i, 54, 68 + i, COLOR_DARK);
  }
  tft.drawLine(34, 68, 44, 74, COLOR_DARK);  // Nét cong
  tft.drawLine(44, 74, 54, 68, COLOR_DARK);

  // Mắt phải nhắm
  for (int i = -1; i <= 1; i++) {
    tft.drawLine(74, 68 + i, 94, 68 + i, COLOR_DARK);
  }
  tft.drawLine(74, 68, 84, 74, COLOR_DARK);
  tft.drawLine(84, 74, 94, 68, COLOR_DARK);
}

// Vẽ mắt tức giận (cau mày)
static void _drawAngryEyes() {
  // Lông mày tức giận (nghiêng vào trong)
  tft.fillTriangle(34, 55,  54, 62,  34, 62, COLOR_ANGRY_RED);  // Mày trái
  tft.fillTriangle(74, 62,  94, 55,  94, 62, COLOR_ANGRY_RED);  // Mày phải

  // Mắt trái - đỏ ngầu
  tft.fillCircle(44, 70, 9,  COLOR_WHITE);
  tft.fillCircle(44, 70, 5,  COLOR_RED);
  tft.fillCircle(44, 70, 2,  COLOR_PUPIL);

  // Mắt phải - đỏ ngầu
  tft.fillCircle(84, 70, 9,  COLOR_WHITE);
  tft.fillCircle(84, 70, 5,  COLOR_RED);
  tft.fillCircle(84, 70, 2,  COLOR_PUPIL);
}

// Vẽ mắt đang nghĩ (nhìn lên)
static void _drawThinkingEyes() {
  // Mắt trái nhìn lên-phải
  tft.fillCircle(44, 68, 10, COLOR_WHITE);
  tft.fillCircle(47, 64, 5,  COLOR_DARK_BLUE);
  tft.fillCircle(47, 64, 2,  COLOR_PUPIL);

  // Mắt phải nhìn lên-phải
  tft.fillCircle(84, 68, 10, COLOR_WHITE);
  tft.fillCircle(87, 64, 5,  COLOR_DARK_BLUE);
  tft.fillCircle(87, 64, 2,  COLOR_PUPIL);
}

// Vẽ miệng cười (arc cong lên)
static void _drawSmileMouth() {
  int cx = TFT_WIDTH / 2;
  // Vẽ nụ cười bằng nhiều đường cong
  for (int i = -2; i <= 2; i++) {
    tft.drawLine(44, 98 + i, 55, 106 + i, COLOR_DARK);
    tft.drawLine(55, 106 + i, 64, 108 + i, COLOR_DARK);
    tft.drawLine(64, 108 + i, 73, 106 + i, COLOR_DARK);
    tft.drawLine(73, 106 + i, 84, 98 + i,  COLOR_DARK);
  }
  // Tô răng
  tft.fillRect(50, 100, 28, 8, COLOR_WHITE);
  // Viền miệng
  tft.drawRect(50, 100, 28, 8, COLOR_DARK);
}

// Vẽ miệng mếu / tức (cong xuống)
static void _drawAngryMouth() {
  for (int i = -2; i <= 2; i++) {
    tft.drawLine(44, 106 + i, 55, 98 + i,  COLOR_DARK);
    tft.drawLine(55, 98 + i,  64, 96 + i,  COLOR_DARK);
    tft.drawLine(64, 96 + i,  73, 98 + i,  COLOR_DARK);
    tft.drawLine(73, 98 + i,  84, 106 + i, COLOR_DARK);
  }
}

// Vẽ miệng thẳng (neutral)
static void _drawNeutralMouth() {
  for (int i = -1; i <= 1; i++) {
    tft.drawLine(48, 103 + i, 80, 103 + i, COLOR_DARK);
  }
}

// Vẽ dấu chấm than cảnh báo (!)
static void _drawWarningSign() {
  tft.setTextColor(COLOR_RED);
  tft.setTextSize(3);
  tft.setCursor(2, 60);
  tft.print("!");
  tft.setCursor(110, 60);
  tft.print("!");
}

// Vẽ icon Zzz (ngủ)
static void _drawZzz() {
  tft.setTextColor(COLOR_BLUE);
  tft.setTextSize(1);
  tft.setCursor(98, 50);
  tft.print("Zzz");
}

// =============================================================================
// API Public
// =============================================================================

void display_init() {
  tft.initR(INITR_BLACKTAB);     // ST7735S với tab đen (160x128)
  // Nếu màn hình của bạn là 128x128 thì dùng INITR_144GREENTAB
  tft.setRotation(0);            // Chiều dọc
  tft.fillScreen(COLOR_DARK);

  // Màn hình chào mừng
  tft.setTextColor(COLOR_YELLOW);
  tft.setTextSize(2);
  tft.setCursor(8, 20);
  tft.print("BUDDY");
  tft.setCursor(5, 42);
  tft.print("ROBOT");
  tft.setTextColor(COLOR_WHITE);
  tft.setTextSize(1);
  tft.setCursor(10, 68);
  tft.print("by Lazy Guys");
  tft.setCursor(10, 82);
  tft.print("Connecting...");

  Serial.println("[Display] LCD ST7735 initialized.");
}

void display_set_face(FaceExpression expression) {
  if (expression == currentFace) return;  // Không vẽ lại nếu không đổi
  currentFace = expression;

  switch (expression) {
    // ----- IDLE -----
    case FACE_IDLE:
      _drawBackground(COLOR_DARK);
      _drawFaceBase(COLOR_SKIN);
      _drawNormalEyes();
      _drawNeutralMouth();
      tft.setTextColor(COLOR_WHITE);
      tft.setTextSize(1);
      tft.setCursor(12, 140);
      tft.print("   Ready...  ");
      break;

    // ----- HAPPY -----
    case FACE_HAPPY:
      _drawBackground(0x0010);   // Nền xanh navy
      _drawFaceBase(COLOR_YELLOW);
      _drawNormalEyes();
      _drawSmileMouth();
      tft.setTextColor(COLOR_GREEN);
      tft.setTextSize(1);
      tft.setCursor(8, 140);
      tft.print(" FOCUS ON! :D");
      break;

    // ----- ANGRY -----
    case FACE_ANGRY:
      _drawBackground(0x4000);   // Nền đỏ tối
      _drawFaceBase(COLOR_ORANGE);
      _drawAngryEyes();
      _drawAngryMouth();
      _drawWarningSign();
      tft.setTextColor(COLOR_RED);
      tft.setTextSize(1);
      tft.setCursor(2, 140);
      tft.print("PUT DOWN PHONE!");
      break;

    // ----- SLEEPING -----
    case FACE_SLEEPING:
      _drawBackground(0x000A);   // Nền tối xanh
      _drawFaceBase(COLOR_SKIN);
      _drawSleepingEyes();
      _drawNeutralMouth();
      _drawZzz();
      tft.setTextColor(0x8410);  // Xám
      tft.setTextSize(1);
      tft.setCursor(16, 140);
      tft.print("No face...  ");
      break;

    // ----- THINKING -----
    case FACE_THINKING:
      _drawBackground(0x001A);
      _drawFaceBase(COLOR_SKIN);
      _drawThinkingEyes();
      _drawNeutralMouth();
      // Dấu chấm hỏi
      tft.setTextColor(COLOR_YELLOW);
      tft.setTextSize(2);
      tft.setCursor(100, 50);
      tft.print("?");
      tft.setTextColor(COLOR_WHITE);
      tft.setTextSize(1);
      tft.setCursor(10, 140);
      tft.print(" Processing...");
      break;
  }
}

void display_show_status(const char* line1, const char* line2) {
  // Chỉ cập nhật vùng status bar phía dưới (không xóa mặt)
  tft.fillRect(0, 132, TFT_WIDTH, 28, COLOR_DARK);
  tft.setTextColor(COLOR_WHITE);
  tft.setTextSize(1);
  tft.setCursor(2, 136);
  tft.print(line1);
  tft.setCursor(2, 148);
  tft.print(line2);
}

void display_show_pomodoro(int minutes, int seconds) {
  // Vùng hiển thị đồng hồ đếm ngược (phần dưới màn hình)
  tft.fillRect(0, 125, TFT_WIDTH, 35, COLOR_DARK);

  // Icon Pomodoro
  tft.setTextColor(COLOR_RED);
  tft.setTextSize(1);
  tft.setCursor(2, 128);
  tft.print("FOCUS:");

  // Thời gian to
  char timeBuf[10];
  snprintf(timeBuf, sizeof(timeBuf), "%02d:%02d", minutes, seconds);
  tft.setTextColor(COLOR_YELLOW);
  tft.setTextSize(2);
  tft.setCursor(40, 126);
  tft.print(timeBuf);
}

void display_clear() {
  tft.fillScreen(COLOR_DARK);
  currentFace = FACE_IDLE;
}

void display_blink_warning() {
  unsigned long now = millis();
  if (now - lastBlinkTime >= 400) {  // Chớp mỗi 400ms
    lastBlinkTime = now;
    blinkState = !blinkState;
    if (blinkState) {
      // Viền đỏ nhấp nháy
      for (int i = 0; i < 4; i++) {
        tft.drawRect(i, i, TFT_WIDTH - 2*i, TFT_HEIGHT - 2*i, COLOR_RED);
      }
    } else {
      // Xóa viền
      for (int i = 0; i < 4; i++) {
        tft.drawRect(i, i, TFT_WIDTH - 2*i, TFT_HEIGHT - 2*i, COLOR_DARK);
      }
    }
  }
}
