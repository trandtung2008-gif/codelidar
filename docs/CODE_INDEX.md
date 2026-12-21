# Chỉ mục mã nguồn và kiến trúc

Luồng vào: `PhanMem_QuanTrac_HamLo.py` hoặc `python -m hamlo` → GUI → mô-đun nghiệp vụ xác định bên dưới. Tìm theo định danh hàm/lớp thay vì số dòng thay đổi khi sửa mã.

| Nhóm | Điểm cần đọc | Vai trò |
|---|---|---|
| Cài đặt/khởi chạy | `pyproject.toml`, `hamlo.app` | Khai báo gói/thư viện, cửa sổ Tk và vòng lặp GUI. |
| Dữ liệu vào | `read_point_cloud`, `read_e57_points`, `read_topcon_alg`, `validate_topcon_e57` | Nạp điểm, kiểm tra định dạng và pose, đọc metadata Topcon. Không chuyển CLR thành E57. |
| Hình học | `voxel_downsample`, `icp_align`, `estimate_normals`, `robust_circle_fit` | Giảm mẫu khi tính toán, căn chỉnh, pháp tuyến, khớp tròn. Không giảm dung lượng lưu trữ nguồn. |
| Bề mặt | `analyse_surface`, `surface_core_filter`, `summarise_surface`, `cycle_comparison` | Thống kê theo mốc, phủ và vùng; cặp ma trận không thay thế lần so sánh trực tiếp độc lập. |
| Tiết diện | `find_tunnel_axis_and_boundaries`, `segment_surfaces`, `design_boundary`, `analyse_stations` | Trục, phân vùng, nguồn chuẩn, khoảng cách và thống kê tại trạm. |
| Thể tích | `shaft_volume_reference`, `shaft_volume_radii`, `calculate_shaft_volumes` | Giới hạn Z/dải thành, hỗ trợ cung, miền chung, đoạn đủ vòng và thể tích. |
| Giao diện | `SurfaceMonitorApp`, `SurfaceOverlayDialog`, `ShaftVolumePanel`, `DecompositionDialog` | Các cửa sổ, thao tác đặt mốc, hiển thị và xuất kết quả. |

## Cây mã

`src/hamlo/io/` đọc dữ liệu/ALG, `geometry/` xử lý hình học, `analysis/` thực hiện các phép phân tích, và `ui/` phục vụ hiển thị/xuất. [CODE_SYMBOLS.json](../CODE_SYMBOLS.json) chỉ đường dẫn/số dòng của từng hàm và lớp.

## Sơ đồ chỉnh sửa được

- [Component](uml/component.puml) và [Deployment](uml/deployment.puml).
- [Activity: so bề mặt và gán ALG](uml/activity_surface_alg.puml).
- [Activity: kiểm hỗ trợ và tính thể tích](uml/activity_shaft_volume.puml).
- [Activity: trích tiết diện và xác nhận chuẩn](uml/activity_sections.puml).
- [Activity: kiểm thử đối chiếu](uml/activity_validation.puml).

## Hợp đồng và cập nhật chỉ mục

Xem [ARCHITECTURE](ARCHITECTURE.md) về đơn vị, NaN, `comparison_distances`, nguồn chuẩn `reference_label` và vị trí điểm lõi khi vẽ 3D. Chạy `python -B scripts/update_code_index.py` để tạo lại `CODE_SYMBOLS.json` sau khi đổi mã. [Xuất PDF UML](PLANTUML_VSCODE.md).
