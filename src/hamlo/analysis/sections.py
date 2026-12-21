"""Station section sampling and geometric summary."""

import numpy as np

from hamlo.analysis.reference import surface_distance
from hamlo.config import (
    SEC_MAX_STATIONS,
    SEC_MIN_PTS,
    SEC_OB_LIMIT,
    SEC_OB_TOL,
    SEC_SHAFT_RADIAL_TOL,
    SEC_SHAFT_SPREAD_TOL,
    SEC_SLAB_HALF,
    SEC_STATION_MAX_PTS,
    SEC_STATION_STEP,
    SEC_UB_RATIO_MAX,
    SEC_UB_TOL,
)


def analyse_stations(P, labels, design, s_bounds, step=SEC_STATION_STEP,
                     half=SEC_SLAB_HALF, min_pts=SEC_MIN_PTS, allowed=None, shaft=False):
    """Bảng tiết diện theo từng trạm: tĩnh không, lấn lòng, đào thừa, đạt/KHÔNG.

    Mỗi trạm cắt một đới dày 2*half quanh mốc s, tính sai lệch của mọi điểm
    trong đới tới biên thiết kế, rồi lấy phân vị 99.5 (lấn) và 0.5 (thừa) để
    một vài điểm lạ không quyết định kết luận. Tĩnh không lấy bề rộng giữa
    hai vách và chiều cao từ sàn tới vòm, cũng bằng phân vị.

    `allowed` = tập nhãn được tính vào tiết diện. Mặc định bỏ nhãn 5/6 (mặt
    đầu/cuối của phòng vì chúng vuông góc với mặt cắt). Giếng đứng truyền
    (2,3,4,5) — bỏ nhãn 1 vì đáy giếng nằm ngang, đo tới biên đứng sẽ báo lấn
    giả cả mét.

    `shaft=True` đổi tiêu chí đạt sang dạng ĐỐI XỨNG: chuẩn của giếng là mặt
    bao thực đo (đường tròn khớp bình phương tối thiểu) nên khoảng một nửa
    điểm thành nằm phía trong, một nửa phía ngoài; đòi "lấn ≤ 3% điểm" như
    hầm thiết kế là không thể đạt. Thay vào đó kiểm tra 2 điều:
      - |bán kính trung bình từng độ sâu - R chuẩn| ≤ SEC_SHAFT_RADIAL_TOL
        (tiết diện có bị thu nhỏ/loe ra theo chiều sâu không),
      - 95% điểm thành cách tiết diện chuẩn ≤ SEC_SHAFT_SPREAD_TOL (độ nhám).
    """
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Bước trạm phải là số hữu hạn lớn hơn 0.")
    if not np.isfinite(half) or half <= 0:
        raise ValueError("Nửa bề dày lát cắt phải là số hữu hạn lớn hơn 0.")
    s0, s1 = s_bounds
    rows = []
    if not np.isfinite(s0) or not np.isfinite(s1) or s1 <= s0:
        return rows
    count = (s1 - s0) / step
    if not np.isfinite(count) or count >= SEC_MAX_STATIONS:
        raise ValueError("Khoảng và bước cắt cho phép tối đa %d trạm." % SEC_MAX_STATIONS)
    n = int(np.floor(count)) + 1
    positions = s0 + np.arange(n) * step
    if n > 1 and not np.all(np.diff(positions) > 0):
        raise ValueError("Bước trạm quá nhỏ so với độ lớn tọa độ.")
    # Dam may lon: lay mau buoc deu (tat dinh, lap lai duoc). Phan vi khong doi
    # dang ke khi con ~400 000 diem, doi lai nhanh hon nhieu khi doi thiet ke.
    if len(P) > SEC_STATION_MAX_PTS:
        step_n = int(np.ceil(len(P) / float(SEC_STATION_MAX_PTS)))
        P = P[::step_n]
        labels = np.asarray(labels)[::step_n]
    for s in positions:
        m = np.abs(P[:, 1] - s) <= half
        lab = labels[m]
        # Nhan 5/6 la 2 mat dau hoi cua phong: chung vuong goc voi mat cat nen
        # khong duoc tinh vao tiet dien (neu tinh se bao lan gia ca met).
        if allowed is None:
            valid = (lab > 0) & (lab < 5)
        else:
            valid = np.isin(lab, np.asarray(allowed, dtype=lab.dtype)) if lab.size \
                else np.zeros(0, bool)
        cnt = int(valid.sum())
        row = {"s": float(s), "station_step": float(step), "n": cnt, "pass": False, "ok": False,
               "ub_max": np.nan, "ob_max": np.nan, "ub_ratio": np.nan,
               "ob_ratio": np.nan, "w_free": np.nan, "h_free": np.nan,
               "spread95": np.nan, "r_mean": np.nan, "dr": np.nan}
        if cnt >= min_pts:
            u = P[m, 0][valid]
            v = P[m, 2][valid]
            lab = lab[valid]
            d = surface_distance(u, v, lab, design)
            dv = d[np.isfinite(d)]
            if len(dv) >= 50:
                row["ub_max"] = float(np.percentile(dv, 99.5))
                row["ob_max"] = float(np.percentile(dv, 0.5))
                row["ub_ratio"] = float(np.mean(dv > SEC_UB_TOL))
                row["ob_ratio"] = float(np.mean(dv < SEC_OB_TOL))
                # Tinh khong lay theo phan vi toa do cua ca mat cat (khong theo nhom
                # nhan: nhan vach chi giu phan duoi vung vom nen se bao thieu).
                row["w_free"] = float(np.percentile(u, 99.5) - np.percentile(u, 0.5))
                row["h_free"] = float(np.percentile(v, 99.5) - np.percentile(v, 0.5))
                row["ok"] = True
                row["spread95"] = float(np.percentile(np.abs(dv), 95))
                if design.get("type") == "circular":
                    cu, cv = float(design["u0"]), float(design["vc"])
                else:
                    cu, cv = float(design["u0"]), float(design["v_f"]) + 0.5 * float(design["H"])
                row["r_mean"] = float(np.median(np.hypot(u - cu, v - cv)))
                if design.get("type") == "circular":
                    row["dr"] = float(row["r_mean"] - float(design["R"]))
                elif shaft:
                    # Gieng chu nhat: do lech kich thuoc mat cat so voi chuan.
                    row["dr"] = float(max(abs(row["w_free"] - float(design["B"])),
                                          abs(row["h_free"] - float(design["H"]))))
                if shaft:
                    row["pass"] = bool(
                        np.isfinite(row["spread95"]) and
                        row["spread95"] <= SEC_SHAFT_SPREAD_TOL and
                        (not np.isfinite(row["dr"]) or
                         abs(row["dr"]) <= SEC_SHAFT_RADIAL_TOL))
                else:
                    # Dat khi: khong lan qua dung sai, va khong dao thua qua gioi han
                    row["pass"] = bool(row["ub_ratio"] <= SEC_UB_RATIO_MAX and
                                       row["ub_max"] <= 0.050 and
                                       row["ob_max"] >= SEC_OB_LIMIT)
                row["n_used"] = int(len(dv))
        rows.append(row)
    return rows


