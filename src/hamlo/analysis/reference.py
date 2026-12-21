"""Profile design and signed distance to a reference boundary."""

import numpy as np

from hamlo.geometry.fitting import robust_circle_fit


def design_from_params(ptype, B, H, u0, v_f):
    """Dựng mô hình tiết diện thiết kế từ 4 tham số người dùng nhập.

    - circular : đường tròn đường kính B, tâm cách sàn R.
    - horseshoe: sàn phẳng + 2 vách đứng + vòm bán nguyệt bán kính R = B/2,
                 cao độ xuân (nơi vòm bắt đầu) = v_f + H - R.
    - box      : hình chữ nhật B x H.
    """
    B = float(max(0.3, B))
    H = float(max(0.3, H))
    u0 = float(u0)
    v_f = float(v_f)
    d = {"type": ptype, "u0": u0, "v_f": v_f, "B": B, "H": H, "R": 0.0,
         "v_s": v_f, "vc": v_f + H / 2.0, "source": "manual", "rms": 0.0}
    if ptype == "circular":
        R = B / 2.0
        d.update(R=R, H=2.0 * R, vc=v_f + R, v_s=v_f)
    elif ptype == "box":
        d.update(R=0.0, vc=v_f + H / 2.0)
    else:
        R = B / 2.0
        H = max(R, H)
        d.update(R=R, H=H, v_s=v_f + H - R)
    return d


