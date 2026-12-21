"""Structural surface and shaft segmentation."""

import numpy as np

from hamlo.config import (
    SEC_CORE_MARGIN,
    SEC_END_BAND,
    SEC_SHAFT_BOTTOM_BAND,
    SEC_SHAFT_WALL_BAND,
)
from hamlo.geometry.axes import find_tunnel_axis_and_boundaries
from hamlo.geometry.fitting import _mad_sigma, _safe_range, robust_circle_fit, robust_plane_fit


def _core_mask(Q, ind1, ind2, margin=SEC_CORE_MARGIN):
    """Điểm lõi: cách mép của 2 trục độc lập ít nhất `margin` (bỏ góc tiếp giáp)."""
    m = np.ones(len(Q), bool)
    for j in (ind1, ind2):
        lo, hi = np.percentile(Q[:, j], [1.0, 99.0])
        if hi - lo > 3.0 * margin:
            m &= (Q[:, j] >= lo + margin) & (Q[:, j] <= hi - margin)
    return m


def _plane_detail(Q, dep, name, total):
    """Hồi quy một mặt phẳng: toạ độ `dep` = f(2 toạ độ còn lại).

    Hồi quy trên lõi mặt (bỏ 12 cm sát mép), sau đó đếm điểm lõi trên toàn
    mặt bằng ngưỡng 3 sigma MAD -> vừa sạch phương trình vừa báo được
    bao nhiêu điểm thực sự thuộc mặt.
    """
    n = len(Q)
    ind = [i for i in range(3) if i != dep]
    names = ("U", "S", "V")
    d = {
        "name": name, "count": n, "n_core": 0, "pct": 0.0,
        "u_range": _safe_range(Q[:, 0]), "s_range": _safe_range(Q[:, 1]),
        "v_range": _safe_range(Q[:, 2]),
        "area": 0.0, "equation": "Không đủ điểm", "rms_mm": 0.0,
        "model": "plane", "mesh": None, "coef": None,
    }
    if n < 30:
        return d

    core = _core_mask(Q, ind[0], ind[1])
    Qc = Q[core] if int(core.sum()) >= 30 else Q
    sol, res, rms, keep = robust_plane_fit(Qc[:, ind[0]], Qc[:, ind[1]], Qc[:, dep])

    # điểm thực sự thuộc mặt: |phần dư| <= 3 sigma trên toàn bộ bucket
    res_all = Q[:, dep] - (sol[0] * Q[:, ind[0]] + sol[1] * Q[:, ind[1]] + sol[2])
    sig = _mad_sigma(res_all)
    inl = np.abs(res_all - np.median(res_all)) <= max(3.0 * sig, 1e-6)
    d["n_core"] = int(inl.sum())
    d["pct"] = d["n_core"] / max(1, total) * 100.0
    d["rms_mm"] = float(rms) * 1000.0
    d["equation"] = "%s = %.4f*%s + %.4f*%s + %.3f" % (
        names[dep], sol[0], names[ind[0]], sol[1], names[ind[1]], sol[2])
    d["coef"] = sol

    # diện tích = tích 2 cạnh lớn nhất (cạnh còn lại là bề dày của mặt)
    sides = [Q[:, 0], Q[:, 1], Q[:, 2]]
    spans = sorted([float(np.percentile(c, 99) - np.percentile(c, 1)) for c in sides])
    d["area"] = max(0.0, spans[1] * spans[2])

    r1 = _safe_range(Q[:, ind[0]])
    r2 = _safe_range(Q[:, ind[1]])
    G1, G2 = np.meshgrid(np.linspace(r1[0], r1[1], 8), np.linspace(r2[0], r2[1], 8))
    GD = sol[0] * G1 + sol[1] * G2 + sol[2]
    grid = [None, None, None]
    grid[ind[0]], grid[ind[1]], grid[dep] = G1, G2, GD
    d["mesh"] = (grid[0], grid[1], grid[2])
    return d


