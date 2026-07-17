// =============================================================================
// audio_controller.cpp - Điều khiển âm thanh I2S qua MAX98357A
// Phát file WAV từ SPIFFS (Flash filesystem của ESP32)
// Thư viện: ESP8266Audio (hoạt động trên ESP32) hoặc AudioFileSourceSPIFFS
// Nhóm: Lazy Guys
//
// Hướng dẫn cài thư viện:
//   - Mở Arduino IDE -> Sketch -> Include Library -> Manage Libraries
//   - Tìm và cài: "ESP8266Audio" by Earle F. Philhower
//   - Thư viện này hỗ trợ cả ESP32 và hỗ trợ WAV qua I2S
// =============================================================================
#include "audio_controller.h"
#include "config.h"
#include <Arduino.h>
#include <SPIFFS.h>
#include <driver/i2s.h>

// Cấu hình I2S port
#define I2S_NUM         I2S_NUM_0
#define I2S_SAMPLE_RATE 16000   // Sample rate WAV file (Hz) - phải khớp file .wav
#define I2S_BITS        16      // Bit depth
#define I2S_BUFFER_SIZE 1024    // Buffer đọc WAV (bytes)

// Trạng thái phát
static bool _isPlaying = false;

// =============================================================================
// Khởi tạo I2S
// =============================================================================
void audio_init() {
  // Cấu hình I2S
  i2s_config_t i2s_config = {
    .mode                 = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX),
    .sample_rate          = I2S_SAMPLE_RATE,
    .bits_per_sample      = I2S_BITS_PER_SAMPLE_16BIT,
    .channel_format       = I2S_CHANNEL_FMT_ONLY_LEFT,  // MAX98357A: mono
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags     = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count        = 8,
    .dma_buf_len          = 64,
    .use_apll             = false,
    .tx_desc_auto_clear   = true,
    .fixed_mclk           = 0
  };

  // Cấu hình chân I2S
  i2s_pin_config_t pin_config = {
    .bck_io_num   = I2S_BCLK,
    .ws_io_num    = I2S_LRC,
    .data_out_num = I2S_DOUT,
    .data_in_num  = I2S_PIN_NO_CHANGE
  };

  i2s_driver_install(I2S_NUM, &i2s_config, 0, NULL);
  i2s_set_pin(I2S_NUM, &pin_config);
  i2s_zero_dma_buffer(I2S_NUM);

  // Khởi tạo SPIFFS
  if (!SPIFFS.begin(true)) {
    Serial.println("[Audio] SPIFFS mount FAILED! Check if data folder is uploaded.");
    return;
  }

  Serial.println("[Audio] I2S & SPIFFS initialized OK.");
  Serial.println("[Audio] Files in SPIFFS:");
  File root = SPIFFS.open("/");
  File file = root.openNextFile();
  while (file) {
    Serial.printf("  - %s (%d bytes)\n", file.name(), file.size());
    file = root.openNextFile();
  }
}

