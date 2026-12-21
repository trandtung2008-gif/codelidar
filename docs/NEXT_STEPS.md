# Phần còn cần kiểm chứng

Sau [lượt kiểm thử mở rộng](FOLLOWUP_REVIEW.md), các lỗi vòng đời kết quả, thống kê thiếu/một trạm, tham số cắt, CSV và lưu Excel đã được sửa. Bộ kiểm thử hiện có 73 ca đạt; không cần chạy lại nếu mã và điều kiện không đổi.

1. **Độ phủ tiết diện:** đã có ca đủ vòng, cung hẹp, nửa vòng và mật độ không đều. Cung 5,73° vẫn PASS với 2/72 ô góc. Cần định nghĩa hỗ trợ góc/phạm vi áp dụng và kiểm trên ca có đáp án trước khi đổi quyết định trạm; không lấy một ngưỡng ô góc tùy ý làm chuẩn nghiệm thu.
2. **Nhận dạng thành giếng:** đã tách riêng phép phân loại với trục/tâm đúng, mảng lệch ±100/±200 mm và vật cản. Lệch ±200 mm bị loại hết bởi dải 150 mm. Cần phương pháp phân biệt lệch thành thật với vật cản/che khuất, đánh giá điểm bỏ sót và giữ nhầm trên dữ liệu có nhãn, rồi kiểm cả bước tìm trục.
3. **Chuẩn và thời gian:** xác định mục tiêu mô tả scan hay biến dạng giữa kỳ; cần chuẩn chung, hệ tọa độ, thứ tự thời gian và nguồn độc lập. Chuẩn tự khớp không phải thiết kế.
4. **ALG thực địa:** ca tổng hợp đã kiểm không áp hai lần. Vẫn cần xác nhận hệ E57 và ghép đúng trạm/ALG trước khi áp dữ liệu thật. Không thay `36test.e57` bằng `36.e57` hoặc coi không có pose là tọa độ cục bộ.
5. **Căn chỉnh/độ bất định:** cần ca biến đổi biết trước và vùng kiểm tra độc lập; chưa có LoD95 hay căn cứ gọi 50 mm là ngưỡng biến dạng. Thể tích đã đối chiếu giải tích trên dữ liệu tổng hợp; chưa có chuẩn thể tích ngoài thực địa.
6. **Báo cáo và dùng thử:** các luồng Tk tổng hợp và Excel đã kiểm; còn GUI với dữ liệu lớn, cài máy khác, hiệu năng có kiểm soát và đối chiếu sáu hình báo cáo bằng đúng nguồn/cấu hình.

Giữ bằng chứng mới dưới tên riêng khi mã/điều kiện đổi, không ghi đè kết quả cũ. Không suy nghiệm thu chất lượng từ parity hoặc từ hai test đang mô tả giới hạn đã biết.
