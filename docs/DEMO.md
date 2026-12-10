# Demo CMD 10 phút và Wireshark

## Chuẩn bị

Từ thư mục chứa README, cài `python -m pip install -r requirements.txt`.
Chuẩn bị tệp mẫu theo [hướng dẫn CMD](HUONG_DAN_TEST_CMD.md); dùng đúng
đường dẫn và tên tệp đã tạo. Chạy lệnh từ thư mục chứa `lanchat.py`.
Mở CMD thật trên Windows; dùng font hỗ trợ tiếng Việt và `chcp 65001`.
Đóng các phiên cũ đang dùng TCP 5001–5003 trước khi bắt đầu.

Chạy `run_debug_demo.bat`: Alice 5001, Bob 5002, Charlie 5003; rate gửi file
262144 B/s để nhìn được tiến độ và chat trong khoảng 8 giây của file 2 MiB.
Debug chỉ dùng để chứng minh mạng; khi demo giao diện gọn dùng `run_local_demo.bat`.

## Khởi động khi demo trên hai máy

Mục 7 của đề yêu cầu demo trên ít nhất hai máy. Các file demo local ở trên
chỉ dùng để tập trước. Để dùng lại kịch bản ba người bên dưới trên hai máy,
chạy Alice và Charlie ở máy A, Bob ở máy B; bỏ `--local`.

Ví dụ máy A có IPv4 192.168.1.10, mở hai CMD, mỗi cửa sổ chạy một lệnh:

```cmd
python -X utf8 lanchat.py --name Alice --ip 192.168.1.10 --port 5001 --debug --file-rate 262144
python -X utf8 lanchat.py --name Charlie --ip 192.168.1.10 --port 5003 --debug --file-rate 262144
```

Máy B có IPv4 192.168.1.11:

```cmd
python -X utf8 lanchat.py --name Bob --ip 192.168.1.11 --port 5002 --debug --file-rate 262144
```

Thay hai IP bằng địa chỉ thật từ `ipconfig`. Cả hai máy phải cho phép Python
nhận UDP 9999 và các cổng TCP đã chọn qua firewall. Dùng mạng cho phép các
thiết bị truy cập nhau. Trên mỗi cửa sổ, `/list` phải thấy đủ hai người còn lại
trước khi bắt đầu. Xem [kết quả rà soát và các lưu ý LAN](AUDIT.md).

File gửi phải có trên máy gửi; file nhận nằm trên chính máy nhận. Khi so
SHA-256, chạy lệnh hash ở từng máy, không dùng đường dẫn của máy kia.

## Kịch bản

| Thời gian | CMD / thao tác | Điều cần trình bày |
|---|---|---|
| 0:00–1:00 | Khởi động ba peer, mỗi cửa sổ `/help` | Process độc lập, tên/TCP/UDP/mode và thư mục nhận riêng |
| 1:00–2:00 | Không nhập gì, quan sát ít nhất 3 UDP SEND; cả ba `/list` | Presence background khoảng 3s, discovery không cần nhập IP, không tự thêm mình |
| 2:00–2:30 | Bob `/status away`, Alice `/list`; Bob `/status online` | Status truyền trong UDP, không spam online mỗi heartbeat |
| 2:30–3:30 | Alice `/chat Bob`; Bob `/list`, `/chat 1`; hai bên gửi tin tiếng Việt | TCP connect/OPEN thật, Unicode, nhiều tin liên tiếp đúng thứ tự |
| 3:30–4:00 | Alice gõ dở, đưa con trỏ sang trái; Bob gửi tin | Thông báo nằm trên prompt, draft/con trỏ còn đúng; hoàn tất dòng để gửi |
| 4:00–5:00 | Charlie `/chat Alice`, gửi hai tin; Alice `/list`, `/chat Charlie` | Unread tăng 2, mở ra đọc đúng thứ tự, unread về 0; quay lại Bob |
| 5:00–6:00 | Alice `/send sample.txt`, `/send empty.bin` | File text/rỗng lưu downloads của Bob, completion sau FILE_OK |
| 6:00–7:00 | Alice `/send sample.bin`; trong lúc đó hai bên gửi tin | Có % tiến độ, hai chiều chat và UDP heartbeat vẫn chạy; so SHA-256 |
| 7:00–7:30 | Alice gửi sample.txt lần nữa, thử `/send "My Report.txt"` | Trùng tên tạo `(1)`, giữ file gốc; path khoảng trắng hợp lệ |
| 7:30–8:30 | Dừng cưỡng bức Charlie, quan sát timestamp UDP RECV cuối/timeout | Offline sau khoảng 10s kể từ last_seen; không đồng nhất Away với Offline |
| 8:30–9:00 | Alice `/unknown`, `/chat 99`, `/send missing.bin` | Báo lỗi, không crash, trở lại prompt |
| 9:00–10:00 | Alice `/leave`, `/list`, reconnect Bob; `/quit` và Ctrl+C ở peer còn lại | Leave chỉ một chat, shutdown không treo; nêu kết quả test và giới hạn LAN |

