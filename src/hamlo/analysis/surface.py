"""Core-point surface comparison, thresholds and zones."""

import os
import time

import numpy as np
from scipy.ndimage import label
from scipy.spatial import cKDTree

from hamlo.config import (
    SURF_CORE_SPACING,
    SURF_DEPTH,
    SURF_K_DIST,
    SURF_K_NORMAL,
    SURF_MAX_CORES,
    SURF_MIN_ZONE_CORES,
    SURF_THRESHOLD_MM,
    SURF_VOXEL_REF,
    SURF_VOXEL_TGT,
    SURF_ZONE_VOXEL,
)
from hamlo.geometry.cloud import icp_align, subsample_points, voxel_downsample


def estimate_normals(ref, cores, k=SURF_K_NORMAL, toward=None):
    """Pháp tuyến tại các điểm lõi bằng PCA trên k láng giềng gần nhất.

    Pháp tuyến = vector riêng ứng với trị riêng nhỏ nhất của ma trận hiệp
    phương. Hướng được thống nhất: luôn chỉ về phía `toward` (mặc định là tâm
    đám mây) — với phòng quét từ trong thì đó là hướng "vào trong", nhờ vậy dấu
    của khoảng cách M3C2 có ý nghĩa nhất quán (dương = bề mặt lấn vào trong).
    """
    tree = cKDTree(ref)
    k = int(min(k, len(ref)))
    _, idx = tree.query(cores, k=k, workers=-1)
    nb = ref[idx]
    nb = nb - nb.mean(axis=1, keepdims=True)
    cov = np.einsum("mki,mkj->mij", nb, nb)
    _, vec = np.linalg.eigh(cov)
    normals = vec[:, :, 0]

    if toward is None:
        toward = ref.mean(0)
    s = np.einsum("ij,ij->i", toward - cores, normals)
    s = np.where(s >= 0.0, 1.0, -1.0)
    return normals * s[:, None]


def surface_distances(target, cores, normals, k=SURF_K_DIST, depth=SURF_DEPTH,
                      max_radius=0.50, min_neighbors=8):
    """Khoảng cách M3C2 rút gọn (m) từ `cores` tới bề mặt `target`.

    Lấy k điểm gần nhất của `target`, chiếu lên pháp tuyến, bỏ điểm nằm ngoài
    trụ ±`depth`, rồi lấy trung vị. Trung vị (thay vì trung bình) chống được
    điểm lạ và mép vật thể. Trả về (dist, sigma, n):

        dist   khoảng cách có dấu (dương = lấn theo hướng pháp tuyến)
        sigma  sai số chuẩn ước lượng từ MAD
        n      số điểm lọt vào trụ

    Chỉ nhận kết quả khi láng giềng thứ k cách <= `max_radius` và có ít nhất
    `min_neighbors` điểm trong trụ. Không có điều kiện này, ở chỗ bề mặt chu kỳ
    sau bị mất hẳn (cửa mở, bị che), k-NN sẽ kéo điểm của bề mặt khác vào và báo
    "thay đổi" ~1 m trong khi thực chất là không có dữ liệu.
    """
    tree = cKDTree(target)
    k = int(min(k, len(target)))
    dk, idx = tree.query(cores, k=k, workers=-1)
    if dk.ndim == 1:
        dk = dk[:, None]
    dk_near = dk[:, -1]

    v = target[idx] - cores[:, None, :]
    proj = np.einsum("mkj,mj->mk", v, normals)

    ok = (np.abs(proj) <= depth) & (dk_near[:, None] <= max_radius)
    cnt = ok.sum(axis=1)

    dist = np.full(len(cores), np.nan)
    sigma = np.full(len(cores), np.nan)
    good = cnt >= min_neighbors
    if good.any():
        sub = np.where(ok[good], proj[good], np.nan)
        med = np.nanmedian(sub, axis=1)
        mad = np.nanmedian(np.abs(sub - med[:, None]), axis=1)
        dist[good] = med
        sigma[good] = 1.4826 * mad / np.sqrt(np.maximum(cnt[good], 1))
    return dist, sigma, cnt


