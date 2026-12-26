# UML 3DCloud — bản cập nhật theo mã thực tế

**Nguồn đối chiếu:** nhánh `review/modularize-lidar`, commit `67b0e0dd6f6dbe0dda172ffcf30a255ac21c9acd`. HEAD và nhánh trên GitHub khớp tại lúc bắt đầu; không đổi mã chức năng. Các sơ đồ mô tả triển khai/luồng thực tế hoặc quy trình kiểm chứng, không phải chứng nhận nghiệm thu.

| Sơ đồ | Nội dung | Tham chiếu mã |
|---|---|---|
| [component](component.svg) | Lớp thành phần và trách nhiệm | src/hamlo/app.py, ui/, analysis/, io/, geometry/ |
| [deployment](deployment.svg) | Chạy cục bộ, tệp nguồn và đầu ra | app.py, io/point_cloud.py, io/topcon.py, Chay_Phan_Mem.bat |
| [activity_input_loading](activity_input_loading.svg) | Nạp E57/LAS/CSV/TXT, kiểm ALG | io/point_cloud.py: read_point_cloud(), read_e57_points(); io/topcon.py; ui/surface_app.py: load_paths() |
| [activity_surface_alg](activity_surface_alg.svg) | So sánh nhiều lượt E57, ALG, ICP, khoảng cách có dấu và mặt nạ | ui/surface_app.py: set_topcon_alg(), _cloud_before_icp(), run_analysis(); analysis/surface.py: analyse_surface(), cycle_comparison(); io/topcon.py |
| [activity_sections](activity_sections.svg) | Trục, phân vùng, chuẩn, trạm và đánh giá tiết diện | ui/section_dialog.py: _load_and_process(), _refresh_design_inner(); analysis/reference.py, analysis/sections.py |
| [activity_shaft_volume](activity_shaft_volume.svg) | Thể tích miền quan sát chung và đoạn đủ vòng | ui/shaft_volume_panel.py: calculate(), export(); analysis/shaft_volume.py: calculate_shaft_volumes() |
| [activity_validation](activity_validation.svg) | Quy trình kiểm chứng và truy vết | tests/, verification/, docs/TEST_PLAN.md (quy trình kiểm chứng, không phải luồng UI) |
| [sequence_result_lifecycle](sequence_result_lifecycle.svg) | Hủy phiên cũ, phân tích, cập nhật và xuất | ui/surface_app.py: load_paths(), _clear_surface_result(), run_analysis(), export_excel() |

Mỗi sơ đồ có `.puml` chỉnh sửa được, SVG phóng to không vỡ chữ và PNG DPI cao tiện chèn báo cáo. Dùng SVG khi in hoặc đưa vào Word/slide; không ép sơ đồ dài vào một slide nhỏ. Các ô thiếu dữ liệu ghi NaN/None, không thay bằng 0. Điểm mốc zero theo quy ước; không khẳng định phù hợp ground truth. Chuẩn tự động không phải thiết kế độc lập. ICP và tích phân vùng quan sát chung có giới hạn; không dùng cho quyết định an toàn hiện trường khi chưa có kiểm chứng.

Xem [hướng dẫn xuất PlantUML](../PLANTUML_VSCODE.md) để xuất PDF. Các ảnh được sinh offline từ PlantUML với font Arial, PNG DPI 170.
