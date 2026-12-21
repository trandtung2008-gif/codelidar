"""Shared defaults from the student baseline."""

import os
from pathlib import Path

import numpy as np

DATA_DIR = str(Path(os.environ.get("HAMLO_DATA_DIR", os.getcwd())).resolve())

STD_THETA = np.linspace(0.0, 180.0, 361)

Z_LEVELS = np.arange(0.0, 20.25, 0.25)

R0 = 2.500

INPUT_EXTS = (".las", ".e57", ".csv", ".txt")

MAX_LOAD_POINTS = 3_000_000

STABLE_THETA_LIM = 15.0        # |góc| <= lim hoặc >= 180-lim (2 cung hông hầm)

STABLE_Z_LO, STABLE_Z_HI = 3.0, 17.0   # chỉ dùng 2 đầu hầm

RANSAC_TAU = 0.010             # bán kính dung sai inlier 10 mm (~2.5 sigma nhiễu máy quét)

RANSAC_ITERS = 500

RANSAC_MAX_SAMPLE = 20000

ROBUST_PEAK_FRAC = 0.01

ROBUST_PEAK_MIN = 3

MEDFILT_SIZE = (3, 15)

SAVGOL_WINDOW = 25

SAVGOL_POLY = 3

GAUSS_SIGMA_Z = 1.2

SEC_UB_TOL = 0.030          # lan vao long cho phep (m)

SEC_OB_TOL = -0.050         # dao thua cho phep (m)

SEC_OB_LIMIT = -0.100       # dao thua qua muc -> tram khong dat (m)

SEC_UB_RATIO_MAX = 0.03     # > 3% so diem lan long qua nguong -> canh bao

SEC_MAX_STATIONS = 10000    # gioi han cong viec, khong phai nguong chat luong

SEC_STATION_STEP = 0.50     # buoc tram cua bang tiet dien (m)

SEC_SLAB_HALF = 0.25        # nua be day doi cat moi tram (m)

SEC_REF_LEN = 3.0           # chieu dai doan lay lam chuan tu dong (m)

SEC_END_BAND = 0.15         # be day dai sat mat dau/cuoi cua phong (m)

SEC_MIN_PTS = 120           # so diem toi thieu trong mot doi cat

SEC_CORE_MARGIN = 0.12      # cat mep tiep giap truoc khi hoi quy (m)

SEC_STATION_MAX_PTS = 450000  # tran diem dung cho bang tram (lay mau buoc deu)

SEC_SLICE_MAX_PTS = 40000   # tran diem tinh sai lech cho mot mat cat dang xem

SEC_SHAFT_DZ_RATIO = 1.5       # chieu sau phai troi hon be ngang it nhat 1.5 lan

SEC_SHAFT_MIN_DEPTH = 2.0      # sau hon moi coi la gieng (m)

SEC_SHAFT_MIN_WIDTH = 1.0      # be ngang nho nhat de con coi la mot tiet dien (m)

SEC_SHAFT_BOTTOM_BAND = 0.30   # be day dai sat day gieng -> nhan "day" (m)

SEC_SHAFT_WALL_BAND = 0.15     # be day lop diem sat mat bao -> nhan "thanh" (m)

SEC_SHAFT_DENSITY_FRAC = 0.01  # cat do sau o noi mat do < 1% mat do dinh

SEC_SHAFT_STABLE_RATIO = 2.5   # tiet dien ngang khong duoc doi qua 2.5 lan

SEC_SHAFT_RADIAL_TOL = 0.030   # ban kinh trung binh moi do sau lech chuan toi da (m)

SEC_SHAFT_SPREAD_TOL = 0.080   # 95% diem thanh cach tiet dien chuan toi da (m)

SURF_VOXEL_REF = 0.05      # lưới điểm tham chiếu khi căn chỉnh ICP (m)

SURF_VOXEL_TGT = 0.02      # lưới điểm đích khi tính khoảng cách (m)

SURF_CORE_SPACING = 0.10   # khoảng cách điểm lõi (m) — 10 cm cho ra ~20k điểm/phòng

SURF_MAX_CORES = 60_000

SURF_K_NORMAL = 30         # số láng giềng để ước lượng pháp tuyến

SURF_K_DIST = 60           # số láng giềng để tính khoảng cách M3C2

SURF_DEPTH = 1.0           # nửa chiều sâu trụ tìm kiếm (m)

SURF_ZONE_VOXEL = 0.20     # ô gom vùng thay đổi (m)

SURF_MIN_ZONE_CORES = 20   # vùng nhỏ hơn (20 ô 10 cm ~ 0.2 m2) thì bỏ

SURF_THRESHOLD_MM = 50.0   # ngưỡng "có thay đổi" mặc định (mm)

SURF_ORDER_NOTE = "File 1, File 2… là nhãn theo thứ tự trong danh sách. Ngày đo cần đối chiếu hồ sơ khảo sát."

SURF_CONFIG = os.path.join(DATA_DIR, "cau_hinh_be_mat.txt")

SURF_STARTUP_CONFIG = os.path.join(DATA_DIR, "cau_hinh_cap_khoi_dong.json")

SHAFT_VOLUME_SECTORS = 72

SHAFT_VOLUME_MIN_HALF_POINTS = 3

SHAFT_VOLUME_RADIAL_SPREAD = 0.10  # m, độ rộng P90 − P10 cho một cung

SHAFT_VOLUME_SOURCE = "https://doi.org/10.7494/geol.2013.39.3.211"