def cluster_changed(cores, mask, voxel=SURF_ZONE_VOXEL):
    """Gom các điểm lõi bị thay đổi thành vùng liên thông (26 hướng).

    Trả về (labels theo từng điểm lõi, số nhãn). Nhãn 0 = không thay đổi.
    """
    labels = np.zeros(len(cores), np.int32)
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return labels, 0

    sel = cores[idx]
    origin = sel.min(0)
    q = np.floor((sel - origin) / voxel).astype(np.int64)
    shape = tuple(int(v) + 1 for v in q.max(0))
    grid = np.zeros(shape, dtype=bool)
    grid[q[:, 0], q[:, 1], q[:, 2]] = True

    lab_grid, n = label(grid, structure=np.ones((3, 3, 3), dtype=int))
    labels[idx] = lab_grid[q[:, 0], q[:, 1], q[:, 2]]
    return labels, int(n)


def classify_surface_zone(centroid, per_cycle_mean):
    """Phân loại vùng thay đổi: KẾT CẤU VÁCH, VẬT CẢN (Người/Thiết bị), hoặc CÁP/THIẾT BỊ GIẾNG."""
    cx, cy, cz = centroid
    r = float(np.hypot(cx, cy))
    # 1. Vật thể nằm giữa lòng sàn buồng đáy (r < 1.4m và Z in [-1m, 3.5m]):
    # Đây là lòng sàn nơi người đứng hoặc để đồ, cách xa thành vách
    if r < 1.4 and -1.0 <= cz <= 3.5:
        return "VẬT CẢN (Người/Thiết bị)"
    # 2. Vật thể treo dọc thân giếng đứng (cz > 10m):
    # Dây cáp mỏ, ống thông gió, thang leo trong lòng ống giếng bị rung lắc / dịch chuyển
    if cz > 10.0:
        return "CÁP / THIẾT BỊ GIẾNG"
    # 3. Tính không liên tục (đổi dấu đột ngột lồi -> lõm)
    valid_cycles = [v for v in per_cycle_mean if np.isfinite(v)]
    if len(valid_cycles) >= 2:
        signs = [np.sign(v) for v in valid_cycles if abs(v) > 60.0]
        if len(set(signs)) > 1:
            return "VẬT CẢN DI DỜI"
    return "VÙNG VÁCH CẦN KIỂM TRA"


def surface_core_filter(cores, filter_obstacles, reference_alg):
    # Các quy tắc vật cản dùng tọa độ cục bộ của trạm mốc. Đồ thị và tâm vùng
    # vẫn dùng tọa độ phân tích, kể cả khi đám mây đã quy về hệ dự án bằng ALG.
    local_cores = cores
    if reference_alg is not None:
        local_cores = np.linalg.solve(reference_alg[:3, :3],
                                      (cores - reference_alg[:3, 3]).T).T
    z_local = local_cores[:, 2]
    is_interior = (np.hypot(local_cores[:, 0], local_cores[:, 1]) < 1.4) & (z_local >= -1.0) & (z_local <= 3.5)
    valid_mask = ~is_interior if filter_obstacles else np.ones(len(cores), dtype=bool)
    return local_cores, valid_mask


