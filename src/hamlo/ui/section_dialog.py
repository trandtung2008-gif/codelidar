"""Tk dialog for decomposition and section analysis."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle, Wedge
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from hamlo.analysis.reference import (
    design_boundary,
    design_from_params,
    estimate_design,
    reference_label,
    surface_distance,
)
from hamlo.analysis.sections import (
    analyse_stations,
    section_specs,
    station_summary,
    summarise_surface_deviation,
)
from hamlo.analysis.segmentation import segment_surfaces
from hamlo.config import (
    SEC_END_BAND,
    SEC_OB_LIMIT,
    SEC_OB_TOL,
    SEC_REF_LEN,
    SEC_SHAFT_RADIAL_TOL,
    SEC_SHAFT_SPREAD_TOL,
    SEC_SLAB_HALF,
    SEC_SLICE_MAX_PTS,
    SEC_STATION_STEP,
    SEC_UB_RATIO_MAX,
    SEC_UB_TOL,
)
from hamlo.geometry.axes import find_tunnel_axis_and_boundaries
from hamlo.io.dependencies import openpyxl
from hamlo.io.point_cloud import read_point_cloud
from hamlo.ui.viewer import _project3d


class DecompositionDialog(tk.Toplevel):
    """Cửa sổ Hồi quy 3D Bóc tách các mặt & Kiểm tra tiết diện chuẩn.

    Cấu trúc: thanh công cụ (chọn file, loại tiết diện, vị trí cắt) -> thanh
    tiết diện chuẩn (nhập tay hoặc tự động) -> panel báo cáo + bảng theo trạm
    -> hai đồ thị (3D các mặt và mặt cắt ngang).
    """

    def __init__(self, parent, pts, current_fname, file_paths=None, clouds_dict=None):
        super().__init__(parent)
        self.title("BÓC TÁCH CÁC BỀ MẶT KẾT CẤU & KIỂM TRA TIẾT DIỆN CHUẨN - LiDAR")
        self.geometry("1480x880")
        self.minsize(1180, 740)
        self.configure(bg="#0f172a")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.file_paths = list(file_paths) if file_paths else [current_fname]
        self.clouds_dict = clouds_dict if clouds_dict is not None else {current_fname: pts}
        self.current_fname = current_fname
        self.pts_raw = pts

        self.active_surface_view = "all"
        self.profile_mode = tk.StringVar(value="horseshoe")
        self.manual_design = tk.BooleanVar(value=False)
        self.cur_s = 0.0
        self.slice_marker_3d = None
        self._slice_job = None
        self._invalidate_bg()
        self.design = None
        self.auto_design = None
        self.rows = []
        self.summary = None
        self.surf_dev = {}
        self.ent = {}

        self._setup_ui()
        self._load_and_process(pts)

    # ------------------------------------------------------------------ UI
    def _setup_ui(self):
        top_bar = tk.Frame(self, bg="#1e293b", pady=6, padx=10)
        top_bar.pack(fill=tk.X, side=tk.TOP)

        tk.Label(top_bar, text="File LiDAR:", font=("Arial", 9, "bold"),
                 fg="#94a3b8", bg="#1e293b").pack(side=tk.LEFT, padx=(0, 4))
        self.combo_file = ttk.Combobox(top_bar, values=[os.path.basename(f) for f in self.file_paths],
                                       state="readonly", width=18)
        idx_cur = 0
        for i, fp in enumerate(self.file_paths):
            if fp == self.current_fname or os.path.basename(fp) == os.path.basename(self.current_fname):
                idx_cur = i
                break
        if self.file_paths:
            self.combo_file.current(idx_cur)
        self.combo_file.bind("<<ComboboxSelected>>", self._on_file_change)
        self.combo_file.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(top_bar, text="Mở file khác...", font=("Arial", 8, "bold"),
                  bg="#334155", fg="white", command=self._open_other_file).pack(side=tk.LEFT, padx=(0, 14))

        tk.Label(top_bar, text="Loại tiết diện:", font=("Arial", 9, "bold"),
                 fg="#94a3b8", bg="#1e293b").pack(side=tk.LEFT, padx=(0, 4))
        self.rad_profile = {}
        for text, val in [("Móng ngựa", "horseshoe"), ("Chữ nhật", "box"), ("Tròn", "circular")]:
            rb = tk.Radiobutton(top_bar, text=text, variable=self.profile_mode, value=val,
                                font=("Arial", 9, "bold"), fg="#f8fafc", bg="#1e293b",
                                selectcolor="#0284c7",
                                command=self._on_profile_mode_change)
            rb.pack(side=tk.LEFT, padx=3)
            self.rad_profile[val] = rb

        self.lbl_slice_axis = tk.Label(top_bar, text="Lý trình S (m):", font=("Arial", 9, "bold"),
                                       fg="#38bdf8", bg="#1e293b")
        self.lbl_slice_axis.pack(side=tk.LEFT, padx=(14, 4))
        self.scale_s = tk.Scale(top_bar, from_=-10.0, to=10.0, resolution=0.1, orient=tk.HORIZONTAL,
                                length=170, bg="#334155", fg="white", highlightthickness=0,
                                command=self._on_slider_s)
        self.scale_s.pack(side=tk.LEFT, padx=(0, 10))
        self.scale_s.bind("<ButtonRelease-1>", self._flush_slider)

        tk.Button(top_bar, text="Xuất Excel", font=("Arial", 9, "bold"), bg="#0369a1", fg="white",
                  padx=10, pady=3, relief=tk.FLAT,
                  command=self._export_excel).pack(side=tk.RIGHT)
        tk.Button(top_bar, text="Xuất ảnh PNG", font=("Arial", 9, "bold"), bg="#059669", fg="white",
                  padx=10, pady=3, relief=tk.FLAT,
                  command=self._export_png).pack(side=tk.RIGHT, padx=6)

        # ---- Thanh tiết diện chuẩn ----
        dbar = tk.Frame(self, bg="#132033", pady=5, padx=10)
        dbar.pack(fill=tk.X, side=tk.TOP)

        tk.Checkbutton(dbar, text="Dùng thiết kế nhập tay", variable=self.manual_design,
                       font=("Arial", 9, "bold"), fg="#f8fafc", bg="#132033",
                       selectcolor="#0284c7", activebackground="#132033",
                       command=self._refresh_design).pack(side=tk.LEFT, padx=(0, 10))

        self.lbl_ent = {}
        for key, label, default in (("B", "B (m)", 5.0), ("H", "H (m)", 4.5),
                                    ("u0", "Tim ngang u0 (m)", 0.0), ("vf", "Cao độ sàn (m)", 0.0)):
            lb = tk.Label(dbar, text=label, font=("Arial", 8, "bold"), fg="#94a3b8",
                          bg="#132033")
            lb.pack(side=tk.LEFT, padx=(6, 2))
            self.lbl_ent[key] = lb
            e = tk.Entry(dbar, width=7, font=("Consolas", 9), justify="center")
            e.insert(0, "%.2f" % default)
            e.pack(side=tk.LEFT)
            e.bind("<Return>", lambda _e: self._refresh_design())
            e.bind("<FocusOut>", lambda _e: self._refresh_design())
            self.ent[key] = e

        tk.Button(dbar, text="Đo lại từ dữ liệu", font=("Arial", 8, "bold"), bg="#334155",
                  fg="white", command=self._reset_design).pack(side=tk.LEFT, padx=(12, 6))
        self.lbl_src = tk.Label(dbar, text="", font=("Arial", 8, "italic"), fg="#38bdf8",
                                bg="#132033", anchor="w")
        self.lbl_src.pack(side=tk.LEFT, padx=(6, 0))

        # ---- Thanh chế độ xem ----
        view_bar = tk.Frame(self, bg="#0f172a", pady=5, padx=10)
        view_bar.pack(fill=tk.X, side=tk.TOP)
        tk.Label(view_bar, text="BÓC TÁCH MẶT 3D:", font=("Arial", 9, "bold"),
                 fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT, padx=(0, 8))
        self.view_btns = tk.Frame(view_bar, bg="#0f172a")
        self.view_btns.pack(side=tk.LEFT)
        self.btn_views = {}
        self._build_view_buttons([
            ("Tất cả các mặt", "all", "#334155"),
            ("Sàn", "floor", "#0284c7"),
            ("Vách trái", "left", "#b45309"),
            ("Vách phải", "right", "#7e22ce"),
            ("Vòm / Trần", "crown", "#047857"),
        ])

        # ---- Khu vực chính ----
        main_box = tk.Frame(self, bg="#0f172a")
        main_box.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        left_pnl = tk.Frame(main_box, bg="#1e293b", width=470)
        left_pnl.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        left_pnl.pack_propagate(False)

        tk.Label(left_pnl, text="BÁO CÁO GIỚI HẠN - HỒI QUY - TIẾT DIỆN CHUẨN",
                 font=("Arial", 9, "bold"), fg="#38bdf8", bg="#1e293b").pack(fill=tk.X, pady=(6, 4))

        nb = ttk.Notebook(left_pnl)
        nb.pack(fill=tk.BOTH, expand=True, padx=4)
        tab_report = tk.Frame(nb, bg="#0f172a")
        tab_table = tk.Frame(nb, bg="#0f172a")
        nb.add(tab_report, text="Báo cáo")
        nb.add(tab_table, text="Bảng theo trạm")

        sb_txt = tk.Scrollbar(tab_report, orient=tk.VERTICAL)
        self.txt_summary = tk.Text(tab_report, font=("Consolas", 8), bg="#0f172a", fg="#f1f5f9",
                                   wrap=tk.WORD, yscrollcommand=sb_txt.set, padx=6, pady=6,
                                   relief=tk.FLAT)
        sb_txt.config(command=self.txt_summary.yview)
        sb_txt.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_summary.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        cols = ("s", "n", "w_free", "h_free", "ub", "ob", "ubr", "obr", "kq")
        heads = ("Trạm (m)", "Điểm", "Rộng (m)", "Cao (m)", "Lấn (mm)",
                 "Thừa (mm)", "% lấn", "% thừa", "Kết quả")
        widths = (62, 48, 62, 56, 62, 62, 48, 52, 78)
        style = ttk.Style(self)
        try:
            style.configure("Sec.Treeview", rowheight=17, font=("Consolas", 8))
            style.configure("Sec.Treeview.Heading", font=("Arial", 8, "bold"))
        except Exception:
            pass
        self.tree = ttk.Treeview(tab_table, columns=cols, show="headings", style="Sec.Treeview")
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="center")
        self.tree.tag_configure("bad", background="#fee2e2", foreground="#991b1b")
        self.tree.tag_configure("good", background="#dcfce7", foreground="#14532d")
        sb_tree = tk.Scrollbar(tab_table, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb_tree.set)
        sb_tree.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.lbl_sec_alert = tk.Label(left_pnl, text="ĐANG PHÂN TÍCH...", font=("Arial", 9, "bold"),
                                      bg="#0284c7", fg="white", pady=6, wraplength=450)
        self.lbl_sec_alert.pack(fill=tk.X, pady=(6, 6), padx=4)

        plot_box = tk.Frame(main_box, bg="#0f172a")
        plot_box.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.fig = plt.Figure(figsize=(11.5, 7.0), dpi=100, facecolor="#0f172a")
        gs = self.fig.add_gridspec(2, 2, width_ratios=[1.22, 1.0], height_ratios=[1.0, 0.62],
                                   left=0.035, right=0.985, top=0.945, bottom=0.065,
                                   wspace=0.13, hspace=0.30)
        self.ax3d = self.fig.add_subplot(gs[:, 0])
        self.ax2d = self.fig.add_subplot(gs[0, 1])
        self.ax_trend = self.fig.add_subplot(gs[1, 1])
        self.trend_cursor = None
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_box)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        # Doi kich thuoc cua so -> anh nen da chup khong con dung
        self.canvas.mpl_connect("resize_event", self._on_canvas_resize)
        # Xoay / zoom khung 3D raster bang chuot (xem _paint_3d)
        self.cam_azim, self.cam_elev, self.cam_zoom = -60.0, 18.0, 1.0
        self._home3d = (-60.0, 18.0)
        self._drag3d = None
        self._z_up3d = False
        self._p3d = np.zeros((0, 3))
        self._rgb3d = np.zeros((0, 4), np.uint8)
        self._p3d_half = self._p3d
        self._rgb3d_half = self._rgb3d
        self._lo3d = np.zeros(3)
        self._hi3d = np.zeros(3)
        self._mesh3d_lines = []
        self._center3d_pts = np.zeros((0, 3))
        self._marker3d_pts = None
        self._lab3d = []
        self._axlab3d = []
        self._dyn3d = []
        self.slice_marker_3d = None
        for cid, fn in (("button_press_event", self._on_3d_press),
                        ("motion_notify_event", self._on_3d_move),
                        ("button_release_event", self._on_3d_release),
                        ("scroll_event", self._on_3d_scroll)):
            self.canvas.mpl_connect(cid, fn)

    # -------------------------------------------------------------- xử lý
    @staticmethod
    def _view_items(mode_type):
        """Danh sách nút lọc 3D theo chế độ."""
        if mode_type == "shaft":
            return [("Tất cả các mặt", "all", "#334155"),
                    ("Đáy giếng", "floor", "#0284c7"),
                    ("Thành −X", "left", "#b45309"),
                    ("Thành +X", "right", "#7e22ce"),
                    ("Thành −Y", "crown", "#047857"),
                    ("Thành +Y", "wyp", "#0e7490")]
        if mode_type == "tunnel":
            return [("Tất cả các mặt", "all", "#334155"),
                    ("Sàn", "floor", "#0284c7"),
                    ("Vách trái", "left", "#b45309"),
                    ("Vách phải", "right", "#7e22ce"),
                    ("Vòm / Trần", "crown", "#047857")]
        return [("Tất cả các mặt", "all", "#334155"),
                ("Sàn", "floor", "#0284c7"),
                ("Vách trái", "left", "#b45309"),
                ("Vách phải", "right", "#7e22ce"),
                ("Trần", "crown", "#047857"),
                ("Mặt đầu/cuối", "end", "#475569")]

    def _build_view_buttons(self, items):
        """Dựng lại thanh nút lọc 3D (mỗi chế độ có bộ mặt khác nhau)."""
        for w in list(self.view_btns.winfo_children()):
            w.destroy()
        self.btn_views = {}
        for text, key, bg_col in items:
            b = tk.Button(self.view_btns, text=text, font=("Arial", 9, "bold"), bg=bg_col,
                          fg="white", padx=10, pady=3, relief=tk.RAISED, bd=2,
                          command=lambda k=key: self._set_surface_view(k))
            b.pack(side=tk.LEFT, padx=4)
            self.btn_views[key] = b

    def _apply_mode_texts(self, mode_type):
        """Đổi nhãn giao diện theo chế độ: trục cắt, tên tham số, nút lọc 3D."""
        prof = {"B": "B (m)", "H": "H (m)",
                "u0": "Tim ngang u0 (m)", "vf": "Cao độ sàn (m)"}
        heads = {"s": "Trạm (m)", "w": "Rộng (m)", "h": "Cao (m)",
                 "crown": "Vòm / Trần"}
        if mode_type == "shaft":
            prof = {"B": "B rộng X (m)", "H": "L rộng Y (m)",
                    "u0": "Tim X u0 (m)", "vf": "Mép Y dưới (m)"}
            heads = {"s": "Độ sâu (m)", "w": "R tb (m)", "h": "Rộng (m)",
                     "crown": "Thành −Y"}
            self.lbl_slice_axis.config(text="Độ sâu Z (m):")
        elif mode_type == "room_shaft":
            self.lbl_slice_axis.config(text="Vị trí Dọc Y (m):")
        else:
            self.lbl_slice_axis.config(text="Lý trình Z (m):")

        for k, lb in getattr(self, "lbl_ent", {}).items():
            lb.config(text=prof.get(k, ""))
        for k, rb in getattr(self, "rad_profile", {}).items():
            rb.config(state=(tk.DISABLED if (mode_type == "shaft" and k == "horseshoe")
                             else tk.NORMAL))
            if mode_type == "shaft" and k == "horseshoe":
                rb.deselect()

        items = self._view_items(mode_type)
        keys = tuple(k for _, k, _ in items)
        if getattr(self, "_view_keys", None) != keys:
            self._build_view_buttons(items)
            self._view_keys = keys
        if self.active_surface_view not in keys:
            self.active_surface_view = "all"

        try:
            self.tree.heading("s", text=heads["s"])
            self.tree.heading("w_free", text=heads["w"])
            self.tree.heading("h_free", text=heads["h"])
        except Exception:
            pass

    def _entry_float(self, key, default=0.0):
        try:
            return float(self.ent[key].get().replace(",", "."))
        except Exception:
            return float(default)

    def _set_entries(self, d):
        for key, val in (("B", d["B"]), ("H", d["H"]), ("u0", d["u0"]), ("vf", d["v_f"])):
            self.ent[key].delete(0, tk.END)
            self.ent[key].insert(0, "%.2f" % float(val))

    def _load_and_process(self, pts):
        try:
            self.config(cursor="watch")
            self.update_idletasks()
        except Exception:
            pass
        try:
            self.pts_raw = pts
            self.axis_info = find_tunnel_axis_and_boundaries(pts, fname=self.current_fname)
            if self.axis_info is None:
                messagebox.showerror("Lỗi", "Đám mây điểm quá ít hoặc không hợp lệ!")
                return
            self.labels, self.surface_stats, self.surface_details = \
                segment_surfaces(pts, self.axis_info)

            sugg = self.axis_info.get("suggested_profile", "horseshoe")
            # File mới thì lấy lại loại tiết diện gợi ý (hầm -> móng ngựa,
            # giếng đứng -> tròn/chữ nhật, phòng/công trình -> chữ nhật);
            # người dùng vẫn đổi tay được sau đó.
            self.profile_mode.set(sugg)
            self._apply_mode_texts(self.axis_info["mode_type"])
            self.scale_s.config(from_=round(self.axis_info["s_bounds"][0], 1),
                                to=round(self.axis_info["s_bounds"][1], 1))

            self._estimate_reference()
            self._refresh_design(keep_s=True)
            # Chup anh nen sau khi cua so hien ra de lan keo slider dau tien
            # da nhanh ngay (khong phai cho 0.2 s chup nen giua luc dang keo).
            self.after(250, self._deferred_capture_bg)
        except Exception as e:
            messagebox.showerror("Lỗi phân tích", "Lỗi trong quá trình bóc tách mặt:\n%s" % e)
        finally:
            try:
                self.config(cursor="")
            except Exception:
                pass

    def _estimate_reference(self):
        s0, s1 = self.axis_info["s_bounds"]
        L = max(0.1, s1 - s0)
        mode = self.axis_info["mode_type"]
        # Chỉ phòng mới phải lùi khỏi mặt đầu/cuối (tường mỏng vuông góc với
        # mặt cắt). Giếng lấy ngay từ đáy: đáy giếng chính là mặt cắt ngang
        # đầy đủ nhất của công trình.
        pad = SEC_END_BAND if mode == "room_shaft" else 0.0
        ref_len = float(min(max(1.0, 0.15 * L), SEC_REF_LEN))
        lo = s0 + pad
        hi = lo + min(ref_len, max(0.5, L - 2.0 * pad))
        self.auto_design = estimate_design(self.axis_info["pts_local"],
                                           self.profile_mode.get(), lo, hi, mode=mode)
        self._set_entries(self.auto_design)

    def _reset_design(self):
        """Tính lại chuẩn tự động từ đoạn đầu hầm và trả về chế độ tự động."""
        self.manual_design.set(False)
        self._estimate_reference()
        self._refresh_design(keep_s=True)

    def _current_design(self):
        t = self.profile_mode.get()
        if self.manual_design.get():
            return design_from_params(t, self._entry_float("B", 5.0), self._entry_float("H", 4.5),
                                      self._entry_float("u0", 0.0), self._entry_float("vf", 0.0))
        d = dict(self.auto_design)
        d.pop("_segs", None)
        d["type"] = t
        if t == "box":
            d.update(R=0.0, vc=d["v_f"] + d["H"] / 2.0)
        elif t == "circular":
            R = d["B"] / 2.0
            d.update(R=R, H=2.0 * R, vc=d["v_f"] + R)
        else:
            R = d["B"] / 2.0
            d.update(R=R, H=max(R, d["H"]), v_s=d["v_f"] + max(R, d["H"]) - R)
        return d

    def _refresh_design(self, keep_s=False):
        if getattr(self, "auto_design", None) is None:
            return
        # Bao hieu "dang tinh" de nguoi dung biet app dang chay (du lieu lon mat ~1 s)
        try:
            self.config(cursor="watch")
            self.update_idletasks()
        except Exception:
            pass
        try:
            self._refresh_design_inner(keep_s)
        finally:
            try:
                self.config(cursor="")
            except Exception:
                pass

    def _refresh_design_inner(self, keep_s=False):
        self.design = self._current_design()
        P = self.axis_info["pts_local"]
        mode = self.axis_info["mode_type"]
        if mode == "shaft":
            # Đáy giếng nằm ngang: đo tới biên đứng sẽ báo "lấn" giả cả mét,
            # nên bảng trạm chỉ dùng 4 cung thành giếng.
            self.rows = analyse_stations(P, self.labels, self.design,
                                         self.axis_info["s_bounds"], allowed=(2, 3, 4, 5),
                                         shaft=True)
            dev_keys = (("Left_Wall", 2), ("Right_Wall", 3), ("Crown_Arch", 4),
                        ("End_Front", 5), ("Shaft_Wall", (2, 3, 4, 5)))
        else:
            self.rows = analyse_stations(P, self.labels, self.design,
                                         self.axis_info["s_bounds"])
            dev_keys = None
        self.summary = station_summary(self.rows)
        self.surf_dev = summarise_surface_deviation(P, self.labels, self.design, keys=dev_keys)

        s_min, s_max = self.axis_info["s_bounds"]
        if keep_s or not (s_min <= self.cur_s <= s_max):
            self.cur_s = round(0.5 * (s_min + s_max), 1)
            self.scale_s.set(self.cur_s)

        src = reference_label(self.design)
        if mode == "shaft" and self.design["type"] == "circular":
            size_txt = "D=%.2f m (R=%.2f m)" % (2.0 * self.design["R"], self.design["R"])
        elif mode == "shaft":
            size_txt = "B=%.2f m × L=%.2f m" % (self.design["B"], self.design["H"])
        else:
            size_txt = "B=%.2f m, H=%.2f m, R=%.2f m" % (
                self.design["B"], self.design["H"], self.design["R"])
        self.lbl_src.config(text="Chuẩn: %s | %s" % (src, size_txt))
        self._update_report()
        self._fill_table()
        self._update_trend()
        self._set_surface_view(self.active_surface_view)

    def _mm(self, x):
        if x is None or not np.isfinite(x):
            return float("nan")
        return float(x) * 1000.0

    def _update_report(self):
        self.txt_summary.delete("1.0", tk.END)
        ax = self.axis_info
        det = self.surface_details
        d = self.design
        sm = self.summary or {}
        dev = self.surf_dev or {}
        mode_type = ax["mode_type"]
        is_shaft = mode_type == "shaft"
        specs = section_specs(mode_type)

        def dev_line(key):
            v = dev.get(key)
            if not v:
                return "   • Sai lệch so chuẩn : không đủ dữ liệu"
            return ("   • So với chuẩn       : lấn %+.0f mm | thừa %+.0f mm | trung bình %+.0f mm"
                    % (self._mm(v["ub"]), self._mm(v["ob"]), self._mm(v["mean"])))

        def surf_block(title, key, extra=""):
            s = det.get(key)
            if not s:
                return ["%s: KHÔNG CÓ DỮ LIỆU" % title, ""]
            u0, u1 = s["u_range"]
            s0, s1 = s["s_range"]
            v0, v1 = s["v_range"]
            line_model = ("Mô hình             : " + s["equation"])
            out = [
                "%s:" % title,
                "   • Số điểm            : %s điểm (%.1f%% tổng; lõi %s)"
                % (format(s["count"], ","), s["pct"], format(s["n_core"], ",")),
                "   • Giới hạn ngang U   : %.2f → %.2f m  (%.2f m)" % (u0, u1, u1 - u0),
                "   • Giới hạn %-9s: %.2f → %.2f m  (%.2f m)"
                % (ax["s_name"], s0, s1, s1 - s0),
                "   • Giới hạn cao độ V  : %.2f → %.2f m  (%.2f m)" % (v0, v1, v1 - v0),
                "   • Diện tích          : %.1f m²" % s["area"],
                "   " + line_model,
                "   • Sai số hồi quy RMS : ±%.1f mm%s"
                % (s["rms_mm"], "  (mặt không phẳng / lẫn điểm mặt khác)" if s["rms_mm"] > 50.0 else ""),
            ]
            if extra:
                out.append(extra)
            out.append(dev_line(key))
            out.append("")
            return out

        lines = []
        lines.append("=" * 56)
        lines.append("1. NGUỒN TIẾT DIỆN CHUẨN")
        lines.append("-" * 56)
        if d.get("source") == "manual":
            lines.append("• Nguồn: THIẾT KẾ NHẬP TAY (B, H, u0, cao độ sàn)")
        else:
            sr = d.get("s_ref", ax["s_bounds"])
            lines.append("• Nguồn: " + reference_label(d))
            lines.append("  Phạm vi %s = %.2f → %.2f m; %s điểm tham chiếu"
                         % ("Z" if is_shaft else "S", sr[0], sr[1], d.get("n_ref", "?")))
            lines.append("  (chưa có bản vẽ thiết kế nên dùng mốc nội bộ; kết quả so với mốc này)")
        lines.append("• Loại tiết diện    : %s" % {"horseshoe": "Móng ngựa (sàn phẳng + vòm bán nguyệt)",
                                                    "circular": "Tròn",
                                                    "box": "Chữ nhật"}[d["type"]])
        if is_shaft and d["type"] == "circular":
            lines.append("• Đường kính D = %.2f m | R = %.2f m | Tim (X, Y) = (%.2f, %.2f) m"
                         % (2.0 * d["R"], d["R"], d["u0"], d["vc"]))
        elif is_shaft:
            lines.append("• B rộng X = %.2f m | L rộng Y = %.2f m | Tim (X, Y) = (%.2f, %.2f) m"
                         % (d["B"], d["H"], d["u0"], d["v_f"] + d["H"] / 2.0))
        else:
            lines.append("• B = %.2f m | H = %.2f m | R = %.2f m" % (d["B"], d["H"], d["R"]))
            lines.append("• Tim ngang u0 = %.2f m | Cao độ sàn = %.2f m" % (d["u0"], d["v_f"]))
        if d["type"] == "horseshoe":
            lines.append("• Cao độ xuân vòm (vòm bắt đầu) = %.2f m" % d["v_s"])
        if d.get("rms"):
            rel = d["rms"] / max(1e-6, d["R"]) * 100.0
            lines.append("• Sai số khớp chuẩn  : RMS = %.1f mm (%.1f%% R) → %s"
                         % (d["rms"] * 1000.0, rel, "ĐẠT" if rel < 5.0 else "CẦN KIỂM TRA"))
        lines.append("• Trục phân tích     : %s" % ax.get("axis_note", ""))
        lines.append("")
        lines.append("=" * 56)
        lines.append("2. HỆ TRỤC & GIỚI HẠN KHÔNG GIAN TỔNG THỂ")
        lines.append("-" * 56)
        lines.append("• Chế độ: %s" % ax.get("mode_label", "HẦM DỌC"))
        lines.append("• %s : %.2f → %.2f m  (%s = %.2f m)"
                     % (ax["s_name"], ax["s_bounds"][0], ax["s_bounds"][1],
                        "Sâu" if is_shaft else "Dài", ax["length_L"]))
        lines.append("• %s: %.2f → %.2f m  (B = %.2f m)"
                     % (ax["u_name"], ax["u_bounds"][0], ax["u_bounds"][1], ax["width_W"]))
        lines.append("• %s : %.2f → %.2f m  (L = %.2f m)"
                     % (ax["v_name"], ax["v_bounds"][0], ax["v_bounds"][1], ax["height_H"]))
        lines.append("")
        lines.append("=" * 56)
        lines.append("3. BÓC TÁCH & HỒI QUY TỪNG MẶT")
        lines.append("-" * 56)
        if is_shaft:
            # Đáy giếng: mặt phẳng ngang -> báo cao độ đáy thay cho "độ dốc".
            lines += surf_block("[1] %s" % specs[0][1], "Floor",
                                "   • Cao độ đáy giếng  : %.2f → %.2f m  (độ dốc %.2f%% / %.2f%%)"
                                % (det["Floor"]["s_range"][0], det["Floor"]["s_range"][1],
                                   det["Floor"].get("slope_l", 0.0),
                                   det["Floor"].get("slope_t", 0.0)))
            sw = det.get("Shaft_Wall")
            lines += surf_block(("[2] " + sw["name"]) if sw else "[2] THÀNH GIẾNG", "Shaft_Wall")
            lines.append("   • Chia 4 cung để xem riêng (nút lọc 3D):")
            for key, title, short, color, vk in specs[1:]:
                wd = det.get(key)
                if not wd:
                    continue
                dv = dev.get(key) or {}
                lines.append("     - %-12s: %s điểm (%.1f%%), RMS %.0f mm | lấn %+.0f / thừa %+.0f mm"
                             % (short, format(wd["count"], ","), wd["pct"],
                                wd["rms_mm"],
                                self._mm(dv.get("ub")) if dv else float("nan"),
                                self._mm(dv.get("ob")) if dv else float("nan")))
            lines.append("")
        else:
            for i, (key, title, short, color, vk) in enumerate(specs, 1):
                extra = ""
                sd = det.get(key)
                if key == "Floor" and sd:
                    extra = ("   • Dốc dọc %.2f%% | dốc ngang %.2f%%"
                             % (sd.get("slope_l", 0.0), sd.get("slope_t", 0.0)))
                elif sd and key in ("Left_Wall", "Right_Wall", "Crown_Arch"):
                    extra = ("   • Góc nghiêng vách  : %.1f°" % sd.get("wall_angle", 90.0)
                             if sd.get("model") == "plane" else
                             "   • Cung cong theo cùng trụ với vòm")
                lines += surf_block("[%d] %s" % (i, title), key, extra)
        lines.append("• Vật cản / không phân loại: %s điểm (%.1f%%)"
                     % (format(det["Other"]["count"], ","), det["Other"]["pct"]))
        lines.append("")
        lines.append("=" * 56)
        lines.append("4. TIẾT DIỆN CHUẨN THEO TRẠM")
        lines.append("-" * 56)
        swing = float("nan")
        ps = "Z" if is_shaft else "S"
        along = "theo chiều sâu" if is_shaft else "dọc tuyến"
        if sm.get("n_total"):
            lines.append("• Số trạm khảo sát : %d (bước %.2f m, đới dày %.2f m)"
                         % (sm["n_total"], SEC_STATION_STEP, 2 * SEC_SLAB_HALF))
            lines.append("• Trạm đủ dữ liệu : %d" % sm["n_ok"])
            lines.append("• Trạm ĐẠT dung sai: %d/%d (%.0f%%)"
                         % (sm["n_pass"], sm["n_ok"],
                            100.0 * sm["n_pass"] / max(1, sm["n_ok"])))
            if is_shaft:
                R0 = float(d.get("R") or 0.0)
                if sm.get("n_dr", 0):
                    lines.append("• Bán kính tại trạm có số đo: %.3f m (Z=%.2f) … %.3f m (Z=%.2f) | chuẩn R = %.3f m"
                                 % (R0 + sm["dr_min"], sm["dr_min_s"],
                                    R0 + sm["dr_max"], sm["dr_max_s"], R0))
                else:
                    lines.append("• Bán kính theo trạm: chưa có số đo hợp lệ.")
                if sm.get("n_dr", 0) >= 2:
                    lines.append("• Dao động bán kính tại các trạm có số đo: %.0f mm"
                                 % (sm["dr_span"] * 1000.0))
                else:
                    lines.append("• Dao động bán kính: cần ít nhất hai trạm có số đo.")
                lines.append("• Tiêu chí giếng     : |ΔR| ≤ %.0f mm và 95%% điểm thành trong ±%.0f mm"
                             % (SEC_SHAFT_RADIAL_TOL * 1000.0, SEC_SHAFT_SPREAD_TOL * 1000.0))
            if sm.get("worst"):
                w = sm["worst"]
                lines.append("• Trạm lấn nhiều nhất: %s = %.2f m, %+.0f mm (%.1f%% điểm lấn)"
                             % (ps, w["s"], self._mm(w["ub_max"]), w["ub_ratio"] * 100.0))
            if sm.get("worst_ob"):
                w = sm["worst_ob"]
                lines.append("• Trạm đào thừa nhiều nhất: %s = %.2f m, %.0f mm (%.1f%% điểm thừa)"
                             % (ps, w["s"], self._mm(w["ob_max"]), w["ob_ratio"] * 100.0))
            tr = sm.get("trend")
            if tr:
                lines.append("• Xu hướng %s: lấn %+.0f → %+.0f mm | thừa %+.0f → %+.0f mm  (%s %.2f → %.2f)"
                             % (along, self._mm(tr["ub0"]), self._mm(tr["ub1"]),
                                self._mm(tr["ob0"]), self._mm(tr["ob1"]),
                                ps, tr["s0"], tr["s1"]))
                swing = max(abs(self._mm(tr["ub1"] - tr["ub0"])),
                            abs(self._mm(tr["ob1"] - tr["ob0"])))
                if is_shaft:
                    # Voi gieng, xu huong doc truc = thay doi BAN KINH TRUNG BINH
                    # giua tram dau va tram cuoi (khong dung p99.5 tung diem).
                    swing = (abs(sm["dr_last"] - sm["dr_first"]) * 1000.0
                             if sm.get("n_dr", 0) >= 2 else float("nan"))
                if swing > 50.0:
                    lines.append("• [!] Tiết diện thay đổi %.0f mm %s (loe ra hoặc thu nhỏ)"
                                 % (swing, along))
                    lines.append("  → nếu không phải chủ ý thiết kế, cần kiểm tra lại đào/neo.")
            run = sm.get("run", (0.0, 0.0, 0.0))
            if run[2] > 0:
                run_len = min(run[2], float(ax["s_bounds"][1] - ax["s_bounds"][0]))
                lines.append("• Đoạn đạt liên tục dài nhất: %s = %.2f → %.2f m (%.2f m)"
                             % (ps, run[0], run[1], run_len))
            else:
                lines.append("• Không có đoạn nào đạt liên tục")
        if is_shaft:
            lines.append("• Dung sai áp dụng : |ΔR| ≤ %.0f mm và 95%% điểm thành trong ±%.0f mm"
                         % (SEC_SHAFT_RADIAL_TOL * 1000.0, SEC_SHAFT_SPREAD_TOL * 1000.0))
            lines.append("  (chuẩn là MẶT BAO THỰC ĐO nên dùng dung sai ĐỐI XỨNG; không áp")
            lines.append("   ngưỡng 'lấn ≤ 3%' của hầm thiết kế, vì mặt bao là đường trung")
            lines.append("   bình của chính dữ liệu — luôn có ~50% điểm nằm phía trong.)")
        else:
            lines.append("• Dung sai áp dụng : lấn ≤ %.0f mm, thừa ≤ %.0f mm; đào thừa quá %.0f mm"
                         % (SEC_UB_TOL * 1000, abs(SEC_OB_TOL) * 1000, abs(SEC_OB_LIMIT) * 1000))
            lines.append("  hoặc quá %.0f%% điểm lấn là không đạt (lấy phân vị 99,5 / 0,5)."
                         % (SEC_UB_RATIO_MAX * 100))
        lines.append("")
        lines.append("=" * 56)
        lines.append("5. KẾT LUẬN")
        lines.append("-" * 56)
        # Chuan chi dang tin khi: (a) duong tron chuan khop du lieu, va (b) ban than
        # cac mat dung la mat phang / cung tron (RMS nho so voi kich thuoc tiet dien).
        bad_model = bool(d.get("rms")) and d["rms"] / max(1e-6, d["R"]) > 0.05
        if is_shaft:
            # Không lấy "Shaft_Wall" (trụ) làm điều kiện: giếng chữ nhật đương
            # nhiên không khớp trụ, nhưng 4 mặt phẳng thành vẫn khớp tốt.
            face_keys = ("Left_Wall", "Right_Wall", "Crown_Arch", "End_Front")
        else:
            face_keys = ("Floor", "Left_Wall", "Right_Wall", "Crown_Arch")
        face_rms = [(det[k]["rms_mm"], det[k]["name"]) for k in face_keys if det.get(k)]
        size_mm = 1000.0 * min(max(float(d.get("B", 1.0)), 1e-6),
                               max(float(d.get("H", 1.0)), 1e-6))
        worst_face = max(face_rms) if face_rms else (0.0, "")
        bad_faces = bool(face_rms) and worst_face[0] > 0.05 * size_mm
        bad_fit = bad_model or bad_faces
        if bad_model:
            lines.append("• [!] Mô hình chuẩn KHÔNG khớp dữ liệu (RMS %.1f mm = %.1f%% R)."
                         % (d["rms"] * 1000.0, d["rms"] / max(1e-6, d["R"]) * 100.0))
            lines.append("  Nguyên nhân thường gặp: sai trục hầm (dữ liệu bị xoay), hoặc chọn")
            lines.append("  sai loại tiết diện (tròn / móng ngựa / chữ nhật).")
        if bad_faces:
            lines.append("• [!] Mặt '%s' lệch ±%.0f mm tới mặt phẳng/cung đều (%.0f%% bề rộng"
                         % (worst_face[1], worst_face[0], worst_face[0] / max(1e-6, size_mm) * 100.0))
            lines.append("  tiết diện) → dữ liệu KHÔNG phải một hầm/phòng có tiết diện không đổi:")
            lines.append("  có thể gồm nhiều tầng/nhiều ngăn, hoặc vật cản, hoặc bị chia cắt.")
            lines.append("  Số liệu lấn lòng / đào thừa bên dưới chỉ để tham khảo.")
        if bad_fit:
            lines.append("  Hãy kiểm tra lại trục, loại tiết diện và phạm vi dữ liệu trước khi dùng.")
        if sm.get("n_ok"):
            ratio = sm["n_pass"] / max(1, sm["n_ok"])
            if bad_fit:
                verdict = "CẦN KIỂM TRA: mô hình chuẩn không khớp dữ liệu"
                col = "#b45309"
            elif sm["n_ok"] < 2 or sm["n_ok"] < sm["n_total"]:
                verdict = "KHÔNG ĐỦ DỮ LIỆU: chưa thể kết luận toàn phạm vi"
                col = "#b45309"
            elif swing > 50.0:
                verdict = "THEO DÕI: tiết diện thay đổi %.0f mm %s" % (
                    swing, "theo chiều sâu" if is_shaft else "dọc tuyến")
                col = "#b45309"
            elif ratio >= 0.95:
                verdict = "TRONG DUNG SAI tại ít nhất 95% trạm có số đo"
                col = "#059669"
            elif ratio >= 0.70:
                verdict = "THEO DÕI: có trạm vượt dung sai cục bộ"
                col = "#b45309"
            else:
                verdict = ("CẢNH BÁO: nhiều trạm vượt dung sai cắt" if is_shaft
                           else "CẢNH BÁO: nhiều trạm lấn lòng / đào thừa")
                col = "#dc2626"
            self.lbl_sec_alert.config(text=verdict + " (%.0f%% trạm đạt)" % (ratio * 100.0), bg=col)
            lines.append("• Đánh giá tổng hợp: %s" % verdict)
            if not bad_fit:
                reason = "%d/%d trạm nằm trong dung sai (ngưỡng đạt 95%%)" % (
                    sm["n_pass"], sm["n_ok"])
                if swing > 50.0:
                    reason += "; tiết diện thay đổi %.0f mm giữa đầu và cuối tuyến" % swing
                lines.append("  Lý do: " + reason + ".")
        else:
            self.lbl_sec_alert.config(text="KHÔNG ĐỦ DỮ LIỆU ĐỂ KẾT LUẬN", bg="#334155")
            lines.append("• Đánh giá tổng hợp: KHÔNG ĐỦ DỮ LIỆU")
        lines.append("• Xem chi tiết từng trạm ở tab 'Bảng theo trạm'.")
        lines.append("• Ghi chú: 'lấn' = bề mặt lấn vào lòng %s (underbreak),"
                     % ("giếng" if is_shaft else "hầm"))
        lines.append("  'thừa' = đào rộng ra ngoài biên (overbreak).")
        self.txt_summary.insert(tk.END, "\n".join(lines))

    def _fill_table(self):
        for it in self.tree.get_children():
            self.tree.delete(it)
        shaft = self.axis_info.get("mode_type") == "shaft"
        for r in self.rows:
            if not r.get("ok"):
                self.tree.insert("", "end", values=(
                    "%.2f" % r["s"], r["n"], "-", "-", "-", "-", "-", "-", "Thiếu dữ liệu"))
                continue
            w_txt = "%.2f" % r["w_free"] if np.isfinite(r["w_free"]) else "-"
            if shaft and np.isfinite(r.get("r_mean", np.nan)):
                # Gieng tron: ban kinh trung binh noi ro tiet dien hon hop bao X.
                w_txt = "%.3f" % r["r_mean"]
            self.tree.insert("", "end", tags=("good" if r["pass"] else "bad",), values=(
                "%.2f" % r["s"], r.get("n_used", r["n"]),
                w_txt,
                "%.2f" % r["h_free"] if np.isfinite(r["h_free"]) else "-",
                "%+.0f" % self._mm(r["ub_max"]), "%+.0f" % self._mm(r["ob_max"]),
                "%.1f" % (r["ub_ratio"] * 100.0), "%.1f" % (r["ob_ratio"] * 100.0),
                "ĐẠT" if r["pass"] else "VƯỢT"))

    # ------------------------------------------------------------- đồ thị
    def _update_trend(self):
        """Biểu đồ sai lệch theo từng trạm — trả lời "giới hạn từ đây đến đâu".

        Hai chế độ dùng hai bộ ngưỡng khác nhau, phải vẽ đúng bộ của chế độ đó
        nếu không biểu đồ sẽ mâu thuẫn với bảng trạm:
        - Hầm/phòng: dải −50…+30 mm (có bản vẽ; lấn nguy hiểm hơn đào thừa) và
          đường đứt nét −100 mm = mức đào thừa quá mức.
        - Giếng: chuẩn là mặt bao thực đo nên dải ĐỐI XỨNG ±80 mm; tiêu chí đạt
          là spread95 ≤ 80 mm nên vẽ thêm đường spread95 (cam) — nhìn đường đó
          mới biết trạm nào vượt, vì đường đỏ p99,5 là đuôi 0,5 % điểm, tự nhiên
          cao hơn dải. Bỏ đường −100 mm (không dùng trong tiêu chí giếng).
        """
        ax = self.ax_trend
        ax.clear()
        ax.set_facecolor("#1e293b")
        ok = [r for r in self.rows if r.get("ok")]
        if len(ok) < 2:
            ax.text(0.5, 0.5, "Chưa đủ trạm để vẽ xu hướng", color="white",
                    ha="center", va="center", transform=ax.transAxes, fontsize=9)
            self.trend_cursor = None
            return

        is_shaft = self.axis_info.get("mode_type") == "shaft"
        s_arr = np.array([r["s"] for r in ok])
        ub = np.array([self._mm(r["ub_max"]) for r in ok])
        ob = np.array([self._mm(r["ob_max"]) for r in ok])

        if is_shaft:
            tol_lo = -SEC_SHAFT_SPREAD_TOL * 1000.0
            tol_hi = SEC_SHAFT_SPREAD_TOL * 1000.0
            band_lab = "Dải dung sai ±%.0f mm" % (tol_hi)
        else:
            tol_lo = SEC_OB_TOL * 1000.0
            tol_hi = SEC_UB_TOL * 1000.0
            band_lab = "Dải dung sai %+.0f … %+.0f mm" % (tol_lo, tol_hi)
        ax.axhspan(tol_lo, tol_hi, color="#10b981", alpha=0.16, zorder=0, label=band_lab)
        ax.axhline(0.0, color="#94a3b8", linewidth=0.8, linestyle=":", zorder=1)
        # Khung doc theo du lieu de nhin ro xu huong, van giu nguyen dai dung sai
        y_lo = min(float(np.min(ob)), tol_lo) - 12.0
        y_hi = max(float(np.max(ub)), tol_hi) + 12.0
        if not is_shaft and SEC_OB_LIMIT * 1000.0 >= y_lo - 1e-9:
            ax.axhline(SEC_OB_LIMIT * 1000.0, color="#38bdf8", linewidth=0.9,
                       linestyle="--", alpha=0.8)
        ax.set_ylim(y_lo, y_hi)
        ax.plot(s_arr, ub, color="#ef4444", linewidth=1.7, marker="o", markersize=2.5,
                label="Lấn lớn nhất (P99,5)")
        ax.plot(s_arr, ob, color="#38bdf8", linewidth=1.5, linestyle="--", marker="o", markersize=2.5,
                label="Thừa lớn nhất (P0,5)")
        if is_shaft:
            sp = np.array([self._mm(r.get("spread95", np.nan)) for r in ok])
            ax.plot(s_arr, sp, color="#fb923c", linewidth=1.3, linestyle=(0, (1, 1.6)),
                    marker="o", markersize=2.0,
                    label="95% bề mặt (spread95)")
        self.trend_cursor = ax.axvline(self.cur_s, color="#facc15", linewidth=1.8, zorder=3)

        ax.set_title("SAI LỆCH THEO TRẠM (mm) — dải xanh = trong dung sai",
                     color="white", fontsize=9, fontweight="bold")
        ax.set_xlabel(self.axis_info["s_label"], color="white", fontsize=8)
        ax.set_ylabel("Sai lệch (mm)", color="white", fontsize=8)
        ax.tick_params(colors="white", labelsize=7)
        ax.grid(True, linestyle=":", alpha=0.22)
        ax.legend(loc="best", fontsize=6.5, facecolor="#0f172a",
                  edgecolor="none", labelcolor="white", ncol=2)

    def _set_surface_view(self, view_key):
        self.active_surface_view = view_key
        self._invalidate_bg()       # 3D doi -> anh nen cu khong con dung
        for k, b in self.btn_views.items():
            if k == view_key:
                b.config(relief=tk.SUNKEN, bd=3, font=("Arial", 9, "bold", "underline"))
            else:
                b.config(relief=tk.RAISED, bd=2, font=("Arial", 9, "bold"))
        self._render_3d()
        self._update_slice()

    def _plot_coords(self, u, s, v):
        """Đổi trục vẽ 3D theo chế độ.

        Hầm/phòng giữ (u, s, v) = trục tiến nằm ngang. GIẾNG ĐỨNG phải vẽ
        Z THẲNG ĐỨNG (đáy ở dưới, miệng ở trên): trả (u, v, s) để trục đứng
        của hình là độ sâu, nếu không giếng bị "đặt nằm nghiêng" và đáy
        giếng trông như lơ lửng phía trên.
        """
        if self.axis_info.get("mode_type") == "shaft":
            return u, v, s
        return u, s, v

    def _slice_marker_coords(self, s_target):
        """Viền vàng 'mặt cắt đang xem' trong hình 3D, tại độ sâu/lý trình s_target."""
        d = self.design
        if self.axis_info.get("mode_type") == "shaft":
            # Giếng: vẽ đúng biên tiết diện (tròn/hộp) nằm NGANG tại độ sâu này.
            A, B = design_boundary(d)
            uu = np.concatenate([A[:, 0], B[-1:, 0]])
            vv = np.concatenate([A[:, 1], B[-1:, 1]])
            ss = np.full(len(uu), float(s_target))
            return self._plot_coords(uu, ss, vv)
        half = d["B"] / 2.0
        v_min, v_max = self.axis_info["v_bounds"]
        uu = np.array([d["u0"] - half, d["u0"] + half, d["u0"] + half,
                       d["u0"] - half, d["u0"] - half])
        ss = np.full(5, float(s_target))
        vv = np.array([v_min, v_min, v_max, v_max, v_min])
        return self._plot_coords(uu, ss, vv)

    def _render_3d(self):
        """Dựng dữ liệu + hoạ sĩ cho khung 3D dạng RASTER (không dùng mpl3d).

        mpl3d chiếu và vẽ lại từng marker mỗi khung: ~1 s/khung với 24 000 điểm
        nên kéo chuột xoay bị treo. Ở đây tự chiếu điểm (`_project3d`, cùng kỹ
        thuật với Fast3DViewer của app chính) rồi tráng vào ảnh RGBA có bộ đệm
        độ sâu: ~0,05 s/khung với 100 000 điểm. Mặt hồi quy, tim, viền mặt cắt
        và nhãn mặt được chiếu thành đường/chữ 2D đè lên ảnh.
        """
        ax = self.ax3d
        ax.clear()
        ax.set_facecolor("#0f172a")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_frame_on(False)
        ax.set_aspect("equal")

        P = self.axis_info["pts_local"]
        L = self.labels
        mode = self.axis_info.get("mode_type", "tunnel")
        is_shaft = mode == "shaft"
        self._z_up3d = mode != "tunnel"
        if is_shaft:
            # Lay mau THEO TUNG MAT: day gieng chi ~1.5% diem nen lay mau toan
            # cuc se chi con vai tram diem day -> khong nhin thay day gieng.
            caps = {1: 8000, 2: 25000, 3: 25000, 4: 25000, 5: 25000}
            idxs = []
            for lbl, cap in caps.items():
                ii = np.flatnonzero(L == lbl)
                if len(ii) == 0:
                    continue
                idxs.append(ii[::max(1, len(ii) // cap)])
            idx = (np.concatenate(idxs) if idxs
                   else np.arange(0, len(P), max(1, len(P) // 60000)))
        else:
            idx = np.arange(0, len(P), max(1, len(P) // 60000))
        P_sub, L_sub = P[idx], L[idx]

        specs = section_specs(mode)
        palette = {i: (sp[3], sp[2], sp[4]) for i, sp in enumerate(specs, 1)}
        view = self.active_surface_view
        xx, yy, zz = self._plot_coords(P_sub[:, 0], P_sub[:, 1], P_sub[:, 2])
        self._p3d = np.column_stack([xx, yy, zz])
        rgb = np.zeros((len(P_sub), 4), np.uint8)
        for lbl, (color, name, k) in palette.items():
            mask = L_sub == lbl
            if not np.any(mask):
                continue
            if view == "all" or view == k:
                rgba = mcolors.to_rgba(color, alpha=0.92)
            else:
                rgba = mcolors.to_rgba("#475569", alpha=0.10)
            rgb[mask] = (np.asarray(rgba) * 255).astype(np.uint8)
        self._rgb3d = rgb
        self._p3d_half = self._p3d[::2]
        self._rgb3d_half = rgb[::2]
        if len(self._p3d):
            self._lo3d = self._p3d.min(0)
            self._hi3d = self._p3d.max(0)
        else:
            self._lo3d, self._hi3d = np.zeros(3), np.ones(3)

        self._im3d = ax.imshow(np.zeros((8, 8, 4), np.uint8), extent=(-1, 1, -1, 1),
                               origin="lower", interpolation="nearest", zorder=1)
        self._box3d, = ax.plot([], [], color="#64748b", lw=0.8, zorder=2)

        # Luoi day cua mat hoi quy dang chon (ve bang duong 2D sau khi chieu)
        self._mesh3d_lines = []
        mesh_color = "#38bdf8"
        for key, title, short, color, vk in specs:
            if vk != view:
                continue
            sd = self.surface_details.get(key)
            if sd and sd.get("mesh") is not None:
                ug, sg, vg = self._plot_coords(*sd["mesh"])
                nr, nc = ug.shape
                grid = np.column_stack([ug.ravel(), sg.ravel(), vg.ravel()]).reshape(nr, nc, 3)
                for i in range(nr):
                    self._mesh3d_lines.append(grid[i])
                for j in range(nc):
                    self._mesh3d_lines.append(grid[:, j])
                mesh_color = color
        self._mesh3d, = ax.plot([], [], color=mesh_color, lw=0.7, alpha=0.55, zorder=3)

        s_min, s_max = self.axis_info["s_bounds"]
        d = self.design
        v_ref = d["vc"] if d["type"] == "circular" else (
            d["v_s"] if d["type"] == "horseshoe" else d["v_f"] + d["H"] / 2.0)
        cx, cy, cz = self._plot_coords(np.array([d["u0"], d["u0"]]),
                                       np.array([s_min, s_max]),
                                       np.array([v_ref, v_ref]))
        self._center3d_pts = np.column_stack([cx, cy, cz])
        self._center3d, = ax.plot([], [], color="#ef4444", linewidth=2.0, zorder=4)

        mx, my, mz = self._slice_marker_coords(self.cur_s)
        self._marker3d_pts = np.column_stack([mx, my, mz])
        self.slice_marker_3d, = ax.plot([], [], color="#facc15", linewidth=2.0, zorder=5)

        # Nhan ten tung mat (gieng) + nhan truc, dat trong khong gian 3D
        self._lab3d = []
        if is_shaft and view == "all":
            u_min, u_max = self.axis_info["u_bounds"]
            v_min, v_max = self.axis_info["v_bounds"]
            cu = 0.5 * (u_min + u_max)
            cv = 0.5 * (v_min + v_max)
            Ls = max(0.5, s_max - s_min)
            anchors = {1: (cu, v_min, s_min + 0.03 * Ls),
                       2: (u_min, cv, s_min + 0.62 * Ls),
                       3: (u_max, cv, s_min + 0.80 * Ls),
                       4: (cu, v_min, s_min + 0.45 * Ls),
                       5: (cu, v_max, s_min + 0.95 * Ls)}
            for lbl, (color, name, k) in palette.items():
                if lbl not in anchors or not np.any(L_sub == lbl):
                    continue
                au, as_, av = anchors[lbl]
                px, py, pz = self._plot_coords(au, as_, av)
                t = ax.text(0, 0, name, color=color, fontsize=8.5, fontweight="bold",
                            ha="center", va="center", zorder=6,
                            bbox=dict(facecolor="#0f172a", alpha=0.8,
                                      edgecolor=color, linewidth=0.8, pad=1.5))
                self._lab3d.append((t, np.array([float(px), float(py), float(pz)])))

        def _short(lbl):
            parts = lbl.split()
            return " ".join(parts[-2:]) if len(parts) >= 2 else lbl
        if is_shaft:
            names3 = (_short(self.axis_info["u_label"]), _short(self.axis_info["v_label"]),
                      _short(self.axis_info["s_label"]))
        else:
            names3 = (_short(self.axis_info["u_label"]), _short(self.axis_info["s_label"]),
                      _short(self.axis_info["v_label"]))
        self._axlab3d = [ax.text(0, 0, s, color="#94a3b8", fontsize=7.5,
                                 ha="center", va="center", zorder=6) for s in names3]

        names = {sp[4]: sp[2] for sp in specs}
        if view == "all":
            suffix = "TOÀN BỘ CÁC MẶT"
        elif view == "end":
            suffix = "RIÊNG: MẶT ĐẦU / CUỐI"
        else:
            suffix = "RIÊNG: %s" % names.get(view, view).upper()
        ax.set_title("HỒI QUY BÓC TÁCH 3D (%s)" % suffix, color="white",
                     fontsize=10, fontweight="bold")
        handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=4,
                              color=sp[3], label=sp[2]) for sp in specs]
        handles.append(plt.Line2D([], [], color="#ef4444", lw=2.0,
                                  label="Tim giếng (chuẩn)" if is_shaft else "Tim tuyến (chuẩn)"))
        handles.append(plt.Line2D([], [], color="#facc15", lw=2.0, label="Mặt cắt đang xem"))
        self._leg3d = ax.legend(handles=handles, loc="upper left", fontsize=6.8, framealpha=0.6,
                                facecolor="#0f172a", edgecolor="none", labelcolor="white")
        # Chú giải nằm TRONG ô 3D nên phải vẽ lại sau ảnh raster mỗi khung blit,
        # nếu không ảnh đè mất chữ chú giải.
        self._dyn3d = ([self._im3d, self._box3d, self._mesh3d, self._center3d,
                        self.slice_marker_3d]
                       + [t for t, _ in self._lab3d] + list(self._axlab3d)
                       + [self._leg3d])
        self._paint_3d(hq=True)

    def _project_marker(self):
        """Chiếu viền mặt cắt vàng theo góc camera hiện tại."""
        if self.slice_marker_3d is None or self._marker3d_pts is None:
            return
        if self.slice_marker_3d.axes is not self.ax3d:
            return
        px, py, _ = _project3d(self._marker3d_pts, self.cam_azim, self.cam_elev, self._z_up3d)
        self.slice_marker_3d.set_data(px, py)

    def _paint_3d(self, hq=True):
        """Tráng ảnh raster + chiếu các đường/nhãn đè lên, rồi blit.

        hq=False (đang kéo chuột): nửa số điểm, nửa độ phân giải, bỏ sắp xếp
        độ sâu — khung nhìn vẫn tính trên toàn bộ điểm nên không giật tỉ lệ.
        """
        ax = self.ax3d
        az, el, zup = self.cam_azim, self.cam_elev, self._z_up3d
        Xf, Yf, Df = _project3d(self._p3d, az, el, zup)
        if Xf.size:
            xmin, xmax = float(Xf.min()), float(Xf.max())
            ymin, ymax = float(Yf.min()), float(Yf.max())
        else:
            xmin, xmax, ymin, ymax = -1.0, 1.0, -1.0, 1.0
        if not np.isfinite([xmin, xmax, ymin, ymax]).all() or xmax <= xmin or ymax <= ymin:
            xmin, xmax, ymin, ymax = -1.0, 1.0, -1.0, 1.0
        bb = ax.get_position()
        aspect = (bb.width * self.fig.get_figwidth()) / max(
            1e-6, bb.height * self.fig.get_figheight())
        H = 430 if hq else 215
        W = max(8, int(round(H * aspect)))
        hw = 0.5 * (xmax - xmin) * 1.10
        hh = 0.5 * (ymax - ymin) * 1.10
        if hw / hh < aspect:
            hw = hh * aspect
        else:
            hh = hw / aspect
        hw *= self.cam_zoom
        hh *= self.cam_zoom
        xc, yc = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
        x_lo, x_hi, y_lo, y_hi = xc - hw, xc + hw, yc - hh, yc + hh
        dx = (x_hi - x_lo) / W

        if hq:
            X, Y, D, src = Xf, Yf, Df, self._rgb3d
        else:
            X, Y, D = _project3d(self._p3d_half, az, el, zup)
            src = self._rgb3d_half
        buf = np.zeros((H, W, 4), np.uint8)
        if X.size:
            ix = ((X - x_lo) / dx).astype(np.int32)
            iy = ((Y - y_lo) / dx).astype(np.int32)
            m = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
            if m.any():
                if hq:
                    order = np.argsort(D[m], kind="quicksort")  # xa trước, gần sau
                    ixs, iys, srcs = ix[m][order], iy[m][order], src[m][order]
                    # splat 2x2 pixel cho điểm dày dặn hơn ở độ phân giải 430
                    for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                        jx, jy = ixs + ox, iys + oy
                        mm = (jx < W) & (jy < H)
                        flat = jy[mm] * W + jx[mm]
                        buf.reshape(-1, 4)[flat] = srcs[mm]
                else:
                    flat = iy[m] * W + ix[m]
                    buf.reshape(-1, 4)[flat] = src[m]
        self._im3d.set_data(buf)
        self._im3d.set_extent((x_lo, x_hi, y_lo, y_hi))
        ax.set_xlim(x_lo, x_hi)
        ax.set_ylim(y_lo, y_hi)

        lo, hi = self._lo3d, self._hi3d
        corners = np.array([[lo[0], lo[1], lo[2]], [hi[0], lo[1], lo[2]],
                            [hi[0], hi[1], lo[2]], [lo[0], hi[1], lo[2]],
                            [lo[0], lo[1], hi[2]], [hi[0], lo[1], hi[2]],
                            [hi[0], hi[1], hi[2]], [lo[0], hi[1], hi[2]]])
        edges = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
                 (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))
        cx, cy, _ = _project3d(corners, az, el, zup)
        xs, ys = [], []
        for a, b in edges:
            xs += [cx[a], cx[b], np.nan]
            ys += [cy[a], cy[b], np.nan]
        self._box3d.set_data(xs, ys)
        bx = 0.5 * (cx.min() + cx.max())
        by = 0.5 * (cy.min() + cy.max())
        off = 0.05 * (x_hi - x_lo)
        for t, (a, b) in zip(self._axlab3d, ((0, 1), (1, 2), (0, 4))):
            mx = (cx[a] + cx[b]) / 2.0
            my = (cy[a] + cy[b]) / 2.0
            ex, ey = cx[b] - cx[a], cy[b] - cy[a]
            ln = float(np.hypot(ex, ey)) or 1.0
            nx, ny = -ey / ln, ex / ln
            if (mx - bx) * nx + (my - by) * ny < 0.0:
                nx, ny = -nx, -ny
            t.set_position((mx + nx * off, my + ny * off))

        if self._mesh3d_lines:
            xs, ys = [], []
            for poly in self._mesh3d_lines:
                px, py, _ = _project3d(poly, az, el, zup)
                xs += list(px) + [np.nan]
                ys += list(py) + [np.nan]
            self._mesh3d.set_data(xs, ys)
        if len(self._center3d_pts):
            px, py, _ = _project3d(self._center3d_pts, az, el, zup)
            self._center3d.set_data(px, py)
        self._project_marker()
        for t, anchor in self._lab3d:
            px, py, _ = _project3d(anchor.reshape(1, 3), az, el, zup)
            t.set_position((float(px[0]), float(py[0])))

        if self._rot_bg is not None and self._blit_3d():
            # 3D vừa đổi góc/zoom -> nền slider (chứa ảnh 3D cũ) không còn đúng
            self._slice_bg = None
        else:
            self.canvas.draw()

    def _blit_3d(self):
        """Lát nền + chỉ vẽ lại các hoạ sĩ động của khung 3D (xoay chuột)."""
        if self._rot_bg is None:
            return False
        try:
            c = self.canvas
            c.restore_region(self._rot_bg)
            for a in self._dyn3d:
                self.ax3d.draw_artist(a)
            c.blit(self.fig.bbox)
            return True
        except Exception:
            self._invalidate_bg()
            return False

    # -- chuột trên khung 3D -------------------------------------------------
    def _on_3d_press(self, event):
        if event.inaxes is not self.ax3d:
            return
        if event.dblclick:
            self.cam_azim, self.cam_elev = self._home3d
            self.cam_zoom = 1.0
            self._paint_3d(hq=True)
            return
        if event.button == 1:
            if self._rot_bg is None:
                self._capture_slice_bg(paint=False)
            self._drag3d = (event.x, event.y)

    def _on_3d_move(self, event):
        if self._drag3d is None:
            return
        x0, y0 = self._drag3d
        self._drag3d = (event.x, event.y)
        self.cam_azim = (self.cam_azim + (event.x - x0) * 0.4) % 360.0
        self.cam_elev = float(np.clip(self.cam_elev - (event.y - y0) * 0.4, -89.0, 89.0))
        self._paint_3d(hq=False)

    def _on_3d_release(self, event):
        if self._drag3d is not None:
            self._drag3d = None
            self._paint_3d(hq=True)

    def _on_3d_scroll(self, event):
        if event.inaxes is not self.ax3d:
            return
        step = 0.85 if event.button == "up" else 1.0 / 0.85
        self.cam_zoom = float(np.clip(self.cam_zoom * step, 0.05, 8.0))
        self._paint_3d(hq=True)

    def _nearest_row(self, s):
        if not self.rows:
            return None
        return min(self.rows, key=lambda r: abs(r["s"] - s))

    def _draw_design_2d(self, tol_ub=None, tol_ob=None):
        """Vẽ biên tiết diện chuẩn + DẢI DUNG SAI (vùng cho phép) trên mặt cắt 2D.

        Dải dung sai là vùng giữa hai biên: phía trong `R − tol_ub` và phía
        ngoài `R − tol_ob`. Chỉ vẽ cho tiết diện TRÒN hoặc HỘP — móng ngựa có
        góc khuyết nên không offset đơn giản được, khi đó bỏ qua (không ảnh
        hưởng số liệu, chỉ là hình minh hoạ).
        """
        d = self.design
        u0, v_f, B, H, R = d["u0"], d["v_f"], d["B"], d["H"], d["R"]
        band_c = "#34d399"
        if tol_ub is not None and tol_ob is not None and tol_ub > tol_ob:
            if abs(tol_ub + tol_ob) < 1e-9:
                band_lab = "Dải dung sai ±%.0f mm" % (tol_ub * 1000.0)
            else:
                band_lab = "Dải dung sai %+.0f … %+.0f mm" % (tol_ob * 1000.0,
                                                              tol_ub * 1000.0)
            # d > 0 = lan vao long (ban kinh NHO hon R) -> bien trong R - tol_ub
            # d < 0 = dao thua ra ngoai (ban kinh LON hon R) -> bien ngoai R - tol_ob
            if d["type"] == "circular":
                r_in, r_out = R - tol_ub, R - tol_ob
                if r_out > r_in > 0.0:
                    self.ax2d.add_patch(Wedge((u0, d["vc"]), r_out, 0.0, 360.0,
                                              width=r_out - r_in, facecolor=band_c,
                                              alpha=0.14, edgecolor="none",
                                              zorder=0.6, label=band_lab))
                    th = np.linspace(0.0, 2.0 * np.pi, 361)
                    for rr in (r_in, r_out):
                        self.ax2d.plot(u0 + rr * np.cos(th), d["vc"] + rr * np.sin(th),
                                       color=band_c, linewidth=0.9, alpha=0.55,
                                       linestyle=(0, (4, 3)), zorder=0.7)
            elif d["type"] == "box":
                out = max(0.0, -tol_ob)   # be rong cho phep dao thua (ra ngoai)
                inn = max(0.0, tol_ub)    # be rong cho phep lan (vao trong)
                x0o, x1o = u0 - B / 2.0 - out, u0 + B / 2.0 + out
                y0o, y1o = v_f - out, v_f + H + out
                x0i, x1i = u0 - B / 2.0 + inn, u0 + B / 2.0 - inn
                y0i, y1i = v_f + inn, v_f + H - inn
                if x1i > x0i and y1i > y0i:
                    strips = (((x0o, y0o), x1o - x0o, y0i - y0o),      # day
                              ((x0o, y1i), x1o - x0o, y1o - y1i),      # dinh
                              ((x0o, y0i), x0i - x0o, y1i - y0i),      # trai
                              ((x1i, y0i), x1o - x1i, y1i - y0i))      # phai
                    for k, (xy, w, h) in enumerate(strips):
                        if w <= 0.0 or h <= 0.0:
                            continue
                        self.ax2d.add_patch(Rectangle(
                            xy, w, h, facecolor=band_c, alpha=0.14,
                            edgecolor="none", zorder=0.6,
                            label=band_lab if k == 0 else None))
                    for (xb, yb, wb, hb) in ((x0i, y0i, x1i - x0i, y1i - y0i),
                                             (x0o, y0o, x1o - x0o, y1o - y0o)):
                        self.ax2d.add_patch(Rectangle(
                            (xb, yb), wb, hb, facecolor="none", edgecolor=band_c,
                            linewidth=0.9, alpha=0.55, linestyle=(0, (4, 3)),
                            zorder=0.7))
        if d["type"] == "circular":
            th = np.linspace(0.0, 2.0 * np.pi, 200)
            self.ax2d.plot(u0 + R * np.cos(th), d["vc"] + R * np.sin(th),
                           color="#facc15", linewidth=2.2, zorder=2.2,
                           label="Thiết kế: tròn R=%.2f m" % R)
        elif d["type"] == "box":
            self.ax2d.plot([u0 - B / 2, u0 + B / 2, u0 + B / 2, u0 - B / 2, u0 - B / 2],
                           [v_f, v_f, v_f + H, v_f + H, v_f],
                           color="#facc15", linewidth=2.2, zorder=2.2,
                           label="Thiết kế: hộp %.2f x %.2f m" % (B, H))
        else:
            v_s = d["v_s"]
            self.ax2d.plot([u0 - B / 2, u0 + B / 2], [v_f, v_f], color="#facc15",
                           linewidth=2.2, zorder=2.2, label="Thiết kế: sàn + vách + vòm")
            self.ax2d.plot([u0 - B / 2, u0 - B / 2], [v_f, v_s], color="#facc15",
                           linewidth=2.2, zorder=2.2)
            self.ax2d.plot([u0 + B / 2, u0 + B / 2], [v_f, v_s], color="#facc15",
                           linewidth=2.2, zorder=2.2)
            th = np.linspace(0.0, np.pi, 120)
            self.ax2d.plot(u0 + R * np.cos(th), v_s + R * np.sin(th), color="#facc15",
                           linewidth=2.2, linestyle="--", zorder=2.2,
                           label="Vòm R = %.2f m" % R)
        # Truc tim (duong tam) de doi chieu vi tri
        self.ax2d.axvline(u0, color="#ef4444", linewidth=1.0, linestyle=":",
                          alpha=0.85, zorder=2.1, label="Tim ngang u0 = %.2f m" % u0)

    def _on_canvas_resize(self, event=None):
        self._invalidate_bg()
        # Ti le o 3D doi theo kich thuoc cua so -> tinh lai bo dem anh raster
        # sau khi bo cuc on dinh (150 ms), khong tinh lai moi su kien resize.
        try:
            if getattr(self, "_resize3d_job", None) is not None:
                self.after_cancel(self._resize3d_job)
            self._resize3d_job = self.after(150, self._after_resize3d)
        except Exception:
            pass

    def _after_resize3d(self):
        self._resize3d_job = None
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        self._invalidate_bg()
        if getattr(self, "axis_info", None) is not None:
            self._paint_3d(hq=True)

    def _deferred_capture_bg(self):
        """Chup nen sau khi cua so da hien (goi qua after, co the da bi dong)."""
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        self._capture_slice_bg(paint=True)

    # ------------------------------------------- ve nhanh khi keo slider
    def _invalidate_bg(self):
        """Hủy cả hai ảnh nền blit (slider và xoay chuột) khi hình đổi."""
        self._slice_bg = None
        self._rot_bg = None

    def _capture_slice_bg(self, paint=True):
        """Chụp HAI ảnh nền để lát nhanh cho hai thao tác khác nhau.

        - `_slice_bg`: ẩn mặt cắt 2D + viền mặt cắt vàng, GIỮ nguyên khung 3D
          (ảnh raster + chú giải). Kéo slider chỉ vẽ lại 2D + viền (~0.2 s).
        - `_rot_bg`: ẩn thêm toàn bộ hoạ sĩ động của 3D. Xoay chuột chỉ vẽ lại
          ảnh raster + đường/nhãn 3D (~0.05 s), không phải vẽ lại 2D.
        """
        self._invalidate_bg()
        if not self.winfo_ismapped():
            return
        marker = self.slice_marker_3d
        try:
            self.ax2d.set_visible(False)
            if marker is not None:
                marker.set_visible(False)
            self.canvas.draw()
            self._slice_bg = self.canvas.copy_from_bbox(self.fig.bbox)
            for a in self._dyn3d:
                a.set_visible(False)
            self.canvas.draw()
            self._rot_bg = self.canvas.copy_from_bbox(self.fig.bbox)
        except Exception:
            self._invalidate_bg()
        finally:
            self.ax2d.set_visible(True)
            if marker is not None:
                marker.set_visible(True)
            for a in self._dyn3d:
                a.set_visible(True)
        if not paint:
            return
        if self._slice_bg is not None:
            self._blit_slice()
        else:
            self.canvas.draw_idle()

    def _blit_slice(self):
        """Lát nền + vẽ lại mặt cắt 2D và viền mặt cắt. Trả False nếu không lát được."""
        if self._slice_bg is None:
            return False
        try:
            c = self.canvas
            c.restore_region(self._slice_bg)
            self.ax2d.draw(c.get_renderer())
            if self.slice_marker_3d is not None:
                self.ax3d.draw_artist(self.slice_marker_3d)
            c.blit(self.fig.bbox)
            return True
        except Exception:
            self._invalidate_bg()
            return False

    def _paint_slice(self, fast):
        if fast and self._blit_slice():
            return
        # Ve lai toan bo -> anh nen cu khong con dung
        self._invalidate_bg()
        self.canvas.draw_idle()

    def _update_slice(self, fast=False):
        self.ax2d.clear()
        self.ax2d.set_facecolor("#1e293b")

        s_target = self.cur_s
        P = self.axis_info["pts_local"]
        m = np.abs(P[:, 1] - s_target) <= SEC_SLAB_HALF
        idx = np.flatnonzero(m)
        # Doi cat co the rat day (dam may 3 trieu diem -> ~200 000 diem/doi).
        # Lay mau buoc deu de ve nhanh; phan vi va hinh dang khong doi.
        if len(idx) > SEC_SLICE_MAX_PTS:
            idx = idx[::int(np.ceil(len(idx) / float(SEC_SLICE_MAX_PTS)))]
        sl = P[idx]
        lab = self.labels[idx]
        u_pts, v_pts = sl[:, 0], sl[:, 2]
        d = surface_distance(u_pts, v_pts, lab, self.design)

        if self.slice_marker_3d is not None:
            mx, my, mz = self._slice_marker_coords(s_target)
            self._marker3d_pts = np.column_stack([mx, my, mz])
            self._project_marker()

        if self.trend_cursor is not None:
            self.trend_cursor.set_xdata([s_target, s_target])

        if len(sl) < 20 or not np.any(np.isfinite(d)):
            self.ax2d.text(0.5, 0.5, "S = %.2f m: không đủ điểm trong đới cắt" % s_target,
                           color="white", ha="center", va="center",
                           transform=self.ax2d.transAxes, fontsize=10)
            self._paint_slice(fast)
            return

        if len(sl) > 2500:
            pick = np.random.default_rng(42).choice(len(sl), 2500, replace=False)
            u_d, v_d, dd = u_pts[pick], v_pts[pick], d[pick]
        else:
            u_d, v_d, dd = u_pts, v_pts, d

        # Gieng: chuan la mat bao thuc do -> dung sai DOI XUNG (cung nguong
        # voi tieu chi dat cua bang tram), khong dung nguong lan/thua cua ham.
        if self.axis_info.get("mode_type") == "shaft":
            tol_ub, tol_ob = SEC_SHAFT_SPREAD_TOL, -SEC_SHAFT_SPREAD_TOL
        else:
            tol_ub, tol_ob = SEC_UB_TOL, SEC_OB_TOL
        m_ub = np.isfinite(dd) & (dd > tol_ub)
        m_ob = np.isfinite(dd) & (dd < tol_ob)
        m_ok = np.isfinite(dd) & (~m_ub) & (~m_ob)
        # Cham nho (s=3.2) de muc khong lan ~30 mm quanh toa do that: o 2D
        # 1 m chi ~64 px nen cham to lam diem trong nhu "loi ra ngoai dai".
        if np.any(m_ok):
            self.ax2d.scatter(u_d[m_ok], v_d[m_ok], color="#10b981", s=3.2, alpha=0.9,
                              zorder=3, label="Trong dung sai")
        if np.any(m_ob):
            self.ax2d.scatter(u_d[m_ob], v_d[m_ob], color="#38bdf8", s=3.2, alpha=0.85,
                              zorder=3, label="Đào thừa (overbreak)")
        if np.any(m_ub):
            self.ax2d.scatter(u_d[m_ub], v_d[m_ub], color="#ef4444", s=11, marker="x",
                              alpha=0.95, zorder=3.1, label="Lấn lòng (underbreak)")

        self._draw_design_2d(tol_ub, tol_ob)

        row = self._nearest_row(s_target)
        ok_txt = ""
        if row and row.get("ok"):
            if self.axis_info.get("mode_type") == "shaft" and np.isfinite(row.get("r_mean", np.nan)):
                # Gieng: hien ban kinh trung binh + do lech R (dung tieu chi dat),
                # tranh hien p99.5 lan/thua canh chu "DAT" gay kho hieu.
                ok_txt = "  —  %s (R tb %.3f m, ΔR %+.0f mm)" % (
                    "ĐẠT" if row["pass"] else "VƯỢT",
                    row["r_mean"], self._mm(row.get("dr", np.nan)))
            else:
                ok_txt = "  —  %s (+%.0f / %.0f mm)" % (
                    "ĐẠT" if row["pass"] else "VƯỢT",
                    self._mm(row["ub_max"]), self._mm(row["ob_max"]))
        title_axis = {"room_shaft": "Dọc Y", "shaft": "Độ sâu Z"}.get(
            self.axis_info["mode_type"], "Lý trình Z")
        self.ax2d.set_title("MẶT CẮT NGANG  (%s = %.2f m)%s" % (title_axis, s_target, ok_txt),
                            color="white", fontsize=8.5, fontweight="bold")

        # Khung nhin: bao ca dam diem lan bien thiet ke, chua 8% le moi ben
        dsn = self.design
        du = dsn["B"] / 2.0
        u_lo = min(float(np.min(u_d)), dsn["u0"] - du)
        u_hi = max(float(np.max(u_d)), dsn["u0"] + du)
        if dsn["type"] == "circular":
            v_lo = min(float(np.min(v_d)), dsn["vc"] - dsn["R"])
            v_hi = max(float(np.max(v_d)), dsn["vc"] + dsn["R"])
        else:
            v_lo = min(float(np.min(v_d)), dsn["v_f"])
            v_hi = max(float(np.max(v_d)), dsn["v_f"] + dsn["H"])
        pad = 0.08 * max(u_hi - u_lo, v_hi - v_lo, 0.5)
        self.ax2d.set_xlim(u_lo - pad, u_hi + pad)
        self.ax2d.set_ylim(v_lo - pad, v_hi + pad)
        self.ax2d.set_aspect("equal", adjustable="box")

        self.ax2d.set_xlabel(self.axis_info["u_label"], color="white", fontsize=8)
        self.ax2d.set_ylabel(self.axis_info["v_label"], color="white", fontsize=8)
        self.ax2d.tick_params(colors="white", labelsize=7)
        self.ax2d.grid(True, linestyle=":", alpha=0.25)
        leg = self.ax2d.legend(loc="upper left", fontsize=6.5, framealpha=0.75,
                               facecolor="#0f172a", edgecolor="none", labelcolor="white")
        # O mau cua dai dung sai ve voi alpha 0.14 rat nhat -> tang do dam
        # rieng trong chu giai de nhin ro.
        try:
            for h in leg.get_patches():
                h.set_alpha(0.5)
        except Exception:
            pass
        self._paint_slice(fast)

    # ------------------------------------------------------------- sự kiện
    def _on_slider_s(self, val):
        """Gom nhieu su kien keo slider thanh MOT lan ve (tranh treo giao dien).

        Tk tu cap nhat con truot ngay, con do thi chi ve lai sau khi nguoi dung
        dung tay ~70 ms. Neu ve ngay moi buoc thi dam may 3 trieu diem se treo
        vi moi khung hinh mat 0.2-0.4 s.
        """
        try:
            v = float(val)
        except (TypeError, ValueError):
            return
        self.cur_s = v
        if self._slice_job is not None:
            return
        self._slice_job = self.after(70, self._run_slice_job)

    def _run_slice_job(self):
        self._slice_job = None
        if self._slice_bg is None:
            self._capture_slice_bg(paint=False)
        self._update_slice(fast=True)

    def _flush_slider(self, event=None):
        """Nha chuot khoi slider -> ve day du ngay (cap nhat ca con tro xu huong)."""
        if self._slice_job is not None:
            try:
                self.after_cancel(self._slice_job)
            except Exception:
                pass
            self._slice_job = None
        self._update_slice()

    def _on_profile_mode_change(self):
        if getattr(self, "axis_info", None) is None:
            return
        self._estimate_reference()
        self._refresh_design(keep_s=True)

    def _on_file_change(self, event=None):
        sel_name = self.combo_file.get()
        for fp in self.file_paths:
            if os.path.basename(fp) == sel_name:
                self.current_fname = fp
                pts = self.clouds_dict.get(fp)
                if pts is None:
                    pts = read_point_cloud(fp)
                    self.clouds_dict[fp] = pts
                self._load_and_process(pts)
                break

    def _open_other_file(self):
        fpath = filedialog.askopenfilename(
            title="Chọn file LiDAR để bóc tách mặt",
            filetypes=[("LiDAR Point Cloud", "*.las *.e57 *.csv *.txt"),
                       ("LAS", "*.las"), ("E57", "*.e57"),
                       ("CSV / TXT", "*.csv *.txt"), ("All Files", "*.*")])
        if not fpath:
            return
        pts = read_point_cloud(fpath)
        if fpath not in self.file_paths:
            self.file_paths.append(fpath)
            self.combo_file.config(values=[os.path.basename(f) for f in self.file_paths])
        self.clouds_dict[fpath] = pts
        self.current_fname = fpath
        self.combo_file.set(os.path.basename(fpath))
        self._load_and_process(pts)

    # -------------------------------------------------------------- xuất
    def _export_png(self):
        base = os.path.splitext(self.current_fname)[0]
        out_f = base + "_BocTach_TietDien.png"
        try:
            self.fig.savefig(out_f, dpi=150, facecolor=self.fig.get_facecolor())
            messagebox.showinfo("Thành công", "Đã xuất ảnh:\n%s" % out_f)
        except Exception as e:
            messagebox.showerror("Lỗi", "Không lưu được ảnh:\n%s" % e)

    def _export_excel(self):
        base = os.path.splitext(self.current_fname)[0]
        out_f = base + "_BocTach_TietDien.xlsx"
        try:
            wb = openpyxl.Workbook()
            thin = Side(style="thin", color="B0B7C3")
            border = Border(left=thin, right=thin, top=thin, bottom=thin)
            head_font = Font(bold=True, color="FFFFFF", size=10)
            head_fill = PatternFill("solid", fgColor="1F4E78")

            def write_head(ws, header):
                ws.append(header)
                for c in range(1, len(header) + 1):
                    cell = ws.cell(row=1, column=c)
                    cell.font = head_font
                    cell.fill = head_fill
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    cell.border = border

            # --- Sheet 1
            ws = wb.active
            ws.title = "Tong_Quan"
            ax, d, sm = self.axis_info, self.design, self.summary or {}
            rows = [
                ("Hạng mục", "Giá trị"),
                ("File dữ liệu", os.path.basename(self.current_fname)),
                ("Chế độ", ax.get("mode_label", "Hầm dọc")),
                ("Trục phân tích", ax.get("axis_note", "")),
                ("%s (m)" % ax["s_name"], "%.2f → %.2f" % ax["s_bounds"]),
                ("%s (m)" % ax["u_name"], "%.2f → %.2f" % ax["u_bounds"]),
                ("%s (m)" % ax["v_name"], "%.2f → %.2f" % ax["v_bounds"]),
                ("Nguồn tiết diện chuẩn",
                 reference_label(d)),
                ("Khoảng tham chiếu thực dùng (m)",
                 "%.3f → %.3f" % tuple(d["s_ref"]) if "s_ref" in d else "Không áp dụng"),
                ("Số điểm tham chiếu", d.get("n_ref")),
                ("Loại tiết diện", d["type"]),
                ("B (m)", round(d["B"], 3)),
                ("H (m)", round(d["H"], 3)),
                ("R (m)", round(d["R"], 3)),
                ("Tim ngang u0 (m)", round(d["u0"], 3)),
                ("Cao độ sàn (m)", round(d["v_f"], 3)),
                ("Tổng số trạm", sm.get("n_total", 0)),
                ("Trạm đạt dung sai", sm.get("n_pass", 0)),
                ("Dung sai lấn (mm)", SEC_UB_TOL * 1000),
                ("Dung sai thừa (mm)", abs(SEC_OB_TOL) * 1000),
                ("Đào thừa quá mức (mm)", abs(SEC_OB_LIMIT) * 1000),
                ("% điểm lấn cho phép", SEC_UB_RATIO_MAX * 100),
            ]
            for r in rows:
                ws.append(list(r))
            for c in range(1, 3):
                for r in range(1, ws.max_row + 1):
                    ws.cell(row=r, column=c).border = border
            ws.column_dimensions["A"].width = 34
            ws.column_dimensions["B"].width = 40

            # --- Sheet 2
            ws2 = wb.create_sheet("Cac_Mat")
            write_head(ws2, ["Mặt", "Số điểm", "Điểm lõi", "% tổng", "U từ", "U đến",
                             "S từ", "S đến", "V từ", "V đến", "Diện tích (m2)",
                             "Mô hình", "Phương trình", "RMS (mm)", "Lấn (mm)", "Thừa (mm)"])
            for key in (("Floor", "Left_Wall", "Right_Wall", "Crown_Arch",
                         "End_Front", "End_Back", "Shaft_Wall")
                        if ax["mode_type"] == "shaft" else
                        ("Floor", "Left_Wall", "Right_Wall", "Crown_Arch", "End_Front", "End_Back")):
                s = self.surface_details.get(key)
                if not s:
                    continue
                dev = self.surf_dev.get(key) or {}
                ws2.append([s["name"], s["count"], s["n_core"], round(s["pct"], 1),
                            round(s["u_range"][0], 3), round(s["u_range"][1], 3),
                            round(s["s_range"][0], 3), round(s["s_range"][1], 3),
                            round(s["v_range"][0], 3), round(s["v_range"][1], 3),
                            round(s["area"], 2), s["model"], s["equation"],
                            round(s["rms_mm"], 1),
                            round(self._mm(dev.get("ub")), 1) if dev else "",
                            round(self._mm(dev.get("ob")), 1) if dev else ""])
            widths2 = [22, 10, 10, 8, 8, 8, 8, 8, 8, 8, 12, 10, 42, 10, 10, 10]
            for i, w in enumerate(widths2, 1):
                ws2.column_dimensions[get_column_letter(i)].width = w
            for r in range(1, ws2.max_row + 1):
                for c in range(1, 17):
                    ws2.cell(row=r, column=c).border = border

            # --- Sheet 3
            ws3 = wb.create_sheet("Tiet_Dien_Theo_Tram")
            shaft_xls = ax["mode_type"] == "shaft"
            if shaft_xls:
                head3 = ["Độ sâu Z (m)", "Số điểm", "Bán kính TB (m)", "Rộng Y (m)",
                         "Lấn max (mm)", "Thừa max (mm)", "% điểm lấn", "% điểm thừa",
                         "Lệch R (mm)", "Kết quả"]
            else:
                head3 = ["Trạm S (m)", "Số điểm", "Rộng lọt lòng (m)", "Cao tĩnh không (m)",
                         "Lấn max (mm)", "Thừa max (mm)", "% điểm lấn", "% điểm thừa", "Kết quả"]
            write_head(ws3, head3)
            for r in self.rows:
                if not r.get("ok"):
                    ws3.append([round(r["s"], 2), r["n"]] + ["-"] * (len(head3) - 3) + ["Thiếu dữ liệu"])
                    continue
                if shaft_xls:
                    ws3.append([round(r["s"], 2), r.get("n_used", r["n"]),
                                round(r.get("r_mean", float("nan")), 3)
                                if np.isfinite(r.get("r_mean", np.nan)) else "-",
                                round(r["h_free"], 3) if np.isfinite(r["h_free"]) else "-",
                                round(self._mm(r["ub_max"]), 1), round(self._mm(r["ob_max"]), 1),
                                round(r["ub_ratio"] * 100.0, 1), round(r["ob_ratio"] * 100.0, 1),
                                round(self._mm(r.get("dr", float("nan"))), 1)
                                if np.isfinite(r.get("dr", np.nan)) else "-",
                                "ĐẠT" if r["pass"] else "VƯỢT"])
                else:
                    ws3.append([round(r["s"], 2), r.get("n_used", r["n"]),
                                round(r["w_free"], 3) if np.isfinite(r["w_free"]) else "-",
                                round(r["h_free"], 3) if np.isfinite(r["h_free"]) else "-",
                                round(self._mm(r["ub_max"]), 1), round(self._mm(r["ob_max"]), 1),
                                round(r["ub_ratio"] * 100.0, 1), round(r["ob_ratio"] * 100.0, 1),
                                "ĐẠT" if r["pass"] else "VƯỢT"])
            for i, w in enumerate([14, 10, 16, 14, 13, 13, 12, 12, 13, 14][:len(head3)], 1):
                ws3.column_dimensions[get_column_letter(i)].width = w
            for r in range(1, ws3.max_row + 1):
                for c in range(1, len(head3) + 1):
                    ws3.cell(row=r, column=c).border = border
                if ws3.cell(row=r, column=len(head3)).value == "VƯỢT":
                    for c in range(1, len(head3) + 1):
                        ws3.cell(row=r, column=c).fill = PatternFill("solid", fgColor="FDE2E1")

            wb.save(out_f)
            messagebox.showinfo("Thành công", "Đã xuất báo cáo Excel:\n%s" % out_f)
        except PermissionError:
            messagebox.showerror("Lỗi", "File đang mở trong Excel. Hãy đóng rồi xuất lại:\n%s" % out_f)
        except Exception as e:
            messagebox.showerror("Lỗi", "Không xuất được Excel:\n%s" % e)

    def _on_close(self):
        # Huy job ve lai con treo (neu nguoi dung bam X khi dang keo slider)
        for job in ("_slice_job", "_resize3d_job"):
            jid = getattr(self, job, None)
            if jid is not None:
                try:
                    self.after_cancel(jid)
                except Exception:
                    pass
                setattr(self, job, None)
        plt.close(self.fig)
        self.destroy()
