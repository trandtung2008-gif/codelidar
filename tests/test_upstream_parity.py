"""Parity with the pinned submitted source; known quality gaps are reported separately."""
from __future__ import annotations

import os
import subprocess
import sys
import types
from pathlib import Path
from zipfile import ZipFile

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[1]
PIN = "800896cae5aa3bf899396167a0ff21a5599f688b"
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pytest
from hamlo import compat as new
from hamlo.analysis import sections, shaft_volume, surface
from hamlo.io import topcon


def original():
    payload = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{PIN}:codelidar"])
    text = payload.decode("utf-8-sig").replace("\r\n", "\n")
    body = text[text.index("\nimport os\n") + 1:]
    module = types.ModuleType("upstream_codelidar")
    module.__file__ = str(ROOT / "codelidar")
    exec(compile(body, module.__file__, "exec"), module.__dict__)
    return module


@pytest.fixture(scope="session")
def raw():
    return original()


def plane():
    x, y = np.meshgrid(np.linspace(-0.6, 0.6, 31), np.linspace(-0.6, 0.6, 31))
    return np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]


def ring(radius, partial=False):
    sectors = 72 if not partial else 36
    theta = (np.arange(sectors)[:, None] + np.array([.15, .4, .65, .85])) * 2 * np.pi / 72
    a, z = np.meshgrid(theta.ravel(), np.arange(-4, 15) / 10)
    return np.c_[(radius * np.cos(a)).ravel(), (radius * np.sin(a)).ravel(), z.ravel()]


def test_actual_checkout():
    assert Path(new.__file__).resolve().is_relative_to(ROOT / "src")
    assert Path(surface.__file__).resolve().is_relative_to(ROOT / "src")


@pytest.mark.parametrize("icp", [False, True])
def test_plane_raw_parity(raw, icp):
    p = plane()
    q = p + [0, 0, .01]
    rs = [m.analyse_surface([p, q], use_icp=icp, log=lambda _: None)
          for m in (raw, surface)]
    for key in ("cores", "normals", "dists"):
        np.testing.assert_allclose(rs[0][key], rs[1][key], equal_nan=True)
    if not icp:
        assert np.nanmedian(np.abs(rs[1]["dists"][:, 1])) == pytest.approx(10, abs=1e-7)


def test_no_overlap_distance_not_zero(raw):
    p = plane()
    for mod in (raw, surface):
        result = mod.analyse_surface([p, p + [100, 0, 0]], log=lambda _: None)
        assert result["days"][1]["valid_n"] == 0
        assert np.isnan(result["dists"][:, 1]).all()


def alg_bytes(matrix):
    return ("GLS-2000 ALG File\n" + "\n".join(" ".join(map(str, row)) for row in matrix)).encode()


def test_alg_plain_and_nested_zip(raw, tmp_path):
    mat = np.eye(4)
    mat[:3, 3] = [8, 9, 10]
    plain = tmp_path / "gls2000.alg"
    plain.write_bytes(alg_bytes(mat))
    zipped = tmp_path / "one_scan.zip"
    with ZipFile(zipped, "w") as z:
        z.writestr("GC-35/SCN0001/GLS2000.ALG", alg_bytes(mat))
    for path in (plain, zipped):
        for mod in (raw, topcon):
            _, actual = mod.read_topcon_alg(str(path))
            np.testing.assert_array_equal(actual, mat)


@pytest.mark.parametrize("reason", ["rotation", "homogeneous", "ambiguous_zip"])
def test_alg_invalid_input_rejected(tmp_path, reason):
    mat = np.eye(4)
    p = tmp_path / "gls2000.alg"
    if reason == "rotation":
        mat[0, 0] = 2
    elif reason == "homogeneous":
        mat[3, 3] = 2
    if reason == "ambiguous_zip":
        p = tmp_path / "multiple.zip"
        with ZipFile(p, "w") as z:
            z.writestr("scan1/gls2000.alg", alg_bytes(mat))
            z.writestr("scan2/gls2000.alg", alg_bytes(mat))
    else:
        p.write_bytes(alg_bytes(mat))
    with pytest.raises(ValueError):
        topcon.read_topcon_alg(str(p))


