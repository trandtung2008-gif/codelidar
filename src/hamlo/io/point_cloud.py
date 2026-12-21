"""LAS, E57 and text point-cloud loading."""

import os
import warnings

import laspy
import numpy as np

from hamlo.config import MAX_LOAD_POINTS
from hamlo.io.dependencies import HAS_PYE57, pye57


def read_e57_points(fpath, max_points=MAX_LOAD_POINTS):
    """Đọc file .e57 (ASTM E2807) -> mảng (N, 3) toạ độ X, Y, Z đơn vị mét.

    - Ghép TẤT CẢ các trạm máy (scan) trong file. transform=True để áp dụng phép
      quay/tịnh tiến riêng của từng trạm, đưa về hệ toạ độ chung của file.
    - File .e57 lưu số thực nên KHÔNG có scale như LAS, toạ độ đọc ra đã là mét.
    - Nếu vượt quá `max_points`, lấy mẫu ngẫu nhiên với seed cố định để kết quả
      lặp lại được giữa các lần chạy.
    """
    if not HAS_PYE57:
        raise RuntimeError(
            "Chưa cài thư viện đọc E57 (pye57).\n\n"
            "Mở Command Prompt và chạy:\n"
            "    pip install pye57\n\n"
            "rồi khởi động lại phần mềm.")

    e57 = pye57.E57(fpath)
    try:
        parts = []
        for idx in range(e57.scan_count):
            data = e57.read_scan(idx, intensity=False, transform=True,
                                 ignore_missing_fields=True)
            if "cartesianX" in data:
                x = np.asarray(data["cartesianX"], dtype=np.float64)
                y = np.asarray(data["cartesianY"], dtype=np.float64)
                z = np.asarray(data["cartesianZ"], dtype=np.float64)
            elif "sphericalRange" in data:
                # File chỉ lưu toạ độ cầu -> tự đổi sang Descartes
                rr = np.asarray(data["sphericalRange"], dtype=np.float64)
                az = np.asarray(data["sphericalAzimuth"], dtype=np.float64)
                el = np.asarray(data["sphericalElevation"], dtype=np.float64)
                x = rr * np.cos(el) * np.cos(az)
                y = rr * np.cos(el) * np.sin(az)
                z = rr * np.sin(el)
            else:
                continue

            ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
            if not ok.all():
                x, y, z = x[ok], y[ok], z[ok]
            if x.size:
                parts.append(np.column_stack((x, y, z)))
    finally:
        e57.close()

    if not parts:
        raise RuntimeError("File .e57 không có dữ liệu toạ độ đọc được.")

    pts = np.vstack(parts)

    if pts.shape[0] > max_points:
        rng = np.random.default_rng(42)
        sel = np.sort(rng.choice(pts.shape[0], max_points, replace=False))
        pts = pts[sel]

    return pts


def read_point_cloud(fpath, max_points=MAX_LOAD_POINTS):
    """Đọc .las / .e57 / .csv / .txt -> mảng (N, 3) float64.

    Dùng chung cho cả chế độ hầm tròn và chế độ bề mặt tổng quát. `.e57` được cắt
    mẫu theo `max_points`; `.las` đọc nguyên (dữ liệu hầm tổng hợp rất nhẹ).
    """
    ext = os.path.splitext(fpath)[1].lower()
    if ext == ".las":
        las = laspy.read(fpath)
        pts = np.column_stack((np.array(las.x), np.array(las.y), np.array(las.z)))
    elif ext == ".e57":
        pts = read_e57_points(fpath, max_points=max_points)
    elif ext in (".csv", ".txt"):
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="loadtxt: input contained no data")
                data = np.loadtxt(fpath, delimiter=",", skiprows=1, ndmin=2)
        except ValueError as exc:
            raise RuntimeError("CSV/TXT cần dòng tiêu đề và các cột số X, Y, Z, phân cách bằng dấu phẩy.") from exc
        if data.size == 0:
            raise RuntimeError("File không có đủ điểm hợp lệ (cần ít nhất 10 điểm X, Y, Z).")
        if data.shape[1] < 3:
            raise RuntimeError("File không có đủ dữ liệu 3D (cần các cột X, Y, Z).")
        pts = data[:, :3]
    else:
        raise RuntimeError("Định dạng không hỗ trợ: %s" % ext)

    pts = np.asarray(pts, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] < 3:
        raise RuntimeError("File không có đủ dữ liệu 3D (cần các cột X, Y, Z).")
    pts = pts[np.isfinite(pts).all(axis=1)]
    if pts.shape[0] < 10:
        raise RuntimeError("File không có đủ điểm hợp lệ (cần ít nhất 10 điểm X, Y, Z).")
    return pts[:, :3]