Chỉ dừng cưỡng bức peer của demo. Có thể đóng process/window Charlie để thử
timeout; tránh kill Python theo tên vì có thể làm mất các phiên khác. Không kill
bên nhận lúc đang ghi file nếu muốn chứng minh cleanup bình thường.

CMD kiểm tra hash (file của lượt đầu; thay tên nếu file đã có từ trước):

```cmd
certutil -hashfile sample.bin SHA256
certutil -hashfile "downloads\127.0.0.1_5002\sample.bin" SHA256
```

## Đổi sang demo hai máy

Trên hai máy cùng LAN/Wi-Fi tin cậy, kiểm tra `ipconfig`, cấu hình quyền Python
trên Private network nếu cần. Mỗi máy mở CMD từ thư mục repo của chính máy:

```cmd
python -X utf8 lanchat.py --name Alice --port 5000 --debug --file-rate 262144
```

Máy còn lại thay tên Bob. Dùng cùng TCP 5000 là hợp lệ vì IP khác nhau. Nếu cần,
thêm `--ip IP-của-chính-máy --broadcast broadcast-của-subnet`. Chạy lại phần
discovery/status/chat/file/hash/timeout. Local multicast không phải bằng chứng
LAN broadcast. Đây là bước **MANUAL TEST REQUIRED**, chưa được thực hiện trên
hai máy vật lý trong đợt kiểm tra 25/11/2026.

## Capture Wireshark thật

1. Mở Wireshark trước khi chạy peer. Trên LAN chọn Wi-Fi/Ethernet chứa IPv4
   đang quảng bá. Trên Windows local chọn **Adapter for loopback traffic capture**
   do Npcap cung cấp. Tên adapter có thể khác giữa các bản cài; xem
   [hướng dẫn loopback chính thức](https://wiki.wireshark.org/CaptureSetup/loopback).
2. Capture, khởi động peer và chờ khoảng 10s. Lọc `udp.port == 9999`.
   LAN nhìn đích broadcast; local nhìn `ip.dst == 239.255.99.99` và nguồn 127.0.0.1.
   Xem UDP payload `HELLO|name|tcp_port|status`, port nguồn là ephemeral.
3. Để đo chu kỳ **một peer**, lọc thêm port nguồn UDP tìm thấy hoặc chuỗi tên:
   `udp.port == 9999 && udp contains "HELLO|Alice|"`. Quan sát Time/Delta time
   giữa các datagram Alice; không lấy khoảng giữa gói của Alice và Bob. Đổi
   status có thể tạo packet gửi ngay, nên đo giai đoạn không đổi status.
4. Khi Alice chọn Bob, lọc `tcp.port == 5002` trong local demo hoặc
   `tcp.port == 5000` trên hai máy. Tìm SYN, SYN-ACK, ACK theo cùng tcp.stream.
   `tcp.flags.syn == 1` giúp tìm SYN/SYN-ACK; ACK cuối cần xem stream đầy đủ.
5. Gửi chat, chọn **Follow → TCP Stream**. Payload gồm 4 byte big-endian header
   length, JSON OPEN/MSG UTF-8 và nội dung. TCP segment có thể chia/gộp frame;
   không đếm mỗi packet thành một tin. Filter `tcp.stream == N` (N lấy từ capture).
6. Gửi file: có TCP connection mới cùng listening port nhưng source port/stream
   khác. OPEN purpose=file, FILE metadata/size/hash, body thô, FIN phía sender,
   FILE_OK và đóng connection. Đối chiếu với một stream chat vẫn có MSG trong
   khoảng thời gian file đang truyền. Xem [protocol](PROTOCOL.md).
7. Lưu `.pcapng` và chụp màn hình packet thật cho báo cáo: UDP presence/chu kỳ,
   handshake TCP, MSG, FILE/FILE_OK. Ghi adapter/port/mode/ngày và lọc đã dùng.

Filter thường dùng:

```text
udp.port == 9999
udp.port == 9999 && ip.dst == 239.255.99.99
udp.port == 9999 && udp contains "HELLO|Alice|"
tcp.port == 5001 || tcp.port == 5002 || tcp.port == 5003
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.stream == N
```

`N` là placeholder cần thay bằng số stream thực tế. Cách dùng field SYN được
mô tả trong [Wireshark User's Guide](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkFindPacketSection.html).
Đợt này chưa tạo capture hoặc ảnh Wireshark; không dùng ảnh mô phỏng làm bằng chứng.
