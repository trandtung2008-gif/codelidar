# Cài đặt và sử dụng bản mô-đun

## Khởi chạy

1. Mở thư mục gốc repo trong VS Code. Dùng Python Windows x64 có Tk và cài dependency trong môi trường riêng của bản mới. Không đổi môi trường của thư mục `student/code`.
2. Tạo môi trường và cài gói từ gốc repo:

~~~powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-windows.lock
& .\.venv\Scripts\python.exe -m pip install --no-deps -e '.[e57,dev]'
& .\.venv\Scripts\python.exe -m hamlo
~~~

Nếu không có đúng Python này, không tự xem một bản khác là đã tái lập: ghi phiên bản dùng được và chạy kiểm thử trước. LAS/CSV không cần pye57; E57 cần gói này.

## Thao tác

1. **Bề mặt:** chọn các bản sao E57 để chạy, chọn tệp mốc, đặt ngưỡng và tùy chọn ICP/lọc, rồi phân tích. Sau khi đổi tệp mốc hoặc cách quy chiếu, phải phân tích lại.
2. **Gán ALG (nếu có provenance):** chỉ chọn E57 cục bộ đúng một scan và ALG của đúng trạm. Nếu file đã có pose không đơn vị, dùng chế độ giữ tọa độ tệp. Không đoán cặp file theo tên và không trộn dữ liệu trong các hệ không đối chiếu được.
3. **Chồng lớp:** ghi rõ đang xem trước hay sau ICP. Không lấy hình đã căn để chứng minh độc lập rằng không có sai lệch.
4. **Tiết diện:** có thể mở một tệp, kiểm trục và nguồn chuẩn rồi ghi bảng theo trạm. Khớp với chính dữ liệu không phải so với chuẩn thiết kế.
5. **Thể tích:** chọn khoảng Z, bước cắt và dải thành; kiểm độ phủ chung, đọc riêng đoạn đủ vòng. Nếu không đủ, ghi “không đủ quan sát”, không điền số 0.
6. **Xuất:** dùng thư mục thử riêng; một số chức năng có thể xuất cạnh E57 bản sao. Đính kèm cấu hình và hình/bảng có định danh, không sửa dữ liệu gốc.

Các thao tác và tiêu chí có trong [kịch bản thử](TEST_PLAN.md); không mặc định xem đã kiểm hết hành vi trên GUI.

## Trạng thái máy hiện tại và kiểm tra

Ngày 21/12/2026 đã tạo `.venv` riêng trong `code_git`, cài theo tệp khóa và kiểm import đúng `code_git/src/hamlo`. Có thể mở `Chay_Phan_Mem.bat` hoặc chạy `& .\.venv\Scripts\python.exe -m hamlo --data-dir <thư_mục_bản_sao>`. Đây là cài mới trên cùng máy; chưa xác nhận cài trên máy khác.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B -I -m pytest -p no:cacheprovider -q tests
& .\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests scripts verification/run_review_checks.py verification/probe_geometry_followup.py
& .\.venv\Scripts\python.exe -m pip check
```

Màu trong cửa sổ 3D biểu thị trường khoảng cách trên điểm lõi mốc đã áp bộ lọc; vùng thiếu không được vẽ. Dùng chồng lớp để xem hình học các đám mây trước/sau ICP. Khi phân tích lỗi, kết quả lượt trước được xóa và cần phân tích lại trước khi xuất.

Nguồn chuẩn tự khớp hiện ghi đúng phạm vi thực dùng và số điểm; không coi nhãn trạm ĐẠT là xác nhận đủ vòng hoặc đạt thiết kế. [Các giới hạn đã đo](FOLLOWUP_REVIEW.md).

## Sau lượt sửa tiếp theo

CSV/TXT dùng dấu phẩy, có dòng tiêu đề, ba cột đầu là X/Y/Z theo mét và ít nhất 10 điểm hữu hạn. Một hàng, thiếu cột hoặc dữ liệu số sai sẽ có thông báo lỗi.

Thêm/xóa file sẽ xóa kết quả bề mặt và đóng 3D/chồng lớp cũ; bấm phân tích lại trước khi xuất. Đổi tham số hoặc đầu vào thể tích cũng hủy kết quả và khóa nút xuất. Nếu Excel đang mở báo cáo, đóng file rồi xuất lại.

Một trạm vẫn hiển thị bán kính đo được nhưng chưa đủ để tính biến thiên. Có trạm thiếu thì chưa kết luận toàn phạm vi. Nhãn trong dung sai chỉ nói về trạm có số đo; cung hẹp và bộ lọc thành vẫn có giới hạn trong [rà soát mới](FOLLOWUP_REVIEW.md).
