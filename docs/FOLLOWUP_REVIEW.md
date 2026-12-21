# Kiểm thử mở rộng và sửa lỗi tiếp theo

Tiếp nối lượt rà soát ngày 21/12/2026. Repo `student/code_git`, nhánh `review/modularize-lidar`, HEAD nền `01b315916cc56be485d8131f2bcb5cd9fcd63763`; upstream ghim `800896cae5aa3bf899396167a0ff21a5599f688b`. Tại thời điểm chạy kiểm thử, mã sửa chưa commit/push; dùng hash từng tệp trong bằng chứng để xác định bản thực chạy. [Lượt trước](REVIEW.md) giữ nguyên số liệu lịch sử.

## Lỗi đã sửa

| Vấn đề | Hành vi sau sửa | Kiểm tra |
|---|---|---|
| Thêm/xóa file còn bảng, kết quả cặp hoặc cửa sổ cũ | Hủy kết quả bề mặt, bảng, đồ thị 3D và chồng lớp khi đầu vào đổi; đọc file thất bại hoàn toàn giữ kết quả của đầu vào cũ. | Tk thật: phân tích ba file, mở 3D/chồng lớp, xóa một file; nạp lỗi và nạp thành công. |
| Một trạm lệch +20 mm bị tổng hợp thành 0 | Giữ số đo trạm; số đo thiếu là NaN; biến thiên cần ít nhất hai trạm. Báo cáo thiếu trạm không kết luận toàn phạm vi; nhãn đạt chỉ nói dung sai tại trạm có số đo. | Ca rỗng/một trạm/nhiều trạm, kiểm cả số liệu và văn bản báo cáo. |
| Bước trạm 0/âm/NaN/Inf hoặc quá nhỏ gây vòng lặp lớn | Từ chối bước và nửa bề dày không hợp lệ trước khi tính; tối đa 10.000 trạm; kiểm trạm tăng nghiêm ngặt. Độ dài đoạn đạt dùng bước thực. | Ca tham số lỗi, bước 10⁻¹² m và đoạn đạt với bước 0,25 m. Giới hạn 10.000 là giới hạn tính toán, không phải tiêu chí chất lượng. |
| CSV một hàng gây IndexError | Dữ liệu luôn được đọc thành mảng hai chiều; báo thiếu điểm/cột hoặc dữ liệu số không hợp lệ. | Một điểm, chỉ tiêu đề, thiếu cột, NaN/Inf, chữ trong cột số. |
| Xuất báo cáo bề mặt vào Excel đang khóa | Thông báo không ghi được; giữ kết quả để người dùng xuất lại. | Giả lập PermissionError tại lệnh lưu. |

Kiểm thêm gán ALG lặp lại: mỗi lần biến đổi đều xuất phát từ điểm đầu vào, không tích lũy phép biến đổi; bỏ ALG trả về điểm gốc. Đây là ma trận tổng hợp, chưa xác nhận ghép ALG thực địa.

## Kết quả chạy

[followup_checks.json](../verification/followup_checks.json) ghi thời điểm thực chạy, môi trường, câu lệnh, stdout/stderr, HEAD và hash mã:

- **73 kiểm thử đạt**, không skip: 31 ca trước, 24 ca hồi quy/GUI/báo cáo mới, 18 ca hình học/tham số. Trong 18 ca cuối có **hai test mô tả giới hạn đã biết**; chúng đạt khi tái hiện đúng giới hạn, không phải nghiệm thu phương pháp đạt.
- Ruff đạt trên `src`, `tests`, `scripts`, `verification/run_review_checks.py` và `verification/probe_geometry_followup.py`; pip check, CLI help và import đúng `.venv`/checkout đạt.
- GUI thể tích trên Tk thật: tính hai đám mây tổng hợp, xuất và đọc lại ba sheet Excel, kiểm thể tích/ΔV; đổi tham số hoặc tọa độ đầu vào hủy kết quả, khóa xuất; bước 0 và tệp Excel bị khóa có thông báo lỗi.
- `codelidar` không đổi byte trong lượt kiểm tra; khác hash Git blob do LF/CRLF, nội dung sau chuẩn hóa xuống dòng vẫn trùng. Không sửa repo cũ hoặc dữ liệu gốc.

## Đối chiếu thể tích bằng đáp án độc lập

[geometry_followup.json](../verification/geometry_followup.json) và [mã sinh ca](../verification/probe_geometry_followup.py) lưu tham số tổng hợp, đáp án giải tích, kết quả và hash mã. Trụ có 72 nhóm góc, bốn điểm mỗi nhóm ở mỗi cao độ; không dùng công thức của hàm đang kiểm tra để sinh đáp án.

