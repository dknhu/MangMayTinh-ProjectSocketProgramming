# Kiểm thử LAN Chat trên Windows Command Prompt và kịch bản quay demo

Làm theo phần thử trên một máy trước để kiểm tra chat, unread và truyền file
với ba người dùng độc lập. Sau đó dùng hai máy thật để kiểm tra LAN broadcast.
Cuối tài liệu có lịch quay khoảng 10 phút, phần debug riêng và mẫu ghi kết quả.

## 1 Phân biệt cửa sổ nhập lệnh

Chuẩn bị bốn cửa sổ:

| Cửa sổ | Vai trò | TCP port trong demo local |
|---|---|---|
| A | Alice | 5001 |
| B | Bob | 5002 |
| C | Charlie | 5003 |
| D | CMD Windows để chuẩn bị file, xem hash, netstat và chạy test | Không chạy peer |

**Nhập đúng loại lệnh vào đúng nơi:**

- CMD Windows có prompt đường dẫn, ví dụ G:\...\LAN_Chat_Simplified>. Nhập cd,
  python, certutil, netstat và tên batch ở đây.
- Ứng dụng có dấu nhập >. Tên người dùng hiện ở phần đầu; thông báo Switched to
  cho biết người đang được chọn. Nhập /list, /chat, /send,
  /status, /leave, /quit và nội dung tin nhắn ở đây.
- Mỗi lệnh trong ứng dụng kết thúc bằng Enter. Riêng bài thử đang gõ dở sẽ
  yêu cầu chưa nhấn Enter.

Không nhập lệnh python/certutil vào prompt chat: ứng dụng sẽ xem chúng là tin nhắn.

## 2 Chuẩn bị từ CMD Windows

Mở Command Prompt rồi nhập ở cửa sổ D:

~~~cmd
cd /d "G:\HK4\MMT\Project #1\LAN_Chat_Simplified\LAN_Chat_Simplified"
chcp 65001
python --version
python -m pip install -r requirements.txt
dir lanchat.py
~~~

Đây là thư mục con chứa lanchat.py, không phải thư mục workspace bên ngoài.
Nếu dir báo không tìm thấy file, kiểm tra lại đường dẫn trước khi chạy.
Python 3.11 trở lên được khuyến nghị trong README; môi trường kiểm thử trước
đó dùng Python 3.14.6.

Tạo bốn file mẫu bằng các lệnh sau tại D. Các lệnh giữ file cũ nếu tên đã tồn tại:

~~~cmd
python -X utf8 -c "from pathlib import Path; Path('demo_samples').mkdir(exist_ok=True)"
python -X utf8 -c "from pathlib import Path; p=Path('demo_samples/sample.txt'); p.exists() or p.write_text('Xin ch\u00e0o Bob!\nT\u1ec7p ki\u1ec3m th\u1eed.',encoding='utf-8')"
python -X utf8 -c "from pathlib import Path; p=Path('demo_samples/sample.bin'); p.exists() or p.write_bytes(bytes(range(256))*32768)"
python -X utf8 -c "from pathlib import Path; p=Path('demo_samples/empty.bin'); p.exists() or p.write_bytes(b'')"
python -X utf8 -c "from pathlib import Path; p=Path('demo_samples/My Report.txt'); p.exists() or p.write_text('File path with spaces.',encoding='utf-8')"
dir demo_samples
~~~

Nếu các tên chưa có từ trước:

| File | Mục đích |
|---|---|
| sample.txt | Văn bản UTF-8 có tiếng Việt |
| sample.bin | Nhị phân 8 MiB để quan sát tiến độ |
| empty.bin | File rỗng, 0 byte |
| My Report.txt | Đường dẫn có khoảng trắng |

Các file trên chỉ là dữ liệu mẫu. Không lấy nội dung hoặc thời gian tạo của
chúng làm minh chứng đã truyền thành công.

## 3 Khởi động ba peer trên một máy

Tại D chạy:

~~~cmd
run_local_demo.bat --file-rate 262144
~~~

Batch mở ba cửa sổ A/B/C. Mỗi cửa sổ chạy một process Python thật; tên nằm ở
tiêu đề và phần thông tin khởi động. Giới hạn 262144 byte/giây giúp file 8 MiB
truyền khoảng 32 giây theo tốc độ cấu hình, đủ thời gian thử chat khi gửi file.
Thời gian thực tế còn phụ thuộc I/O và lập lịch.