def _angular_span(th):
    """Khoảng góc mà tập điểm thực sự phủ (xử lý cả vòng tròn kín).

    `np.percentile(th)` sai khi góc vắt qua ±π (thành giếng tròn kín): phân vị
    1% và 99% nằm hai phía của đường cắt nên hiệu của chúng chỉ còn ~2π*0,02.
    Cách làm: sắp xếp góc, tìm KHE HỞ LỚN NHẤT; cung thực phủ = 2π − khe hở đó.
    """
    th = np.sort(np.asarray(th, float))
    n = th.size
    if n < 3:
        return 0.0, 0.0
    gaps = np.diff(th)
    wrap = float(th[0] + 2.0 * np.pi - th[-1])
    all_gaps = np.concatenate([gaps, [wrap]])
    i = int(np.argmax(all_gaps))
    t_start = float(th[0]) if i >= len(gaps) else float(th[i + 1])
    span = float(2.0 * np.pi - max(float(all_gaps[i]), 0.0))
    return t_start, float(np.clip(span, 0.0, 2.0 * np.pi))


def _cylinder_detail(Q, name, total, full=False):
    """Hồi quy một mặt trụ tròn (trục song song S) cho vòm/trần.

    Trả về (detail, (uc, vc, R)) — bộ ba tâm/bán kính còn dùng để kiểm tra
    xem vách có cùng một trụ với vòm hay không. `full=True` dành cho thành
    giếng tròn kín (cung phủ gần đủ 2π).
    """
    n = len(Q)
    d = {
        "name": name, "count": n, "n_core": 0, "pct": 0.0,
        "u_range": _safe_range(Q[:, 0]), "s_range": _safe_range(Q[:, 1]),
        "v_range": _safe_range(Q[:, 2]),
        "area": 0.0, "equation": "Không đủ điểm", "rms_mm": 0.0,
        "model": "cylinder", "mesh": None, "cyl": None,
    }
    if n < 30:
        return d, None

    core = _core_mask(Q, 1, 1)          # chỉ cắt 2 đầu lý trình
    Qc = Q[core] if int(core.sum()) >= 30 else Q
    uc, vc, R, rms, keep = robust_circle_fit(Qc[:, 0], Qc[:, 2])

    res_all = np.hypot(Q[:, 0] - uc, Q[:, 2] - vc) - R
    sig = _mad_sigma(res_all)
    inl = np.abs(res_all - np.median(res_all)) <= max(3.0 * sig, 1e-6)
    d["n_core"] = int(inl.sum())
    d["pct"] = d["n_core"] / max(1, total) * 100.0
    d["rms_mm"] = float(rms) * 1000.0
    d["equation"] = "(U - %.2f)² + (V - %.2f)² = %.2f²   (R = %.2f m)" % (uc, vc, R, R)
    d["cyl"] = (uc, vc, R)

    th = np.arctan2(Q[:, 2] - vc, Q[:, 0] - uc)
    if full:
        t_lo, span = _angular_span(th)
        if span >= 0.95 * 2.0 * np.pi:
            span = 2.0 * np.pi
    else:
        t_lo, t_hi = np.percentile(th, [1.0, 99.0])
        span = float(np.clip(t_hi - t_lo, 0.15, np.pi))
    s_lo, s_hi = d["s_range"]
    d["area"] = float(R * span * max(0.0, s_hi - s_lo))

    tt = np.linspace(t_lo, t_lo + span, 24)
    ss = np.linspace(s_lo, s_hi, 8)
    T, S = np.meshgrid(tt, ss)
    d["mesh"] = (uc + R * np.cos(T), S, vc + R * np.sin(T))
    return d, (uc, vc, R)