Với bán kính tuyến tính `r(z)=2+0,2z`, Z từ 0 đến 1 m, tích phân mặt cắt đa giác là 13,847304408 m³. Kết quả bước 0,5 m là 13,852533752 m³; bước 0,25 m là 13,848611744 m³. Chênh đúng sai số quy tắc hình thang; chia đôi bước làm sai số tích phân này giảm bốn lần. Thể tích tròn giải tích là 13,864895578 m³: còn riêng sai số xấp xỉ đa giác 72 cạnh, không quy toàn bộ chênh cho tích phân.

Các ca khác đã đạt: khoảng Z 1,1 m không chia hết cho bước tối đa 0,5 m vẫn giữ hai đầu; hai file thiếu các cung khác nhau chỉ tích phân trên 34/72 cạnh chung (47,222%); đảo thứ tự file giữ trị số tương ứng; vùng khuyết Z không được nối thành đoạn kín; không có miền Z chung trả thiếu thể tích; tịnh tiến chung tọa độ giữ thể tích.

## Hai giới hạn phương pháp đã đo rõ

| Ca tổng hợp | Kết quả quan sát | Ý nghĩa |
|---|---|---|
| Đủ vòng 720 điểm | 72/72 ô góc; trong dung sai | Ca tham chiếu. |
| 200 điểm trong cung 5,73° | Chỉ 2/72 ô có điểm; khoảng trống góc 354,27°; vẫn `program_pass=true` | Đếm điểm và kiểm dung sai không chứng minh đủ vòng. |
| Nửa vòng 360 điểm | 37/72 ô; khoảng trống 180°; vẫn PASS | Chưa có tiêu chí hỗ trợ góc trong quyết định tại trạm. |
| Mật độ không đều, 1.036 điểm | 37/72 ô; khoảng trống lớn nhất 10°; vẫn PASS | Số ô có điểm là chỉ số chẩn đoán, chưa phải tiêu chí nghiệm thu chung. |
| Mảng thành lệch ±100 mm | Giữ 330/330 điểm mảng | Ca tham chiếu trong dải lọc. |
| Mảng thành lệch ±200 mm | Loại 330/330 điểm mảng | Bộ lọc thành 150 mm có thể loại cả biến dạng thật. |

Mảng lệch nằm trong 30° góc và Z=4…6 m của giếng R=2,5 m, cao 10 m; trục/tâm được cho đúng để tách riêng ảnh hưởng của phân loại. 200 điểm vật cản ở bán kính 1 m đều bị loại trong các ca này. Đây chưa phải đánh giá tự tìm trục hoặc đầy đủ vật cản/che khuất ngoài thực địa. Hai nhóm trên ghi `KNOWN_LIMITATION`; chưa đổi ngưỡng phủ hoặc thay phương pháp phân loại chỉ để làm test đạt.

## E57 sau sửa

[real_e57_followup.json](../verification/real_e57_followup.json) là lượt mới với các bản sao `../evaluation/data/e57/{29,31,32}.e57`; mốc 29, giới hạn 3 triệu điểm/file, seed 42, ngưỡng 50 mm, ICP bật, lọc vật cản tắt, không ALG. Cả ba hash đầu vào trước/sau không đổi.

26.788 điểm lõi; mảng lõi/pháp tuyến/khoảng cách và trung vị cặp khớp upstream; chênh lớn nhất 0 mm. Trung vị tuyệt đối 31 so 29 là 17,499031 mm; 32 so 29 là 20,794629 mm. Đây là parity số, không xác nhận độ chính xác dữ liệu hay biến dạng theo thời gian.

Tiết diện 29: lấy mẫu tối đa 400.000 điểm, bước 0,5 m, lát dày 0,5 m, chuẩn tự khớp R=3,040080909 m; 19 trạm, 18 có số đo, 16 `PROGRAM_PASS`, hai vượt và một thiếu. [Bảng CSV](../verification/section_29_followup.csv) trích từ JSON, không phải xuất GUI. Đã kiểm báo cáo sẽ không kết luận toàn phạm vi khi có trạm thiếu.

## Phần chưa đủ điều kiện kết luận

Cần thiết kế và kiểm chứng tiêu chí phủ góc, phân loại thành giữ được lệch thật, chuẩn chung và hệ tọa độ/thời gian đo, ALG thực địa, vùng ổn định độc lập và độ bất định/LoD95. Chưa thử đầy đủ GUI với toàn bộ dữ liệu lớn, chưa kiểm cài máy khác hoặc đối chiếu toàn bộ hình báo cáo. [Danh sách tiếp theo](NEXT_STEPS.md) phân biệt việc đã kiểm với phần còn thiếu.
