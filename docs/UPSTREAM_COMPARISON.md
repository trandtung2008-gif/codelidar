# So sánh mã Tùng với bản nội bộ trước

## Xuất phát điểm

| Bản | Nguồn nhận diện | Phạm vi so |
|---|---|---|
| Mã Tùng cập nhật | `student/code_git`, `800896c`, tệp `codelidar` | JSON danh mục E57/ALG, launcher BAT, chương trình Python và README rất ngắn. |
| Ảnh chụp đầu vào trước | `student/code/snapshot/PhanMem_QuanTrac_HamLo.py`, trên baseline `d7cef08` | So AST ở cấp định nghĩa với phần Python trong bản mới, không tính thay đổi định dạng. |
| Bản nội bộ đã tổ chức | `student/code/src/hamlo`, baseline `d7cef08`, có tài liệu làm việc cập nhật ngoài commit | Đối chiếu cấu trúc, giao diện, các biện pháp xử lý vùng thiếu và kiểm thử; không phải tổ tiên Git của mã mới. |

Không merge hai lịch sử không liên quan. Tạo nhánh từ chính bản Tùng; mang lại cấu trúc và kiểm thử có ích bằng các thay đổi truy vết được. Giữ nguyên bản nội bộ cũ và tệp thô upstream.

## Nội dung thay đổi có ý nghĩa

| Chủ đề | Thay đổi thấy trong mã Tùng | Việc kiểm khi chuyển sang mã mới |
|---|---|---|
| Mốc so sánh | Đặt tệp đã chọn lên đầu; hủy bảng/kết quả cũ và yêu cầu chạy lại. | Kiểm đổi mốc trước/sau một lượt; không hiển thị lại kết quả theo mốc cũ. |
| Hệ tọa độ | Đọc `gls2000.alg` hoặc ZIP có đúng một ALG; kiểm ma trận quay hợp lệ, E57 một lượt và không có pose khác đơn vị trước khi cho gán. | Gắn đúng tệp từng trạm; thử ALG hợp lệ, ma trận không hợp lệ và E57 không đủ điều kiện. Không tự gán hai cặp tên trong JSON mẫu. |
| Chồng lớp | Phân biệt tọa độ từ tệp/ALG trước ICP và hình sau khi áp dụng ICP. | Lưu mode/tệp đang xem; tránh dùng chính bản đã căn làm bằng chứng độc lập. |
| Lọc vùng | Dùng tọa độ cục bộ của trạm mốc để phân loại/lọc vật cản dù đám mây có thể đã được quy chiếu. | Kiểm bất biến khi cùng biến đổi toàn bộ dữ liệu và ma trận; kiểm bảng so sánh dùng đúng mẫu số. |
| Thể tích | Luồng mới ước tính bán kính theo 72 cung đều, sàng hỗ trợ trên/dưới mặt lát, tính diện tích đa giác và tích phân hình thang trên phần quan sát chung. | Kiểm trụ đủ vòng, trụ thiếu cung và dữ liệu bất hợp lệ; tách thể tích miền chung và đoạn liên tục đủ vòng. Không coi thiếu cung là thể tích 0. |
| Tiết diện | Các hàm chính và hộp thoại của snapshot cũ giữ cùng cây cú pháp; chưa đủ để khẳng định kết quả vì còn cấu hình, dữ liệu và cách gọi. | Lặp ca đối chứng và ít nhất một dòng theo trạm trên E57 nếu dữ liệu/môi trường cho phép. |
| Lối thao tác cũ | Không còn hai hàm `detect_mode`, `save_last_folder` ở cấp mô-đun; giao diện bề mặt đổi các nút chọn thư mục/chế độ cũ. | Không chép lại giao diện cũ chỉ để giữ nút; cập nhật lại hướng dẫn và chỉ giữ đường dẫn tương thích cần thiết. |

Đối chiếu tĩnh: 55 → 62 định nghĩa cấp mô-đun trong hai payload Python; 9 thêm, 2 bỏ, 7 có thân/hình thức cú pháp thay đổi. Đây là thống kê nội dung mã, không phải số tính năng hoàn tất. Với `analyse_surface` (so bề mặt), cách tính dùng điểm lõi và pháp tuyến rút gọn, không phải hiện thực đầy đủ M3C2.

## Không được chuyển kết luận cũ sang bản mới

- Số đối chiếu 29–31/29–32 và ca chuẩn 96 cạnh trong `../evaluation/evidence` là lịch sử của bản trước. Ghi phiên bản và điều kiện mới nếu chạy lại.
- Độ phủ bằng không là không có bằng chứng, dù một ô tổng hợp của mã nguồn có thể hiện 0. Cần xem số lõi hợp lệ và mặt nạ; không gọi là “ổn định”.
- Đoạn đủ vòng và miền góc–cao độ chung có ý nghĩa khác nhau. Không suy rộng cho toàn giếng, an toàn công trình hay biến dạng theo thời gian.