def summarise_surface_deviation(P, labels, design, max_pts=300000, keys=None):
    """Sai lệch lớn nhất (phân vị 99.5 / 0.5) của từng mặt so với chuẩn.

    Đám mây rất lớn chỉ lấy mẫu bước đều (không ngẫu nhiên) để giữ tính lặp
    lại được; thống kê phân vị gần như không đổi khi lấy 300 000 điểm.

    `keys` = danh sách (tên mặt, nhãn) cần thống kê; nhãn có thể là một số
    hoặc một tuple (ví dụ (2,3,4,5) = toàn bộ chu vi thành giếng).
    """
    step = max(1, len(P) // max(1, int(max_pts)))
    Ps = P[::step]
    labs = np.asarray(labels)[::step]
    d = surface_distance(Ps[:, 0], Ps[:, 2], labs, design)
    if keys is None:
        keys = (("Floor", 1), ("Left_Wall", 2), ("Right_Wall", 3), ("Crown_Arch", 4))
    out = {}
    for key, lab in keys:
        if isinstance(lab, (tuple, list, np.ndarray)):
            dd = d[np.isin(labs, lab)]
        else:
            dd = d[labs == lab]
        dd = dd[np.isfinite(dd)]
        if len(dd) < 20:
            out[key] = None
            continue
        out[key] = {"n": int(len(dd)),
                    "ub": float(np.percentile(dd, 99.5)),
                    "ob": float(np.percentile(dd, 0.5)),
                    "mean": float(np.mean(dd))}
    return out


def station_summary(rows):
    """Tổng hợp bảng trạm: số trạm, số đạt, trạm xấu nhất, đoạn đạt dài nhất."""
    good = [r for r in rows if r.get("ok")]
    passed = [r for r in good if r.get("pass")]
    out = {"n_total": len(rows), "n_ok": len(good), "n_pass": len(passed),
           "worst": None, "worst_ob": None, "trend": None, "run": (0.0, 0.0, 0.0)}
    if good:
        out["worst"] = max(good, key=lambda r: r["ub_max"])
        out["worst_ob"] = min(good, key=lambda r: r["ob_max"])
        if len(good) >= 2:
            a, b = good[0], good[-1]
            out["trend"] = {"s0": a["s"], "s1": b["s"],
                            "ub0": a["ub_max"], "ub1": b["ub_max"],
                            "ob0": a["ob_max"], "ob1": b["ob_max"]}
    best = (0.0, 0.0, 0.0)
    start = None
    prev = None
    step = float(rows[0].get("station_step", SEC_STATION_STEP)) if rows else SEC_STATION_STEP
    for r in rows:
        if r.get("ok") and r.get("pass"):
            if start is None:
                start = r["s"]
            prev = r["s"]
        else:
            if start is not None:
                length = prev - start + step
                if length > best[2]:
                    best = (start, prev, length)
                start = None
    if start is not None:
        length = prev - start + step
        if length > best[2]:
            best = (start, prev, length)
    out["run"] = best
    # Bien thien ban kinh trung binh theo chieu sau (chi co o che do gieng)
    drs = [(float(r["dr"]), r["s"]) for r in good if np.isfinite(r.get("dr", np.nan))]
    out["n_dr"] = len(drs)
    if drs:
        vals = [d for d, _ in drs]
        out["dr_span"] = max(vals) - min(vals) if len(drs) >= 2 else float("nan")
        out["dr_min"], out["dr_max"] = min(vals), max(vals)
        out["dr_min_s"] = min(drs, key=lambda t: t[0])[1]
        out["dr_max_s"] = max(drs, key=lambda t: t[0])[1]
        # Xu huong: so sanh tram dau va tram cuoi (giong cach tinh cua ham),
        # khong dung min/max de mot tram co niche cuc bo khong keo ket luan.
        out["dr_first"], out["dr_last"] = vals[0], vals[-1]
    else:
        out["dr_span"] = float("nan")
        out["dr_min"] = out["dr_max"] = float("nan")
        out["dr_min_s"] = out["dr_max_s"] = float("nan")
        out["dr_first"] = out["dr_last"] = float("nan")
    return out


def section_specs(mode_type):
    """Danh sách mặt kết cấu để báo cáo / vẽ 3D / xuất Excel.

    Trả về list các bộ (key, tiêu đề, nhãn ngắn, màu, view_key). Thứ tự trong
    list cũng là số thứ tự nhãn: phần tử 0 -> nhãn 1, phần tử 1 -> nhãn 2...
    """
    if mode_type == "shaft":
        return [
            ("Floor", "ĐÁY GIẾNG", "Đáy giếng", "#f8fafc", "floor"),
            ("Left_Wall", "THÀNH −X", "Thành −X", "#fbbf24", "left"),
            ("Right_Wall", "THÀNH +X", "Thành +X", "#e879f9", "right"),
            ("Crown_Arch", "THÀNH −Y", "Thành −Y", "#34d399", "crown"),
            ("End_Front", "THÀNH +Y", "Thành +Y", "#22d3ee", "wyp"),
        ]
    specs = [
        ("Floor", "MẶT SÀN", "Sàn", "#38bdf8", "floor"),
        ("Left_Wall", "VÁCH TRÁI", "Vách trái", "#fbbf24", "left"),
        ("Right_Wall", "VÁCH PHẢI", "Vách phải", "#e879f9", "right"),
        ("Crown_Arch", "VÒM NÓC / TRẦN", "Vòm/Trần", "#34d399", "crown"),
    ]
    if mode_type != "tunnel":
        specs += [("End_Front", "MẶT ĐẦU HỒI", "Mặt đầu", "#94a3b8", "end"),
                  ("End_Back", "MẶT CUỐI", "Mặt cuối", "#64748b", "end")]
    return specs
