# 🤖 Buddy Robot

> **Trợ lý học tập thông minh** được xây dựng bởi nhóm **Lazy Guys**.

Buddy Robot kết hợp **Python AI trên laptop** với **ESP32** để hỗ trợ người học tập trung: theo dõi khuôn mặt, nhận diện điện thoại, nhận lệnh giọng nói, chạy Pomodoro, phát âm thanh và hiển thị trạng thái trên LCD.

## ✨ Tính năng

- Theo dõi khuôn mặt bằng MediaPipe và điều khiển hướng robot khi ở trạng thái bình thường.
- Khi cấp nguồn, Buddy mặc định ở chế độ Sleep và chỉ bắt đầu hoạt động sau lệnh giọng nói `Ready` hoặc `Sẵn sàng`.
- Khi đang hoạt động, lệnh `Sleep` hoặc `Đi ngủ` sẽ đưa Buddy về trạng thái nghỉ, dừng motor và tạm dừng các logic AI khác.
- Điều khiển di chuyển bằng giọng nói: `Tiến` / `Forward`, `Lùi` / `Backward`, `Sang trái` / `Left`, `Sang phải` / `Right`.
- Lệnh di chuyển bằng giọng nói có ưu tiên cao hơn face tracking; Buddy chỉ quay lại bám khuôn mặt khi không còn lệnh điều hướng thủ công.
- Pomodoro Focus 30 phút bằng phím `P`, `E` hoặc lệnh giọng nói.
- Hiển thị khuôn mặt Buddy và đồng hồ đếm ngược trên LCD ST7735.
- Nhận diện điện thoại và hướng nhìn xuống bằng YOLOv8 + MediaPipe Face Mesh.
- Chức năng distraction detection chỉ hoạt động trong Focus, không chạy ở trạng thái Ready.
- Khi không còn thấy khuôn mặt khoảng 1 giây trong Focus, Buddy phát:
  `hay_tro_lai_ghe_ngoi.wav`.
- Trong Focus, FaceTracker vẫn kiểm tra sự hiện diện nhưng tạm dừng điều khiển motor để tránh xung đột với bộ đếm Pomodoro.
- Phát âm thanh WAV qua I2S MAX98357A.
- Giao tiếp laptop ↔ ESP32 qua TCP socket Wi-Fi.
- Tự đồng bộ trạng thái khi ESP32 báo phiên Pomodoro hoàn tất hoặc khi kết nối lại.

## 🧠 Kiến trúc hệ thống

```mermaid
flowchart LR
    C[Webcam + Microphone] --> P[Laptop AI\nPython]
    P -->|TCP 8266\n1-byte commands| E[ESP32\nArduino C++]
    E --> L[LCD ST7735]
    E --> A[MAX98357A + Speaker]
    E --> M[Motor Driver\nL298N / MX1508]
    E --> W[Warning LED]
    E -->|Status responses| P
```

### Hai khối chính

| Khối | Nền tảng | Ngôn ngữ | Vai trò |
|---|---|---|---|
| AI Brain | Laptop | Python 3.10+ | Webcam, AI vision, speech recognition, state machine và TCP client |
| Embedded Controller | ESP32 Dev Module | C++ Arduino | LCD, audio, motor, LED, TCP server và Pomodoro timer |

Laptop là bộ điều phối. ESP32 là bộ điều khiển phần cứng và giữ timer Pomodoro ở phía thiết bị.

## 🛠️ Công nghệ và công cụ

### Laptop AI

- Python 3.10 hoặc 3.11
- OpenCV 4.10: webcam, hiển thị camera và overlay
- MediaPipe 0.10: face detection và gaze tracking
- Ultralytics YOLOv8: nhận diện điện thoại
- SpeechRecognition + Google Speech-to-Text: lệnh giọng nói tiếng Việt
- PyAudio: thu âm microphone
- NumPy và Pillow: xử lý dữ liệu hình ảnh
- TCP socket built-in của Python: giao tiếp với ESP32

### ESP32

- Arduino IDE 2.x
- ESP32 Arduino Core
- Adafruit GFX Library
- Adafruit ST7735 and ST7789 Library
- ESP8266Audio
- SPIFFS: lưu và phát các file WAV

## 📁 Cấu trúc thư mục

