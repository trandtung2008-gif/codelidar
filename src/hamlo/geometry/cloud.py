"""Point sampling and ICP alignment."""

from scipy.spatial import cKDTree
import numpy as np



def voxel_downsample(P, size, max_cells=(1 << 21) - 1):
    """Giữ 1 điểm đại diện cho mỗi ô lưới cạnh `size` (m).

    Dùng khóa 1D bằng phép dịch bit thay cho np.unique(axis=0): 2,7 triệu điểm
    mất 2,6 s với cách cũ, còn 0,3 s với cách này (đo trên file ReCap 54 MB).
    """
    if len(P) == 0:
        return P
    lo = P.min(0)
    q = np.floor((P - lo) / size).astype(np.int64)
    np.clip(q, 0, max_cells, out=q)
    key = (q[:, 0] << 42) | (q[:, 1] << 21) | q[:, 2]
    _, idx = np.unique(key, return_index=True)
    return P[idx]


def subsample_points(P, n, seed=0):
    """Lấy ngẫu nhiên tối đa `n` điểm, seed cố định để kết quả lặp lại được."""
    if len(P) <= n:
        return P
    rng = np.random.default_rng(seed)
    return P[rng.choice(len(P), n, replace=False)]


def icp_align(src, dst, max_iter=30, thr=0.03):
    """ICP điểm-điểm có cắt tỉa, trả về (R, t, rms_mm, tỉ lệ cặp ghép).

    Chỉ ghép những cặp gần hơn `thr` (3 cm). Với dữ liệu công trình, đồ đạc bị
    di chuyển giữa các chu kỳ sẽ kéo lệch ICP nếu ghép tất cả; cắt tỉa giữ lại
    phần bề mặt kết cấu trùng nhau nên căn chỉnh ổn định hơn nhiều.
    Phép biến đổi: p' = p @ R.T + t.
    """
    tree = cKDTree(dst)
    cur = np.array(src, dtype=np.float64, copy=True)
    R = np.eye(3)
    t = np.zeros(3)
    rms = float("inf")
    frac = 0.0
    for _ in range(max_iter):
        d, idx = tree.query(cur, k=1, workers=-1)
        mask = d < thr
        if mask.sum() < 500:
            break
        A, B = cur[mask], dst[idx[mask]]
        ca, cb = A.mean(0), B.mean(0)
        U, S, Vt = np.linalg.svd((A - ca).T @ (B - cb))
        Ri = Vt.T @ U.T
        if np.linalg.det(Ri) < 0:          # chặn phép phản chiếu
            Vt[-1] *= -1
            Ri = Vt.T @ U.T
        ti = cb - Ri @ ca
        cur = cur @ Ri.T + ti
        R = Ri @ R
        t = Ri @ t + ti
        new_rms = float(np.sqrt((d[mask] ** 2).mean()))
        frac = float(mask.mean())
        if abs(rms - new_rms) < 1e-7:
            rms = new_rms
            break
        rms = new_rms
    return R, t, rms * 1000.0, frac
