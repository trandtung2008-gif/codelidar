# Xem và xuất sơ đồ trong VS Code

Cấu hình dự án được chuyển từ working tree `../code/.vscode` và `../code/scripts/export_plantuml_pdf.ps1` ngày 21/12/2026. Không sửa User Settings hoặc repo cũ. Mã `.puml` của repo mới vẫn ở `docs/uml/`.

1. Mở thư mục `code_git` bằng VS Code, mở và lưu một tệp `.puml`.
2. Xem bằng `Alt+D` của extension `jebbs.plantuml` (cấu hình render cục bộ).
3. Chọn **Tasks: Run Task → PlantUML: Export PDF (Vietnamese)**.
4. Kết quả PDF/SVG ở `artifacts/plantuml_pdf/`; thư mục này được bỏ qua bởi Git.

Task nằm ở [.vscode/tasks.json](../.vscode/tasks.json), gọi [script PowerShell](../scripts/export_plantuml_pdf.ps1). Script dùng Java + PlantUML tạo SVG rồi Chrome/Edge headless tạo PDF qua profile tạm; cửa sổ trình duyệt của người dùng không được sử dụng. `ExecutionPolicy Bypass` của task chỉ áp dụng cho tiến trình đó.

Máy hiện tại có Java và JAR ở `C:/Users/Admin/.plantuml/1.2026.10/plantuml.jar`. Khi chuyển máy, cài Java và cung cấp JAR bằng `-PlantUmlJar`; cấu hình extension cũng cần trỏ đúng JAR cục bộ. Không coi đường dẫn này là thành phần được đóng gói trong repo.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/export_plantuml_pdf.ps1 -InputFile docs/uml/component.puml
```

Đã chạy tác vụ trên `component.puml`, xuất PDF một trang bằng Chrome, render bằng Poppler và xem ảnh: chữ tiếng Việt có dấu, không cắt sơ đồ. [PDF mẫu cục bộ](../artifacts/plantuml_pdf/component.pdf) không đi theo Git; có thể tái tạo bằng task trên. Chưa xuất/kiểm trực quan tất cả sơ đồ và chưa in ra máy in vật lý.

Mở PDF bằng extension được gợi ý trong `.vscode/extensions.json`, hoặc Chrome/Edge và dùng `Ctrl+P` khi cần in.