def estimate_design(P, ptype, s_lo, s_hi, mode="tunnel"):
    """Ước lượng tiết diện chuẩn = mặt bao thực đo của một đoạn lý trình.

    Đây KHÔNG phải thiết kế. Dùng khi chưa có bản vẽ: lấy đoạn đầu hầm làm
    mốc nội bộ, rồi mọi trạm so với mốc đó. Nhờ vậy hầm bị thu nhỏ / loe ra
    dọc tuyến vẫn bị phát hiện (khác với fit lại từng lát cắt).

    Chế độ giếng: mặt cắt nằm trong (u, v) = (X, Y), nên "B" là bề rộng X và
    "H" là bề rộng Y; với tiết diện tròn thì khớp đường tròn trên TOÀN BỘ
    chu vi (không lấy riêng 45% phía trên như hầm, vì giếng không có "vòm").
    """
    m = (P[:, 1] >= s_lo) & (P[:, 1] <= s_hi)
    Q = P[m]
    if len(Q) < 200:
        Q = P
    u, v = Q[:, 0], Q[:, 2]

    u_lo, u_hi = np.percentile(u, [0.5, 99.5])
    v_f = float(np.percentile(v, 0.5))
    v_hi = float(np.percentile(v, 99.5))
    W = float(max(0.5, u_hi - u_lo))
    H0 = float(max(0.5, v_hi - v_f))

    d = {"type": ptype, "u0": float(0.5 * (u_lo + u_hi)), "v_f": v_f,
         "B": W, "H": H0, "R": 0.5 * W, "v_s": v_f, "vc": v_f + 0.5 * H0,
         "source": "auto", "rms": 0.0, "s_ref": (float(s_lo), float(s_hi)),
         "n_ref": int(len(Q))}
    d["requested_s_ref"] = (float(s_lo), float(s_hi))
    d["reference_scope"] = "whole_cloud_fallback" if int(m.sum()) < 200 else "interval"
    if d["reference_scope"] == "whole_cloud_fallback":
        d["s_ref"] = (float(P[:, 1].min()), float(P[:, 1].max()))
    if mode == "shaft":
        if ptype == "circular" and len(P) >= 100:
            # Fit trên TOÀN BỘ điểm (không chỉ đới đáy): đáy giếng là một đĩa
            # đặc nên khớp đường tròn trên đó sẽ ra bán kính sai; thành giếng
            # chiếm đa số điểm và lọc MAD giữ lại đúng vòng thành.
            st = max(1, len(P) // 200000)
            uc, vc, R, rms, _ = robust_circle_fit(P[::st, 0], P[::st, 2])
            span = max(W, H0)
            if np.isfinite(R) and 0.30 * span <= R <= 0.85 * span and rms < 0.05:
                d.update(u0=float(uc), vc=float(vc), R=float(R),
                         v_f=float(vc - R), B=2.0 * R, H=2.0 * R, rms=float(rms))
                d.update(reference_scope="whole_cloud", n_ref=len(P[::st]),
                         sample_stride=st,
                         s_ref=(float(P[:, 1].min()), float(P[:, 1].max())))
                return d
        d.update(B=W, H=H0, R=0.0, vc=v_f + 0.5 * H0)
        return d
    if ptype == "box" or len(Q) < 100:
        return d

    m_arc = v >= v_f + 0.55 * H0
    if int(m_arc.sum()) < 50:
        return d
    uc, vc, R, rms, _ = robust_circle_fit(u[m_arc], v[m_arc])
    if not np.isfinite(R) or R <= 0 or not (0.15 * W <= R <= 3.0 * W):
        return d

    d["rms"] = float(rms)
    if ptype == "circular":
        d.update(u0=float(uc), vc=float(vc), R=float(R),
                 v_f=float(vc - R), B=2.0 * R, H=2.0 * R)
    else:
        v_s = float(min(max(vc, v_f), v_hi - 0.05 * H0))
        d.update(u0=float(uc), R=0.5 * W, v_s=v_s,
                 B=W, H=float((v_s - v_f) + 0.5 * W))
    return d


def design_boundary(design, n_arc=96):
    """Đổi biên thiết kế thành đa giác kín, hướng ngược kim đồng hồ.

    Trả về (A, B) là hai đầu của từng đoạn. Với đa giác CCW thì phía trong
    công trình nằm bên TRÁI hướng đi, nhờ vậy dấu của khoảng cách suy ra
    trực tiếp từ pháp tuyến trái, không cần xét từng mặt riêng lẻ.
    """
    t = design.get("type", "horseshoe")
    u0 = float(design["u0"])
    v_f = float(design["v_f"])
    W = float(design["B"])
    H = float(design["H"])
    R = float(design["R"])
    lo, hi = u0 - W / 2.0, u0 + W / 2.0

    if t == "circular":
        th = np.linspace(0.0, 2.0 * np.pi, n_arc + 1)
        pts = np.column_stack([u0 + R * np.cos(th), design["vc"] + R * np.sin(th)])
    elif t == "box":
        pts = np.array([[lo, v_f], [hi, v_f], [hi, v_f + H], [lo, v_f + H], [lo, v_f]])
    else:
        v_s = float(design["v_s"])
        th = np.linspace(0.0, np.pi, n_arc + 1)
        arc = np.column_stack([u0 + R * np.cos(th), v_s + R * np.sin(th)])
        if v_s > v_f + 1e-6:
            pts = np.vstack([[lo, v_f], [hi, v_f], [hi, v_s], arc, [lo, v_s], [lo, v_f]])
        else:
            pts = np.vstack([[lo, v_f], [hi, v_f], arc])

    A, B = pts[:-1], pts[1:]
    keep = np.hypot(*(B - A).T) > 1e-9
    return A[keep], B[keep]


def surface_distance(u, v, labels, design, segs=None):
    """Sai lệch có dấu tới BIÊN THIẾT KẾ GẦN NHẤT (m).

    Dương = lấn vào lòng hầm (underbreak), âm = đào thừa ra ngoài (overbreak).
    Cách làm: biên thiết kế là một đa giác kín; mỗi điểm lấy đoạn gần nhất
    (KDTree trên trung điểm các đoạn), chiếu vuông góc lên đoạn đó rồi lấy
    dấu theo phía trái/phải. Nhờ vậy điểm trên cung tròn không bị đo vào
    đường vách thẳng đứng, và điểm nhãn 0 (vật cản) bị loại khỏi thống kê.
    """
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    lab = np.asarray(labels)
    out = np.full(len(u), np.nan)
    m = lab > 0
    if not np.any(m):
        return out

    if segs is None:
        segs = design.get("_segs")
        if segs is None:
            segs = design_boundary(design)
            design["_segs"] = segs
    A, B = segs
    if len(A) == 0:
        return out

    D = B - A
    L2 = (D ** 2).sum(1)
    L = np.sqrt(np.maximum(L2, 1e-18))
    P = np.column_stack([u[m], v[m]])
    n = len(P)
    sd = np.empty(n)
    # Tinh dung khoang cach toi MOI doan, chia lo de khong ton bo nho.
    # (Chi ~100 doan nen re hon dung KDTree tren trung diem: doan san dai 5 m
    #  co trung diem o tam, dung KDTree se bo sot no.)
    chunk = 4096
    for i0 in range(0, n, chunk):
        p = P[i0:i0 + chunk]
        ex0 = p[:, None, 0] - A[None, :, 0]
        ey0 = p[:, None, 1] - A[None, :, 1]
        t = np.clip((ex0 * D[:, 0] + ey0 * D[:, 1]) / L2, 0.0, 1.0)
        qx = A[None, :, 0] + t * D[:, 0]
        qy = A[None, :, 1] + t * D[:, 1]
        ex = p[:, None, 0] - qx
        ey = p[:, None, 1] - qy
        j = np.argmin(ex * ex + ey * ey, axis=1)
        rows = np.arange(len(p))
        sd[i0:i0 + chunk] = (-D[j, 1] * ex[rows, j] + D[j, 0] * ey[rows, j]) / L[j]
    out[m] = sd
    return out


def reference_label(design):
    """Describe the actual input scope of the fitted reference."""
    if design.get("source") == "manual":
        return "THIẾT KẾ NHẬP TAY"
    scope = design.get("reference_scope", "interval")
    if scope == "whole_cloud":
        return "MẶT BAO THỰC ĐO (toàn bộ mây điểm của file, có lấy mẫu)"
    if scope == "whole_cloud_fallback":
        return "MẶT BAO THỰC ĐO (toàn bộ mây điểm do đoạn chọn thiếu điểm)"
    return "MẶT BAO THỰC ĐO (đoạn tham chiếu)"