Nếu muốn mở thủ công, mở ba CMD riêng; trong mỗi cửa sổ cd vào thư mục project,
chạy chcp 65001 rồi chạy đúng một lệnh tương ứng:

**A**

~~~cmd
python -X utf8 lanchat.py --name Alice --port 5001 --local --file-rate 262144
~~~

**B**

~~~cmd
python -X utf8 lanchat.py --name Bob --port 5002 --local --file-rate 262144
~~~

**C**

~~~cmd
python -X utf8 lanchat.py --name Charlie --port 5003 --local --file-rate 262144
~~~

Chọn batch hoặc mở thủ công, không chạy cả hai bộ cùng lúc trên các port này.

LOCAL dùng TCP loopback và UDP multicast loopback chung discovery port 9999.
Kết quả local không xác nhận UDP broadcast giữa hai máy LAN.

## 4 Kiểm tra discovery và danh sách

Chờ khoảng 3 giây. Ở A:

~~~text
/help
/list
~~~

Làm /list ở B và C.

**PASS:** mỗi cửa sổ thấy đúng hai peer còn lại, có IP:port, status và unread;
không liệt kê chính mình. Với đúng bộ demo này, địa chỉ đều là 127.0.0.1 và
TCP port là 5001/5002/5003.

**Ảnh nên chụp:** A đang /list, nhìn thấy Bob và Charlie; hoặc cả ba CMD cạnh nhau.

## 5 Kiểm tra trạng thái online và away

Ở B:

~~~text
/status away
~~~

Ở A:

~~~text
/list
~~~

**PASS:** Bob có status away nhưng vẫn có trong danh sách. Away không đóng chat.
Sau đó B nhập:

~~~text
/status online
~~~

A /list lại để kiểm tra. Trong frontend CMD, trạng thái được đổi bằng /status;
không tự chuyển away khi thu nhỏ terminal.

Thử tự trở lại online khi nhắn tin: Bob chọn Alice bằng `/chat Alice`, đặt
`/status away` rồi gửi một dòng văn bản. Alice nhận tin và thấy Bob chuyển
`online`; dùng `/list` để đối chiếu. Chỉ nhận tin hoặc xem danh sách không đổi
away thành online. Nếu UDP đang lỗi, chương trình cảnh báo và vẫn gửi chat.

## 6 Chat TCP hai chiều và chọn người bằng số

Ở A:

~~~text
/chat Bob
~~~

Đợi thông báo Connected to Bob. Ở B, đợi thấy kết nối từ Alice rồi nhập:

~~~text
/chat Alice
~~~

Sau đó A gửi từng dòng:

~~~text
Xin chào Bob, mình là Alice.
Đây là tin số 1.
Đây là tin số 2.
~~~

B trả lời:

~~~text
Chào Alice, mình nhận đủ rồi.
Tiếng Việt có dấu vẫn đọc được.
~~~

**PASS:** mỗi bên nhìn thấy tin của bên kia; ba tin từ Alice đến đúng thứ tự.
Ở bên gửi, trạng thái gửi thành công chưa phải xác nhận người nhận đã đọc.

Thử chọn bằng số: tại A nhập /list, xem số hiện tại của Bob rồi nhập /chat với
số đó. Ví dụ Bob là số 1:

~~~text
/chat 1
~~~

Không cố định số thứ tự cho một người nếu danh sách đã thay đổi.

## 7 Nhận tin khi đang gõ và giữ con trỏ

Điều kiện: A đang chat Bob; B đang chat Alice.

1. A gõ Mình đang viết một tin nhắn nhưng **chưa nhấn Enter**.
2. A bấm mũi tên trái vài lần để đưa con trỏ vào giữa dòng.
3. B nhập và gửi:

~~~text
Bob gửi tin trong lúc Alice đang gõ.
~~~

4. Quan sát A: tin Bob hiện phía trên dòng nhập; chữ đang gõ và vị trí con trỏ
   vẫn được giữ.
5. A tiếp tục nhập rồi nhấn Enter; B kiểm tra dòng đã gửi.

**PASS:** draft không mất, tiếp tục sửa/gửi được, nội dung bên B đúng với dòng
A hoàn tất. Đây là bài cần quan sát trên CMD thật.

