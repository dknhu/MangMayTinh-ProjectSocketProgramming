# Quy ước giao tiếp v1

> Cập nhật 25/11/2026: UDP/chat/file đã tích hợp. Framing v1 và FILE không đổi;
> CLI dùng lại các service. Local CMD thêm multicast loopback, chuyển session
> chat thêm BYE retire/drained để giữ thứ tự (mô tả bên dưới).

Tài liệu mô tả giao thức của ứng dụng CMD. Lịch sử phân công
và bàn giao được lưu trong `archive/development-notes.zip`.

## 1. Peer và UDP

Peer là bản chụp dictionary, không chia sẻ dictionary đang bị worker sửa:

```python
{"peer_id": "192.168.1.10:5000", "name": "Quan", "ip": "192.168.1.10",
 "tcp_port": 5000, "status": "online", "last_seen": 12345.0}
```

- Chỉ IPv4; `peer_id = IP:TCP_port`, không dùng tên hay TCP source port tạm.
- Discovery sở hữu peer list; `last_seen` là `time.monotonic()` tại máy nhận.
- UDP port **9999**, presence UTF-8 `HELLO|name|tcp_port|status`.
- LAN gửi tới broadcast cấu hình được (mặc định 255.255.255.255). CMD `--local`
  dùng multicast 239.255.99.99 qua interface 127.0.0.1, TTL 0, chung UDP port;
  IP vẫn lấy từ nguồn datagram. Không sử dụng chung application state.
- Tên 1–64 byte UTF-8, không chứa `|`, ký tự điều khiển hoặc xuống dòng.
- Datagram tối đa 512 byte; port số nguyên 1–65535; status `online` hoặc `away`.
- Broadcast mỗi **3 giây**, gửi ngay lúc khởi động/đổi status; xóa sau **10 giây** im lặng.
- CMD đang away sẽ tự đặt online khi chấp nhận một tin nhắn gửi đi, rồi quảng bá
  trạng thái mới. Nhận tin hoặc chỉ đổi người chat không làm thay đổi trạng thái.
  Lỗi cập nhật UDP được báo riêng, không ngăn việc xếp gửi tin nhắn qua TCP.
- IP lấy từ nguồn `recvfrom`, TCP port lấy từ presence, không lấy UDP source port.
- TCP mặc định **5000**, cấu hình được; nhiều instance cùng máy dùng port khác.
- TCP listener chạy trước khi quảng bá. Hai máy khác nhau có thể cùng port 5000.
- Bỏ qua endpoint của mình; tên trùng được phép. Away vẫn đang hiện diện.
- Timeout UDP không tự đóng mọi TCP/file còn tốt. Restart cùng endpoint giữ
  cùng khóa lịch sử trong phiên chạy của máy bên kia.

## 2. Framing TCP (đã triển khai)

```text
[4 byte unsigned big-endian: H][H byte JSON UTF-8][payload_length byte payload]
```

`H` đếm byte JSON đã mã hóa UTF-8, không phải số ký tự; 1–16384 byte.
Mỗi header có `version:1`, `type`, `payload_length` (số nguyên, không nhận bool).
Từ chối khóa trùng, UTF-8/JSON/type/version/length sai. MSG tối đa 65536 byte.
FILE tối đa **1 GiB**, máy nhận có thể cấu hình thấp hơn. Frame điều khiển
OPEN/FILE_OK/ERROR/BYE có payload_length=0.

`read_header()`/`recv_exact()` luôn đọc đúng ranh giới, không đọc dư. Không bọc
socket bằng `makefile()` hoặc bộ đọc buffer rồi chỉ bàn giao socket.
Không giả định một recv là một message. `Hello Minh` dài 10 byte; `Chào` dài 5 byte:

```python
send_frame(sock, {"type": "MSG"}, "Chào".encode("utf-8"))
```

## 3. OPEN và sở hữu socket

Một TCP listening port chung cho chat/file. Mỗi lượt FILE mở **một kết nối mới**.
Frame đầu luôn là OPEN:

```json
{"version":1,"type":"OPEN","payload_length":0,"purpose":"file","peer_id":"192.168.1.10:5000","name":"Quan","tcp_port":5000,"transfer_id":"8f9c4303-7f9e-4ed5-84ea-09b5d354fb59"}
```

Chat dùng purpose="chat", không cần transfer_id. FILE dùng UUID chuẩn, duy nhất
trong lượt đang chạy. Receiver kiểm tra peer_id khớp IP nguồn kết nối và tcp_port
trong OPEN. Endpoint identity không phải xác thực người dùng.

TCP listener nhận kết nối rồi đọc OPEN trong worker. Deadline tuyệt đối là **3 giây
tính từ accept**, áp dụng chung cho 4 byte độ dài, JSON header và payload rỗng.
Mỗi recv dùng thời gian còn lại; gửi nhỏ giọt không gia hạn deadline. Adapter
trong chat.py dùng lại recv_frame, không buffer hoặc đọc dư sang frame kế tiếp.

