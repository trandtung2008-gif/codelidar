# Kịch bản kiểm thử và truy vết

| Ca | Dữ liệu/thiết lập | Kỳ vọng và hiện vật | Mã |
|---|---|---|---|
| P01 | Cùng Python/phụ thuộc, payload nguyên bản và bản mô-đun, nhập không chạy GUI | Kết quả toán học/tệp được đối chiếu; không coi thời gian thực thi hay đường dẫn là chênh thuật toán. | NFR-01/04 |
| P02 | 29/31/32 E57; 29 mốc; tối đa 3M điểm/tệp; 50 mm; ICP bật; lọc vật cản tắt; không tự gán ALG | Ghi số lõi, số hợp lệ, trung vị tuyệt đối, tỷ lệ vượt ngưỡng, trạng thái ICP từng cặp; lưu JSON và so lại số lịch sử đúng cấu hình. | FR-01/02, NFR-03 |
| P03 | Bộ mặt phẳng tổng hợp dịch biết trước, và ca không có quan sát chung | Ca thiếu phải không bị diễn giải là ổn định. Kiểm mặt nạ, mẫu số, kết quả trên màn hình/Excel riêng. | FR-02/06, NFR-03/04 |
| P04 | Vòng tròn biết bán kính; một E57 theo trạm khi có thể | Chỉ dùng sai khác đa giác nếu đúng biên 96 đoạn và khoảng cách đến cạnh; ghi phép đo, trạm, độ dày, độ phủ, hình/bảng. | FR-03, NFR-04 |
| P05 | ALG tổng hợp tịnh tiến/quay hợp lệ, sai hàng cuối/sai phép quay/ZIP nhiều ALG; E57 pose hoặc nhiều scan nếu có | Ma trận hợp lệ đọc đúng; lỗi có thông báo; kiểm rằng ứng dụng không áp dụng hai lần. | FR-05, NFR-02 |
| P06 | Trụ bán kính cố định đủ vòng; trụ thiếu góc; tham số Z không hợp lệ | Đối chiếu công thức đa giác 72 cạnh, sau đó đánh giá chênh so với tròn giải tích. Miền thiếu chỉ báo độ phủ hoặc không đủ cho đoạn kín. | FR-07, NFR-03/04 |
| P07 | GUI: đổi mốc, chồng lớp, xuất; một tệp để trích tiết diện | Thông báo/cửa sổ đúng, tạo đúng tệp vào thư mục dùng thử, input không thay đổi. Smoke test mở cửa sổ không chứng minh cả luồng. | FR-01/03/06, NFR-01/02 |
| P08 | Đối chiếu manifest E57 với hồ sơ GIS-03 | Hash và định danh đúng; tên gợi ý trong JSON không đủ để ghép cặp cho phép áp dụng ALG. | FR-04, NFR-02 |

## Dữ liệu dùng lại

- Từ thư mục cùng cấp với repo: `../evaluation/DATA_MANIFEST.csv`, `data/e57/{29,31,32}.e57`, ca đối chứng dưới `ground_truth/`, và `evidence/` lịch sử. Dùng bản sao, không tải lại NAS.
- Các cặp `36test.e57 / GC-36.zip` và `35.e57 / GC2-35.zip` trong JSON đầu tệp nộp là gợi ý của tác giả, không phải xác nhận đúng hệ/scan.
- PASS nếu có đầu vào, đáp án độc lập hoặc đối chiếu đã xác định, lệnh/tham số và đầu ra. PARITY chỉ chứng minh bản tách lặp lại bản gốc, kể cả khi bản gốc có hạn chế. Không có mẫu đủ điều kiện thì BLOCKED/NOT RUN; không suy từ kiểm tra tĩnh.

Ghi kết quả chạy tách khỏi kế hoạch: commit, input/hash, môi trường, cặp/mốc, vùng phủ, ngưỡng, kết quả quan sát, trạng thái, và giới hạn. Không chép kết quả cũ làm kết quả mới.