**Cảnh nên quay:** thấy đồng thời dòng gõ dở của A và thao tác gửi của B.
Đừng nhấn Ctrl+C để xóa draft: Ctrl+C được dùng để thoát ứng dụng.

## 8 Nhiều cuộc trò chuyện và unread

Giữ A đang chat Bob. Tại C:

~~~text
/chat Alice
Charlie gửi tin thứ nhất.
Charlie gửi tin thứ hai.
~~~

Ở A phải xuất hiện thông báo New message from Charlie với unread tăng lên 1,
rồi 2. A nhập:

~~~text
/list
~~~

**PASS bước đầu:** Charlie có unread 2, active chat của A vẫn là Bob.

A chuyển sang:

~~~text
/chat Charlie
/list
~~~

**PASS bước sau:** hai tin Charlie hiện đúng thứ tự và unread về 0. A có thể
trả lời Charlie, sau đó quay về Bob:

~~~text
/chat Bob
~~~

**Ảnh nên chụp:** unread 2 trước khi chọn Charlie và unread 0 sau khi mở.

## 9 Gửi file văn bản và file rỗng

Điều kiện: A đang Bob; để dễ quan sát B chọn Alice.

Tại A:

~~~text
/send demo_samples/sample.txt
~~~

Đợi File transfer completed ở hai bên rồi gửi tiếp:

~~~text
/send demo_samples/empty.bin
~~~

**PASS:** file text có đủ nội dung; file rỗng nhận được 0 byte; không báo lỗi.

File Bob nhận tự động nằm trong thư mục project:

~~~text
downloads\127.0.0.1_5002\
~~~

Đây không phải thư mục Downloads mặc định của Windows. Ở D có thể kiểm tra:

~~~cmd
dir "downloads\127.0.0.1_5002"
explorer "downloads\127.0.0.1_5002"
~~~

Nếu đã có file trùng tên, bản mới được thêm số như sample (1).txt. Lấy đúng
tên/đường dẫn được Bob báo sau khi nhận xong.

## 10 Vừa truyền file vừa chat và kiểm tra hash

A gửi:

~~~text
/send demo_samples/sample.bin
~~~

Trong lúc tiến độ chưa hoàn tất, A gửi:

~~~text
Alice vẫn gửi tin khi file đang truyền.
~~~

B trả lời ngay:

~~~text
Bob vẫn trả lời khi đang nhận file.
~~~

**PASS:** hai tin đến trước khi file completed; prompt vẫn nhận nhập lệnh.
Đợi File transfer completed. Chỉ thấy 100% byte gửi chưa đủ, vì sender còn chờ
xác nhận lưu và kiểm tra file từ receiver.

Tại D, so sánh SHA-256:

~~~cmd
certutil -hashfile "demo_samples\sample.bin" SHA256
certutil -hashfile "downloads\127.0.0.1_5002\sample.bin" SHA256
~~~

Nếu Bob nhận thành sample (1).bin hoặc tên khác, thay đúng tên ở lệnh thứ hai.

**PASS:** chuỗi SHA-256 của hai file giống hệt nhau và kích thước khớp.

**Cảnh nên quay:** tiến độ đang tăng cùng tin nhắn hai chiều, sau đó hai kết quả hash.

## 11 Đường dẫn có khoảng trắng và không ghi đè file

Tại A:

~~~text
/send "demo_samples/My Report.txt"
~~~

Đợi hoàn tất rồi gửi cùng đường dẫn thêm một lần.

**PASS:** Bob có hai file riêng, bản sau được thêm số; bản đầu không bị ghi đè.
Nếu đã có nhiều bản từ trước, số có thể là (2), (3)... thay vì luôn (1).

Muốn thử đường dẫn tuyệt đối, dùng:

~~~text
/send "G:\HK4\MMT\Project #1\LAN_Chat_Simplified\LAN_Chat_Simplified\demo_samples\My Report.txt"
~~~

## 12 Rời một chat và giữ các kết nối khác

Sau phần unread, kết nối A với Charlie vẫn có thể được giữ dù A đã quay về Bob.
Để xác lập lại điều kiện rõ ràng, A chọn Charlie rồi quay về Bob:

~~~text
/chat Charlie
/chat Bob
/leave
/list
~~~

