"""Independent synthetic geometry checks; retain limitations as limitations."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from hamlo.analysis import reference, sections, segmentation, shaft_volume

ROOT = Path(__file__).resolve().parents[1]


def cylinder(radius=2., slope=0., excluded=(), gap=None, shift=(0., 0., 0.)):
    bins = np.array([i for i in range(72) if i not in excluded])
    theta = (bins[:, None] + np.array([.15, .4, .65, .85])) * 2*np.pi/72
    angle, z = np.meshgrid(theta.ravel(), np.arange(-20, 61) / 40)
    r = radius + slope*z
    points = np.c_[(r*np.cos(angle)).ravel(), (r*np.sin(angle)).ravel(), z.ravel()]
    if gap is not None:
        points = points[(points[:, 2] < gap[0]) | (points[:, 2] > gap[1])]
    return points + shift


def run_cases():
    result = {"volume": {}, "section_characterization": {}, "wall_characterization": {}}
    coefficient = .5*72*np.sin(2*np.pi/72)
    taper = cylinder(slope=.2)
    for step in (.5, .25):
        r = shaft_volume.calculate_shaft_volumes([taper], 0., 1., step, (0., 0.), 2., .5)
        polygon_integral = coefficient*(2.**2 + 2.*2.2 + 2.2**2)/3
        trapezoid_bias = coefficient*.2**2*np.sum(np.diff(r["levels"])**3)/6
        circle_integral = np.pi*(2.**2 + 2.*2.2 + 2.2**2)/3
        result["volume"][f"taper_step_{step}"] = dict(
            step_m=step, coverage=r["coverage"], measured_m3=float(r["closed_volumes"][0]),
            polygon_integral_m3=float(polygon_integral),
            predicted_trapezoid_m3=float(polygon_integral+trapezoid_bias),
            circle_integral_m3=float(circle_integral),
            note="72-sided geometry and trapezoidal integration have distinct approximation errors")
    r = shaft_volume.calculate_shaft_volumes([cylinder()], 0., 1.1, .5, (0., 0.), 2., .4)
    result["volume"]["nondivisible_z"] = dict(levels=r["levels"].tolist(),
        actual_step=r["thickness"], measured_m3=float(r["closed_volumes"][0]),
        expected_m3=float(coefficient*4*1.1))
    clouds = [cylinder(2., excluded=range(18)), cylinder(2.1, excluded=range(36,54))]
    r = shaft_volume.calculate_shaft_volumes(clouds, 0., 1., .25, (0.,0.), 2., .4)
    reversed_result = shaft_volume.calculate_shaft_volumes(list(reversed(clouds)), 0.,1.,.25,(0.,0.),2.,.4)
    result["volume"]["different_missing_arcs"] = dict(coverage=r["coverage"], expected_coverage=34/72,
        measured_m3=r["common_volumes"].tolist(),
        expected_m3=(.5*34*np.sin(2*np.pi/72)*np.square([2.,2.1])).tolist(),
        reversed_m3=reversed_result["common_volumes"].tolist(),
        closed_missing=r["closed_volumes"] is None)
    r = shaft_volume.calculate_shaft_volumes([cylinder(gap=(.4,.6))],0.,1.,.1,(0.,0.),2.,.4)
    result["volume"]["height_gap"] = dict(coverage=r["coverage"],
        closed_bounds=r["closed_bounds"], interval_coverage=r["interval_coverage"].tolist(),
        levels=r["levels"].tolist())
    r = shaft_volume.calculate_shaft_volumes([cylinder(),cylinder(shift=(0,0,10))],0.,1.,.25,(0.,0.),2.,.4)
    result["volume"]["no_common_height"] = dict(coverage=r["coverage"],
        common_missing=r["common_volumes"] is None, closed_missing=r["closed_volumes"] is None)
    moved = shaft_volume.calculate_shaft_volumes([cylinder(shift=(123,-456,7))],7.,8.,.25,(123.,-456.),2.,.4)
    result["volume"]["translated"] = dict(measured_m3=float(moved["closed_volumes"][0]),
        expected_m3=float(coefficient*4))

    angles = {
        "full_ring": np.linspace(-np.pi,np.pi,720,endpoint=False),
        "dense_narrow_arc": np.linspace(-.05,.05,200),
        "half_ring": np.linspace(-np.pi/2,np.pi/2,360),
        "uneven_density": np.r_[np.linspace(-.05,.05,1000),np.linspace(-np.pi,np.pi,36,endpoint=False)],
    }
    design = reference.design_from_params("circular",5,5,0,-2.5)
    for name, angle in angles.items():
        points = np.c_[2.5*np.cos(angle),np.full(len(angle),.5),2.5*np.sin(angle)]
        row = sections.analyse_stations(points,np.full(len(points),3),design,(.5,.6),shaft=True,allowed=(2,3,4,5))[0]
        theta = np.sort(np.mod(angle,2*np.pi))
        max_gap = np.max(np.diff(np.r_[theta,theta[0]+2*np.pi]))
        result["section_characterization"][name] = dict(points=len(points),
            occupied_bins_of_72=len(np.unique(np.floor(theta/(2*np.pi)*72).astype(int)%72)),
            largest_gap_deg=float(np.degrees(max_gap)), program_pass=bool(row["pass"]),
            residual_p95_mm=float(row["spread95"]*1000),
            status="REFERENCE_CASE" if name=="full_ring" else "KNOWN_LIMITATION",
            note="Point count and tolerance pass do not establish complete angular support")

    angle, height = np.meshgrid(np.arange(360)*np.pi/180,np.linspace(0,10,51))
    patch = ((angle < np.pi/6) & (height >= 4) & (height <= 6)).ravel()
    for delta in (-.2,-.1,.1,.2):
        radius = np.full(angle.size,2.5)
        radius[patch] += delta
        points = np.c_[radius*np.cos(angle.ravel()),height.ravel(),radius*np.sin(angle.ravel())]
        obstacle = np.c_[np.ones(200),np.linspace(4,6,200),np.zeros(200)]
        all_points = np.vstack([points,obstacle])
        axis = dict(pts_local=all_points,mode_type="shaft",s_bounds=(0.,10.),
            u_bounds=(-2.5,2.5),v_bounds=(-2.5,2.5),width_W=5.,length_L=10.,height_H=5.,
            shaft_section=dict(center=(0.,0.),R=2.5))
        labels,_,_ = segmentation.segment_surfaces(all_points,axis)
        retained = np.isin(labels[:len(points)][patch],(2,3,4,5))
        result["wall_characterization"][f"offset_{delta}"] = dict(
            signed_radius_offset_mm=delta*1000, patch_points=int(patch.sum()),
            retained_patch_points=int(retained.sum()), excluded_patch_points=int((~retained).sum()),
            obstacles_retained_as_wall=int(np.isin(labels[len(points):],(2,3,4,5)).sum()),
            status="KNOWN_LIMITATION" if abs(delta)>.15 else "REFERENCE_CASE",
            note="Fixed 150 mm wall selection can exclude true departures as well as obstacles")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("refusing to overwrite evidence")
    if not Path(sections.__file__).resolve().is_relative_to(ROOT/"src"):
        parser.error("use this checkout's .venv")
    result = run_cases()
    result["provenance"] = dict(base_commit=subprocess.check_output(
        ["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        worktree_dirty=bool(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT)),
        source_files={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT/"src").rglob("*.py"))},
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with args.out.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,ensure_ascii=False,allow_nan=False,indent=2)
        stream.write("\n")
    print(f"Saved {args.out}; known limitations are not acceptance passes.")


if __name__ == "__main__":
    main()
