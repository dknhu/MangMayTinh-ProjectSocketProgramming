# Báo cáo LAN Chat - bản CMD

- report.pdf: 8 trang nội dung (gồm tài liệu tham khảo), 10 trang tổng gồm thêm bìa và mục lục.
- main.tex, references.bib, figures/: nguồn LaTeX và 6 sơ đồ.
- proofCMD.png: ảnh chat, trạng thái và gửi/nhận tệp đã chèn vào mục 4.6.
- udp-broadcast.png, tcp-handshake.png: hai ảnh Wireshark đã chèn vào Chương 6.
- udp-broadcast.pcapng: capture UDP gốc được giữ riêng, không đưa vào ZIP báo cáo.
- SOURCE_ANALYSIS.md: đối chiếu chức năng với mã nguồn hiện tại.
- EVIDENCE_CHECKLIST.md: phần đã kiểm thử và minh chứng còn thiếu.
- evidence/: kết quả test, danh sách mã nguồn và log build.
- report-package.zip: gói PDF và nguồn LaTeX để chuyển máy.

Tài liệu tham khảo chỉ giữ sách Computer Networking: A Top-Down Approach,
James F. Kurose và Keith W. Ross, bản 8, Pearson, 2021, cho cơ sở lý thuyết
TCP/UDP. Phần mô tả chương trình và số liệu kiểm thử dựa trên source và minh
chứng của dự án. Mục tham khảo đặt cuối trang kết luận để báo cáo gọn hơn.

## Build

Từ thư mục chứa lanchat.py:

```cmd
python -B -X utf8 report/build_report.py
```

Hoặc mở report và chạy build.bat. Script dùng Tectonic hoặc XeLaTeX/BibTeX,
biên dịch trong thư mục tạm rồi tự dọn. Workspace hiện có Tectonic portable
ở ../tmp/report-build/tools/tectonic.exe tính từ repo; đó không phải thư viện
của ứng dụng chat. Máy khác cần cài Tectonic hoặc TeX Live/MiKTeX.

Nguồn dùng Times New Roman, Arial và Consolas. Trên máy không có các font này,
cần thay font tương ứng rồi kiểm lại bố cục. PDF được render để rà soát chữ
tiếng Việt, bảng và sơ đồ sau khi build.

## Cập nhật minh chứng

```cmd
python -B -X utf8 report/collect_evidence.py
```

Lệnh chạy bộ test CMD và mạng, không cần Tkinter. Đọc test_results.json rồi
cập nhật số lượng, thời gian và ngày trong main.tex nếu có thay đổi.

Bìa đã điền thông tin trường, khoa, môn Mạng Máy Tính, giảng viên Lê Hà Minh,
lớp 25C02, học kỳ 1 năm học 2026–2027 và thành viên theo thông tin nhóm cung cấp.
Các ảnh đã được chèn trong bản hiện tại:

| Tên tệp dưới report/ | Vị trí và nội dung cần thể hiện |
|---|---|
| proofCMD.png | Mục 4.6: chat Nhu–Kei, away tự về online khi gửi tin, /list, gửi/nhận README.md và đường dẫn nhận |
| udp-broadcast.png | Chương 6: ảnh UDP broadcast đã có ở thư mục report/ |
| tcp-handshake.png | Chương 6: ảnh TCP đã có ở thư mục report/; LaTeX chỉ hiển thị phần danh sách gói |

Hai ảnh Wireshark được giữ nguyên tệp gốc. Với ảnh TCP, phần chi tiết đang chọn
gói 1634 thuộc phiên cũ được ẩn bằng tùy chọn trim/clip của LaTeX; ba gói bắt tay
6893, 6894, 6895 vẫn hiện đầy đủ trong danh sách. Capture UDP đã được đối chiếu
bằng TShark; kết quả ở evidence/wireshark_verification.json. Chưa có capture TCP
riêng, nên số liệu TCP hiện đối chiếu từ ảnh.

Ảnh proofCMD.png được giữ nguyên; LaTeX dùng trim/clip để hiển thị hai cửa sổ
xếp dọc cho dễ đọc. Ảnh xác nhận thông báo hoàn tất ở hai bên và đường dẫn nhận
trên CMD; chưa thể hiện Explorer, tệp trùng tên hay vừa chat vừa truyền tệp.
Các IP/đường dẫn trong mục 4.5 là ví dụ cấu hình; mục 4.6 mô tả đúng ảnh thực tế.
Không dùng sơ đồ thay minh chứng bắt gói. Khi bổ sung ảnh, kiểm lại chữ, chú thích
và ngắt trang sau khi build.

Chương 4 phân biệt thao tác người dùng, xử lý bên trong và kết quả lưu tệp.
Thư mục mặc định được đặt theo IP và cổng của bên nhận; phần giải thích dựa
trên src/cli.py và src/file_transfer.py, không thay đổi chức năng chương trình.

Bản hiện tại chỉ mô tả CMD. GUI, demo cửa sổ và kết quả test trước chuyển đổi
được lưu trong docs/archive/development-notes.zip ở thư mục gốc dự án.
Kiểm thử local không xác nhận broadcast hoặc hoạt động giữa hai máy LAN.

Ảnh/capture UDP hiện xác nhận máy 172.20.10.6 phát broadcast; chưa xác nhận máy
thứ hai nhận được. Ảnh bắt tay TCP được chụp trên loopback của cùng máy.
