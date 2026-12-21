"""Run from any path; tests consume existing E57 copies, export only to a fresh local artifact."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import types
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[1]
PIN = "800896cae5aa3bf899396167a0ff21a5599f688b"
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pye57
import scipy

from hamlo import compat as new
from hamlo.analysis import reference, sections, segmentation, surface
from hamlo.geometry import axes
from hamlo.io import point_cloud

assert Path(new.__file__).resolve().is_relative_to(ROOT / "src")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (tuple, list, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        return clean(v.item())
    if isinstance(v, float) and not np.isfinite(v):
        return None
    return v


def run_section(cloud, cap):
    if len(cloud) > cap:
        rng = np.random.default_rng(42)
        cloud = cloud[np.sort(rng.choice(len(cloud), cap, False))]
    frame = axes.find_tunnel_axis_and_boundaries(cloud, fname="29.e57")
    labels, _, _ = segmentation.segment_surfaces(cloud, frame)
    local = frame["pts_local"]
    lo, hi = map(float, frame["s_bounds"])
    shaft = frame["mode_type"] == "shaft"
    allowed = (2, 3, 4, 5)
    design = reference.estimate_design(local, "circular", lo, hi,
                                       mode="shaft" if shaft else "tunnel")
    step, half = float(new.SEC_STATION_STEP), float(new.SEC_SLAB_HALF)
    rows = sections.analyse_stations(local, labels, design, (lo, hi), step=step,
                                    half=half, allowed=allowed, shaft=shaft)
    for row in rows:
        mask = (np.abs(local[:, 1] - row["s"]) <= half) & np.isin(labels, allowed)
        ang = np.mod(np.arctan2(local[mask, 2] - design["vc"],
                                 local[mask, 0] - design["u0"]), 2 * np.pi)
        bins = np.unique(np.floor(ang / (2*np.pi) * 72).astype(int) % 72)
        row["angle_bins_observed_of_72"] = len(bins)
        row["bin_policy"] = "one or more selected points in each 5-degree bin; not area coverage"
    return dict(frame=frame["mode_type"], units="m unless noted", bounds=(lo,hi),
                dataset="29.e57", sampled_points=len(cloud), step_m=step,
                slice_thickness_m=2*half, reference_mode="fit to same scan; not independent",
                design=design, row_count=len(rows), rows=rows)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--data-dir", required=True, type=Path)
    arg.add_argument("--out", required=True, type=Path)
    arg.add_argument("--point-cap", type=int, default=3_000_000)
    arg.add_argument("--section-cap", type=int, default=400_000)
    args = arg.parse_args()
    if args.out.exists():
        arg.error("refusing to overwrite evidence")
    paths = [args.data_dir / f"{i}.e57" for i in (29, 31, 32)]
    if not all(p.is_file() for p in paths):
        arg.error("expected 29.e57, 31.e57, 32.e57")
    baseline = args.data_dir.parent.parent / "evidence/surface_29_31_32.json"
    old_result = json.loads(baseline.read_text(encoding="utf-8-sig")) if baseline.is_file() else None
    payload = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{PIN}:codelidar"])
    text = payload.decode("utf-8-sig").replace("\r\n", "\n")
    module = types.ModuleType("upstream_codelidar")
    module.__file__ = str(ROOT / "codelidar")
    exec(compile(text[text.index("\nimport os\n")+1:], module.__file__, "exec"), module.__dict__)
    input_data = []
    clouds = []
    for idx, p in enumerate(paths):
        print(f"Reading {p.name}", flush=True)
        start = time.perf_counter()
        original_hash = digest(p)
        with pye57.E57(str(p)) as ef:
            metadata = [dict(point_count=ef.get_header(i).point_count,
                             rotation=ef.get_header(i).rotation_matrix,
                             translation=ef.get_header(i).translation,
                             has_pose=ef.get_header(i).has_pose())
                        for i in range(ef.scan_count)]
        cloud = point_cloud.read_point_cloud(str(p), args.point_cap)
        raw_io = None
        if not idx:
            raw_io = bool(np.array_equal(cloud, module.read_point_cloud(str(p), args.point_cap)))
        clouds.append(cloud)
        input_data.append(dict(file=p.name, sha256=original_hash, scans=metadata,
                               loaded_points=len(cloud), upstream_io_parity=raw_io,
                               elapsed_s=time.perf_counter() - start))
    kwargs = dict(threshold_mm=50, use_icp=True, filter_obstacles=False, log=lambda s: print(s, flush=True))
    print("Upstream raw calculation", flush=True)
    start = time.perf_counter()
    a = module.analyse_surface(clouds, **kwargs)
    upstream_s = time.perf_counter() - start
    print("Modular calculation", flush=True)
    start = time.perf_counter()
    b = surface.analyse_surface(clouds, **kwargs)
    modular_s = time.perf_counter() - start
    match = {k: bool(np.allclose(a[k], b[k], atol=1e-9, rtol=1e-12, equal_nan=True))
             for k in ("cores", "normals", "dists")}
    pair = surface.cycle_comparison(b)
    match["pair_median"] = bool(np.allclose(module.cycle_comparison(a)["med"], pair["med"],
                                           atol=1e-9, rtol=1e-12, equal_nan=True))
    absolute_delta = np.abs(a["dists"] - b["dists"]) if a["dists"].shape == b["dists"].shape else np.array([np.nan])
    maxdiff = float(np.nanmax(absolute_delta)) if np.isfinite(absolute_delta).any() else None
    section = None
    section_error = None
    print("Section 29.e57", flush=True)
    try:
        section = run_section(clouds[0], args.section_cap)
    except Exception as exc:
        section_error = f"{type(exc).__name__}: {exc}"
    for p, entry in zip(paths, input_data):
        entry["unchanged"] = entry["sha256"] == digest(p)
    keys = ("n_points", "valid_n", "valid_pct", "median_abs_mm", "p90_abs_mm", "changed_pct", "icp")
    summary = [{k: day.get(k) for k in keys} for day in b["days"]]
    prior_delta = None
    if old_result and args.point_cap == 3_000_000:
        prior_delta = {name: float(np.nanmax(np.abs(np.array([d[name] for d in summary]) -
                                np.array([d[name] for d in old_result["with_icp"]]))))
                       for name in ("valid_pct", "median_abs_mm", "changed_pct")}
    tracked = dict(current_commit=subprocess.check_output(
                       ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
                   worktree_dirty=bool(subprocess.check_output(
                       ["git", "-C", str(ROOT), "status", "--porcelain"])),
                   runner_sha256=digest(Path(__file__)), upstream_commit=PIN, upstream_blob_sha256=hashlib.sha256(payload).hexdigest(),
                   source_files={str(p.relative_to(ROOT)).replace("\\","/"): digest(p)
                                 for p in sorted((ROOT / "src").rglob("*.py"))})
    result = dict(tracked=tracked, environment=dict(python=sys.version, numpy=np.__version__,
                  scipy=scipy.__version__, pye57=str(pye57.__version__.__version__)),
                  input_cap=args.point_cap, inputs=input_data,
                  settings=dict(reference="29.e57", threshold_mm=50, icp=True,
                                obstacle_filter=False, alg="not used",
                                e57_sample_seed=42, section_sample_seed=42,
                                section_point_cap=args.section_cap),
                  parity=match, max_distance_diff_mm=maxdiff, prior_modular_delta=prior_delta,
                  elapsed_s=dict(upstream=upstream_s, modular=modular_s),
                  core_count=len(b["cores"]), days=summary,
                  pair_median_mm=pair["med"], section=section, section_error=section_error,
                  limitations="Historical scans; registered residual is not ground truth or temporal deformation.")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(clean(result), f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")
    print(f"Saved {args.out}; parity={match}; section_error={section_error}", flush=True)
    return 0 if all(match.values()) and section_error is None and all(x["unchanged"] for x in input_data) else 1


if __name__ == "__main__":
    raise SystemExit(main())
