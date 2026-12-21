"""Robust fitting and numeric scale helpers."""

from scipy.optimize import least_squares
import numpy as np



def _mad_sigma(x):
    """Do lech chuan ben vung = 1.4826 * MAD (khong bi vai diem la keo lech)."""
    x = np.asarray(x, float)
    if x.size == 0:
        return 0.0
    med = np.median(x)
    return float(1.4826 * np.median(np.abs(x - med)))


def _safe_range(x, lo=1.0, hi=99.0):
    x = np.asarray(x, float)
    if x.size == 0:
        return (0.0, 0.0)
    a, b = np.percentile(x, [lo, hi])
    return (float(a), float(b))


def robust_plane_fit(a1, a2, t, iters=3, k=3.0):
    """Hồi quy mặt phẳng t = p0*a1 + p1*a2 + p2, lặp và loại điểm lạ theo MAD.

    Trả về (hệ số (3,), phần dư, RMS trên điểm lõi, mask điểm lõi).
    """
    a1 = np.asarray(a1, float)
    a2 = np.asarray(a2, float)
    t = np.asarray(t, float)
    keep = np.ones(len(t), bool)
    sol = np.array([0.0, 0.0, float(np.median(t)) if len(t) else 0.0])
    for _ in range(iters):
        if int(keep.sum()) < 10:
            break
        A = np.column_stack([a1[keep], a2[keep], np.ones(int(keep.sum()))])
        try:
            sol, *_ = np.linalg.lstsq(A, t[keep], rcond=None)
        except np.linalg.LinAlgError:
            break
        res = t - (sol[0] * a1 + sol[1] * a2 + sol[2])
        sig = _mad_sigma(res[keep])
        if sig <= 1e-9:
            break
        new = np.abs(res - np.median(res[keep])) <= k * sig
        if int(new.sum()) < 10:
            break
        keep = new
    res = t - (sol[0] * a1 + sol[1] * a2 + sol[2])
    rms = float(np.sqrt(np.mean(res[keep] ** 2))) if int(keep.sum()) else float("nan")
    return np.asarray(sol, float), res, rms, keep


def robust_circle_fit(u, v, iters=3, k=3.0):
    """Khớp đường tròn (uc, vc, R) bền vững: đại số -> lọc MAD -> hình học.

    Bước 1 dùng nghiệm đại số (tuyến tính, nhanh) để có xấp xỉ ban đầu.
    Bước 2 lặp loại điểm lạ theo MAD. Bước 3 tinh chỉnh bằng least_squares
    trên khoảng cách hình học thật (|p-c| - R) với loss='soft_l1', nên tâm
    và bán kính không bị lệch do cung tròn ngắn hay điểm lạ.
    """
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    keep = np.ones(len(u), bool)
    uc = float(np.median(u)) if len(u) else 0.0
    vc = float(np.median(v)) if len(v) else 0.0
    R = 0.5 * max(0.1, float(np.percentile(u, 98) - np.percentile(u, 2))) if len(u) else 1.0
    for _ in range(iters):
        if int(keep.sum()) < 10:
            break
        uu, vv = u[keep], v[keep]
        A = np.column_stack([2.0 * uu, 2.0 * vv, np.ones(len(uu))])
        try:
            sol, *_ = np.linalg.lstsq(A, uu ** 2 + vv ** 2, rcond=None)
        except np.linalg.LinAlgError:
            break
        uc, vc = float(sol[0]), float(sol[1])
        r2 = float(sol[2] + uc ** 2 + vc ** 2)
        if r2 > 0:
            R = float(np.sqrt(r2))
        res = np.hypot(u - uc, v - vc) - R
        sig = _mad_sigma(res[keep])
        if sig <= 1e-9:
            break
        new = np.abs(res - np.median(res[keep])) <= k * sig
        if int(new.sum()) < 10:
            break
        keep = new
    if int(keep.sum()) >= 10 and np.isfinite(R) and R > 0:
        try:
            # Tinh chinh hinh hoc chi can toi da 200k diem inlier (mau buoc deu):
            # least_squares tinh Jacobian bang sai phan, chi phi ti le so diem.
            # 1,7 trieu diem mat ~1,3 s; 200k chi ~0,15 s, R doi < 1 mm.
            iu, iv = u[keep], v[keep]
            st = max(1, len(iu) // 200000)
            iu, iv = iu[::st], iv[::st]
            fit = least_squares(
                lambda p: np.hypot(iu - p[0], iv - p[1]) - p[2],
                x0=[uc, vc, R], loss="soft_l1", f_scale=0.005)
            if fit.success and fit.x[2] > 0:
                uc, vc, R = float(fit.x[0]), float(fit.x[1]), float(fit.x[2])
        except Exception:
            pass
    res = np.hypot(u - uc, v - vc) - R
    rms = float(np.sqrt(np.mean(res[keep] ** 2))) if int(keep.sum()) else float("nan")
    return uc, vc, float(R), rms, keep
