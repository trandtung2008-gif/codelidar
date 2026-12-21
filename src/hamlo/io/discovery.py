"""Discover point-cloud files and last data folder."""

import glob
import os
import re

from hamlo.config import INPUT_EXTS, SURF_CONFIG


def _natural_key(text):
    return [int(c) if c.isdigit() else c.lower()
            for c in re.split(r"(\d+)", os.path.basename(text))]


def discover_files_in(folder):
    """Liệt kê file dữ liệu trong `folder`; mỗi tên gốc lấy 1 file (ưu tiên .las).

    Bỏ qua các file kết quả do phần mềm tự sinh (BaoCao_*, KetQua_*) — chúng
    cũng là .csv nhưng chỉ có bảng số, không phải đám mây điểm.
    """
    picked = {}
    for ext in INPUT_EXTS:
        for path in glob.glob(os.path.join(folder, "*" + ext)):
            name = os.path.basename(path)
            if name.lower() == "cau_hinh_be_mat.txt" or name.lower().startswith(
                    ("baocao_", "ketqua_", "requirements")):
                continue
            stem = os.path.splitext(name)[0].lower()
            picked.setdefault(stem, path)
    return sorted(picked.values(), key=_natural_key)


def get_last_folder():
    """Thư mục dữ liệu đã dùng lần trước (để mở lại đúng chỗ), nếu còn tồn tại."""
    try:
        with open(SURF_CONFIG, "r", encoding="utf-8") as f:
            path = f.read().strip()
        if path and os.path.isdir(path):
            return path
    except Exception:
        pass
    return None
