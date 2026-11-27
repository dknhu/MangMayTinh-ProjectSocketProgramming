# Đối chiếu mã nguồn bản CMD

Bản hiện tại chỉ chạy CMD; không cần Tkinter. Danh sách hàm và dòng hiện tại
nằm trong evidence/source_inventory.json; manifest được thu cùng đợt kiểm thử.

| Cơ chế | Mã nguồn |
|---|---|
| Chạy ứng dụng | lanchat.py; src/cli.py: main, Console.run |
| Lệnh khởi động thay thế | src/main.py chuyển tiếp sang src.cli.main |
| Tạo dịch vụ, listener trước discovery, dừng đủ tài nguyên | src/application.py: Application |
| UDP khoảng 3 giây, trạng thái, timeout hơn 10 giây | src/discovery.py: DiscoveryService |
| Multicast loopback cho nhiều CMD cùng máy | src/discovery.py: LocalDiscovery |
| TCP bind/connect/accept và cổng nguồn tạm thời | src/chat.py: start_listener, _connect, _accept |
| Giữ kết nối chat, tin hai chiều, unread và lịch sử | src/chat.py: _send, _receive, select_peer, get_conversation |
| Đọc đúng phần mô tả và nội dung | src/protocol.py: read_header, recv_exact, recv_frame |
| Tránh đảo thứ tự khi thay kết nối trùng | src/chat.py: _register_session, _retire, _await_handover |
| Socket/luồng riêng cho tệp, SHA-256, xác nhận lưu | src/file_transfer.py: _start, _send, _receive |
| Tên an toàn, tránh ghi đè, xóa phần nhận dở khi xử lý lỗi | src/file_transfer.py: safe_filename, _publish, _receive |
| Giữ chữ và con trỏ khi tin đến | src/cli.py: Console.run, prompt_toolkit, patch_stdout |
| Gửi tin khi away tự đặt online, lỗi UDP không chặn việc xếp gửi TCP | src/cli.py: Console._command; src/discovery.py: set_status |
| Hỗ trợ TCP cho test file | tests/socket_helpers.py: FileListener; chỉ dùng trong test |

Các kiểm thử gồm Application, UDP, TCP chat, protocol, file, console và ba tiến
trình độc lập. Kết quả thực thi ở evidence/test_results.json và log cùng ngày.
Hai điểm chạy còn được thử khi cấm import Tkinter để xác nhận không phụ thuộc GUI.

TCP handshake do hệ điều hành thực hiện; OPEN là thông tin tầng ứng dụng.
TCP ACK không có nghĩa người dùng đã đọc; gửi đủ 100% chưa phải xác nhận đã lưu
tệp. Multicast local khác broadcast LAN. Đã có ảnh UDP broadcast, capture UDP
gốc và ảnh bắt tay TCP loopback; chưa nghiệm thu hai máy LAN.

Capture UDP được đọc bằng TShark: các gói 84728, 85017, 85405 có cùng nguồn
172.20.10.6:61026, đích 255.255.255.255:9999 và nội dung HELLO|Nhu|5001|online.
Hai khoảng gửi lần lượt 3.081993900 và 3.065704800 giây. Ảnh TCP có các gói
6893 (SYN), 6894 (SYN-ACK), 6895 (ACK) giữa cổng 51129 và 5002 trên 127.0.0.1.
Chưa có capture TCP riêng; số gói và Seq/Ack được đọc từ danh sách trong ảnh.
Phần chi tiết của gói cũ 1634 không được dùng để giải thích bắt tay và được
ẩn khi dàn trang bằng LaTeX. Tệp PNG và PCAPNG gốc không bị thay đổi.
Số liệu, phạm vi và SHA-256 các tệp nằm trong evidence/wireshark_verification.json.

Ghi chép và số liệu trước khi bỏ GUI nằm trong docs/archive/development-notes.zip
ở gốc dự án. Ba thành viên được giữ theo README; không suy ra MSSV hay giảng viên
từ những tệp người dùng đã nhận trong downloads/.