// =============================================================================
// Phát file WAV từ SPIFFS
// Hỗ trợ WAV 16-bit PCM, mono, 16000Hz (hoặc sample rate khớp I2S_SAMPLE_RATE)
// =============================================================================
void audio_play(const char* filename) {
  if (_isPlaying) {
    audio_stop();
  }

  // Kiểm tra file tồn tại
  if (!SPIFFS.exists(filename)) {
    Serial.printf("[Audio] File not found: %s\n", filename);
    return;
  }

  File wavFile = SPIFFS.open(filename, "r");
  if (!wavFile) {
    Serial.printf("[Audio] Cannot open file: %s\n", filename);
    return;
  }

  Serial.printf("[Audio] Playing: %s (%d bytes)\n", filename, wavFile.size());
  _isPlaying = true;

  // Bỏ qua WAV header (44 bytes chuẩn PCM WAV)
  // Header structure: RIFF(4) + size(4) + WAVE(4) + fmt (24) + data(4) + datasize(4) = 44 bytes
  uint8_t wavHeader[44];
  wavFile.read(wavHeader, 44);

  // Lấy sample rate từ header để tự điều chỉnh (offset 24, 4 bytes, little-endian)
  uint32_t sampleRate = wavHeader[24] | (wavHeader[25] << 8) |
                        (wavHeader[26] << 16) | (wavHeader[27] << 24);
  uint16_t numChannels = wavHeader[22] | (wavHeader[23] << 8);
  uint16_t bitsPerSample = wavHeader[34] | (wavHeader[35] << 8);

  Serial.printf("[Audio] WAV: %dHz, %dch, %dbit\n", sampleRate, numChannels, bitsPerSample);

  // Cập nhật sample rate I2S theo file
  i2s_set_sample_rates(I2S_NUM, sampleRate);

  // Đọc và phát từng chunk
  uint8_t buffer[I2S_BUFFER_SIZE];
  size_t bytesRead = 0;
  size_t bytesWritten = 0;

  while (wavFile.available() && _isPlaying) {
    bytesRead = wavFile.read(buffer, I2S_BUFFER_SIZE);
    if (bytesRead > 0) {
      // Nếu mono -> duplicate sang stereo (MAX98357A nhận stereo I2S)
      if (numChannels == 1 && bitsPerSample == 16) {
        int16_t stereoBuffer[I2S_BUFFER_SIZE];
        int16_t* src = (int16_t*)buffer;
        int samples = bytesRead / 2;
        for (int i = 0; i < samples; i++) {
          stereoBuffer[i * 2]     = src[i];  // L
          stereoBuffer[i * 2 + 1] = src[i];  // R (duplicate)
        }
        i2s_write(I2S_NUM, stereoBuffer, samples * 4, &bytesWritten, portMAX_DELAY);
      } else {
        i2s_write(I2S_NUM, buffer, bytesRead, &bytesWritten, portMAX_DELAY);
      }
    }
    yield(); // Cho phép các task khác chạy
  }

  wavFile.close();
  i2s_zero_dma_buffer(I2S_NUM);
  _isPlaying = false;
  Serial.printf("[Audio] Finished: %s\n", filename);
}

// =============================================================================
// Dừng phát
// =============================================================================
void audio_stop() {
  _isPlaying = false;
  i2s_zero_dma_buffer(I2S_NUM);
  Serial.println("[Audio] Stopped.");
}

// =============================================================================
// Kiểm tra đang phát
// =============================================================================
bool audio_is_playing() {
  return _isPlaying;
}

// =============================================================================
// Phát beep tone nội bộ qua I2S (không cần file WAV)
// frequency: Hz, duration_ms: thời gian phát
// =============================================================================
void audio_beep(int frequency, int duration_ms) {
  Serial.printf("[Audio] Beep: %dHz for %dms\n", frequency, duration_ms);
  i2s_set_sample_rates(I2S_NUM, 16000);

  int totalSamples = (16000 * duration_ms) / 1000;
  float amplitude = 8000.0f;  // Biên độ (0 - 32767)
  float phase = 0.0f;
  float phaseIncrement = 2.0f * PI * frequency / 16000.0f;

  int16_t stereoBuffer[256];  // 128 sample stereo pairs
  int samplesWritten = 0;
  size_t bytesWritten = 0;

  _isPlaying = true;
  while (samplesWritten < totalSamples && _isPlaying) {
    int batchSize = min(128, totalSamples - samplesWritten);
    for (int i = 0; i < batchSize; i++) {
      int16_t sample = (int16_t)(amplitude * sinf(phase));
      stereoBuffer[i * 2]     = sample;  // L
      stereoBuffer[i * 2 + 1] = sample;  // R
      phase += phaseIncrement;
      if (phase > 2.0f * PI) phase -= 2.0f * PI;
    }
    i2s_write(I2S_NUM, stereoBuffer, batchSize * 4, &bytesWritten, portMAX_DELAY);
    samplesWritten += batchSize;
    yield();
  }

  i2s_zero_dma_buffer(I2S_NUM);
  _isPlaying = false;
}