```text
Buddy-Robot/
├── README.md
├── ESP32_Firmware/
│   ├── ESP32_Firmware.ino       # setup, loop và state machine phần cứng
│   ├── config.h                 # Wi-Fi, GPIO, command codes và audio paths
│   ├── display_controller.*     # LCD faces, status và Pomodoro countdown
│   ├── audio_controller.*       # I2S WAV playback và beep
│   ├── motor_controller.*       # PWM và điều khiển motor
│   ├── network_handler.*        # TCP server trên port 8266
│   └── data/                    # Nội dung SPIFFS cần upload lên ESP32
│       ├── xin_chao.wav
│       ├── focus_start.wav
│       ├── canh_bao.wav
│       ├── hay_tro_lai_ghe_ngoi.wav
│       └── README.txt
└── Laptop_AI/
    ├── main.py                  # Controller và main loop
    ├── requirements.txt
    ├── models/                  # Model assets / hướng dẫn model
    └── modules/
        ├── wifi_client.py       # TCP client và command constants
        ├── face_tracking.py     # MediaPipe face tracking
        ├── anti_distraction.py  # YOLOv8 + gaze tracking
        └── speech_command.py    # Background speech listener
```

## 🔌 Sơ đồ nối dây

> Tất cả thiết bị dùng chung **GND**. Motor phải dùng nguồn ngoài phù hợp; không cấp motor trực tiếp từ GPIO ESP32.

### LCD ST7735 SPI

| ESP32 | LCD ST7735 |
|---|---|
| GPIO 5 | CS |
| GPIO 2 | DC / A0 |
| GPIO 4 | RST |
| GPIO 23 | SDA / MOSI |
| GPIO 18 | SCL / SCLK |
| 3.3V | VCC và LED backlight |
| GND | GND |

### MAX98357A I2S

| ESP32 | MAX98357A |
|---|---|
| GPIO 26 | BCLK |
| GPIO 25 | LRC / LRCLK |
| GPIO 22 | DIN |
| 3.3V hoặc 5V phù hợp module | VIN |
| GND | GND |
| Loa 4–8 Ω | Speaker + / - |

### Motor driver L298N Mini / MX1508

| ESP32 | Motor driver |
|---|---|
| GPIO 32 | Motor trái IN1 |
| GPIO 33 | Motor trái IN2 |
| GPIO 27 | Motor phải IN1 |
| GPIO 14 | Motor phải IN2 |
| GPIO 15 | Motor trái EN |
| GPIO 16 | Motor phải EN |
| GND | GND chung |

Nguồn motor nên nằm trong khoảng phù hợp với motor và driver, thường 5–9V. Chỉ nối chung mass giữa nguồn motor và ESP32.

### LED cảnh báo

```text
ESP32 GPIO 13 → điện trở 220 Ω → LED đỏ (+)
LED đỏ (-) → GND
```

## ⚙️ Cài đặt ESP32

### 1. Arduino IDE và board support

