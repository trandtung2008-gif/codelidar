# Điểm bắt đầu 3DCloud

Cập nhật sau lượt kiểm thử mở rộng 21/12/2026. Đọc [chỉ mục mã](docs/CODE_INDEX.md), [rà soát mới nhất](docs/FOLLOWUP_REVIEW.md) và [hợp đồng dữ liệu](docs/ARCHITECTURE.md).

- Upstream `800896c`; nhánh nội bộ `review/modularize-lidar`; HEAD nền `01b3159`. Bằng chứng ghi trạng thái trước commit hoàn thiện; hash mã thực chạy nằm trong JSON kiểm thử. Chưa push.
- `codelidar` là bản nộp ghép JSON/BAT/Python, giữ nguyên; mã làm việc ở `src/hamlo`. Checkout dùng CRLF còn blob Git dùng LF, không nhầm khác hash byte với khác nội dung. Không sửa `../code` hoặc dữ liệu gốc.
- Đã đối chiếu công việc ở `../code`: xử lý dữ liệu thiếu, màu 3D, nguồn chuẩn, trạng thái ICP, dò tệp và môi trường riêng. [Lượt đầu](docs/REVIEW.md).
- Lượt tiếp theo đã sửa kết quả cũ khi thêm/xóa file, thống kê/báo cáo một trạm hoặc thiếu trạm, bước cắt không hợp lệ, CSV thiếu dữ liệu và lỗi lưu Excel. Kiểm gán ALG lặp lại và luồng thể tích Tk/Excel.
- `.venv` riêng Python 3.12.10 x64, theo `requirements-windows.lock`; gói editable trỏ đúng repo. **73 kiểm thử đạt**, Ruff/pip check/CLI đạt. [Bằng chứng](verification/followup_checks.json). Hai test mô tả giới hạn phương pháp không phải nghiệm thu chất lượng.
- [Kiểm hình học](verification/geometry_followup.json): thể tích trụ thuôn, bước không chia hết, thiếu cung/chiều cao và tịnh tiến đúng đáp án đã nêu. Cung 5,73° vẫn PASS; mảng thành lệch ±200 mm bị lọc hết trong ca tổng hợp. Chưa sửa hai giới hạn phương pháp này.
- [E57 chạy lại sau sửa](verification/real_e57_followup.json): 29/31/32, parity điểm lõi/pháp tuyến/khoảng cách/ma trận cặp; chênh lớn nhất 0 mm; hash đầu vào trước/sau không đổi. [Bảng tiết diện 29](verification/section_29_followup.csv). Parity không chứng minh chất lượng dữ liệu.
- Đã thêm task VS Code/PlantUML, xuất và kiểm trực quan PDF component. [Cách dùng](docs/PLANTUML_VSCODE.md).
- Còn thiếu chuẩn độc lập, xác nhận ALG thực địa, LoD95/vùng ổn định, kiểm GUI dữ liệu lớn/cài máy khác. [Việc tiếp theo](docs/NEXT_STEPS.md).
- Bộ E57 và hồ sơ lịch sử ở `../evaluation`; không dùng kết quả cũ như kết quả mới. JSON đầu payload chỉ là ví dụ của Tùng, không tự ghép ALG.

[So sánh](docs/UPSTREAM_COMPARISON.md) · [Yêu cầu](docs/REQUIREMENTS.md) · [Kịch bản](docs/TEST_PLAN.md) · [Hướng dẫn báo cáo](docs/REPORT_HANDOFF.md) · [Cài đặt/sử dụng](docs/USER_GUIDE.md).
