# LAN Chat & File Sharing

Ứng dụng trò chuyện và gửi file trong mạng LAN, chạy bằng Command Prompt (CMD).
Các máy tự tìm thấy nhau qua UDP và kết nối trực tiếp bằng TCP để trao đổi tin
nhắn, file; không cần máy chủ trung tâm. Có thể chat với nhiều người, xem tin
chưa đọc, đổi trạng thái online/away và theo dõi tiến độ gửi file.

## Cấu trúc project

```text
LAN_Chat_Simplified/
├── src/                  Mã nguồn xử lý lệnh, chat, tìm người dùng và truyền file
├── tests/                Các bài kiểm thử tự động
├── downloads/            Nơi lưu file nhận, tự tạo khi nhận file lần đầu
├── docs/                 Hướng dẫn chi tiết và tài liệu thiết kế
├── report/               Báo cáo PDF, nguồn LaTeX và hình minh chứng
├── lanchat.py            File dùng để khởi động chương trình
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
