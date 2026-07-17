// =============================================================================
// audio_controller.h - Header điều khiển âm thanh I2S MAX98357A
// Nhóm: Lazy Guys
// =============================================================================
#ifndef AUDIO_CONTROLLER_H
#define AUDIO_CONTROLLER_H

#include <Arduino.h>

// --- Khởi tạo I2S và SPIFFS ---
void audio_init();

// --- Phát file âm thanh từ SPIFFS ---
// Truyền đường dẫn file, ví dụ: "/xin_chao.wav"
void audio_play(const char* filename);

// --- Dừng phát âm thanh ---
void audio_stop();

// --- Kiểm tra đang phát không ---
bool audio_is_playing();

// --- Phát beep nội bộ (không cần file, dùng tone) ---
// Tần số Hz, thời gian ms
void audio_beep(int frequency, int duration_ms);

#endif // AUDIO_CONTROLLER_H
