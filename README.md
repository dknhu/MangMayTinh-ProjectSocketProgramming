# LAN Chat & File Sharing

Ứng dụng trò chuyện và gửi file trong mạng LAN, chạy bằng CMD hoặc GUI desktop.
Các máy tự tìm thấy nhau qua UDP và kết nối trực tiếp bằng TCP để trao đổi tin
nhắn, file; không cần máy chủ trung tâm. Có thể chat với nhiều người, xem tin
chưa đọc, đổi trạng thái online/away và theo dõi tiến độ gửi file.

## Giao diện desktop — Ombre

Chạy `python -X utf8 lanchat_gui.py` hoặc mở `run_gui.bat` trên Windows.
GUI dùng Tkinter đi kèm bản cài Python chính thức, không thêm thư viện giao diện.
CLI và các batch cũ vẫn hoạt động độc lập.

Nhập tên, chọn **LAN** (nhiều máy cùng mạng) hoặc **Local** (nhiều cửa sổ cùng
máy), rồi chọn cổng TCP. Mỗi cửa sổ Local phải dùng một cổng TCP khác nhau,
cùng cổng UDP. Mục nâng cao có IPv4, broadcast, UDP, thư mục tải xuống, giới hạn
byte/giây và debug. Nếu khởi động thất bại, lỗi xuất hiện ngay trên form để sửa
và thử lại.

* Chọn người theo tên **và IP:cổng**; tìm kiếm bằng ô bên trái. Online/away và
  unread lấy từ backend. Người offline vẫn giữ lịch sử/bản nháp trong phiên.
* Enter gửi, Shift+Enter xuống dòng; Ctrl+L tìm người, Ctrl+O gửi file, F1 trợ giúp.
  Mỗi người có bản nháp riêng; tin đến không thay composer hoặc lấy mất focus.
* Light/Dark bằng nút ☾/☀. Chỉ theme và tùy chọn giảm chuyển động được lưu ở
  `%LOCALAPPDATA%\LanChat\ui.json`; không lưu tin nhắn hay bản nháp xuống đĩa.
* Tin gửi lỗi có thể bấm **Khôi phục bản nháp**, hoặc Ctrl+R. Kiểm tra với người
  nhận trước khi gửi lại: “đã gửi qua TCP” không phải xác nhận đã đọc.
* Mở bảng File để xem tiến độ, kết quả và hủy lượt đang chạy; chọn **Chi tiết file**
  để xem đường dẫn đầy đủ, SHA-256 hoặc lỗi. 100% byte chưa phải hoàn tất cho tới
  khi bên gửi nhận xác nhận FILE_OK. Khi thoát trong lúc truyền, có thể tiếp tục
  truyền hoặc dừng và thoát.
* Typing từ xa **chưa bật**: Protocol v1 cũ không có thương lượng capability an
  toàn. Không có hiệu ứng giả. Thiết kế follow-up nằm trong [GUI.md](docs/GUI.md).

GUI ↔ GUI, GUI ↔ CLI dùng cùng backend TCP/UDP. Để kiểm tra trực quan hai peer
thật trên máy, chạy `python -B -X utf8 tests/gui_walkthrough.py` (nội dung demo
được gửi bằng TCP thật, file nằm trong thư mục tạm). Xem [kiến trúc và kiểm chứng
GUI](docs/GUI.md), [Light](docs/gui-evidence/light.jpg), [Dark](docs/gui-evidence/dark.jpg).

## Cấu trúc project

```text
LAN_Chat_Simplified/
├── src/                  Mã nguồn xử lý lệnh, chat, tìm người dùng và truyền file
├── tests/                Các bài kiểm thử tự động
├── downloads/            Nơi lưu file nhận, tự tạo khi nhận file lần đầu
├── docs/                 Hướng dẫn chi tiết và tài liệu thiết kế
├── report/               Báo cáo PDF, nguồn LaTeX và hình minh chứng
├── lanchat.py            File dùng để khởi động chương trình
├── lanchat_gui.py        Khởi động GUI desktop Ombre (Tkinter)
├── run_gui.bat           Mở GUI trên Windows
├── requirements.txt      Danh sách thư viện cần cài
├── run_local_demo.bat    Mở 3 CMD để thử trên cùng một máy
├── run_lan.bat           Chạy trong LAN, nhập tên và cấu hình kết nối
├── run_debug_demo.bat    Mở demo có log mạng và giới hạn tốc độ gửi file
└── run_tests.bat         Chạy toàn bộ kiểm thử tự động
```

## Cách sử dụng

**1. Cài thư viện**

Cài Python, mở CMD tại thư mục chứa `lanchat.py`, rồi chạy:

```cmd
chcp 65001
python -m pip install -r requirements.txt
```

**2. Khởi động**

Thử trên **một máy**: mở hai CMD, chạy mỗi lệnh ở một cửa sổ:

```cmd
python -X utf8 lanchat.py --name Nhu --port 5001 --local
python -X utf8 lanchat.py --name Minh --port 5002 --local
```

Tên có thể đổi tùy ý; mỗi cửa sổ trên cùng máy cần một cổng khác nhau.
Hoặc chạy `run_local_demo.bat` để mở sẵn Alice, Bob, Charlie và tự nhập lệnh.

Chạy trên **hai máy cùng LAN**: mỗi máy chạy `run_lan.bat`, nhập tên riêng;
nhấn Enter để dùng cổng 5000 và địa chỉ broadcast mặc định. Cho phép Python
qua Windows Firewall trên mạng đang dùng. Không dùng `--local` khi chạy LAN.

**3. Nhập lệnh trong chương trình**

Chờ vài giây, nhập `/list` để xem người dùng rồi chọn người muốn chat.

| Lệnh / thao tác | Công dụng |
|---|---|
| `/help` | Xem hướng dẫn các lệnh |
| `/list` | Xem người dùng, địa chỉ, trạng thái và số tin chưa đọc |
| `/chat Minh` hoặc `/chat 1` | Chọn người theo tên hoặc số trong danh sách |
| Nhập tin nhắn rồi Enter | Gửi cho người đang chọn |
| `/status away` hoặc `/status online` | Đổi trạng thái |
| `/send README.md` | Gửi file cho người đang chọn |
| `/send "C:\Tai lieu\Bao cao.pdf"` | Gửi file bằng đường dẫn; dùng ngoặc kép nếu có khoảng trắng |
| `/leave` | Đóng cuộc chat hiện tại, vẫn giữ chương trình chạy |
| `/quit` hoặc Ctrl+C | Thoát chương trình |

Nếu trùng tên, dùng `/chat IP:cổng`, ví dụ `/chat 127.0.0.1:5002`.
Đang away mà gửi tin nhắn hợp lệ thì tự chuyển lại online.

File nhận được lưu trong `downloads/<IP>_<cổng TCP của bên nhận>/`, ví dụ
`downloads/127.0.0.1_5002/`. File trùng tên được thêm số để tránh ghi đè.
Lịch sử chat chỉ giữ trong lúc chương trình chạy.

Kiểm thử tự động: nhập `run_tests.bat` trong CMD tại thư mục project.
