# Nhu cầu và yêu cầu 3DCloud

FR-01–04 kế thừa mã số của bản trước. FR-05–07 ghi nhận phạm vi tăng thêm của bản Tùng, không mặc nhiên là yêu cầu chính thức trong phiếu giao đề tài.

| Mã | Nhu cầu nghiệp vụ |
|---|---|
| BN-01 | Đối chiếu hình học nhiều lượt có mốc và vùng hiểu được. |
| BN-02 | Diễn giải hình dạng tiết diện theo trạm/chuẩn, và thể tích chỉ trên miền đủ bằng chứng. |
| BN-03 | Tái lập được các kết quả từ dữ liệu, mã, tham số và bằng chứng. |

| Mã | Yêu cầu chức năng và tiêu chí quan sát |
|---|---|
| FR-01 | Nạp E57 cục bộ, chọn thứ tự và mốc; chặn dưới hai tệp khi so bề mặt, xác định đúng từng mốc/ca. |
| FR-02 | Cho 29 làm mốc, xuất thống kê 29–31/29–32 gồm đơn vị, độ phủ và số lõi hợp lệ, trung vị tuyệt đối và tỷ lệ vượt ngưỡng. Vùng thiếu không phải 0. |
| FR-03 | Với ít nhất một E57, trích trục/vùng thành và bảng/hình theo trạm gồm nguồn chuẩn, bán kính, P95, độ phủ và đơn vị. Tự khớp khác chuẩn thiết kế. |
| FR-04 | Tra CLR↔E57, ghi định danh, nguồn, metadata và trường chưa xác định. Lưu bên ngoài mã; phần mềm không chuyển CLR. |
| FR-05 | Khi dùng ALG, kiểm định dạng, ma trận, một scan và pose; ghi tệp được gán, chỉ áp dụng một lần. |
| FR-06 | Chồng lớp trước/sau ICP: nhận diện đúng tệp và hệ tọa độ, và không nói căn chỉnh thành công khi thiếu cặp/ICP không áp dụng. |
| FR-07 | Ước tính thể tích với cùng vùng Z/góc được quan sát giữa các tệp; phân biệt miền chung và đoạn đủ vòng, thiếu thì báo không đủ. |

| Mã | Yêu cầu phi chức năng và tiêu chí quan sát |
|---|---|
| NFR-01 | Windows x64, môi trường tái lập, không yêu cầu đường dẫn máy của Tùng; ghi phiên bản thực chạy và điểm chưa xác nhận. |
| NFR-02 | Không đổi dữ liệu nguồn; xuất tại thư mục làm việc; giữ provenance, phiên bản, tham số và nhật ký. |
| NFR-03 | Dễ hiểu và không kết luận quá bằng chứng: đơn vị, dấu, mốc, độ phủ, mẫu số và thông báo khi thiếu hoặc có sai khác. Ngưỡng 50 mm không phải LoD95. |
| NFR-04 | So thuật toán trên ca có đáp án và ca thật; hiệu năng chỉ ghi với cấu hình, khối lượng và môi trường đã đo. |

Xem [kịch bản và truy vết](TEST_PLAN.md); hàng nào thiếu phép đo hoặc chỉ có kiểm tra mã thì không gắn PASS cho toàn yêu cầu.
