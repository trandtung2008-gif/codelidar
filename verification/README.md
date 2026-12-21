# Kiểm chứng bản 3DCloud mới

Rà trên nhánh `review/modularize-lidar`, bản gốc Tùng ghim tại `800896cae5aa3bf899396167a0ff21a5599f688b`. Thử đối chiếu với phần Python của đúng blob Git, không dùng `student/code` làm nguồn cho gói `hamlo` mới. Các lượt lịch sử dùng Python 3.12.10 Windows từ môi trường bản trước. Lượt rà soát mới bên dưới dùng `.venv` riêng của repo này; chưa kiểm cài trên máy khác.

## Trạng thái mới nhất

Lượt tiếp theo có **73 kiểm thử đạt** (hai test mô tả giới hạn đã biết), Ruff/pip check/CLI đạt. Đọc [báo cáo mới](../docs/FOLLOWUP_REVIEW.md); các phần 16 và 31 kiểm thử bên dưới là lịch sử.

- [followup_checks.json](followup_checks.json): môi trường riêng, lệnh, kết quả, thời điểm và hash mã.
- [geometry_followup.json](geometry_followup.json): thể tích trụ thuôn/miền thiếu đúng đáp án; cung hẹp và thành lệch ±200 mm vẫn có giới hạn.
- [real_e57_followup.json](real_e57_followup.json), [section_29_followup.csv](section_29_followup.csv): lượt E57 mới sau sửa; parity 0 mm và hash đầu vào không đổi. CSV trích từ JSON, không phải xuất GUI.

Lệnh bổ sung (chọn tên tệp chưa tồn tại):

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B -I verification/probe_geometry_followup.py --out verification/geometry_followup_rerun.json
```

## Chạy lại

Chạy tại gốc repo mới, dùng `.venv` riêng đã cài theo tệp khóa. Các lệnh dưới đây chọn tên bằng chứng mới để giữ lượt cũ.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -B -I -m pytest -p no:cacheprovider -q tests/test_upstream_parity.py
& $py -X utf8 -B -I verification/run_real_e57.py --data-dir '../evaluation/data/e57' --out 'verification/real_e57_rerun.json'
& $py -X utf8 -B -I verification/probe_quality.py
```

- **16 kiểm thử đạt sau hai sửa đổi chất lượng**: nguồn nhập đúng checkout; tương đương với bản gốc trên mặt phẳng; không chồng phủ thì khoảng cách thô là NaN; ALG thường/ZIP và từ chối dữ liệu ALG không hợp lệ; lọc vật cản trong hệ cục bộ của ALG; kiểm giới hạn metadata E57 bằng mô hình; thể tích trụ tổng hợp đủ/thiếu cung; mặt cắt vòng tròn; chọn lại mốc trên Tk và xóa kết quả cũ; hai ca bổ sung kiểm ô Excel thiếu và tính nhất quán bộ lọc của ma trận cặp. Không đồng nghĩa toàn bộ yêu cầu đạt.
- [`real_e57.json`](real_e57.json): 29, 31, 32 E57; ba tệp chỉ đọc, SHA-256 trước/sau không đổi. Kiểm phiên bản Python, mã băm mã nguồn, cấu hình và phiên bản đầu vào trong JSON. Dùng 29 làm mốc, tối đa 3 triệu điểm/tệp, ICP bật, ngưỡng 50 mm, không dùng ALG và tắt lọc vật cản. Mảng lõi, pháp tuyến, khoảng cách, trung vị từng cặp của bản tách mô-đun khớp nguyên bản; chênh lệch khoảng cách lớn nhất 0 mm. 26.788 điểm lõi.
- 31 so với 29: trung vị tuyệt đối 17,499 mm; 24.018/26.788 lõi hợp lệ; 19,74% số lõi hợp lệ vượt 50 mm. 32 so với 29: 20,795 mm; 25.048/26.788; 20,94%. Đây là độ lệch hình học sau khi áp dụng cấu hình trên, không phải LoD95 hay kết luận biến dạng.
- Một lần cắt trên 29 dùng 400.000 điểm lấy mẫu từ đầu vào đã giới hạn 3 triệu, bước 0,5 m, lát dày 0,5 m, đường tròn khớp từ chính scan (R=3,040081 m), không dùng chuẩn thiết kế độc lập. 19 trạm: 18 trạm có số đo; phần mềm gắn 16 PASS, 2 không đạt và một không đủ điểm. Trạm −2,254 m: 8.668 điểm chọn, P95 tuyệt đối 29,135 mm, chênh bán kính −7,351 mm, chỉ 39/72 ô góc 5° có điểm nhưng chương trình vẫn gắn PASS. Số ô có điểm là phép kiểm phụ, không phải độ phủ diện tích.
- [`quality_probes.json`](quality_probes.json) là **kết quả quan sát trước sửa**, không tính là các ca nghiệm thu đạt: (1) bản đang rà hiển thị không có lõi so sánh hợp lệ trong GUI nhưng ghi số 0 ở các ô thống kê thiếu trong Excel; (2) với bộ lọc loại 24/30 lõi, trung vị thống kê 0 mm còn ma trận cặp 100 mm do lấy tập lõi khác; (3) 200 điểm trong cung 5,73° vẫn có thể được gắn PASS ở lát cắt. Xem mã nguồn ở commit/chữ ký được ghi trong căn cứ tương ứng; nếu thay đổi, chạy lại trước khi báo cáo phiên bản mới.

