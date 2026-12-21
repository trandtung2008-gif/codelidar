"""Horizontal tunnel registration and radius-grid processing."""

from scipy.ndimage import gaussian_filter1d
from scipy.ndimage import median_filter
from scipy.optimize import least_squares
from scipy.signal import savgol_filter
import numpy as np
from hamlo.config import (
    GAUSS_SIGMA_Z,
    MEDFILT_SIZE,
    R0,
    RANSAC_ITERS,
    RANSAC_MAX_SAMPLE,
    RANSAC_TAU,
    ROBUST_PEAK_FRAC,
    ROBUST_PEAK_MIN,
    SAVGOL_POLY,
    SAVGOL_WINDOW,
    STABLE_THETA_LIM,
    STABLE_Z_HI,
    STABLE_Z_LO,
    STD_THETA,
    Z_LEVELS,
)



def polar_theta_r(xy):
    """Chuyển (x, y) sang (theta do 0..180, ban kinh r)."""
    th = np.rad2deg(np.arctan2(xy[:, 1], xy[:, 0]))
    th = np.where(th < -90.0, th + 360.0, th)
    return th, np.hypot(xy[:, 0], xy[:, 1])


def stable_mask(pts):
    """Vùng neo: 2 cung hông hầm + 2 đầu hầm (nơi biến dạng hội tụ vòm nhỏ nhất)."""
    th, _ = polar_theta_r(pts[:, :2])
    return ((th <= STABLE_THETA_LIM) | (th >= 180.0 - STABLE_THETA_LIM)) & \
           ((pts[:, 2] <= STABLE_Z_LO) | (pts[:, 2] >= STABLE_Z_HI))


def register_ransac(pts, r0=R0, tau=RANSAC_TAU, iters=RANSAC_ITERS, seed=1,
                    max_sample=RANSAC_MAX_SAMPLE):
    """Đăng ký bằng khớp đường tròn BÁN KÍNH THIẾT KẾ CỐ ĐỊNH theo RANSAC.

    Bước 1: lấy mẫu 2 điểm A, B trong vùng neo. Vì R = r0 đã biết nên tâm phải nằm
            trên trung trực AB, cách trung điểm h = sqrt(r0^2 - (L/2)^2) -> đúng 2 ứng viên.
    Bước 2: chấm điểm bằng số điểm có || |p-c| - r0 | < tau (tau rộng rãi để KHÔNG
            thiên lệch do cắt inlier không đối xứng).
    Bước 3: tinh chỉnh bằng least-squares THƯỜNG trên tập inlier -> không thiên lệch
            khi dữ liệu sạch, nhưng vẫn loại được cáp/ống/người/thiết bị.

    Với mây điểm lớn, vùng neo được lấy mẫu ngẫu nhiên (seed cố định) xuống tối đa
    `max_sample` điểm khi ước lượng tâm. Chỉ có 2 tham số cần ước lượng nên 20 000
    điểm là quá đủ; giữ nguyên toàn bộ thì 1,48 triệu điểm mất 24 s vô ích.

    Trả về (shift(x,y), tỉ lệ inlier, số điểm vùng neo).
    """
    sp_all = pts[stable_mask(pts), :2]
    n = len(sp_all)
    if n < 10:
        return np.array([0.0, 0.0]), 0.0, n

    rng = np.random.default_rng(seed)
    if n > max_sample:
        pick = np.random.default_rng(seed + 7).choice(n, max_sample, replace=False)
        sp = sp_all[np.sort(pick)]
    else:
        sp = sp_all
    ns = len(sp)

    best_n, best_c = -1, np.zeros(2)
    for _ in range(iters):
        a = sp[rng.integers(0, ns)]
        b = sp[rng.integers(0, ns)]
        d = b - a
        L = np.hypot(d[0], d[1])
        if L < 1e-6 or L > 2.0 * r0:
            continue
        h = np.sqrt(max(r0 * r0 - (L / 2.0) ** 2, 0.0))
        mid = 0.5 * (a + b)
        nrm = np.array([-d[1], d[0]]) / L
        for sgn in (1.0, -1.0):
            c = mid + sgn * h * nrm
            rr = np.hypot(sp[:, 0] - c[0], sp[:, 1] - c[1])
            nin = int(np.count_nonzero(np.abs(rr - r0) < tau))
            if nin > best_n:
                best_n, best_c = nin, c

    rr = np.hypot(sp[:, 0] - best_c[0], sp[:, 1] - best_c[1])
    inlier = np.abs(rr - r0) < tau
    if int(inlier.sum()) < 10:
        inlier = np.ones(ns, dtype=bool)
        best_c = np.zeros(2)

    sol = least_squares(
        lambda c: np.hypot(sp[inlier, 0] - c[0], sp[inlier, 1] - c[1]) - r0,
        x0=best_c)
    return sol.x, float(inlier.sum()) / float(ns), n