def summarise_surface(dists, cores, threshold_mm, filter_obstacles=False, reference_alg=None):
    """Thống kê từng chu kỳ + gom vùng thay đổi từ ma trận khoảng cách có sẵn."""
    n_cycle = dists.shape[1]
    local_cores, valid_mask = surface_core_filter(cores, filter_obstacles, reference_alg)

    per_day = []
    for k in range(n_cycle):
        v = dists[:, k]
        ok = np.isfinite(v) & valid_mask
        a = np.abs(v[ok])
        per_day.append({
            "valid_pct": float(ok.mean() * 100.0),
            "valid_n": int(ok.sum()),
            "changed_n": int((a > threshold_mm).sum()),
            "median_abs_mm": float(np.median(a)) if a.size else float("nan"),
            "p90_abs_mm": float(np.percentile(a, 90)) if a.size else float("nan"),
            "max_abs_mm": float(a.max()) if a.size else float("nan"),
            "changed_pct": float((a > threshold_mm).mean() * 100.0) if a.size else float("nan"),
            "match_pct": float((a <= threshold_mm).mean() * 100.0) if a.size else float("nan"),
        })

    over = np.abs(dists) > threshold_mm
    over[:, 0] = False
    over[~valid_mask, :] = False

    labels, n_lab = cluster_changed(cores, over.any(axis=1))

    zones = []
    area_cell = SURF_CORE_SPACING ** 2
    for lab_id in range(1, n_lab + 1):
        m = labels == lab_id
        n = int(m.sum())
        if n < SURF_MIN_ZONE_CORES:
            continue
        sub = dists[m][:, 1:]
        if not np.isfinite(sub).any():
            continue
        per_cycle = np.array([
            float(np.nanmean(sub[:, j])) if np.isfinite(sub[:, j]).any() else np.nan
            for j in range(sub.shape[1])
        ])
        abs_sub = np.abs(sub)
        col_max = np.array([
            float(np.nanmax(abs_sub[:, j])) if np.isfinite(abs_sub[:, j]).any() else -1.0
            for j in range(abs_sub.shape[1])
        ])
        p = cores[m]
        c_mean = p.mean(0)
        z_type = classify_surface_zone(local_cores[m].mean(0), per_cycle)
        zones.append({
            "id": lab_id, "n": n, "area_m2": n * area_cell,
            "centroid": c_mean, "size": p.max(0) - p.min(0),
            "max_abs_mm": float(col_max.max()), "worst_day": int(np.argmax(col_max)) + 2,
            "per_cycle_mean": per_cycle,
            "zone_type": z_type,
        })

    zones.sort(key=lambda z: (-z["area_m2"], -z["max_abs_mm"]))
    return per_day, labels, zones


def recalc_threshold(result, threshold_mm, filter_obstacles=False):
    """Cập nhật lại thống kê/vùng khi người dùng đổi ngưỡng hoặc đổi lọc vật cản."""
    per_day, labels, zones = summarise_surface(result["dists"], result["cores"], threshold_mm,
                                               filter_obstacles=filter_obstacles,
                                               reference_alg=result.get("reference_alg"))
    for k, d in enumerate(result["days"]):
        d.update(per_day[k])
    result["labels"] = labels
    result["zones"] = zones
    result["threshold_mm"] = threshold_mm
    result["filter_obstacles"] = filter_obstacles
    return result


def comparison_distances(result):
    """Use the exact summary mask in the reference station frame; keep raw distances."""
    dists = np.asarray(result["dists"], dtype=float)
    if not result.get("filter_obstacles", False):
        return dists
    _, eligible = surface_core_filter(
        result["cores"], True, result.get("reference_alg")
    )
    return np.where(eligible[:, None], dists, np.nan)


