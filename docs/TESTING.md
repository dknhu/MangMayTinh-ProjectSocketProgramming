# Kiểm thử bản CMD

Chạy từ thư mục chứa lanchat.py:

```cmd
run_tests.bat
```

Hoặc:

```cmd
python -B -X utf8 -m unittest discover -s tests -v
```

Chỉ ghi PASS sau khi thấy kết quả OK và mã thoát 0. Bộ kiểm thử không cần
Tkinter hay desktop session. Kết quả mới nhất ở
[test_results.json](../report/evidence/test_results.json), log chi tiết ở
[tests_20261127.log](../report/evidence/tests_20261127.log).

## Phạm vi tự động

| Nhóm | Nội dung |
|---|---|
| Application | Khởi động, lỗi cổng/UDP, dừng đủ dịch vụ, chat/file qua IP đã cấu hình |
| Discovery | Cú pháp, trạng thái, timeout, lỗi socket, retry và UDP/TCP cục bộ |
| Chat | Tiếng Việt, nhiều phiên, thứ tự tin, unread, rời chat và kết nối thất bại |
| File | Văn bản/nhị phân/rỗng, tiến độ, SHA-256, trùng tên, ngắt/hủy/timeout và dọn file dở |
| Protocol | Dữ liệu chia nhỏ/gộp, đọc đủ byte, EOF, header lỗi và giới hạn kích thước |
| Console | Lệnh sai, đường dẫn, đổi người chat, giữ chữ/con trỏ, gửi tin khi away tự trở online |
| Tiến trình độc lập | Ba chương trình tự tìm nhau, chat cùng lúc truyền file và timeout thật |

Hai điểm chạy lanchat.py và python -m src.main còn được thử khi chặn mọi
import Tkinter. FileListener trong tests/socket_helpers.py chỉ hỗ trợ test
truyền file, không có dữ liệu chat mô phỏng và không nằm trong src/.

Trạng thái còn được kiểm tra qua UDP thật: chỉ nhận tin hoặc nhập lệnh không
làm mất away; gửi tin hợp lệ khiến các peer khác thấy online. Lỗi cập nhật
presence không chặn chat TCP và không báo online giả.

## Cần kiểm tra trực tiếp

Các test cục bộ dùng socket thật nhưng không thay thế nghiệm thu trên hai máy:

- Hai máy LAN tìm thấy nhau bằng UDP broadcast, cập nhật online/away và timeout.
- Chat tiếng Việt hai chiều, unread từ người thứ ba, rời rồi kết nối lại.
- Gửi tệp vài MiB và chat trong lúc truyền; so SHA-256 nguồn và đích.
- Quan sát CMD khi đang gõ giữa dòng: tin đến phía trên, chữ và con trỏ còn nguyên.
- Chụp Wireshark UDP broadcast và TCP SYN/SYN-ACK/ACK cùng một kết nối.

Hướng dẫn thao tác và kịch bản quay ở [HUONG_DAN_TEST_CMD](HUONG_DAN_TEST_CMD.md),
capture ở [DEMO](DEMO.md). Probe LAN lịch sử chưa nhận lại broadcast; chưa được
gộp thành kết quả PASS hai máy. Các ghi chép cũ ở [AUDIT](AUDIT.md).