Tối đa **16 worker nhận OPEN đồng thời** (MAX_HANDSHAKES trong chat.py, độc lập
max_transfers của file manager). Hết slot thì đóng ngay kết nối mới, không tạo
worker/hàng đợi chờ slot. OPEN xong, sai, thiếu byte hoặc hết hạn đều trả slot.
Socket đã phân loại bỏ timeout OPEN; file manager đặt timeout file riêng.
Dùng recv_frame lấy OPEN/payload rỗng và phân loại purpose:

- chat: chat.py độc quyền đọc/đóng socket, tuần tự hóa ghi frame bằng lock.
- file: gọi `files.receive_file(conn, opening, source_ip)`. Sau lời gọi, manager
  sở hữu/đóng socket, **kể cả khi từ chối/báo lỗi**. Chat không recv/close lần nữa.
- OPEN sai: listener báo lỗi cục bộ và đóng riêng connection.

Không đặt `with conn:` quanh lời gọi bàn giao bất đồng bộ. Không giữ socket FILE
trong danh sách socket chat để rời chat vô tình đóng lượt truyền.

## 4. FILE và hoàn tất

Sau OPEN, gửi header FILE rồi stream dữ liệu nhị phân thô:

```json
{"version":1,"type":"FILE","payload_length":3,"transfer_id":"8f9c4303-7f9e-4ed5-84ea-09b5d354fb59","filename":"hello.txt","sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}
```

Payload ví dụ là 3 byte `abc`, không JSON/base64 hay split theo dấu |.
Sender tính hash trong worker trước khi connect rồi đọc lại để stream, kiểm tra
thay đổi size/mtime nguồn; receiver tự tính SHA-256 khi ghi.

1. Receiver kiểm tra header/tên/size/hash, tạo `.lan-*.part` trong downloads/.
2. Nhận/ghi khối tối đa 64 KiB, giới hạn recv theo số byte còn lại.
3. Sender gửi body rồi `shutdown(SHUT_WR)` (half-close), vẫn đọc được xác nhận.
4. Receiver đợi EOF phía ghi; byte dư, thiếu byte, timeout, hash sai đều là lỗi.
5. Receiver flush/fsync/đóng file, xuất bản tên cuối, trả FILE_OK:

```json
{"version":1,"type":"FILE_OK","payload_length":0,"transfer_id":"8f9c4303-7f9e-4ed5-84ea-09b5d354fb59","size":3,"sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","saved_as":"hello.txt"}
```

Sender chỉ hoàn tất khi FILE_OK khớp transfer_id/size/hash. 100% byte gửi là
**chờ xác nhận**. ACK mất sau khi file đã lưu: receiver giữ file/báo cảnh báo;
sender báo lỗi/chưa xác nhận, không tự gửi lại.

Receiver báo lỗi bằng ERROR rồi đóng connection:

```json
{"version":1,"type":"ERROR","payload_length":0,"transfer_id":"8f9c4303-7f9e-4ed5-84ea-09b5d354fb59","message":"SHA-256 không khớp"}
```

Timeout mặc định 15 giây cho mỗi thao tác socket; tối đa 8 lượt đồng thời (cấu hình
được). File 0 byte vẫn OPEN/FILE, half-close, kiểm tra hash rỗng và FILE_OK;
progress 0% tới khi hoàn tất thì 100%, không chia 0. Progress tối đa khoảng
10 event/giây/lượt cộng các mốc bắt đầu/kết thúc.

## 5. Lưu file, trùng tên, hủy, dừng

- Mặc định `downloads/` trong repo, không phụ thuộc cwd.
- Tên tối đa 240 byte UTF-8; từ chối tên rỗng/đường dẫn, .., ký tự điều khiển,
  tên thiết bị Windows, tên kết thúc bằng dấu chấm/khoảng trắng.
- Trùng tên thành `report (1).pdf`…; không ghi đè file cũ.
- Xuất bản file hoàn chỉnh bằng hard link cùng thư mục (NTFS/ext4 hỗ trợ), sau
  đó xóa `.part`; không ghi đè kể cả hai lượt kết thúc đồng thời.
- Lỗi trước khi lưu hoàn chỉnh: đóng/xóa `.part`; báo thêm lỗi nếu xóa thất bại.
- Hủy đặt tín hiệu dừng/đóng socket; không xóa file đã xuất bản hoàn chỉnh.
- Rời chat không hủy file. Stop ngừng việc mới/hủy/đóng socket/chờ worker tối đa
  5 giây; timeout báo rõ. Khi thoát, đóng socket để đánh thức các thao tác đang chờ.

## 6. Chat và lịch sử