1. Cài [Arduino IDE 2.x](https://www.arduino.cc/en/software).
2. Vào **File → Preferences → Additional Board Manager URLs** và thêm:

   ```text
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```

3. Mở **Boards Manager**, tìm `esp32` và cài **esp32 by Espressif Systems**.
4. Cài các thư viện sau trong **Library Manager**:
   - Adafruit GFX Library
   - Adafruit ST7735 and ST7789 Library
   - ESP8266Audio

### 2. Cấu hình Wi-Fi

Mở `ESP32_Firmware/config.h` và thay đổi:

```cpp
#define WIFI_SSID     "Ten_WiFi_cua_ban"
#define WIFI_PASSWORD "Mat_khau_WiFi"
```

ESP32 cần mạng Wi-Fi 2.4 GHz và laptop phải cùng mạng.

### 3. Cấu hình board

```text
Board       : ESP32 Dev Module
Flash Size  : 4MB (with SPIFFS)
Upload Speed: 921600
Baud rate   : 115200
```

### 4. Upload audio lên SPIFFS

Các file trong `ESP32_Firmware/data/` phải được upload trước khi upload sketch. File mới cho cảnh báo rời ghế là:

```text
hay_tro_lai_ghe_ngoi.wav
```

Audio nên là **WAV PCM, 16-bit, mono, 16000 Hz**. Cài plugin ESP32 filesystem uploader, sau đó chọn:

```text
Tools → ESP32 Sketch Data Upload
```

### 5. Upload firmware

Mở file `ESP32_Firmware/ESP32_Firmware.ino`, chọn đúng COM port và nhấn **Upload**. Mở Serial Monitor ở `115200 baud`; ESP32 sẽ in địa chỉ IP để dùng khi chạy laptop.

Sau khi upload sketch xong, bạn có thể rút ESP32 khỏi laptop và cấp nguồn ngoài/pin cho robot để test. ESP32 và laptop vẫn phải cùng mạng Wi-Fi. Nếu IP thay đổi sau khi cấp nguồn lại, cắm USB lại và mở Serial Monitor để xem IP mới.

## 💻 Cài đặt và chạy Laptop AI

### Yêu cầu

- Windows, Linux hoặc macOS
- Python 3.10 hoặc 3.11
- Webcam
- Microphone
- Internet lần đầu để tải model YOLOv8 và dùng Google Speech-to-Text

### Cài đặt

```bash
cd Laptop_AI
python -m venv venv
```

Windows:

```powershell
venv\Scripts\activate
```

Linux/macOS:

```bash
source venv/bin/activate
```

Cài dependencies:

```bash
pip install -r requirements.txt
```

Nếu PyAudio lỗi trên Windows:

```bash
pip install pipwin
pipwin install pyaudio
```

### Chạy chương trình

Kết nối ESP32:

```bash
python main.py --esp32-ip <ESP32_IP>
```

Ví dụ:

```bash
python main.py --esp32-ip 192.168.1.100
```

Chạy camera và AI không có robot:

```bash
python main.py --no-robot
```

Chọn camera khác hoặc bật debug:

```bash
python main.py --esp32-ip <ESP32_IP> --camera 1
python main.py --no-robot --debug
```

## ⏱️ Logic Focus và distraction detection

```mermaid
stateDiagram-v2
    [*] --> Sleep
    Sleep --> Ready: "Ready" / "Sẵn sàng"
    Ready --> Sleep: "Sleep" / "Đi ngủ"
    Ready --> Focus: P / "Focus" / "Pomodoro"
    Focus --> Sleep: "Sleep" / "Đi ngủ"
    Focus --> Alert: Điện thoại hoặc nhìn xuống đủ ngưỡng
    Alert --> Focus: Đặt điện thoại xuống
    Alert --> Sleep: "Sleep" / "Đi ngủ"
    Focus --> SeatWarning: Không thấy khuôn mặt ~1 giây
    SeatWarning --> Focus: Khuôn mặt xuất hiện lại
    Focus --> Ready: E / "Stop" / hết 30 phút
    Ready --> [*]: Q / ESC
```

- Khi mới cấp nguồn, ESP32 hiển thị mặt ngủ và không phát lời chào.
- Laptop gửi lệnh Sleep khi vừa kết nối để đồng bộ trạng thái nghỉ.
- Chỉ sau khi nghe `Ready` hoặc `Sẵn sàng`, Buddy mới chào và bắt đầu xử lý face tracking / Pomodoro / distraction detection.
- Khi nghe `Sleep` hoặc `Đi ngủ`, Buddy dừng motor, tắt alert/focus nếu có và quay về mặt ngủ.
- Ngoài Focus, anti-distraction detector không chạy và trạng thái cũ được reset.
- Khi bắt đầu Focus, các streak cũ được xóa.
- Điện thoại chỉ được cảnh báo trong Focus.
- Khi mất khuôn mặt liên tục khoảng 30 frame, laptop gửi `W` để ESP32 phát lời nhắc quay lại ghế.
- Lời nhắc chỉ phát một lần cho mỗi lần rời ghế; phải xuất hiện lại trước khi có thể phát lần tiếp theo.
- Motor face tracking bị tạm dừng trong Focus để tránh tạo xung đột với Pomodoro.
- Khi nhận `E`, lệnh Stop hoặc hết giờ, laptop và ESP32 cùng chuyển về Ready.

## 🎮 Điều khiển

| Phím | Tác động |
|---|---|
| `P` | Bắt đầu Pomodoro 30 phút |
| `E` | Kết thúc Pomodoro và về Ready |
| `F` | Bật/tắt Face Tracking ở trạng thái bình thường |
| `R` | Reset cảnh báo thủ công |
| `H` | Hiện/ẩn help overlay |
| `Q` / `ESC` | Thoát; nếu đang Focus sẽ gửi lệnh kết thúc tới ESP32 |

### Lệnh giọng nói

| Cụm từ | Tác động |
|---|---|
| `Ready`, `Sẵn sàng` | Đánh thức Buddy từ Sleep sang Ready |
| `Sleep`, `Đi ngủ` | Đưa Buddy về Sleep và dừng mọi hoạt động |
| `Tiến`, `Forward`, `Go forward`, `Move forward` | Tiến thẳng một đoạn ngắn |
| `Lùi`, `Backward`, `Go back`, `Move backward` | Lùi thẳng một đoạn ngắn |
| `Sang trái`, `Left`, `Move left`, `Turn left` | Xoay sang trái một đoạn ngắn |
| `Sang phải`, `Right`, `Move right`, `Turn right` | Xoay sang phải một đoạn ngắn |
| `Bắt đầu học`, `Focus`, `Pomodoro` | Bắt đầu Focus |
| `Dừng`, `Nghỉ`, `Stop` | Kết thúc Focus |

Các lệnh di chuyển bằng giọng nói được ưu tiên hơn face tracking. Ví dụ, nếu khuôn mặt đang lệch sang phải nhưng bạn nói `Tiến`, Buddy sẽ tiến trước; sau đó mới quay lại logic bám khuôn mặt.

## 📡 Giao thức TCP

ESP32 chạy TCP server tại port `8266`. Laptop gửi command dạng **một byte**.

| Byte | Ý nghĩa |
|---|---|
| `L` | Xoay trái; chỉ dùng khi không Focus |
| `R` | Xoay phải; chỉ dùng khi không Focus |
| `S` | Dừng motor |
| `F` | Tiến thẳng một đoạn ngắn |
| `B` | Lùi thẳng một đoạn ngắn |
| `A` | Bật cảnh báo điện thoại |
| `N` | Tắt cảnh báo điện thoại |
| `P` | Bắt đầu hoặc đồng bộ timer Focus |
| `E` | Kết thúc Focus |
| `W` | Phát lời nhắc quay lại ghế |
| `G` | Chào mừng |
| `H` | Hiện khuôn mặt vui |
| `Z` | Về trạng thái Sleep |

ESP32 có thể trả về các trạng thái như `FOCUS_STARTED`, `FOCUS_ENDED`, `POMODORO_COMPLETE`, `ALERT_CONFIRMED`, `SEAT_WARNING_PLAYED`, `SLEEP_SET` và `HB_OK`.

## 🧪 Checklist test nhanh

1. Upload sketch ESP32 và mở Serial Monitor để lấy IP.
2. Cấp nguồn lại cho robot; màn hình phải ở trạng thái ngủ.
3. Chạy laptop AI:

   ```bash
   python main.py --esp32-ip <ESP32_IP>
   ```

4. Nói `Ready` hoặc `Sẵn sàng`; Buddy phải thức và chào.
5. Test lần lượt `Tiến`, `Lùi`, `Sang trái`, `Sang phải`.
6. Nói `Sleep` hoặc `Đi ngủ`; Buddy phải dừng và quay lại trạng thái ngủ.
7. Nếu không nhận lệnh, xem terminal laptop dòng `[Speech] Recognized: ...` để biết Google STT nghe thành câu gì.

## 🧪 Troubleshooting

### ESP32 không kết nối Wi-Fi

- Kiểm tra SSID và password trong `config.h`.
- Đảm bảo router đang phát mạng 2.4 GHz.
- Xem Serial Monitor để biết lỗi kết nối.

### Laptop không kết nối ESP32

- Hai thiết bị phải cùng mạng Wi-Fi.
- Dùng đúng IP in trên Serial Monitor.
- Thử `ping <ESP32_IP>`.
- Kiểm tra firewall Windows và port `8266`.

### LCD không hiển thị đúng

- Kiểm tra CS, DC, RST, MOSI và SCLK.
- Kiểm tra đúng loại tab ST7735 trong `display_controller.cpp`.
- Nạp lại sketch sau khi thay đổi firmware.

### Không phát được audio

- Kiểm tra BCLK, LRC và DIN.
- Đảm bảo file là WAV PCM 16-bit mono 16 kHz.
- Upload lại toàn bộ thư mục `data/` bằng SPIFFS uploader.
- Kiểm tra đúng tên file, bao gồm cả chữ thường và phần mở rộng `.wav`.

### Không có cảnh báo quay lại ghế

- Đảm bảo file tồn tại tại `ESP32_Firmware/data/hay_tro_lai_ghe_ngoi.wav`.
- Upload lại SPIFFS, không chỉ upload sketch.
- Chức năng này chỉ chạy khi Pomodoro đang Focus.
- Khuôn mặt phải bị mất liên tục khoảng 1 giây để tránh cảnh báo giả do frame lỗi.

### Camera hoặc microphone không hoạt động

- Thử `--camera 1` hoặc `--camera 2`.
- Đóng Zoom, Teams hoặc ứng dụng đang chiếm webcam.
- Kiểm tra quyền Camera/Microphone trong hệ điều hành.
- Kiểm tra microphone và cài lại PyAudio nếu cần.

## 👥 Nhóm phát triển

> **Lazy Guys**  
> Các bạn sinh viên Trường Đại học Khoa học Tự nhiên TP. Hồ Chí Minh

**Thành viên**

- Phạm Cao Bằng
- Đinh Tiến Đạt
- Văn Phú Duy
