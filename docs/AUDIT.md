# Rà soát theo đề gốc — 27/11/2026

Đã đọc đủ 5 trang `LAN_Chat_Socket_Project.docx.pdf` và toàn bộ
`udp_broadcast_demo.py` do người dùng cung cấp. File mẫu dùng để đối chiếu,
không bắt buộc ứng dụng phải nhập lại mã của thầy.

**Kết luận:** chức năng chính đã đạt trong các phép thử bên dưới. Chưa nghiệm
thu trên hai máy vật lý, nên chưa thể xác nhận hoàn thành toàn bộ phần nộp.
Đề cho phép nhiều chương trình trên một máy, nhưng mục 7 vẫn yêu cầu demo
10 phút trên ít nhất hai máy.

## Đối chiếu yêu cầu

| Yêu cầu trong đề | Mã thực hiện | Kết quả |
|---|---|---|
| 3.1 UDP broadcast khoảng 3 giây, danh sách và timeout 10 giây | `src/discovery.py`: `_open_sockets`, `_send_presence`, `_accept_presence`, `_expire_peers` | Đạt trên một máy, có thử broadcast thật ngoài sandbox |
| 3.2 online/away gửi qua UDP và hiện trong danh sách | `DiscoveryService.set_status`; `src/cli.py`: `process_event`, `list_peers` | Đạt; khi chủ động gửi tin thì away tự về online |
| 3.3 chat hai chiều, nhiều người, thông báo tin chưa đọc | `src/chat.py`: `select_peer`, `_connect`, `_receive`; `Console._conversation` | Đạt, ba tiến trình độc lập |
| 3.4 gửi file có %, lưu downloads, chat vẫn hoạt động | `src/file_transfer.py`: `_start`, `_send`, `_receive`, `_publish` | Đạt; kiểm tra SHA-256, tên trùng và lỗi nhận dở |
| 4.1 đủ các lệnh | `src/cli.py`: `HELP`, `_command` | Đạt; chọn theo tên/số và xử lý lệnh sai |
| 4.3 giữ dòng nhập khi có tin đến | `Console.run`: `PromptSession`, `patch_stdout` | Đạt trong console Windows thật, không chỉ test buffer giả |
| 5.1 xử lý nền, chia sẻ dữ liệu có khóa | Khóa trong discovery/chat/console/file và các luồng nền | Đạt; phát và nhận UDP dùng chung một luồng với timeout nhận ngắn |
| 5.2 tự thiết kế giao thức, đọc đủ byte | `src/protocol.py`: `send_header`, `read_header`, `recv_exact` | Đạt: 4 byte độ dài + JSON + nội dung. Định dạng TCP trong đề chỉ là ví dụ |
| 5.3 lỗi kết nối, thiếu file, ngắt truyền, lệnh sai | Các nhánh xử lý lỗi trong chat/file/CLI | Đạt các tình huống đã thử; tiếp tục nhận lệnh |
| 7.1 source và README cài/chạy/test | `README.md`, `requirements.txt`, các file `.bat` | Đủ; bổ sung rõ lệnh chạy test |
| 7.2 báo cáo 5–10 trang, kiến trúc/luồng/giao thức/khó khăn | `report/report.pdf` | Đạt: 10 trang tổng, 8 trang nội dung và tham khảo |
| 7.3 ảnh Wireshark UDP broadcast và bắt tay TCP, giải thích ngắn | Hai ảnh Wireshark và Chương 6 | Đã có; TCP là loopback, không phải hai máy |
| 7.4 demo 10 phút trên ít nhất hai máy | Cần hai thiết bị và mạng thực | Chưa thực hiện |

Không quy đổi thành điểm số dự đoán. Chất lượng demo và phần giải thích khi
bảo vệ còn phụ thuộc phần trình bày của nhóm.

Riêng mốc 1 ở mục 6 yêu cầu demo TCP echo client/server và UDP send/receive.
Chưa thấy cặp chương trình TCP echo riêng trong project hoặc bản lưu trữ;
không coi chat hai chiều là bằng chứng đã nộp mốc echo. Các mốc chức năng 2–5
đã có trong ứng dụng, nhưng checkpoint hai máy ở mốc 2 vẫn chưa được nghiệm thu.

## Kết quả kiểm thử

- **78/78 test đạt**, chạy lại trong 31,831 giây. Ba tiến trình local dùng socket
  thật; chu kỳ UDP 3,007–3,100 giây, offline sau 10,037 giây.
- **LAN broadcast tự động ngoài sandbox:** ba tiến trình với IP Wi-Fi
  `192.168.120.71`, không có `--local`, cùng cổng UDP thử 63605, đích
  `255.255.255.255`. Các peer tự tìm nhau; không chèn danh sách hoặc gói HELLO.
  Dùng cổng thử vì UDP 9999 đang được các chương trình khác sử dụng.
- Trên cấu hình LAN đó: chat tiếng Việt hai chiều, away/online qua broadcast,
  tin chưa đọc, gửi file 2 MiB khi vẫn chat, `/leave` không ngắt file, reconnect,
  peer bị tắt đột ngột, xóa file nhận dở và `/quit` đều đạt.
  Chu kỳ broadcast 3,028–3,081 giây; timeout sau 10,076 giây từ lần thấy cuối.