def cycle_comparison(result, files=None):
    """Bảng từng lượt quét (có cả lượt quét 1) + ma trận so sánh CẶP mọi lượt quét.

    Bài toán là so sánh các lần đo VỚI NHAU, không chỉ "lần cuối với mốc". Hàm
    dựng 3 thứ:

      rows : một dòng cho MỖI lượt quét, kể cả lượt quét 1 (mốc gốc, lệch = 0).
             'median_abs_mm' = lũy kế so mốc; 'vs_prev' = trung vị |D_k − D_(k−1)|
             = mức thay đổi so với lượt quét NGAY TRƯỚC (hai đại lượng khác nhau,
             phải có cả hai mới biết "ngày nào tăng thêm bao nhiêu").
      med  : ma trận N×N, trung vị |D_i − D_j| (mm) giữa hai lượt quét bất kỳ.
      p99  : ma trận N×N, phân vị 99 của |D_i − D_j| (mm).

    Cơ sở: mọi lượt quét đã được đưa về hệ toạ độ lượt quét 1 (ICP hoặc vốn đã thẳng
    hàng) và D được đo tại CÙNG điểm lõi theo CÙNG pháp tuyến, nên
    D_i(k) − D_i(j) là thành phần pháp tuyến của dịch chuyển TƯƠNG ĐỐI giữa
    hai lượt quét đó. Nhờ vậy so sánh cặp chỉ là phép trừ hai cột của `dists`:
    không phải chạy lại láng giềng nên tức thời, và nhất quán tuyệt đối với
    bản đồ 2D/3D đang hiển thị.
    """
    dists = comparison_distances(result)
    n = dists.shape[1]
    names = ["File %d" % (k + 1) for k in range(n)]
    med = np.zeros((n, n))
    p99 = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            dd = dists[:, i] - dists[:, j]
            dd = dd[np.isfinite(dd)]
            if dd.size == 0:
                med[i, j] = med[j, i] = float("nan")
                p99[i, j] = p99[j, i] = float("nan")
                continue
            a = np.abs(dd)
            med[i, j] = med[j, i] = float(np.median(a))
            p99[i, j] = p99[j, i] = float(np.percentile(a, 99.0))

    rows = []
    for k in range(n):
        d = result["days"][k]
        rows.append({
            "i": k + 1,
            "name": names[k],
            "file": os.path.basename(files[k]) if files else "",
            "n_points": int(d.get("n_points", 0)),
            "valid_pct": float(d.get("valid_pct", 0.0)),
            "match_pct": float(d.get("match_pct", 0.0)),
            "changed_pct": float(d.get("changed_pct", 0.0)),
            "median_abs_mm": float(d.get("median_abs_mm", 0.0)),
            "p90_abs_mm": float(d.get("p90_abs_mm", 0.0)),
            "max_abs_mm": float(d.get("max_abs_mm", 0.0)),
            "vs_prev": float("nan") if k == 0 else float(med[k - 1, k]),
            "icp": d.get("icp") or {},
        })
    return {"rows": rows, "names": names, "med": med, "p99": p99}