def test_alg_filter_transforms_back_to_local(raw):
    mat = np.eye(4)
    mat[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    mat[:3, 3] = [100, 200, -40]
    local = np.array([[.1, .2, 1.0], [2.0, 0, 1.0], [0, 0, 4.0]])
    project = local @ mat[:3, :3].T + mat[:3, 3]
    for m in (raw, surface):
        coords, keep = m.surface_core_filter(project, True, mat)
        np.testing.assert_allclose(coords, local)
        np.testing.assert_array_equal(keep, [False, True, True])


def test_cylinder_volume_against_closed_polygon(raw):
    clouds = [ring(2.0), ring(2.1)]
    a, b = [m.calculate_shaft_volumes(clouds, 0., 1., .5, (0., 0.), 2., .4)
            for m in (raw, shaft_volume)]
    expected = .5 * 72 * np.sin(2 * np.pi / 72) * np.square([2., 2.1])
    for result in (a, b):
        assert result["coverage"] == pytest.approx(1.)
        assert result["closed_bounds"] == (0., 1.)
        np.testing.assert_allclose(result["closed_volumes"], expected, atol=1e-10)


def test_volume_with_missing_arc_not_full():
    r = shaft_volume.calculate_shaft_volumes([ring(2.), ring(2.1, partial=True)],
                                           0., 1., .5, (0., 0.), 2., .4)
    assert r["coverage"] == pytest.approx(35 / 72)
    assert r["closed_volumes"] is None
    assert 0 < r["common_volumes"][0] < np.pi * 2.**2
    missing = shaft_volume.calculate_shaft_volumes([ring(2.), ring(9.)],
                                                 0., 1., .5, (0., 0.), 2., .4)
    assert missing["coverage"] == 0
    assert missing["common_volumes"] is None


def test_circle_fit_and_polygon_distance_raw_parity(raw):
    angle = (np.arange(192) + .3) * 2 * np.pi / 192
    u, v = 3.04 * np.cos(angle), 3.04 * np.sin(angle)
    for r in (3., 3.04):
        design = raw.design_from_params("circular", 2 * r, 2 * r, 0., -r)
        labels = np.full(len(u), 3)
        a = raw.surface_distance(u, v, labels, design)
        b = sections.surface_distance(u, v, labels, design)
        np.testing.assert_allclose(a, b)
        assert np.isfinite(b).all()
        assert np.max(np.abs(b * 1000. - (r - 3.04) * 1000.)) < 1.7



def test_select_new_reference_and_clear_stale_view(tmp_path, monkeypatch):
    import tkinter as tk
    import matplotlib.pyplot as plt
    from hamlo.ui import surface_app

    # Empty temporary working folder: no old UI config and no real input touched.
    monkeypatch.setattr(surface_app, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(surface_app, "SURF_STARTUP_CONFIG", str(tmp_path / "none.json"))
    monkeypatch.setattr(surface_app, "get_last_folder", lambda: None)
    root = tk.Tk()
    root.withdraw()
    try:
        app = surface_app.SurfaceMonitorApp(root)
        base, target = "29.e57", "31.e57"
        p = plane()
        app.file_paths = [base, target]
        app.clouds = {base: p, target: p.copy()}
        app.load_info = {base: (len(p), 0.), target: (len(p), 0.)}
        app.refresh_listbox()
        app.result = {"stale": True}
        app.comp = {"stale": True}
        app.listbox_files.selection_set(1)
        app.set_reference_file()
        assert app.file_paths == [target, base]
        assert app.result is None and app.comp is None
        assert "31.e57" in app.txt_report.get("1.0", "end")
        assert "PHÂN TÍCH LẠI" in app.lbl_status.cget("text")
    finally:
        plt.close("all")
        root.destroy()


def test_e57_metadata_guards(monkeypatch):
    from types import SimpleNamespace

    class Header:
        rotation_matrix = np.eye(3)
        translation = np.zeros(3)

        def has_pose(self):
            return True

    class Reader:
        scan_count = 1

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get_header(self, _):
            return Header()

    e57 = Reader()
    monkeypatch.setattr(topcon, "pye57", SimpleNamespace(E57=lambda p: e57))
    topcon.validate_topcon_e57("synthetic.e57")
    e57.scan_count = 2
    with pytest.raises(ValueError, match="đúng một"):
        topcon.validate_topcon_e57("synthetic.e57")
    e57.scan_count = 1
    monkeypatch.setattr(Header, "translation", np.array([0., 0., 0.1]))
    with pytest.raises(ValueError, match="pose"):
        topcon.validate_topcon_e57("synthetic.e57")




def test_filtered_pair_uses_same_pixel_support_and_preserves_raw():
    local = np.vstack([np.c_[np.linspace(0, .1, 24), np.zeros(24), np.ones(24)],
                       np.c_[np.linspace(3, 3.1, 6), np.zeros(6), np.ones(6)]])
    frame = np.eye(4)
    frame[:3, 3] = [100, 200, 25]
    cores = local + frame[:3, 3]
    dists = np.c_[np.zeros(30), np.r_[np.full(24, 100.), np.zeros(6)]]
    saved = dists.copy()
    days, _, _ = surface.summarise_surface(dists, cores, 50, filter_obstacles=True,
                                         reference_alg=frame)
    result = dict(cores=cores, dists=dists, days=days, filter_obstacles=True,
                  reference_alg=frame)
    assert days[1]["valid_n"] == 6
    assert surface.cycle_comparison(result)["med"][0, 1] == days[1]["median_abs_mm"] == 0
    assert surface.cycle_comparison(dict(result, filter_obstacles=False))["med"][0, 1] == 100
    np.testing.assert_array_equal(dists, saved)


def test_no_overlap_xlsx_preserves_missing(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import openpyxl
    from hamlo.ui import surface_app

    monkeypatch.setattr(surface_app, "DATA_DIR", str(tmp_path))
    first = plane()
    result = surface.analyse_surface([first, first + [100, 0, 0]], log=lambda s: None)
    app = SimpleNamespace(result=result, file_paths=["a.e57", "b.e57"],
                          scope_note="synthetic", alg_by_file={})
    surface_app.SurfaceMonitorApp.export_excel(app, open_after=False)
    wb = openpyxl.load_workbook(tmp_path / "BaoCao_BeMat_TongQuat.xlsx")
    try:
        ws = wb["Tong_Quan"]
        assert ws.cell(3, 5).value == 0  # zero coverage is a measured count ratio
        assert all(ws.cell(3, i).value is None for i in (6, 7, 8, 9, 13, 14))
    finally:
        wb.close()
