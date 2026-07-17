Thư mục này chứa các file âm thanh WAV để nạp lên SPIFFS của ESP32.

=== YÊU CẦU FILE WAV ===
- Format: PCM WAV (không nén)
- Bit depth: 16-bit
- Channels: Mono (1 kênh) - code sẽ tự duplicate sang stereo cho MAX98357A
- Sample Rate: 16000 Hz (16kHz) - khuyến nghị để tiết kiệm bộ nhớ SPIFFS

=== CÁCH TẠO FILE WAV ===
Bạn có thể dùng Audacity (miễn phí) để tạo/chuyển đổi:
1. Mở Audacity
2. Record hoặc import âm thanh
3. Tracks -> Stereo to Mono (nếu cần)
4. File -> Export -> WAV
5. Chọn: Signed 16-bit PCM, Sample Rate: 16000Hz

Hoặc dùng công cụ online: https://convertio.co/wav-converter/

=== DANH SÁCH FILE CẦN CÓ ===
1. xin_chao.wav    - Âm thanh chào mừng (VD: "Xin chào! Tôi là Buddy Robot!")
2. focus_start.wav - Âm thanh bắt đầu (VD: "Bắt đầu phiên học 30 phút!")
3. canh_bao.wav    - Âm thanh cảnh báo (VD: "Hãy để điện thoại xuống!")

=== KÍCH THƯỚC GỢI Ý ===
SPIFFS của ESP32-DevKitC-32D (4MB Flash):
- Partition scheme: "Default 4MB with spiffs" -> SPIFFS: 1.5MB
- Tổng 3 file WAV nên < 1MB để an toàn

=== NẠPLÊN ESP32 ===
1. Đặt 3 file .wav vào thư mục này (ESP32_Firmware/data/)
2. Cài Arduino plugin: https://github.com/me-no-dev/arduino-esp32fs-plugin
3. Mở Arduino IDE -> Tools -> "ESP32 Sketch Data Upload"
4. Sau đó mới nạp sketch .ino như thường

=== TEST KHÔNG CÓ FILE WAV ===
Nếu chưa có file WAV, hệ thống vẫn chạy được nhưng sẽ không có âm thanh.
audio_controller.cpp sẽ in lỗi ra Serial: "[Audio] File not found"
Thay vào đó, code sẽ dùng audio_beep() (tone tổng hợp) cho một số sự kiện.
