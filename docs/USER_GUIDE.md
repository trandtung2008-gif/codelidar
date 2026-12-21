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
