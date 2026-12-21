"""Topcon ALG transforms and E57 header validation."""

import os
from zipfile import ZipFile

import numpy as np

from hamlo.io.dependencies import pye57


def read_topcon_alg(path):
    """Đọc ma trận GLS-2000 4×4 từ tệp ALG hoặc gói ZIP của một trạm."""
    source = os.path.abspath(path)
    if source.lower().endswith(".zip"):
        with ZipFile(source) as archive:
            entries = [entry for entry in archive.infolist()
                       if not entry.is_dir()
                       and os.path.basename(entry.filename.replace("\\", "/")).lower() == "gls2000.alg"]
            if len(entries) != 1:
                raise ValueError("Gói ZIP phải chứa đúng một tệp gls2000.alg. "
                                 "Hãy chọn trực tiếp tệp ALG của trạm cần dùng.")
            with archive.open(entries[0]) as handle:
                data = handle.read(4097)
            source += "!/" + entries[0].filename
    elif source.lower().endswith(".alg"):
        with open(source, "rb") as handle:
            data = handle.read(4097)
    else:
        raise ValueError("Hãy chọn tệp .alg hoặc gói .zip của trạm Topcon.")

    if len(data) > 4096:
        raise ValueError("Tệp ALG quá dài so với định dạng ma trận GLS-2000.")
    lines = [line.strip() for line in data.decode("utf-8-sig").splitlines() if line.strip()]
    if not lines or lines[0] != "GLS-2000 ALG File":
        raise ValueError("Tệp không có tiêu đề GLS-2000 ALG File.")
    rows = [line.split() for line in lines[1:]]
    if len(rows) != 4 or any(len(row) != 4 for row in rows):
        raise ValueError("Tệp ALG phải chứa ma trận 4 hàng, 4 cột.")
    try:
        matrix = np.array(rows, dtype=float)
    except ValueError as exc:
        raise ValueError("Ma trận ALG chứa giá trị không phải số.") from exc
    if not np.isfinite(matrix).all() or not np.allclose(matrix[3], [0, 0, 0, 1], rtol=0, atol=1e-9):
        raise ValueError("Ma trận ALG có số không hữu hạn hoặc sai hàng cuối [0 0 0 1].")
    rotation = matrix[:3, :3]
    if (not np.allclose(rotation.T @ rotation, np.eye(3), rtol=0, atol=1e-5)
            or not np.isclose(np.linalg.det(rotation), 1.0, rtol=0, atol=1e-5)):
        raise ValueError("Phần quay của ma trận ALG không hợp lệ. Kiểm tra lại tệp của trạm.")
    return source, matrix


def validate_topcon_e57(path):
    """Ma trận của một trạm dùng cho E57 một lượt quét ở tọa độ cục bộ."""
    if not os.fspath(path).lower().endswith(".e57"):
        raise ValueError("Tùy chọn Topcon ALG chỉ dùng cho tệp E57.")
    with pye57.E57(os.fspath(path)) as e57:
        if e57.scan_count != 1:
            raise ValueError("Gán ALG cần tệp E57 chứa đúng một lượt quét. "
                             "Hãy dùng tệp E57 riêng của từng trạm.")
        header = e57.get_header(0)
        if header.has_pose() and (not np.allclose(header.rotation_matrix, np.eye(3), rtol=0, atol=1e-9)
                                 or not np.allclose(header.translation, 0, rtol=0, atol=1e-9)):
            raise ValueError("E57 đã có phép quay/dịch trong pose. Chọn 'Giữ tọa độ file' "
                             "hoặc dùng bản xuất E57 ở tọa độ cục bộ của trạm.")