- MSG payload UTF-8, nhận đủ byte rồi decode. BYE chỉ rời một phiên chat.
- Chat sở hữu history/unread trong bộ nhớ; Console hiển thị bản chụp từ phần chat.
- History và mỗi snapshot giữ tối đa **500 tin gần nhất mỗi peer**, gồm cả tin
  gửi/nhận/lỗi. Thêm tin thứ 501 loại tin cũ nhất. Kết quả gửi về muộn chỉ cập
  nhật object tin đó; không chèn lại tin đã bị loại.
- Unread đếm mọi tin đến chưa đọc kể từ lần mở hội thoại gần nhất, kể cả tin đã
  bị loại khỏi history. Vì vậy unread có thể lớn hơn 500; chọn peer reset về 0.
- `select_peer(id)`/`select_peer(None)` đổi active peer. Cùng lock với xử lý tin
  đến, đặt active và reset unread của peer được chọn.
- Mọi thay đổi history/unread phát snapshot `conversation`, revision tăng theo
  từng peer (gửi/nhận/đánh dấu đọc dùng cùng bộ đếm). Không phát snapshot cũ với revision mới.
- Tin của active peer unread=0, peer khác tăng unread; lịch sử theo phiên chạy.
- Lỗi gửi cập nhật message state="failed", phát operation_failed.
- Kết nối/send/recv chạy nền; phần nhập lệnh nhận thao tác và trả nhanh.

### Hai peer mở chat đồng thời

Mỗi kết nối được xếp hạng bằng cặp `(peer_id bên khởi tạo, TCP source port)`.
So sánh peer_id theo thứ tự từ điển của chuỗi IPv4:TCP_port; so sánh source port
bằng số khi cùng bên khởi tạo. Hai đầu lấy cùng thông tin từ OPEN và endpoint
của socket. Giữ kết nối có hạng nhỏ nhất khi có kết nối trùng. Nếu chỉ một bên
kết nối thì dùng ngay kết nối đó, bất kể hạng.

Khi thay thế, kết nối dư ngừng nhận lệnh gửi mới. Chỉ FIN rồi đổi socket chưa
đủ: reader cũ có thể tạm dừng trước publish trong khi reader mới publish tin sau.
Vì vậy bổ sung handshake trên **socket cũ**, không thêm loại frame/framing mới:

1. Worker giữ write lock để kết thúc MSG đang ghi rồi gửi
   `{"type":"BYE","reason":"retire"}` (header còn có version/payload_length như thường).
2. Reader peer đọc/publish hết MSG đứng trước marker, gửi retire của mình nếu
   chưa gửi, sau đó trả `{"type":"BYE","reason":"drained"}` dưới cùng write lock.
3. Khi nhận drained, sender biết reader bên kia đã publish dữ liệu cũ. Đánh dấu
   handover, half-close socket cũ; reader tiếp tục tới EOF để đóng socket.
4. Send worker chỉ ghi MSG lên socket giữ lại sau khi mọi socket cũ đang nghỉ
   đã có drained. Chờ tối đa 3 giây; lỗi/stop đánh thức waiter, không báo gửi thành công giả.

BYE không có reason vẫn là rời hội thoại bình thường. Các peer nên chạy cùng bản
code: bản cũ hiểu retire như BYE thường sẽ không trả drained, có thể gây báo lỗi
chuyển kết nối. Không tự replay MSG vì TCP mất kết nối có thể đã giao một phần/toàn bộ.
Handshake chỉ bảo đảm ordering khi chuyển các kết nối hoạt động; không cung cấp
exactly-once hoặc xác nhận người nhận đã đọc MSG sau sự cố mạng/process.

Hai đầu hội tụ về một kết nối sau khi đọc hết dữ liệu cũ. Trong giai đoạn
chuyển tiếp có thể còn socket đang đọc nốt; lệnh gửi mới chờ handover rồi dùng
kết nối giữ lại. Test phải so sánh đúng thứ tự, không sort nội dung trước assert.
Cleanup nhận diện đúng object session, nên worker cũ không xóa session mới
khi reconnect. leave/stop vẫn đóng mọi socket chat đang được quản lý.

## 7. CMD và sự kiện

`Application` trong `src/application.py` tạo hàng đợi không giới hạn để các
dịch vụ gửi sự kiện. `Console` là nơi duy nhất đọc hàng đợi và in thông báo;
luồng nhập lệnh tiếp tục đọc bàn phím bằng prompt_toolkit.

`ChatService.get_conversation()` trả bản chụp dưới khóa; `select_peer()` trả
lịch sử và số chưa đọc trước khi mở cùng một lần, tránh bỏ sót tin đến đúng
lúc đổi người chat. Mỗi tin có ID trong bộ nhớ để không in lặp; ID này không
phải số thứ tự của TCP trên mạng.

Sự kiện mở/đóng kết nối chỉ được in sau khi xử lý mạng tương ứng. Debug mặc
định tắt; khi bật, sự kiện có thời điểm và địa chỉ socket. Worker không ghi
thẳng lên dòng nhập, nhờ vậy thông báo mới không làm mất nội dung đang gõ.