def _shaft_wall_detail(Q, name, total, dep, cyl=None):
    """Một cung thành giếng: thử mặt phẳng (dep=0 -> X, dep=2 -> Y) và mặt trụ đứng.

    Giống `_wall_detail` nhưng dùng được cho cả vách song song X (−X/+X, dep=0)
    và vách song song Y (−Y/+Y, dep=2), và hiểu đúng cung góc của thành giếng
    tròn kín (xem `_angular_span`).
    """
    d = _plane_detail(Q, dep, name, total)
    if cyl is None or d["count"] < 30 or d["mesh"] is None:
        return d

    uc, vc, R = cyl
    res = np.hypot(Q[:, 0] - uc, Q[:, 2] - vc) - R
    sig = _mad_sigma(res)
    inl = np.abs(res - np.median(res)) <= max(3.0 * sig, 1e-6)
    if int(inl.sum()) < 30:
        return d
    rms_cyl = float(np.sqrt(np.mean(res[inl] ** 2)))
    rms_pl = d["rms_mm"] / 1000.0
    if not np.isfinite(rms_cyl) or rms_cyl >= 0.85 * max(rms_pl, 1e-9):
        return d

    th = np.arctan2(Q[:, 2] - vc, Q[:, 0] - uc)
    t_lo, span = _angular_span(th)
    span = float(np.clip(span, 0.10, 2.0 * np.pi))
    s_lo, s_hi = d["s_range"]
    d.update(model="cylinder", cyl=(uc, vc, R), rms_mm=rms_cyl * 1000.0,
             n_core=int(inl.sum()), pct=int(inl.sum()) / max(1, total) * 100.0,
             equation="Cung trụ đứng (U - %.2f)² + (V - %.2f)² = %.2f²" % (uc, vc, R),
             area=float(R * span * max(0.0, s_hi - s_lo)))
    T, S = np.meshgrid(np.linspace(t_lo, t_lo + span, 20), np.linspace(s_lo, s_hi, 8))
    d["mesh"] = (uc + R * np.cos(T), S, vc + R * np.sin(T))
    return d


def _wall_detail(Q, name, total, side, cyl=None):
    """Vách: thử cả mặt phẳng và mặt trụ, chọn mô hình có sai số nhỏ hơn."""
    d = _plane_detail(Q, 0, name, total)
    if cyl is None or d["count"] < 30 or d["mesh"] is None:
        return d

    uc, vc, R = cyl
    res_cyl = np.hypot(Q[:, 0] - uc, Q[:, 2] - vc) - R
    sig = _mad_sigma(res_cyl)
    inl = np.abs(res_cyl - np.median(res_cyl)) <= max(3.0 * sig, 1e-6)
    rms_cyl = float(np.sqrt(np.mean(res_cyl[inl] ** 2))) if int(inl.sum()) else np.inf
    rms_pl = d["rms_mm"] / 1000.0

    if not np.isfinite(rms_cyl) or rms_cyl >= 0.85 * rms_pl:
        return d

    th = np.arctan2(Q[:, 2] - vc, Q[:, 0] - uc)
    # Vach trai nam ben trai tam (u < uc), vach phai nam ben phai (u > uc)
    tt = th[(Q[:, 0] - uc) < 0] if side == "left" else th[(Q[:, 0] - uc) > 0]
    if tt.size < 30:
        tt = th
    t_lo, t_hi = np.percentile(tt, [1.0, 99.0])
    span = float(np.clip(t_hi - t_lo, 0.10, np.pi))
    s_lo, s_hi = d["s_range"]

    d["model"] = "cylinder"
    d["cyl"] = (uc, vc, R)
    d["rms_mm"] = rms_cyl * 1000.0
    d["n_core"] = int(inl.sum())
    d["pct"] = d["n_core"] / max(1, total) * 100.0
    d["equation"] = "Cung trụ (U - %.2f)² + (V - %.2f)² = %.2f²" % (uc, vc, R)
    d["area"] = float(R * span * max(0.0, s_hi - s_lo))

    T, S = np.meshgrid(np.linspace(t_lo, t_lo + span, 20), np.linspace(s_lo, s_hi, 8))
    d["mesh"] = (uc + R * np.cos(T), S, vc + R * np.sin(T))
    return d