Đây không phải nghiệm thu Topcon ALG trên dữ liệu thật, thể tích ngoài thực địa, độ chính xác trắc địa hoặc mức biến dạng theo thời gian. Không cần thêm dữ liệu NAS để tái lập các ca đã ghi.


## Dữ liệu Topcon thực: mới kiểm được điều kiện đầu vào

Chỉ mục `nas/CHUYEN_DOI_GIENG_CHINH_2025_E57/E57_SANG_NAS.md` ghép `35.e57` với `GC2-35/SCN0001` và `36.e57` với `GC2-36/SCN0001`. Hai tệp đều một scan, không thấy pose trong header; số bản ghi header lần lượt 2.683.324 và 2.313.481. Đọc được các ma trận `gls2000.alg` ở `GC2-35`, `GC-36`, `GC2-36`; kiểm ma trận đồng nhất hợp lệ, định thức phần quay xấp xỉ 1. Không chạy áp ma trận trên dữ liệu này: không có pose trong E57 không chứng minh tọa độ xuất ở hệ cục bộ của trạm. Chưa thấy `36test.e57` tại các thư mục nguồn kiểm tra. Không dùng `36.e57` thay `36test.e57`: nhánh `GC2-36` không phải `GC-36` của cấu hình Tùng gửi.


## Sau khi áp dụng hai sửa đổi chất lượng

- Xem [kiểm tra lại khi sửa hai lỗi](quality_probes_guardrails.json): với không chồng phủ, tỷ lệ phủ đo được là 0%, còn thống kê độ lệch và so sánh thiếu để trống trong Excel. Với lọc vật cản, trung vị thống kê và trung vị ma trận cặp đều 0 mm khi chỉ dùng sáu lõi còn hợp lệ; khi bỏ lọc, trung vị cặp vẫn 100 mm. Mảng đo thô không đổi.
- Cung hẹp 5,73° với 200 điểm vẫn được chương trình đánh dấu PASS; giới hạn độ phủ lát cắt không được coi là đã sửa.
- [Kết quả toàn bộ lượt sau sửa](real_e57_guardrails.json) tách biệt bản trước sửa, trên cùng đầu vào và cấu hình. [Bảng tiết diện 29](section_29_guardrails.csv) được trích từ JSON lượt sau sửa bằng `export_section_table.py`, không phải kết quả xuất GUI. “PROGRAM_PASS” chỉ là cờ của thuật toán, không chứng minh đủ vòng hoặc đạt thiết kế.

## Lượt tiếp tục rà soát ngày 21/12/2026

Đọc [REVIEW](../docs/REVIEW.md) để đối chiếu phần đã làm ở `student/code` với bản này.

- [review_checks_final.json](review_checks_final.json): 31 passed; Ruff, pip check, CLI, probe và import đúng `.venv`/checkout. Ghi HEAD nền `01b3159`, working tree có thay đổi, hash từng tệp và lệnh thực chạy.
- [real_e57_review.json](real_e57_review.json): chạy mới trên 29/31/32; 26.788 lõi, chênh khoảng cách so payload Tùng 0 mm; đầu vào giữ nguyên hash. Chuẩn tiết diện ghi phạm vi thực dùng và 393.877 điểm.
- [section_29_review.csv](section_29_review.csv): trích bảng từ JSON mới, không phải kết quả xuất GUI. Cung thiếu vẫn có thể được chương trình đánh dấu PASS.
- [review_checks.json](review_checks.json): lần chẩn đoán ban đầu, mọi lệnh đạt nhưng kiểm hash byte giữa blob LF và checkout CRLF không khớp. Không dùng trường `payload_unchanged=false` ở đây để kết luận tệp bị sửa. Bản final giữ hai hash và kiểm cả nội dung chuẩn hóa xuống dòng lẫn byte trước/sau.

Chạy lại vào tên tệp mới (các script từ chối ghi đè):

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B -I verification/run_review_checks.py --out verification/review_checks_rerun.json
& .\.venv\Scripts\python.exe -X utf8 -B -I verification/run_real_e57.py --data-dir ../evaluation/data/e57 --out verification/real_e57_review_rerun.json
& .\.venv\Scripts\python.exe -X utf8 -B -I verification/export_section_table.py verification/real_e57_review_rerun.json verification/section_29_review_rerun.csv
```

Các probe tổng hợp đã chạy lại được lưu trong stdout của mục `quality_probes` ở JSON kiểm tra cuối. Parity và kiểm thử chức năng không thay thế kiểm chứng độ chính xác, hệ tọa độ thực địa, độ phủ trạm hay biến dạng theo thời gian.
