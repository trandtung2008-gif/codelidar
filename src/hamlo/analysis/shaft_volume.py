"""Sector-based shaft cross-section and integration."""

import numpy as np

from hamlo.config import (
    SHAFT_VOLUME_MIN_HALF_POINTS,
    SHAFT_VOLUME_RADIAL_SPREAD,
    SHAFT_VOLUME_SECTORS,
)
from hamlo.geometry.fitting import robust_circle_fit


def shaft_volume_reference(points):
    """Ước lượng tâm và bán kính để khoanh vùng tìm thành giếng gần tròn."""
    xy = points[:, :2]
    lo, hi = np.percentile(xy, [1, 99], axis=0)
    center = (lo + hi) / 2
    radius = float(np.max(hi - lo) / 2)
    distances = np.linalg.norm(xy - center, axis=1)
    rim = xy[np.abs(distances - radius) <= 0.22 * radius] - center
    if len(rim) >= 10:
        x, y, fitted_radius, rms, _ = robust_circle_fit(*rim.T)
        if (0.6 * radius <= fitted_radius <= 1.4 * radius
                and np.hypot(x, y) < 0.35 * radius and rms < 0.08 * radius):
            return center[0] + x, center[1] + y, fitted_radius
    return center[0], center[1], radius


def shaft_volume_radii(points, levels, thickness, center, radius, band):
    """Lấy bán kính thực đo tại các góc đều, để NaN ở cung thiếu bằng chứng."""
    n_sectors = SHAFT_VOLUME_SECTORS
    half = thickness / 2
    z = points[:, 2]
    near = points[(z >= levels[0] - half) & (z <= levels[-1] + half)]
    xy = near[:, :2] - center
    r = np.hypot(xy[:, 0], xy[:, 1])
    wall = np.abs(r - radius) <= band
    z, r, xy = near[wall, 2], r[wall], xy[wall]
    angle = (np.arctan2(xy[:, 1], xy[:, 0]) * (n_sectors / (2 * np.pi))) % n_sectors
    sector = np.floor(angle).astype(int) % n_sectors
    order = np.argsort(z, kind="stable")
    z, r, angle, sector = z[order], r[order], angle[order], sector[order]
    radii = np.full((len(levels), n_sectors), np.nan)
    starts = z.searchsorted(levels - half)
    ends = z.searchsorted(levels + half, side="right")
    for k, (level, start, end) in enumerate(zip(levels, starts, ends)):
        bins = sector[start:end]
        order = start + np.argsort(bins, kind="stable")
        offsets = np.r_[0, np.bincount(bins, minlength=n_sectors).cumsum()]
        for j in range(n_sectors):
            ids = order[offsets[j]:offsets[j + 1]]
            cut = z[ids].searchsorted(level)
            if min(cut, len(ids) - cut) < SHAFT_VOLUME_MIN_HALF_POINTS:
                continue
            angles = angle[ids]
            if angles.min() > j + 0.65 or angles.max() < j + 0.35 or np.ptp(angles) < 0.25:
                continue
            r10, r90 = np.quantile(r[ids], [0.1, 0.9])
            if r90 - r10 > SHAFT_VOLUME_RADIAL_SPREAD:
                continue
            below, above = ids[:cut], ids[cut:]
            z_below, z_above = np.median(z[below]), np.median(z[above])
            if z_above - z_below < 0.10 * thickness:
                continue
            radii[k, j] = np.interp(level, [z_below, z_above],
                                    [np.median(r[below]), np.median(r[above])])
    return radii


def calculate_shaft_volumes(clouds, z_min, z_max, step, center, radius, band):
    """Tích phân diện tích theo Z trên cùng ô góc–cao độ cho mọi file.

    Vế tổng tại công thức (3), Maciaszek và cộng sự (2013), DOI ở trên.
    Hai biên là chính hai mặt cắt đầu/cuối nên hai số hạng kéo dài đầu mút bằng 0.
    """
    params = np.array([z_min, z_max, step, *center, radius, band], dtype=float)
    if not np.isfinite(params).all() or z_max <= z_min or step <= 0 or not 0 < band < radius:
        raise ValueError("Cần Z cuối > Z đầu, bước dương và 0 < dải lọc < bán kính gợi ý.")
    n = (z_max - z_min) / step
    if not 0 < n <= 1000:
        raise ValueError("Chọn bước và khoảng cao độ cho tối đa 1.000 khoảng mặt cắt.")
    n_intervals = max(1, int(np.ceil(n - 1e-9)))
    levels = np.linspace(z_min, z_max, n_intervals + 1)
    dz = np.diff(levels)
    thickness = float((z_max - z_min) / len(dz))
    if np.any(dz <= 0):
        raise ValueError("Bước cắt quá nhỏ so với độ lớn của cao độ.")
    radii = np.stack([shaft_volume_radii(cloud, levels, thickness, center, radius, band)
                      for cloud in clouds])
    theta = (np.arange(SHAFT_VOLUME_SECTORS) + 0.5) * (2 * np.pi / SHAFT_VOLUME_SECTORS)
    # Hạng tử tọa độ đa giác: 1/2 * (x_j*y_{j+1} - x_{j+1}*y_j).
    areas = 0.5 * np.sin(2 * np.pi / SHAFT_VOLUME_SECTORS) * radii * np.roll(radii, -1, axis=-1)
    observed = np.isfinite(areas)
    common_slices = observed.all(axis=0)
    common_cells = common_slices[:-1] & common_slices[1:]
    cells = (areas[:, :-1] + areas[:, 1:]) * (dz[None, :, None] / 2)
    common_volumes = None
    if common_cells.any():
        common_volumes = np.where(common_cells, cells, 0.0).sum(axis=(1, 2))

    # Đoạn liên tục dài nhất có đủ vòng tại mọi lát trong tất cả các file.
    full = np.flatnonzero(common_cells.all(axis=1))
    closed_bounds, closed_volumes = None, None
    if full.size:
        runs = np.split(full, np.flatnonzero(np.diff(full) > 1) + 1)
        best = max(runs, key=len)
        first, last = int(best[0]), int(best[-1] + 1)
        closed_bounds = (float(levels[first]), float(levels[last]))
        closed_volumes = cells[:, first:last].sum(axis=(1, 2))

    coverage = float(np.average(common_cells.mean(axis=1), weights=dz))
    common_areas = np.where(common_slices, areas, 0.0).sum(axis=-1)
    common_areas[:, ~common_slices.any(axis=1)] = np.nan
    interval_start = np.where(common_cells, areas[:, :-1], 0.0).sum(axis=-1)
    interval_end = np.where(common_cells, areas[:, 1:], 0.0).sum(axis=-1)
    supported = common_cells.any(axis=1)
    interval_start[:, ~supported] = interval_end[:, ~supported] = np.nan
    return dict(levels=levels, theta=theta, radii=radii, areas=areas.sum(axis=-1),
                section_coverage=observed.mean(axis=-1), common_sections=common_slices.mean(axis=-1),
                common_areas=common_areas, interval_start=interval_start, interval_end=interval_end,
                interval_coverage=common_cells.mean(axis=-1),
                common_volumes=common_volumes, closed_bounds=closed_bounds,
                closed_volumes=closed_volumes, coverage=coverage, thickness=thickness)