def _segment_shaft_surfaces(P, axis_info):
    """Bóc tách mặt của GIẾNG ĐỨNG: đáy + 4 cung thành giếng.

    Nhãn: 1 = đáy giếng (mặt phẳng nằm ngang ở độ sâu thấp nhất), 2/3 = cung
    thành phía −X/+X, 4/5 = cung thành phía −Y/+Y. Chia thành 4 cung theo
    đường phân giác để mỗi cung là một mảng thành liên tục, nhìn riêng được
    trong chế độ 3D; toàn bộ chu vi vẫn được hồi quy thêm một lần thành mặt
    trụ đứng ("Shaft_Wall") để báo bán kính R và tâm giếng.
    """
    u, s, v = P[:, 0], P[:, 1], P[:, 2]
    s_min = axis_info["s_bounds"][0]
    u_min, u_max = axis_info["u_bounds"]
    v_min, v_max = axis_info["v_bounds"]
    cu = 0.5 * (u_min + u_max)
    cv = 0.5 * (v_min + v_max)
    total = len(P)

    labels = np.zeros(total, dtype=np.int32)
    m_bottom = s <= s_min + SEC_SHAFT_BOTTOM_BAND

    # Chi diem nam SAT mat bao moi la "thanh gieng"; diem long gieng
    # (san trung gian, cau thang, thiet bi, vat lieu) la nhan 0. Neu khong chan,
    # diem long gieng cach bien ~3 m se bi bao "lan long +3000 mm" o moi tram.
    sec = axis_info.get("shaft_section") or {}
    cu, cv = sec.get("center", (0.5 * (u_min + u_max), 0.5 * (v_min + v_max)))
    du = u - cu
    dv = v - cv
    r = np.hypot(du, dv)
    R_hint = sec.get("R")
    if R_hint:
        m_wall = np.abs(r - float(R_hint)) <= SEC_SHAFT_WALL_BAND
    else:
        W, L = u_max - u_min, v_max - v_min
        band = SEC_SHAFT_WALL_BAND
        m_wall = (np.abs(du) >= 0.5 * W - band) | (np.abs(dv) >= 0.5 * L - band)
    m_wall &= ~m_bottom

    near_x = np.abs(du) >= np.abs(dv)
    lab = np.zeros(total, dtype=np.int32)
    lab[near_x & (du < 0.0)] = 2
    lab[near_x & (du >= 0.0)] = 3
    lab[(~near_x) & (dv < 0.0)] = 4
    lab[(~near_x) & (dv >= 0.0)] = 5

    labels[m_wall] = lab[m_wall]
    labels[m_bottom] = 1

    details = {}
    details["Floor"] = _plane_detail(P[m_bottom], 1, "Đáy giếng (Invert)", total)

    # Toàn bộ chu vi: một mặt trụ đứng (giếng tròn) hoặc 4 mặt phẳng.
    wall, cyl = _cylinder_detail(P[m_wall], "Thành giếng (toàn chu vi)", total, full=True)
    details["Shaft_Wall"] = wall

    details["Left_Wall"] = _shaft_wall_detail(P[labels == 2], "Thành −X", total, 0, cyl)
    details["Right_Wall"] = _shaft_wall_detail(P[labels == 3], "Thành +X", total, 0, cyl)
    details["Crown_Arch"] = _shaft_wall_detail(P[labels == 4], "Thành −Y", total, 2, cyl)
    details["End_Front"] = _shaft_wall_detail(P[labels == 5], "Thành +Y", total, 2, cyl)

    fl = details["Floor"]
    if fl["model"] == "plane" and fl["coef"] is not None:
        fl["slope_l"] = float(abs(fl["coef"][1]) * 100.0)
        fl["slope_t"] = float(abs(fl["coef"][0]) * 100.0)
    else:
        fl["slope_l"] = fl["slope_t"] = 0.0

    # Độ xiên thành giếng: hệ số theo S của mặt phẳng (0 = thẳng đứng).
    for key in ("Left_Wall", "Right_Wall", "Crown_Arch", "End_Front"):
        wd = details[key]
        c = wd.get("coef")
        wd["wall_angle"] = float(90.0 - np.rad2deg(np.arctan(abs(c[1])))) \
            if (wd["model"] == "plane" and c is not None and abs(c[1]) > 1e-4) else 90.0

    details["Other"] = {
        "name": "Nội thất / Vật cản",
        "count": int(np.sum(labels == 0)),
        "pct": float(np.sum(labels == 0)) / max(1, total) * 100.0,
    }
    stats = {k: int(v_["count"]) for k, v_ in details.items()}
    return labels, stats, details