- **Console Windows thật:** tạo console riêng ở chế độ ẩn, nhập phím qua Win32,
  nhận tin TCP lúc đang gõ rồi đọc lại màn hình. Dòng `> dang go tin nhan`
  được giữ; con trỏ vẫn ở cột 14, thông báo được chèn phía trên. Gõ tiếp `!`
  rồi Enter, bên kia nhận đúng `dang go tin !nhan`. Ctrl+C thoát với mã 0.
- **File mẫu của thầy:** dùng chính `make_socket()`, chỉ đổi PORT trong bộ nhớ
  sang cổng thử để tránh phiên đang chạy. Broadcast toàn mạng, broadcast subnet
  và loopback đều tới cả ba bộ nhận ngoài sandbox. Cách mở socket của dự án
  cho cùng kết quả. File của thầy không bị sửa.

Phép thử ban đầu trong sandbox không nhận lại broadcast. Cùng phép thử ngoài
sandbox đã nhận đủ, nên không dùng kết quả trong sandbox để kết luận LAN lỗi.
Môi trường công cụ đặt `TERM=dumb`, khiến thư viện chủ động bỏ vẽ lại dòng nhập;
phép thử console thật bỏ biến này trong tiến trình thử như CMD Windows thông
thường. Không thay cấu hình hệ thống hoặc firewall.

`--local` vẫn dùng multicast loopback. **Chế độ LAN dùng broadcast** đúng yêu
cầu. UDP nhận bind mọi interface và đặt SO_REUSEADDR trước bind; UDP phát bật
SO_BROADCAST. Cổng nguồn UDP tạm khác cổng 9999 trong mẫu của thầy, nhưng cổng
đích cố định và định dạng HELLO giống nhau, không trái yêu cầu đề.
SO_REUSEPORT chỉ được thầy bật khi nền tảng hỗ trợ; trên Windows không cần nó.

## Các điểm cần lưu ý trước demo hai máy

1. Hai máy phải truy cập được nhau. Cùng tên Wi-Fi chưa đủ nếu mạng khách hoặc
   bộ phát bật cô lập thiết bị. Chương trình không thể vượt qua việc mạng chặn peer.
2. Cho phép Python nhận kết nối trên đúng hồ sơ Windows Firewall đang dùng,
   với UDP 9999 và TCP port đã chọn. Máy rà soát đang ở hồ sơ Public, firewall
   bật và chặn inbound mặc định; chưa thay đổi quy tắc.
3. Có VPN/nhiều card mạng thì chỉ định `--ip` là IPv4 của **chính máy đang chạy**.
   `lan_ip()` chọn theo route mặc định, có thể chọn card khác mạng demo.
   `run_lan.bat` hiện chưa có ô nhập IP; dùng lệnh bên dưới khi cần.
4. Thư mục nhận phải ghi được và hỗ trợ hard link, ví dụ NTFS. Cách lưu dùng
   `os.link`; chạy từ USB exFAT/FAT32 có thể báo lỗi lưu file. Có thể thêm
   `--downloads "C:\LANChatDownloads"` để nhận vào ổ phù hợp.
5. Dọn file dở chỉ hoạt động khi tiến trình nhận còn chạy để xử lý lỗi.
   Tắt cưỡng bức chính tiến trình nhận có thể để lại `.part`.

Ví dụ hai máy có IP 192.168.1.10 và 192.168.1.11 trên cùng mạng:

```cmd
REM May A: IPv4 cua may A
python -X utf8 lanchat.py --name Nhu --ip 192.168.1.10 --port 5000
```

```cmd
REM May B: IPv4 cua may B
python -X utf8 lanchat.py --name Tri --ip 192.168.1.11 --port 5000
```

IP trên chỉ minh họa; dùng `ipconfig` để lấy địa chỉ thật. Đợi vài giây,
nhập `/list`, rồi `/chat Tri` ở A và `/chat Nhu` ở B. Thử chat hai chiều,
gửi file rồi so nội dung/hash, tắt một peer để quan sát timeout.
Nếu cần `--broadcast`, tính theo subnet mask thật; không lấy cố định đuôi
`.255` cho mọi loại mạng.

## Phạm vi kết luận và bằng chứng

Các phép thử trên một máy, kể cả dùng IP Wi-Fi thật, **không kiểm tra** đường
đi qua access point tới thiết bị thứ hai, firewall của máy kia hoặc mạng trong
buổi demo. Chưa phát hiện lỗi chức năng trong các phép thử đã hoàn tất; vẫn
chưa đủ bằng chứng để cam kết chạy được trên mọi LAN.

Kết quả: [requirements_audit.json](../report/evidence/requirements_audit.json).
Log và mã kiểm thử bổ sung: [requirements-audit.zip](../report/evidence/requirements-audit.zip).
Không sửa logic ứng dụng, không đổi firewall, không tắt các phiên có sẵn.

Các lần rà soát cũ và GUI được giữ trong
[development-notes.zip](archive/development-notes.zip).
