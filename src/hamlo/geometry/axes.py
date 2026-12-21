"""Geometry quality check and shaft or tunnel local axes."""

import numpy as np
from hamlo.config import (
    SEC_SHAFT_DENSITY_FRAC,
    SEC_SHAFT_DZ_RATIO,
    SEC_SHAFT_MIN_DEPTH,
    SEC_SHAFT_MIN_WIDTH,
    SEC_SHAFT_STABLE_RATIO,
)
from hamlo.geometry.fitting import _safe_range, robust_circle_fit



def evaluate_tunnel_data(pts, max_pts=200_000, n_slices=10):
    """Chấm nhanh xem đám mây có đúng là hầm tròn quanh trục Z không.

    Chia dọc trục Z thành các mặt cắt, mỗi mặt cắt khớp một đường tròn bằng bình
    phương tối thiểu đại số. Hầm tròn thật thì bán kính giống nhau ở mọi mặt cắt
    và khớp rất sát; quét phòng/nhà thì bán kính loe rộng và sai số khớp lớn
    (đo trên dữ liệu tổng hợp: loe 0,0 % / sai số 0,1 %; trên 3 file ReCap thật:
    loe 15-70 % / sai số 7-25 %).

    Giả định trục hầm là Z — đúng với quy ước của app, nếu dữ liệu bị xoay thì
    hàm này sẽ báo "không giống hầm" (đúng ý cảnh báo).

    Trả về dict: r (bán kính ước lượng), spread, res_rel, ok.
    """
    S = pts[::max(1, len(pts) // max_pts)]
    if S.shape[0] < 1000:
        return None

    z = S[:, 2]
    lo, hi = np.percentile(z, [1, 99])
    edges = np.linspace(lo, hi, n_slices + 1)
    radii, worst = [], []
    for k in range(n_slices):
        sel = (z >= edges[k]) & (z < edges[k + 1])
        if sel.sum() < 300:
            continue
        xy = S[sel, :2]
        A = np.column_stack([2.0 * xy[:, 0], 2.0 * xy[:, 1], np.ones(len(xy))])
        sol, *_ = np.linalg.lstsq(A, (xy ** 2).sum(1), rcond=None)
        cx, cy = sol[0], sol[1]
        r = float(np.sqrt(sol[2] + cx ** 2 + cy ** 2))
        if not np.isfinite(r) or r <= 0.0:
            continue
        d = np.abs(np.hypot(xy[:, 0] - cx, xy[:, 1] - cy) - r)
        radii.append(r)
        worst.append(float(np.median(d)) / r)

    if len(radii) < 3:
        return None

    r = float(np.median(radii))
    spread = float(np.percentile(radii, 90) - np.percentile(radii, 10)) / r
    res_rel = float(np.median(worst))
    return {"r": r, "spread": spread, "res_rel": res_rel,
            "ok": bool(spread < 0.10 and res_rel < 0.05)}


def _shaft_depth_cut(z, frac=SEC_SHAFT_DENSITY_FRAC):
    """Độ sâu còn tin cậy của giếng: cắt ở nơi mật độ điểm tụt dưới `frac` mật độ đỉnh.

    Máy quét đặt ở đáy giếng nên phần gần máy dày đặc, càng lên cao tia laser
    càng loe rộng và chỉ còn vài điểm trên mỗi mét. Trên ngưỡng này dữ liệu
    không đủ để kết luận về tiết diện, nếu giữ lại sẽ kéo dài trục giả tạo và
    làm mọi trạm phía trên báo "thiếu dữ liệu".
    """
    z0 = float(np.percentile(z, 0.5))
    z1 = float(np.percentile(z, 99.9))
    if not np.isfinite(z0) or not np.isfinite(z1) or z1 <= z0 + 1e-6:
        return z1
    nb = max(10, int(np.ceil((z1 - z0) / 0.5)))
    cnt, edges = np.histogram(z, bins=nb, range=(z0, z1))
    peak = float(cnt.max()) if cnt.size else 0.0
    if peak <= 0:
        return z1
    keep = np.flatnonzero(cnt >= frac * peak)
    if keep.size == 0:
        return z1
    return float(edges[int(keep[-1]) + 1])


def _shaft_section_stable(x, y, z, s_lo, s_hi, ratio=SEC_SHAFT_STABLE_RATIO):
    """Kiểm tra tiết diện ngang có giữ nguyên theo chiều sâu không.

    Giếng thật: mặt cắt ngang ở đoạn dưới và đoạn trên gần bằng nhau. Nếu
    đoạn trên nhỏ hơn hẳn (ví dụ chỉ còn một ống thông gió) thì đó không phải
    cùng một giếng -> không nhận chế độ giếng.
    """
    span = max(1e-6, s_hi - s_lo)
    m_lo = (z >= s_lo) & (z <= s_lo + 0.30 * span)
    m_hi = (z >= s_hi - 0.30 * span) & (z <= s_hi)
    if int(m_lo.sum()) < 200 or int(m_hi.sum()) < 200:
        return True
    def _w(m):
        return max(1e-6, float(np.percentile(x[m], 99.5) - np.percentile(x[m], 0.5)) *
                   float(np.percentile(y[m], 99.5) - np.percentile(y[m], 0.5)))
    a, b = _w(m_lo), _w(m_hi)
    return (max(a, b) / min(a, b)) <= ratio


def find_tunnel_axis_and_boundaries(pts, fname=""):
    """Xác định hệ trục công trình, giới hạn kích thước và trục tim.

    Ba chế độ, chọn theo hình học thật của đám mây điểm:

    - "tunnel"    : hầm/ống nằm ngang  -> u = X, s = Z, v = Y.
    - "shaft"     : giếng đào đứng     -> u = X, s = Z, v = Y (mặt cắt NGANG
                    nằm trong mặt phẳng XY tại từng độ sâu Z).
    - "room_shaft": công trình/phòng   -> u = X, s = Y, v = Z (Z là cao độ).

    Chế độ giếng dùng CÙNG cách đổi trục với hầm (trục tiến là Z), khác ở chỗ:
    tiết diện nằm ngang, nhãn mặt là đáy + 4 cung thành giếng, và độ sâu được
    cắt theo mật độ điểm thay vì theo phân vị (xem `_shaft_depth_cut`).

    Giới hạn dùng percentile 0.5 / 99.5 nên mỗi đầu bỏ 0.5% điểm lạ.
    """
    if pts is None or len(pts) < 10:
        return None
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) < 10:
        return None

    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    dx = float(np.percentile(x, 99.5) - np.percentile(x, 0.5))
    dy = float(np.percentile(y, 99.5) - np.percentile(y, 0.5))
    dz = float(np.percentile(z, 99.5) - np.percentile(z, 0.5))

    is_tunnel_las = ("hamlo" in str(fname).lower()) or \
                    (dz > 12.0 and dy < 4.0 and np.percentile(y, 2) >= -0.5)

    # Gieng dung: truc Z troi han so voi be ngang + tiet dien ngang on dinh
    # theo chieu sau. Khong doi hoi dy < 4 nhu ham (gieng 6 m van la gieng).
    is_shaft = False
    shaft_section = None
    if not is_tunnel_las and dz >= SEC_SHAFT_MIN_DEPTH and \
            dz >= SEC_SHAFT_DZ_RATIO * max(dx, dy, 1e-6) and min(dx, dy) >= SEC_SHAFT_MIN_WIDTH:
        s_cut = _shaft_depth_cut(z)
        s_lo = float(np.percentile(z, 0.5))
        is_shaft = _shaft_section_stable(x, y, z, s_lo, s_cut)

    if is_tunnel_las:
        mode_type = "tunnel"
        u, s, v = x, z, y
        u_label = "Ngang X (m)"
        s_label = "Lý trình Z (m)"
        v_label = "Cao độ Y (m)"
        u_name, s_name, v_name = "Ngang X", "Lý trình Z", "Cao độ Y"
        mode_label = "HẦM DỌC"
        suggested_profile = "horseshoe"
        axis_note = "Hầm dọc trục Z (đúng quy ước của phần mềm)"
        pts_local = np.column_stack([u, s, v])
    elif is_shaft:
        # Truc phan tich = Z (chieu sau). Mat cat nam trong mat phang XY.
        mode_type = "shaft"
        u, s, v = x, z, y
        u_label, s_label, v_label = "Ngang X (m)", "Độ sâu Z (m)", "Ngang Y (m)"
        u_name, s_name, v_name = "Ngang X", "Độ sâu Z", "Ngang Y"
        mode_label = "GIẾNG ĐỨNG"

        # Cat phan tren noi mat do tut duoi nguong: do la diem tam xa, khong
        # du tin cay de tinh tiet dien.
        s_cut = _shaft_depth_cut(z)
        s_lo = float(np.percentile(z, 0.5))
        if s_cut > s_lo + SEC_SHAFT_MIN_DEPTH:
            m_valid = (z >= s_lo) & (z <= s_cut)
            u, s, v = u[m_valid], s[m_valid], v[m_valid]
            axis_note = ("Giếng đứng: trục phân tích là Z, mặt cắt nằm ngang (XY). "
                         "Cắt ở Z = %.2f m vì trên đó mật độ điểm < %.0f%% mật độ đỉnh."
                         % (s_cut, SEC_SHAFT_DENSITY_FRAC * 100.0))
        else:
            axis_note = "Giếng đứng: trục phân tích là Z, mặt cắt nằm ngang (XY)."

        # Goi y tiet dien: do tron neu thanh gieng khop duong tron (dung ca
        # cho buoc boc tach: chi diem nam sat mat tru moi la "thanh gieng",
        # con lai la noi that/vat can).
        u_lo_, u_hi_ = np.percentile(u, [0.5, 99.5])
        v_lo_, v_hi_ = np.percentile(v, [0.5, 99.5])
        shaft_center = (float(0.5 * (u_lo_ + u_hi_)), float(0.5 * (v_lo_ + v_hi_)))
        shaft_R = None
        suggested_profile = "box"
        try:
            st = max(1, len(u) // 200000)      # 3 trieu diem -> chi fit 200k
            uc, vc, R, rms_c, _ = robust_circle_fit(u[::st], v[::st])
            w_box = max(u_hi_ - u_lo_, v_hi_ - v_lo_)
            if np.isfinite(R) and 0.30 * w_box <= R <= 0.85 * w_box and rms_c < 0.05:
                suggested_profile = "circular"
                shaft_center = (float(uc), float(vc))
                shaft_R = float(R)
                axis_note += (" | Thành giếng khớp tròn: R = %.2f m (RMS %.0f mm)"
                              % (R, rms_c * 1000.0))
            else:
                axis_note += (" | Thành giếng không khớp tròn (RMS %.0f mm)"
                              " → dùng tiết diện chữ nhật" % (rms_c * 1000.0))
        except Exception:
            pass
        pts_local = np.column_stack([u, s, v])
        shaft_section = {"center": shaft_center, "R": shaft_R,
                         "hint": suggested_profile}
    else:
        mode_type = "room_shaft"
        u, s, v = x, y, z
        u_label = "Ngang X (m)"
        s_label = "Dọc Y (m)"
        v_label = "Cao độ Z (m)"
        u_name, s_name, v_name = "Ngang X", "Dọc Y", "Cao độ Z"
        mode_label = "CÔNG TRÌNH / PHÒNG"
        suggested_profile = "box"
        axis_note = "Công trình đứng: Z là cao độ, Y là chiều dọc"
        v_p98 = float(np.percentile(v, 98.0))
        if v.max() > v_p98 + 4.0:
            m_valid = (v >= np.percentile(v, 0.5)) & (v <= v_p98 + 0.5)
            u, s, v = u[m_valid], s[m_valid], v[m_valid]
        pts_local = np.column_stack([u, s, v])

    u_min, u_max = _safe_range(u, 0.5, 99.5)
    s_min, s_max = _safe_range(s, 0.5, 99.5)
    v_min, v_max = _safe_range(v, 0.5, 99.5)

    span_axis = max(s_max - s_min, 0.1)
    span_other = max(u_max - u_min, v_max - v_min, 0.1)
    if mode_type == "tunnel" and span_axis < 1.5 * span_other:
        axis_note += " | CẢNH BÁO: chiều dài không trội hơn bề ngang, kiểm tra lại trục"
    if mode_type == "shaft" and span_axis < 1.0 * span_other:
        axis_note += " | CẢNH BÁO: chiều sâu không trội hơn bề ngang, kiểm tra lại trục"

    return {
        "mode_type": mode_type,
        "mode_label": mode_label,
        "suggested_profile": suggested_profile,
        "u_bounds": (u_min, u_max),
        "s_bounds": (s_min, s_max),
        "v_bounds": (v_min, v_max),
        "width_W": max(0.1, u_max - u_min),
        "length_L": max(0.1, s_max - s_min),
        "height_H": max(0.1, v_max - v_min),
        "u_label": u_label,
        "s_label": s_label,
        "v_label": v_label,
        "u_name": u_name,
        "s_name": s_name,
        "v_name": v_name,
        "axis_note": axis_note,
        "shaft_section": shaft_section,
        "center": np.array([float(np.median(u)), float(np.median(s)), float(np.median(v))]),
        "pts_local": pts_local,
    }