def segment_surfaces(pts, axis_info=None):
    """Bóc tách các mặt kết cấu và hồi quy mô hình 3D cho từng mặt.

    Nhãn: 0 = vật cản/không phân loại, 1 = sàn, 2 = vách trái, 3 = vách phải,
    4 = vòm/trần, 5 = mặt đầu hồi, 6 = mặt cuối (hai mặt 5/6 chỉ dùng ở
    chế độ phòng/công trình, nơi thực sự có 4 tường).

    Chế độ giếng đứng có bộ nhãn riêng (xem `_segment_shaft_surfaces`).

    Trả về (labels, surface_stats, surface_details); labels cùng độ dài với
    axis_info["pts_local"].
    """
    if axis_info is None:
        axis_info = find_tunnel_axis_and_boundaries(pts)
    if axis_info is None:
        return np.zeros(len(pts), dtype=np.int32), {}, {}

    P = axis_info["pts_local"]
    u, s, v = P[:, 0], P[:, 1], P[:, 2]
    u_min, u_max = axis_info["u_bounds"]
    s_min, s_max = axis_info["s_bounds"]
    v_min, v_max = axis_info["v_bounds"]
    W, _L, H = axis_info["width_W"], axis_info["length_L"], axis_info["height_H"]
    mode_type = axis_info.get("mode_type", "tunnel")
    total = len(P)

    if mode_type == "shaft":
        return _segment_shaft_surfaces(P, axis_info)

    labels = np.zeros(total, dtype=np.int32)

    m_floor = v <= v_min + 0.12 * H
    m_left = u <= u_min + 0.25 * W
    m_right = u >= u_max - 0.25 * W
    if mode_type == "tunnel":
        m_crown = (v >= v_min + 0.55 * H) & (~m_floor)
        m_end1 = np.zeros(total, bool)
        m_end2 = np.zeros(total, bool)
    else:
        m_crown = (v >= v_max - 0.20 * H) & (~m_floor)
        # Mat dau/cuoi la TUONG mong tai s_min/s_max: chi lay dai sat bien do,
        # KHONG lay 10% chieu dai (neu lay rong se an mat san/tran hai dau).
        m_end1 = s <= s_min + SEC_END_BAND
        m_end2 = s >= s_max - SEC_END_BAND

    m_left = m_left & (~m_floor) & (~m_crown)
    m_right = m_right & (~m_floor) & (~m_crown) & (~m_left)

    labels[m_floor] = 1
    labels[m_left] = 2
    labels[m_right] = 3
    labels[m_crown] = 4
    labels[m_end1] = 5
    labels[m_end2] = 6

    details = {}
    details["Floor"] = _plane_detail(P[m_floor], 2, "Mặt Sàn (Invert)", total)

    # Vòm trước, để lấy trụ tròn mà kiểm tra xem vách có cong theo trụ đó không.
    # Chế độ phòng/công trình thì trần là mặt phẳng, không phải trụ.
    if mode_type == "tunnel":
        crown, cyl = _cylinder_detail(P[m_crown], "Vòm Nóc / Trần", total)
    else:
        crown, cyl = _plane_detail(P[m_crown], 2, "Trần", total), None
    details["Crown_Arch"] = crown

    details["Left_Wall"] = _wall_detail(P[m_left], "Vách Trái", total, "left", cyl)
    details["Right_Wall"] = _wall_detail(P[m_right], "Vách Phải", total, "right", cyl)

    if mode_type != "tunnel":
        details["End_Front"] = _plane_detail(P[m_end1], 1, "Mặt Đầu Hồi", total)
        details["End_Back"] = _plane_detail(P[m_end2], 1, "Mặt Cuối", total)

    # Độ dốc / góc chỉ có ý nghĩa với mô hình mặt phẳng
    fl = details["Floor"]
    if fl["model"] == "plane" and fl["coef"] is not None:
        fl["slope_l"] = float(abs(fl["coef"][1]) * 100.0)
        fl["slope_t"] = float(abs(fl["coef"][0]) * 100.0)
    else:
        fl["slope_l"] = fl["slope_t"] = 0.0
    for key in ("Left_Wall", "Right_Wall"):
        wd = details[key]
        c = wd.get("coef")
        wd["wall_angle"] = float(90.0 - np.rad2deg(np.arctan(abs(c[1])))) \
            if (wd["model"] == "plane" and c is not None and abs(c[1]) > 1e-4) else 90.0

    details["Other"] = {
        "name": "Nội thất / Vật cản",
        "count": int(np.sum(labels == 0)),
        "pct": float(np.sum(labels == 0)) / max(1, total) * 100.0,
    }
    stats = {k: int(v_["count"]) for k, v_ in details.items()}
    return labels, stats, details