**PASS:** A không còn active chat, /list vẫn hoạt động và vẫn thấy các peer online.
Nhập một dòng thường ở A:

~~~text
Tin này chưa có người nhận.
~~~

Ứng dụng phải báo chưa chọn người chat.

C gửi:

~~~text
Charlie vẫn gửi được sau khi Alice rời Bob.
~~~

A phải có notification unread từ Charlie. Sau đó A mở lại Bob:

~~~text
/chat Bob
Alice đã kết nối lại với Bob.
~~~

B chọn Alice nếu cần và trả lời.

**PASS:** /leave đóng phiên đang chọn; ứng dụng, discovery và peer khác tiếp tục.
Mở lại chat được. Trong source hiện tại, /leave không tự hủy file đang truyền.

## 13 Peer offline và timeout

Đảm bảo Charlie không đang nhận file. Ở C:

~~~text
/quit
~~~

Quan sát A/B trong khoảng hơn 10 giây, rồi /list.

**PASS:** có thông báo Charlie offline và Charlie biến mất khỏi danh sách.
Timeout tính từ **presence cuối nhận được**, không phải đúng 10 giây từ lúc gõ
/quit. Khoảng chờ từ lúc thoát có thể ngắn hơn 10 giây do tuổi heartbeat trước đó.

Ở A thử:

~~~text
/chat Charlie
~~~

**PASS:** báo không tìm thấy peer, không crash; A vẫn chat Bob được.

Muốn thử ngắt đột ngột, làm một lượt riêng: khởi động lại Charlie rồi đóng
đúng cửa sổ Charlie khi không truyền file. Không kill mọi process python theo tên.

Do batch dùng cmd /k, sau /quit cửa sổ C có thể vẫn mở và trở về prompt Windows.
Đó là shell còn mở, không phải Python bị treo. Từ prompt Windows ở C có thể chạy
lại lệnh khởi động Charlie trong phần 3.

## 14 Lệnh sai và file không tồn tại

Ở A đang chat Bob, nhập từng lệnh:

~~~text
/unknown
/chat
/chat 999
/chat Nobody
/status busy
/send demo_samples/no-such-file.bin
~~~

**PASS:** thông báo lỗi/nhắc cách dùng, ứng dụng không thoát. File thiếu được
xử lý bởi worker nên thông báo có thể đến sau một chút.

Sau /leave, thử /send lần nữa:

~~~text
/leave
/send demo_samples/sample.txt
~~~

Phải báo chưa chọn người chat.

## 15 Thoát ứng dụng

Ở A và B nhập:

~~~text
/quit
~~~

Để thử Ctrl+C, khởi động lại một peer rồi nhấn Ctrl+C khi đang ở prompt ứng dụng.
Không dùng việc cửa sổ cmd /k còn mở làm tiêu chí cho rằng process Python chưa dừng.

**PASS:** ứng dụng báo đóng, trả về prompt Windows và không còn nhận/gửi chat.

## 16 Quay riêng phần debug UDP và kết nối TCP

Thoát toàn bộ peer của lượt trước rồi chạy tại D:

~~~cmd
run_debug_demo.bat
~~~

Không chạy cùng lúc với bộ local trước trên các port 5001--5003.

1. Không nhập gì trong A khoảng 10--12 giây.
2. Tìm các dòng UDP SEND của Alice, đọc timestamp của ít nhất ba lần gửi liên tiếp.
3. Khoảng giữa heartbeat cùng Alice nên gần 3 giây; hệ điều hành có sai số lập lịch.
   Không đo giữa một dòng Alice và một dòng Bob.
4. Tìm UDP RECV, HELLO của Bob/Charlie, last_seen và cập nhật peer.
5. A /chat Bob để quan sát TCP OPEN. Source port khi chủ động connect là cổng
   tạm; port đích là listening port 5002 của Bob.
6. C /quit; xem TIMEOUT ở A/B và elapsed xấp xỉ hơn 10s từ last_seen.
7. Nếu cần thử UDP trong lúc file đang gửi, A /send demo_samples/sample.bin;
   quan sát UDP SEND vẫn xuất hiện giữa các progress event.

Các log phản ánh socket operation của ứng dụng. Muốn chứng minh packet
SYN/SYN-ACK/ACK hoặc LAN broadcast trong báo cáo, cần capture thật trên Wireshark;
xem [DEMO](DEMO.md) và [checklist minh chứng](../report/EVIDENCE_CHECKLIST.md).

