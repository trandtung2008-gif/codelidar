# Rà soát và tiếp tục từ bản đã làm trong student/code

Lượt 31 kiểm thử dưới đây là lịch sử. [Lượt tiếp theo: 73 kiểm thử, sửa lỗi và giới hạn đã đo](FOLLOWUP_REVIEW.md) là trạng thái mới nhất.

Cập nhật ngày 21/12/2026. Repo đích là `student/code_git`, nhánh `review/modularize-lidar`; mốc đầu lượt là `01b315916cc56be485d8131f2bcb5cd9fcd63763`, nguồn Tùng là `800896cae5aa3bf899396167a0ff21a5599f688b`. Tại thời điểm ghi bằng chứng lượt này, các thay đổi chưa commit/push. Hash từng tệp mã thực chạy nằm trong bằng chứng, không gán kết quả mới cho riêng commit đầu lượt.

## Nguồn và phạm vi đối chiếu

Đã đọc `../code/CONTEXT.md`, `docs/REVIEW.md`, `docs/NEXT_STEPS.md`, các kiểm thử hồi quy/I/O/vòng đời ứng dụng và cấu hình PlantUML trong working tree repo cũ. HEAD repo cũ là `d7cef089bd7a6c2ce27c6004fd3322c96bdf0d6a`; một số tài liệu/công cụ ở đó chưa thuộc commit này. Chỉ đọc repo cũ; không chuyển nguyên lịch sử Git hoặc thay mã mới bằng snapshot cũ.

Bản mới trước lượt này đã có tách mô-đun, ALG, thể tích, tài liệu yêu cầu/UML, đối chiếu bộ ba E57 và hai sửa lỗi Excel/bộ lọc. Bộ kiểm thử ban đầu chạy lại: 16 passed. Do đó tập trung vào các sửa bảo vệ còn thiếu và hoàn thiện môi trường/bàn giao.

## Kết quả theo nhóm công việc

| Nhóm | Phát hiện và xử lý | Bằng chứng/giới hạn |
|---|---|---|
| Dữ liệu thiếu | Thống kê lõi thiếu còn trả 0 trong API. Đổi các chỉ số độ lệch/tỷ lệ thiếu sang NaN; GUI báo thiếu khi một trong các file so sánh không có lõi hợp lệ. Độ phủ 0% vẫn là tỷ lệ đo được. | Kiểm thử không chồng phủ, bộ ba có một file thiếu, Excel và biểu đồ. |
| Bộ lọc | Hai sửa trước đã thống nhất bảng/Excel/ma trận cặp. Giữ `comparison_distances` làm nguồn chung, giữ nguyên ma trận thô để bật/tắt lọc. | Ca 24/30 điểm bị lọc và ca ALG tịnh tiến hệ tọa độ. |
| Màu 3D | Trước đây còn tính lại khoảng cách từ điểm thô gần lõi. Nay vẽ chính trường khoảng cách đã tính trên điểm lõi mốc; không vẽ giá trị NaN hoặc điểm bị lọc. | Kiểm màu, tọa độ ALG, chu kỳ rỗng và trường hợp mọi điểm bị lọc. Hình chồng lớp trước/sau ICP vẫn là chức năng riêng. |
| Kết quả cũ | Phân tích lỗi hoặc còn dưới hai tệp có thể để lại kết quả cũ. Nay xóa kết quả, bảng, đồ thị và cửa sổ 3D trước lượt phân tích mới. | Tk thật chạy thành công/xuất Excel rồi lỗi giả lập, sau đó thử một tệp. |
| ICP | Mã Tùng mới đã giữ `median_to_ref_mm` đúng khi không nhận ICP; xác nhận lại bằng hồi quy. Bổ sung trạng thái `disabled/insufficient_pairs/rejected/applied`, thông báo không đủ cặp và chặn nhận biến đổi khi không có cặp hỗ trợ. | Thử từ chối biến đổi làm sai hơn, thử không có cặp, parity dữ liệu thật. Không chứng minh căn chỉnh độc lập. |
| Nguồn chuẩn | Giếng tròn fit trên toàn bộ mây điểm nhưng GUI/Excel nói đoạn đáy/đầu. Bổ sung phạm vi thực dùng, số điểm, bước lấy mẫu và khoảng người dùng yêu cầu; GUI/Excel cùng dùng `reference_label`. | Trụ tổng hợp R=2,5 m, nhánh dùng toàn bộ do thiếu điểm, Excel đọc lại; ca E57 mới cũng ghi metadata. Phép fit không đổi. |
| Dò tệp | Tệp cấu hình và requirements có thể bị nhận là đám mây TXT. Loại khỏi danh sách. | Ca thư mục tổng hợp gồm cấu hình, requirements, báo cáo và cloud.csv. |
| I/O | Bổ sung kiểm thử thư viện thật cho CSV, LAS, E57 và E57 nhiều scan có pose. | Tệp tạm tự sinh; E57 nhiều scan bị từ chối khi gán ALG. Không thay nghiệm thu Topcon ngoài thực địa. |
| Môi trường | Tạo `.venv` riêng Python 3.12.10 x64, cài tệp khóa và gói editable của repo mới. | Import trỏ vào `code_git/src/hamlo`; `pip check`, CLI và toàn bộ kiểm thử đạt. Cài mới trên cùng máy, chưa kiểm máy khác. |
| Kiến trúc/công cụ | Giữ giao diện vào bề mặt của upstream, không khôi phục nút chuyển chế độ cũ. Bổ sung hợp đồng dữ liệu, công cụ tạo chỉ mục, task VS Code và xuất PDF PlantUML. | Cửa sổ Tk hiện tại đã thử; không tuyên bố đã thử vòng chuyển chế độ cũ vốn không có trong luồng mới. |

