# Kiến trúc hệ thống

## Các thành phần

Ứng dụng dùng mô hình ngang hàng. Mỗi nút vừa lắng nghe TCP, vừa có thể chủ động
kết nối đến người khác. Không có máy chủ chat trung tâm.

| File | Công việc |
|---|---|
| `lanchat.py`, `src/cli.py` | Nhập lệnh và hiển thị trên CMD |
| `src/application.py` | Tạo dịch vụ, nối sự kiện và khởi động/dừng |
| `src/main.py` | Lệnh khởi động CMD thay thế cho `lanchat.py` |
| `src/discovery.py` | Tìm người dùng, trạng thái và timeout bằng UDP |
| `src/chat.py` | Kết nối TCP, gửi nhận tin, lịch sử và tin chưa đọc |
| `src/protocol.py` | Định dạng bản tin và đọc đúng độ dài |
| `src/file_transfer.py` | Gửi nhận tệp, kiểm tra toàn vẹn và lưu an toàn |

Phần nhập lệnh và hiển thị được tách khỏi xử lý mạng. Console là nơi duy nhất
đọc hàng đợi sự kiện để in tin nhắn và thông báo.

## Luồng hoạt động

1. Mở TCP listener trước, sau đó gửi thông báo UDP.
2. Mỗi nút gửi tên, cổng TCP và trạng thái khoảng 3 giây một lần.
3. Bên nhận lấy IP nguồn, cập nhật danh sách và thời điểm nhận gần nhất.
4. Người dùng chọn đối tác; chương trình tạo hoặc dùng lại kết nối TCP.
5. Tin từ người đang chọn được hiển thị; tin của người khác tăng số chưa đọc.
6. Mỗi lần gửi tệp có kết nối TCP riêng, không chặn đường truyền chat.
7. Quá 10 giây không nhận UDP thì loại nút khỏi danh sách hiện diện.

## Chế độ mạng

| Cách chạy | Tìm người dùng | Chat và tệp |
|---|---|---|
| CMD LAN | UDP broadcast, mặc định cổng 9999 | TCP trực tiếp qua IP LAN |
| CMD `--local` | Multicast 239.255.99.99 trên loopback, TTL 0 | TCP 127.0.0.1, khác cổng |

Bản hiện tại chỉ có CMD. Các bản demo cửa sổ cũ được lưu trong
`archive/development-notes.zip`.

## Luồng nền và dữ liệu chung

- Luồng chính đọc lệnh từ bàn phím.
- Một luồng UDP làm cả gửi định kỳ, nhận gói, timeout và thử mở lại khi lỗi.
- Các luồng TCP nhận kết nối, gửi và nhận tin; mỗi socket có một nơi đọc.
- Mỗi lượt truyền tệp có luồng và socket riêng.
- Sự kiện đi qua hàng đợi; khóa bảo vệ danh sách, lịch sử và dữ liệu dùng chung.

CMD dùng thư viện hỗ trợ hiển thị phía
trên dòng nhập, giữ chữ và con trỏ đang gõ. Khi thay kết nối chat trùng nhau,
chương trình xử lý hết tin cũ trước khi gửi trên kết nối được giữ lại.

Chi tiết dữ liệu trong [PROTOCOL](PROTOCOL.md), hướng dẫn chạy ở
[README](../README.md), kiểm thử ở [TESTING](TESTING.md).
