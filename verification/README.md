# Kiểm chứng bản 3DCloud mới

Rà trên nhánh `review/modularize-lidar`, bản gốc Tùng ghim tại `800896cae5aa3bf899396167a0ff21a5599f688b`. Thử đối chiếu với phần Python của đúng blob Git, không dùng `student/code` làm nguồn cho gói `hamlo` mới. Python 3.12.10 Windows từ môi trường đã cài của bản trước chỉ cung cấp thư viện; kiểm tra cài sạch trên máy khác chưa làm.

## Chạy lại

Chạy tại gốc của repo mới. `$py` ví dụ dưới đây chỉ dùng nếu môi trường Python của bản cũ vẫn có sẵn; có thể thay bằng môi trường Python 3.12 với phụ thuộc đã cài theo README của repo mới.

```powershell
$py = '..\code\.venv\Scripts\python.exe'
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