def bin_radius_grid(pts, shift):
    """Lưới bán kính THÔ (Z, Theta): gom bin 0.5 độ + lấy trung vị mỗi bin, điền bin rỗng.

    Lưu ý: với mật độ ~1 điểm/bin thì trung vị CHƯA khử được điểm lạ — việc đó
    do median_filter ở bước sau đảm nhiệm.
    """
    nz, nt = len(Z_LEVELS), len(STD_THETA)
    aligned = pts[:, :2] - shift
    th, r = polar_theta_r(aligned)

    zi = np.clip(np.rint(pts[:, 2] / 0.25).astype(np.int64), 0, nz - 1)
    ti = np.clip(np.floor(th / 0.5).astype(np.int64), 0, nt - 1)
    key = zi * nt + ti

    # Sắp xếp theo (bin, bán kính) -> mỗi bin đã sắp xếp sẵn để lấy trung vị vector hóa
    order = np.lexsort((r, key))
    ks, rs = key[order], r[order]
    if ks.size == 0:
        return np.full((nz, nt), R0)
    bnd = np.searchsorted(ks, np.arange(nz * nt + 1))
    cnt = bnd[1:] - bnd[:-1]
    lo = np.clip(bnd[:-1] + (cnt - 1) // 2, 0, max(len(rs) - 1, 0))
    hi = np.clip(bnd[:-1] + cnt // 2, 0, max(len(rs) - 1, 0))
    med = 0.5 * (rs[lo] + rs[hi])
    med[cnt == 0] = np.nan
    grid = med.reshape(nz, nt)

    # Điền bin rỗng theo phương góc
    idx_all = np.arange(nt)
    empty_rows = []
    for i in range(nz):
        row = grid[i]
        ok = ~np.isnan(row)
        if ok.sum() == 0:
            empty_rows.append(i)
        elif ok.sum() < nt:
            row[~ok] = np.interp(idx_all[~ok], idx_all[ok], row[ok])

    # Mặt cắt hoàn toàn không có điểm -> mượn mặt cắt hợp lệ gần nhất
    if empty_rows:
        valid = np.setdiff1d(np.arange(nz), np.array(empty_rows))
        for i in empty_rows:
            if len(valid):
                grid[i] = grid[valid[np.argmin(np.abs(valid - i))]]
            else:
                grid[i] = R0
    return grid


def build_radius_grid(pts, shift):
    """Lưới bán kính đã quy tâm, sạch nhiễu.

    Thứ tự xử lý (quan trọng):
      1. Gom bin 0.5 độ + trung vị      -> lưới thô
      2. median_filter theo góc         -> DIỆT XUNG do cáp/ống/người/điểm lạ
      3. Savitzky-Golay theo góc        -> khử nhiễu Gauss, giữ hình dạng đỉnh
      4. Gaussian theo trục Z           -> khử jitter giữa các mặt cắt
    """
    grid = bin_radius_grid(pts, shift)
    grid = median_filter(grid, size=MEDFILT_SIZE, mode="reflect")
    grid = savgol_filter(grid, window_length=SAVGOL_WINDOW, polyorder=SAVGOL_POLY, axis=1)
    grid = gaussian_filter1d(grid, sigma=GAUSS_SIGMA_Z, axis=0)
    return grid


def robust_peak(vec, frac=ROBUST_PEAK_FRAC, min_top=ROBUST_PEAK_MIN):
    """Đỉnh biến dạng bền vững: trung bình các giá trị cao nhất.

    np.max trên hàng chục nghìn điểm sẽ chọn đúng 1 điểm nhiễu may mắn,
    gây báo động giả quanh ngưỡng 15/30 mm.

    Luôn duỗi (ravel) về 1D trước khi sắp xếp: np.sort trên mảng 2D chỉ sắp xếp
    theo trục cuối, nên nếu truyền vào cả lưới (81, 361) mà không duỗi thì hàm
    sẽ lấy trung bình vài trăm HÀNG thay vì vài trăm GIÁ TRỊ lớn nhất.
    """
    v = np.sort(np.asarray(vec, dtype=float).ravel())[::-1]
    n = max(1, min(max(min_top, int(round(frac * v.size))), v.size))
    return float(v[:n].mean())


def robust_peak_grid(grid):
    """Đỉnh lún toàn tuyến = max của đỉnh bền vững trên TỪNG mặt cắt.

    Dùng đúng định nghĩa của cột "Độ lún Ngày N" trong bảng Excel (mỗi mặt cắt
    lấy trung bình các ô cao nhất, rồi lấy mặt cắt lớn nhất), nhờ vậy số ghi trên
    hình 3D luôn khớp với bảng Excel. Nếu lấy đỉnh trên toàn lưới một lần thì
    292 ô cao nhất trải rộng ra cả vùng biến dạng và kết quả bị hụt ~3 mm.
    """
    g = np.asarray(grid, dtype=float)
    if g.ndim == 1:
        return robust_peak(g)
    return max(robust_peak(row) for row in g)