Tại D có thể quan sát socket Windows:

~~~cmd
netstat -ano | findstr ":5001"
netstat -ano | findstr ":5002"
netstat -ano | findstr ":5003"
~~~

LISTENING là socket chờ; ESTABLISHED là kết nối đã thiết lập. Khi hai peer nằm
trên cùng máy, một connection có thể hiện hai dòng đảo chiều cho hai process;
không đếm mỗi dòng thành một connection mới. TIME_WAIT sau khi đóng không đồng
nghĩa ứng dụng vẫn đang chat.

## 17 Chạy bộ test tự động và lưu log

Thoát các peer demo rồi tại D chạy:

~~~cmd
run_tests.bat
~~~

Hoặc lưu output:

~~~cmd
run_tests.bat > test-result.txt 2>&1
type test-result.txt
~~~

test-result.txt sẽ bị thay thế nếu chạy lại lệnh chuyển hướng này; dùng tên mới
nếu muốn giữ log của từng lượt.

**PASS:** unittest kết thúc OK và batch in PASS - test suite. Kết quả chạy lại
được ghi trong report/evidence/test_results.json; vẫn phải đọc kết quả của
lần bạn chạy. Bộ kiểm thử hiện chỉ dành cho CMD và mạng, không cần Tkinter.

## 18 Kiểm thử hai máy thật trong LAN

Hai máy phải có cùng source và Python/dependency. Tại CMD Windows của mỗi máy,
cd vào thư mục chứa lanchat.py và cài requirements.

Chạy trên máy A:

~~~cmd
python -X utf8 lanchat.py --name Alice --port 5000 --file-rate 262144
~~~

Chạy trên máy B:

~~~cmd
python -X utf8 lanchat.py --name Bob --port 5000 --file-rate 262144
~~~

Không thêm --local. Hai máy khác IP có thể cùng TCP port 5000. Chờ discovery,
/list rồi lặp lại status, chat hai chiều, file/hash, chat trong lúc gửi file và
offline. Unread ba người cần thêm process hoặc máy Charlie phù hợp.

Nếu cần kiểm tra IP, chạy trước khi mở app ở mỗi máy:

~~~cmd
ipconfig
~~~

Đọc IPv4 và subnet mask của adapter đang dùng. Nếu có nhiều NIC/VPN hoặc auto
IP chọn sai, chỉ định **IP của chính máy** và broadcast đúng subnet.
Ví dụ minh họa cho subnet 192.168.1.0/24:

~~~cmd
python -X utf8 lanchat.py --name Alice --port 5000 --ip 192.168.1.10 --broadcast 192.168.1.255 --debug
python -X utf8 lanchat.py --name Bob --port 5000 --ip 192.168.1.11 --broadcast 192.168.1.255 --debug
~~~

Hai lệnh trên lần lượt ở hai máy và phải thay IP/subnet theo thực tế; đây không
phải thông số đo được trên máy của bạn. Với subnet mask khác /24, broadcast có
thể khác, không luôn lấy địa chỉ kết thúc bằng .255 theo cách trên.

Nếu không thấy nhau:

- Kiểm tra cùng mạng/subnet, cùng UDP port; Wi-Fi khách/trường có thể chặn
  broadcast hoặc bật AP/Client Isolation.
- Kiểm tra VPN, adapter ảo và IP được quảng bá.
- Cho phép đúng Python/app trên Windows Firewall ở Private network tin cậy,
  hoặc inbound UDP 9999 và TCP port đã chọn. Không tắt toàn bộ firewall.
- Nếu thấy peer nhưng không chat được, kiểm tra TCP port/rule inbound.
- Có thể thử ping IP máy kia, nhưng ping thất bại chưa đủ kết luận TCP/UDP hỏng.
- Probe LAN trước đây của dự án chưa nhận broadcast; vì vậy hãy ghi đúng kết
  quả trên mạng đang demo, không lấy PASS local thay cho PASS hai máy.

File nhận ở máy Bob nằm trong downloads/<IPv4-của-Bob>_5000. So SHA-256 tại hai
máy và lưu ảnh/pcap thật nếu dùng làm minh chứng báo cáo.

