# Checklist minh chứng cho bản nộp

Ngày cập nhật 27/11/2026. Đã có ảnh UDP broadcast, capture UDP gốc và ảnh bắt
tay TCP loopback, cùng ảnh CMD chat/trạng thái/gửi tệp. Chưa có capture TCP riêng hay biên bản hai
máy LAN. Ảnh chứng minh những gói quan sát được, không thay cho toàn bộ nghiệm thu.

## Đã có và dùng được

| Minh chứng | Vị trí | Phạm vi chứng minh |
|---|---|---|
| Log suite chạy lại | evidence/tests_20261127.log | 78 test PASS, exit 0; không phải capture |
| Kết quả có cấu trúc | evidence/test_results.json | Windows/Python, elapsed, UDP intervals, timeout |
| SHA-256 baseline | evidence/source_manifest.json | Manifest của source và tài liệu bản CMD hiện tại |
| Inventory AST | evidence/source_inventory.json | Tên class/function và dòng nguồn |
| Tài liệu kiểm thử cũ | ../docs/TESTING.md, ../docs/AUDIT.md | Kết quả 25/11; cần giữ đúng ngày/phạm vi |
| 6 sơ đồ vector | figures/*.tex | Mô hình thiết kế từ source, không phải bằng chứng packet |
| Ảnh và capture UDP | udp-broadcast.png, udp-broadcast.pcapng | Máy 172.20.10.6 phát tới 255.255.255.255:9999, nội dung HELLO, chu kỳ khoảng 3 giây |
| Ảnh TCP loopback | tcp-handshake.png | Danh sách có SYN/SYN-ACK/ACK ở gói 6893–6895; chưa có TCP PCAPNG riêng |
| Đối chiếu Wireshark | evidence/wireshark_verification.json | Số gói, endpoint, khoảng gửi và SHA-256 tệp gốc |
| Ảnh thao tác CMD | proofCMD.png | Chat Nhu–Kei, /list, away tự về online khi gửi tin, hai bên báo hoàn tất README.md 6.219 byte và đường dẫn nhận trên loopback |
| Rà soát theo đề gốc | evidence/requirements_audit.json, evidence/requirements-audit.zip | 78 test đạt; thử LAN broadcast tự động trên một máy bằng IP Wi-Fi thật và console Windows thật; chưa thay cho hai máy vật lý |


## Cần chụp / bổ sung

| ID | Ảnh / thông tin | Thao tác và điều kiện | Trạng thái |
|---|---|---|---|
| C01 | CMD /list | proofCMD.png: Kei xem Mari, Nhu, Tree với endpoint/status/unread | VERIFIED IN PNG |
| C02 | Status | proofCMD.png: Nhu /status away; Kei thấy away, sau Nhu gửi tin thì thấy online | VERIFIED IN PNG |
| C03 | Chat hai chiều | proofCMD.png: Nhu và Kei gửi/trả lời; chưa có nội dung chat tiếng Việt có dấu | VERIFIED: BIDIRECTIONAL CHAT |
| C04 | Unread | Alice đang Bob; Charlie gửi 2 tin; chụp trước/sau /chat Charlie | MISSING |
| C05 | File progress | proofCMD.png: README.md 6.219 byte, tiến độ và completed hai bên; chưa có ảnh tệp lớn ở mức % trung gian | VERIFIED: SMALL FILE |
| C06 | File cùng chat | Chụp cùng thời gian có progress chưa xong và hai tin chat mới | MISSING |
| C07 | Offline | Dừng peer demo; chụp last UDP RECV và timeout log; đo từ last_seen | MISSING |
| C08 | Draft/cursor | Console Windows thật: dùng Win32 nhập phím, đọc buffer, xác nhận chữ/con trỏ được giữ, gửi tiếp đúng nội dung và Ctrl+C thoát; chưa có ảnh minh chứng | VERIFIED: NATIVE CONSOLE; SCREENSHOT OPTIONAL |
| W01 | LAN UDP broadcast | Đã đối chiếu ảnh/capture máy gửi; cần kiểm tra thêm máy LAN thứ hai nhận được | PARTIAL: SENT BROADCAST VERIFIED |
| W02 | UDP presence bytes | Gói 87056 và các gói đã đối chiếu chứa HELLO, tên, TCP port, status | VERIFIED IN PNG + PCAPNG |
| W03 | TCP handshake | Ảnh có gói 6893–6895 cùng cặp cổng; cần TCP PCAPNG và ảnh chọn đúng chi tiết SYN-ACK nếu muốn phân tích sâu | VERIFIED IN PACKET LIST |
| W04 | TCP data | MSG sau handshake; Follow TCP Stream UTF-8/Hex; Seq/Ack/length thực | MISSING |
| I01 | Bìa và nhóm | Đã điền trường/khoa, môn Mạng Máy Tính, Lê Hà Minh, 25C02, HK1 2026–2027 và tên/MSSV/vai trò theo thông tin người dùng; bỏ thời gian thực hiện | PROVIDED BY USER |
| I02 | Phân công thực tế | Xác nhận phân công README và phần tích hợp CMD/report thực tế | NEEDS CONFIRMATION |
| I03 | Hai máy vật lý | IP/adapter/ports, Private firewall, Wi-Fi/AP, ngày/người test, kết quả/hash | NOT TESTED |
| I04 | PDF đề bài/rubric | Đã đọc cả 5 trang PDF gốc do người dùng cung cấp, đối chiếu chức năng, kỹ thuật, rubric và phần nộp | VERIFIED AGAINST PROVIDED PDF |

## Hướng dẫn capture và chèn đúng vị trí

1. LOCAL: chọn Adapter for loopback traffic capture của Npcap; LAN: chọn Wi-Fi/
   Ethernet của máy thực sự đang giao tiếp. Chỉ capture dữ liệu demo được phép.
2. UDP LAN filter: udp.port == 9999. Chọn một peer theo endpoint/payload, đo
   delta cùng peer; đừng lấy hai packet của hai người khác nhau. Đích local
   239.255.99.99 không đáp ứng minh chứng broadcast LAN.
3. TCP demo local: tcp.port == 5002; capture trước khi Alice /chat Bob.
   tcp.flags.syn == 1 chỉ tìm SYN/SYN-ACK; ACK cuối phải xem stream đầy đủ.
4. Chọn một stream N thực từ capture, dùng tcp.stream == N. Ghi frame/time,
   source/destination IP:port, flags, Seq/Ack và bật/tắt relative numbers.
5. Follow -> TCP Stream, chọn UTF-8/Hex. TCP ACK không phải FILE_OK hay đã đọc;
   PSH không đánh dấu ranh giới application message.
6. Lưu pcapng gốc và ảnh chưa chỉnh sửa vào figures/evidence/ hoặc nơi nhóm
   quản lý. Không ghi đè ảnh gốc. Nếu cần crop cho báo cáo, tạo bản sao riêng.
7. Hai ảnh udp-broadcast.png và tcp-handshake.png ở ngay report/ đã được chèn
   vào Chương 6. Build sao chép chúng vào thư mục tạm; tệp gốc không đổi.
   Ảnh TCP được cắt phần chi tiết gói cũ khi hiển thị bằng trim/clip, giữ nguyên
   danh sách có ba gói bắt tay. Nếu thay ảnh, kiểm lại thông số cắt trong main.tex.

Mục 4.6 đã chèn `proofCMD.png`, hiển thị hai cửa sổ theo chiều dọc bằng
trim/clip của LaTeX; tệp ảnh gốc không thay đổi. Đường dẫn nhận trên CMD là
`downloads/127.0.0.1_6036/README.md`, khớp cổng của Kei.
Chưa có ảnh Explorer, tên tệp được thêm `(1)`, tin chưa đọc khác 0, giữ bản nháp
hay chat trong lúc tiến độ tệp chưa hoàn tất. Các hành vi giữ bản nháp và chat
khi truyền tệp đã có kiểm thử; ảnh hiện tại chưa thể hiện chúng.

Các địa chỉ/cổng trong phần hướng dẫn là ví dụ cấu hình. Chương 6 dùng số liệu
UDP đã đọc từ capture và số gói/cổng TCP từ ảnh thật. Không dùng phần chi tiết
gói 1634 để mô tả bắt tay của kết nối 51129–5002.

## Điều kiện trước khi nộp

- [x] Đã đối chiếu PDF đề bài gốc; báo cáo hiện có 10 trang tổng, gồm 8 trang nội dung và tham khảo.
- [x] Bìa hết placeholder; tên/MSSV/lớp/giảng viên và môn Mạng Máy Tính khớp thông tin người dùng cung cấp.
- [ ] Có ảnh CMD thật cho các hành vi chính, đặc biệt draft và concurrency.
- [x] Có ảnh và capture UDP broadcast thật của máy gửi.
- [x] Có ảnh ba bước bắt tay TCP cùng cặp endpoint trên loopback.
- [ ] Bổ sung capture TCP gốc và Packet Details khớp gói bắt tay khi phân tích chi tiết.
- [ ] Có biên bản hai máy, hash file và ghi rõ kết quả nào còn FAIL.
- [ ] Điền bảng packet chỉ từ capture, không lấy giá trị minh họa thành kết quả.
- [ ] Build lại, kiểm mục lục/caption/cross-reference/font/số trang và mọi ảnh.