## Kiểm tra cuối trên môi trường riêng

[review_checks_final.json](../verification/review_checks_final.json) lưu lệnh, exit code, stdout/stderr, Python, đường dẫn import, HEAD và hash mã:

- 31 passed, không skip; gồm 16 ca cũ và 15 ca hồi quy/I/O mới.
- Ruff đạt cho `src`, `tests`, `scripts` và trình ghi bằng chứng mới. Không tuyên bố đã lint các script kiểm chứng lịch sử còn lại.
- `pip check` không có phụ thuộc lỗi; `python -m hamlo --help` chạy được.
- Probe cung hẹp 200 điểm trên 5,73° vẫn `program_pass=true`: giới hạn phương pháp còn nguyên, không tính là nghiệm thu độ phủ đạt.

[review_checks.json](../verification/review_checks.json) giữ lần chẩn đoán trước đó: mọi lệnh kiểm tra đạt nhưng phép so hash byte với blob Git báo khác. Blob Tùng có LF, checkout Windows có 6.815 CRLF; nội dung trùng khi chuẩn hóa riêng xuống dòng. Trình kiểm tra cuối ghi cả hai hash, tình trạng trùng byte với Git (false), trùng sau chuẩn hóa (true) và byte tệp checkout trước/sau kiểm tra không đổi. Không sửa `codelidar` để ép hash khớp.

## E57 chạy lại sau sửa

Nguồn: bản sao `../evaluation/data/e57/{29,31,32}.e57`. Mốc 29; tối đa 3.000.000 điểm/file; seed đọc 42; ngưỡng 50 mm; ICP bật; lọc vật cản tắt; không ALG. [JSON mới](../verification/real_e57_review.json) ghi hash trước/sau đầu vào, hash mã, môi trường và tham số. Cả ba tệp không đổi hash.

| Cặp | Lõi hợp lệ / 26.788 | Độ phủ | Trung vị tuyệt đối | Tỷ lệ hợp lệ vượt 50 mm |
|---|---:|---:|---:|---:|
| 31 so 29 | 24.018 | 89,659549% | 17,499031 mm | 19,735199% |
| 32 so 29 | 25.048 | 93,504554% | 20,794629 mm | 20,943788% |

Điểm lõi, pháp tuyến, ma trận khoảng cách và trung vị cặp khớp payload Tùng; chênh lệch khoảng cách lớn nhất 0 mm. Đây là tương đương số trên cấu hình này, không phải kiểm chứng độ chính xác trắc địa hoặc biến dạng theo thời gian.

Tiết diện 29: lấy mẫu tối đa 400.000 điểm; bước 0,5 m; lát dày 0,5 m; chuẩn tự khớp R=3,040080909 m. Sau xử lý trục, phép fit nhận 393.877 điểm, `sample_stride=1`; khoảng thực dùng −2,988 → 7,333 m khác khoảng yêu cầu −2,754 → 6,419 m. Có 19 trạm, 18 trạm có số đo, chương trình đánh dấu 16 đạt và 2 vượt; một trạm thiếu. [CSV mới](../verification/section_29_review.csv) trích từ JSON, không phải xuất GUI. `PROGRAM_PASS` không xác nhận đủ vòng hay đạt thiết kế.

## Giới hạn còn lại

Chưa đổi quy tắc độ phủ góc và bộ lọc thành giếng 150 mm; chưa có chuẩn thiết kế chung, LoD95, vùng ổn định độc lập, nhật ký thời gian đo hoặc ghép ALG thực địa được xác nhận. Chưa đối chiếu toàn bộ sáu hình báo cáo, chưa thử đầy đủ thao tác GUI với dữ liệu thật/lớn, chưa đo hiệu năng có kiểm soát. Không chuyển kết luận lịch sử sang bản này chỉ từ parity. Xem [việc tiếp theo](NEXT_STEPS.md).