## 19 Kịch bản quay demo khoảng 10 phút

Chuẩn bị file và cài dependency trước khi quay. Dùng bộ local không debug với
--file-rate 262144 để hình gọn; quay log UDP ở một đoạn bổ sung riêng.
Đặt A/B/C cạnh nhau, tăng cỡ chữ để đọc được và luôn cho thấy tên peer.
Chỉ đọc lời xác nhận khi kết quả trên màn hình đúng như mong đợi.

| Thời gian | Thao tác | Lời dẫn gợi ý và cảnh cần giữ |
|---|---|---|
| 0:00--1:00 | Khởi động ba peer, A/B/C /list | Mỗi cửa sổ là một peer độc lập; local dùng UDP multicast để discovery và TCP để chat/file. Giữ cảnh danh sách đủ peer. |
| 1:00--1:40 | Bob away rồi online, Alice /list | Trạng thái thay đổi qua presence; away vẫn hiện diện. |
| 1:40--2:40 | A /chat Bob; B /chat Alice; chat hai chiều | Kết nối TCP được tạo rồi dùng lại cho nhiều tin, có tiếng Việt. |
| 2:40--3:20 | A gõ dở, B gửi tin | Giữ cảnh chữ và con trỏ của A còn đúng, rồi A gửi hoàn tất dòng. |
| 3:20--4:20 | Charlie gửi 2 tin khi A đang Bob; A đổi sang Charlie | Unread tăng 2, mở ra đúng thứ tự, về 0. |
| 4:20--5:10 | A gửi text và empty.bin cho Bob | File văn bản và file 0 byte đều được nhận; chỉ báo hoàn tất sau xác nhận. |
| 5:10--6:30 | A gửi sample.bin, hai bên chat trong lúc progress tăng, D so hash | Giữ cảnh chat đến trước completed và hai SHA-256 khớp. |
| 6:30--7:10 | Gửi My Report.txt hai lần | Path có khoảng trắng dùng được, bản trùng tên không ghi đè. |
| 7:10--8:00 | A /leave, /list; C gửi tiếp; A mở lại Bob | Chỉ rời một chat; peer khác và discovery tiếp tục, reconnect được. |
| 8:00--8:40 | C /quit, chờ offline, A /list | Timeout tính từ last_seen; ghi nhận Charlie biến mất sau khi dừng presence. |
| 8:40--9:20 | Thử lệnh sai và file thiếu | Báo lỗi, còn nhập lệnh bình thường. |
| 9:20--10:00 | A/B /quit, nhắc kết quả và phạm vi | Nêu đây là demo một máy; LAN/broadcast và packet handshake cần phần quay/capture hai máy riêng. |

Đoạn debug bổ sung khoảng 30--60 giây: khởi động run_debug_demo.bat, quay ít nhất
ba UDP SEND cùng peer, một TCP OPEN và một timeout. Nếu làm báo cáo chính thức,
quay thêm hai máy LAN và Wireshark theo checklist, không gộp local thành LAN.

## 20 Mẫu ghi kết quả sau mỗi lượt

Tạo ghi chú với ngày, máy, Windows/Python, mode, TCP/UDP ports và tên video/log.

| Nội dung | PASS hoặc FAIL | Ghi chú hoặc tên ảnh |
|---|---|---|
| Mỗi peer thấy đủ peer còn lại, không thấy chính mình | | |
| Online/away cập nhật | | |
| Chat hai chiều, Unicode, thứ tự tin | | |
| Draft và con trỏ không mất khi nhận nền | | |
| Unread tăng và reset đúng | | |
| Text, binary và file rỗng nhận đúng | | |
| SHA-256 khớp | | |
| Chat và UDP tiếp tục trong lúc gửi file | | |
| Path có khoảng trắng, trùng tên không ghi đè | | |
| Leave, reconnect và peer khác còn dùng được | | |
| Peer offline bị xóa theo timeout | | |
| Lệnh/file lỗi không làm app thoát | | |
| Quit/Ctrl+C dừng được process | | |
| Hai máy LAN và capture broadcast/handshake | | |

Nếu chưa làm một mục, ghi NOT TESTED; nếu cần người kiểm tra màn hình/mạng thật,
ghi MANUAL TEST REQUIRED. Không điền PASS dựa riêng vào việc code có chức năng đó.
