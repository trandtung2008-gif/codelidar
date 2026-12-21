# Hợp đồng dữ liệu và điểm sửa mã

## Luồng đang dùng

`Chay_Phan_Mem.bat` hoặc `python -m hamlo --data-dir <thư mục làm việc>` → `hamlo.app.main` → một Tk root → `SurfaceMonitorApp`. Từ đây mở hộp thoại tiết diện, chồng lớp và bảng thể tích. `MultiDayTunnelApp` còn trong mã tương thích, nhưng entrypoint mới không cung cấp vòng chuyển hầm/bề mặt của repo cũ.

Không tự áp ma trận từ JSON mẫu. GUI giữ điểm trong tệp ở `clouds`; `_cloud_before_icp` tạo tọa độ sau ALG khi được gán. Kết quả ICP được lưu riêng; không ghi lại dữ liệu đầu vào.

## Đơn vị và thiếu dữ liệu

- XYZ, biên tiết diện, bán kính, `surface_distance` và các đại lượng hình học tiết diện dùng mét.
- `surface_distances` trả khoảng cách/sigma bằng mét; `analyse_surface` đổi `dists` và `sigmas` sang mm. `dists` có dạng `(số lõi, số file)`; cột mốc bằng 0 theo quy ước.
- NaN biểu thị không có phép đo; tỷ lệ độ phủ có thể bằng 0. Thống kê thiếu không được thay bằng 0 khi xuất báo cáo. Sigma không tự tạo thành LoD95.
- `comparison_distances(result)` áp mặt nạ lọc chung, không sửa `result["dists"]`. Với ALG, `surface_core_filter` biến đổi lõi ngược về hệ cục bộ mốc để phân loại.
- Ma trận cặp là trung vị/P99 của hiệu hai trường khoảng cách tại cùng lõi; không phải một lượt đăng ký/so sánh độc lập giữa mỗi cặp.

## Hiển thị và phiên kết quả

Bản đồ và màu 3D dùng trường khoảng cách đã tính; vị trí 3D là điểm lõi mốc, không phải đám mây mục tiêu được dựng lại. Dùng cửa sổ chồng lớp nếu cần xem hình học trước/sau ICP. Vùng thiếu hoặc bị lọc không được tô như độ lệch 0.

Khi thêm/xóa file, đổi mốc, cách gán ALG hoặc chạy phân tích mới, hủy kết quả cũ và đóng cửa sổ 3D/chồng lớp. Đọc file thất bại hoàn toàn giữ nguyên đầu vào/kết quả trước đó. Khi đổi ngưỡng/lọc, đóng cửa sổ chứa ảnh chụp kết quả cũ rồi cập nhật bảng/đồ thị. Nếu phân tích lỗi, không được xuất bảng của lượt trước. Trạng thái tổng thể phải nêu khi có file không có lõi so sánh hợp lệ.

## Chuẩn tiết diện

`source=manual` là tham số nhập tay; `source=auto` là mặt bao từ dữ liệu, không phải bản vẽ thiết kế. `reference_scope` ghi `interval`, `whole_cloud_fallback` hoặc `whole_cloud`; `s_ref` và `n_ref` mô tả đầu vào thực dùng, `requested_s_ref` giữ khoảng yêu cầu. Fit giếng tròn toàn file có thêm `sample_stride`. `reference_label` được dùng chung ở GUI và Excel.

Không diễn giải `pass` tại trạm như bằng chứng độ phủ. Phân loại thành và điều kiện dung sai còn là thuật toán cũ; thay phương pháp phải có ca đối chứng riêng.

`station_summary` có `n_dr`: một trạm giữ số đo ΔR nhưng `dr_span=NaN`; không có số đo thì các thống kê bán kính là NaN. Biến thiên cần ít nhất hai trạm. Mỗi hàng từ `analyse_stations` giữ `station_step`; đoạn đạt dùng bước thực. Bước/nửa bề dày phải hữu hạn và dương; tối đa `SEC_MAX_STATIONS=10000` để giới hạn công việc, không phải ngưỡng chất lượng.

Bảng thể tích hủy kết quả khi đổi tham số, phạm vi hoặc danh tính mảng tọa độ đầu vào. Excel ghi bước thực, miền/cung chung và đoạn đủ vòng; không bắc cầu qua khoảng thiếu dữ liệu. [Kiểm giải tích và GUI](FOLLOWUP_REVIEW.md).

## Cập nhật chỉ mục

Sau khi đổi hàm/lớp/chỗ đặt mã, chạy:

```powershell
& .\.venv\Scripts\python.exe -B scripts/update_code_index.py
```

[CODE_SYMBOLS.json](../CODE_SYMBOLS.json) được sinh bằng AST, gồm định nghĩa cấp mô-đun và phương thức lớp; [CODE_INDEX](CODE_INDEX.md) giải thích trách nhiệm và liên kết UML.
