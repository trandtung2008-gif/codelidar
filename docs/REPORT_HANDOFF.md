# Chuyển công việc vào báo cáo của Tùng

- **Chương 1–2:** mô tả bài toán, bộ E57 và nguồn metadata CLR↔E57; nêu chính xác bản nào là mã sinh viên, bản nào tổ chức lại. Dữ liệu Giếng Chính phục vụ minh họa; chưa chứng minh biến dạng theo thời gian.
- **Chương 3:** lấy [yêu cầu](REQUIREMENTS.md), [kiến trúc](CODE_INDEX.md) và phần liên quan ở [so sánh phiên bản](UPSTREAM_COMPARISON.md). Phân biệt thước đo bề mặt giữa các lần quét, thước đo tiết diện so với chuẩn, và tích phân thể tích miền có quan sát chung.
- **Chương 4:** lấy [kịch bản](TEST_PLAN.md), điền bảng từ bằng chứng chạy thực tế. Mỗi hình/bảng ghi phiên bản, file, cấu hình, đơn vị, mẫu số, vùng thiếu và chuẩn. Giữ bản thử tổng hợp tách ca E57 thật. Nếu dùng kiểm thử giá trị 0 trong vùng thiếu, diễn giải theo số hợp lệ và độ phủ chứ không coi bằng 0 là ổn định.
- **Chương 5:** giữ giới hạn: căn chỉnh có thể hấp thụ chênh lệch thật; vùng không quan sát thiếu bằng chứng; CLR→E57 và các yếu tố đo không được xác nhận chỉ nhờ kho mã. Tính thể tích chỉ báo được phần có hỗ trợ thích hợp.
- Đọc hồ sơ trước ở `../evaluation/REPORT_REVIEW.md` và `../evaluation/GLOSSARY_AND_REFERENCES.md`; rà lại DOI và đoạn được dùng trước khi đưa vào báo cáo. Tài liệu cũ giúp đặt giả thuyết, không chứng minh mã mới.

## Cơ sở thuật toán và giới hạn

Mã mới tích phân diện tích dọc Z bằng hình thang, liên hệ với [Maciaszek, Madusiok & Matwij (2013), công thức (3)](https://journals.bg.agh.edu.pl/GEOLOGY/2013.39.3/geol.2013.39.3.211.pdf). Bài báo dùng lát cắt để ước tính thể tích buồng mỏ; các quy tắc 72 cung, lọc dải bán kính, độ phủ chung và đoạn đủ vòng là lựa chọn triển khai của mã này, không phải kết quả hiệu chuẩn Giếng Chính của bài báo.

Hai ca đối chứng tròn cũ giữ nguyên trạng thái lịch sử. Đối với đường tròn 3 m và đa giác đều nội tiếp 96 cạnh, khoảng cách cực đại giữa hai đường biên là khoảng 1,606 mm nếu đo đến cạnh. Đây là giải thích hình học cần kiểm đúng bán kính và cách đo, không phải dung sai đo ngoài hiện trường. Ca tiết diện thật dùng chuẩn tự khớp không cho phép kết luận đạt kích thước thiết kế.