def analyse_surface(clouds, threshold_mm=SURF_THRESHOLD_MM, use_icp=True, filter_obstacles=False,
                    log=print, reference_alg=None):
    """So sánh bề mặt nhiều lượt quét với lượt quét 1 (M3C2 rút gọn).

    `clouds[0]` là mốc gốc. Với mỗi lượt quét sau:
      1. Kiểm tra thẳng hàng (trung vị khoảng cách tới mặt gốc).
      2. Nếu lệch và `use_icp`: chạy ICP, chỉ nhận khi trung vị giảm >= 10 %.
      3. Tính khoảng cách có dấu tại các điểm lõi của lượt quét 1.

    Trả về dict: cores, normals, dists (mm, có dấu, shape (n_core, n_cycle)),
    sigmas, labels, zones, days, threshold_mm, elapsed.
    """
    t_start = time.perf_counter()
    ref = clouds[0]

    # Hộp bao bền vững của lượt quét gốc (phân vị 1–99 %) dùng chung cho đồ thị 2D
    # và 3D. Không lấy từ điểm lõi: điểm lạ nằm rời rạc nên mỗi điểm chiếm trọn
    # một ô 10 cm, khiến 5 % "điểm lõi" nằm tít trên cao và mọi khung nhìn bị kéo
    # dài thành cột.
    lo_b = np.percentile(ref, 1.0, axis=0)
    hi_b = np.percentile(ref, 99.0, axis=0)
    pad_b = 0.03 * (hi_b - lo_b) + 1e-6
    bounds = (lo_b - pad_b, hi_b + pad_b)

    t0 = time.perf_counter()
    ref_ds = voxel_downsample(ref, SURF_VOXEL_REF)
    ref_fine = voxel_downsample(ref, SURF_VOXEL_TGT)
    tree_fine = cKDTree(ref_fine)

    cores = voxel_downsample(ref, SURF_CORE_SPACING)
    cores = subsample_points(cores, SURF_MAX_CORES, seed=7)
    normals = estimate_normals(ref_fine, cores)
    log("  lưới tham chiếu: %s điểm | điểm lõi: %s | %.2f s"
        % (f"{len(ref_ds):,}", f"{len(cores):,}", time.perf_counter() - t0))

    n_cycle = len(clouds)
    dists = np.full((len(cores), n_cycle), np.nan)
    sigmas = np.full((len(cores), n_cycle), np.nan)
    days = []

    for k, C in enumerate(clouds):
        t0 = time.perf_counter()
        info = {"i": k + 1, "n_points": len(C), "icp": None, "aligned_cloud": None}

        tgt = voxel_downsample(C, SURF_VOXEL_TGT)
        if k > 0:
            probe = subsample_points(tgt, 40_000, seed=3)
            d0, _ = tree_fine.query(probe, k=1, workers=-1)
            med0 = float(np.median(d0)) * 1000.0
            info["median_to_ref_mm"] = med0

            if use_icp:
                src = subsample_points(voxel_downsample(C, SURF_VOXEL_REF), 40_000, seed=4)
                R, t, rms, frac = icp_align(src, ref_ds)
                aligned = tgt @ R.T + t
                d1, _ = tree_fine.query(subsample_points(aligned, 40_000, seed=3),
                                        k=1, workers=-1)
                med1 = float(np.median(d1)) * 1000.0
                applied = frac > 0 and med1 < 0.90 * med0
                info["icp"] = {
                    "enabled": True,
                    "status": "applied" if applied else ("insufficient_pairs" if frac <= 0 else "rejected"),
                    "applied": applied, "median_before": med0, "median_after": med1,
                    "rot_deg": float(np.degrees(np.arccos(
                        np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0)))),
                    "t_mm": t * 1000.0, "pair_frac": frac,
                }
                if applied:
                    tgt = aligned
                    info["aligned_cloud"] = C @ R.T + t
                    info["icp_transform"] = (R, t)
                    info["median_to_ref_mm"] = med1
            else:
                info["icp"] = {"enabled": False, "status": "disabled", "applied": False, "median_before": med0,
                               "median_after": med0}
            d, s, cnt = surface_distances(tgt, cores, normals)
            dists[:, k] = d * 1000.0
            sigmas[:, k] = s * 1000.0
        else:
            dists[:, 0] = 0.0
            sigmas[:, 0] = 0.0
            info["median_to_ref_mm"] = 0.0

        info["elapsed"] = time.perf_counter() - t0
        days.append(info)

    # --- thống kê từng lượt quét + gom vùng thay đổi ---
    per_day, labels, zones = summarise_surface(dists, cores, threshold_mm,
                                             filter_obstacles=filter_obstacles,
                                             reference_alg=reference_alg)
    for k in range(n_cycle):
        days[k].update(per_day[k])

    return {
        "cores": cores, "normals": normals, "dists": dists, "sigmas": sigmas,
        "labels": labels, "zones": zones, "days": days, "bounds": bounds,
        "threshold_mm": threshold_mm, "n_cycle": n_cycle,
        "reference_alg": reference_alg, "filter_obstacles": filter_obstacles,
        "elapsed": time.perf_counter() - t_start,
    }


def surface_icp_note(info):
    if not info["enabled"]:
        return "ICP tắt"
    if info.get("status") == "insufficient_pairs" or info.get("pair_frac") == 0:
        return "ICP không đủ cặp ghép; giữ tọa độ đầu vào"
    distances = "%.2f → %.2f mm" % (info["median_before"], info["median_after"])
    if info["applied"]:
        return "ICP đã áp dụng (%s, xoay %.2f°)" % (distances, info["rot_deg"])
    return "ICP đã thử, giữ tọa độ đầu vào (%s)" % distances
