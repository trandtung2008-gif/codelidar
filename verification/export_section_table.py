"""Export a selective section table from evidence, not a new run."""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("table", type=Path)
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    section = evidence["section"]
    if not section or evidence.get("section_error"):
        parser.error("no completed section result")
    with args.table.open("x", encoding="utf-8-sig", newline="") as file:
        columns = (
            "scan", "station_local_m", "slice_thickness_m", "selected_wall_points",
            "used_wall_points", "angle_bins_occupied_of_72", "reference_mode", "reference_radius_m",
            "signed_median_radius_minus_reference_mm", "p95_abs_residual_mm",
            "signed_p99_5_residual_mm", "signed_p0_5_residual_mm", "program_status",
        )
        out = csv.writer(file)
        out.writerow(columns)
        for r in section["rows"]:
            def mm(key):
                v = r.get(key)
                return round(v * 1000.0, 6) if v is not None else None
            out.writerow((
                section["dataset"], round(r["s"], 6), section["slice_thickness_m"], r["n"],
                r.get("n_used"), r["angle_bins_observed_of_72"], "fit_to_same_scan_not_independent",
                round(section["design"]["R"], 9), mm("dr"), mm("spread95"), mm("ub_max"), mm("ob_max"),
                ("PROGRAM_PASS" if r["pass"] else "PROGRAM_FAIL") if r["ok"] else "INSUFFICIENT",
            ))


if __name__ == "__main__":
    main()
