"""Main surface comparison app, startup pair and report export."""

import json
import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from hamlo.analysis.surface import (
    analyse_surface,
    comparison_distances,
    cycle_comparison,
    recalc_threshold,
    surface_icp_note,
)
from hamlo.config import (
    DATA_DIR,
    SURF_CORE_SPACING,
    SURF_ORDER_NOTE,
    SURF_STARTUP_CONFIG,
    SURF_THRESHOLD_MM,
)
from hamlo.io.dependencies import HAS_PYE57, openpyxl
from hamlo.io.discovery import discover_files_in, get_last_folder
from hamlo.io.point_cloud import read_point_cloud
from hamlo.io.topcon import read_topcon_alg, validate_topcon_e57
from hamlo.ui.section_dialog import DecompositionDialog
from hamlo.ui.shaft_volume_panel import ShaftVolumePanel
from hamlo.ui.surface_plots import SurfaceOverlayDialog
from hamlo.ui.viewer import Fast3DViewer


class SurfaceMonitorApp:
    """Chế độ 2 — quan trắc bề mặt tổng quát (M3C2 rút gọn).

    Không giả định hầm tròn: chỉ cần các lượt quét nằm trong cùng hệ toạ độ (hoặc
    ICP căn được). Kết quả là bản đồ khoảng cách có dấu, các vùng thay đổi và
    bảng Excel tổng quan.
    """

    def __init__(self, root):
        self.root = root
        self.root.title("SO SÁNH HÌNH HỌC BỀ MẶT — LiDAR (M3C2)")
        self.root.geometry("1500x900")
        self.root.configure(bg="#f0f2f5")

        self.data_dir = get_last_folder() or DATA_DIR
        self.file_paths = []
        self.clouds = {}
        self.alg_by_file = {}
        self.load_info = {}
        self.result = None
        self.cur_day = 1
        self.diff_mode = "base"    # "base" = so lượt quét 1; "prev" = liền trước; "pair" = cặp tuỳ chọn
        self.pair_from = 0         # lượt quét gốc khi diff_mode == "pair"
        self.comp = None           # cycle_comparison(): bảng lượt quét + ma trận cặp
        self.scope_note = ""       # "Dùng 3/50 file trong thư mục" — để báo cáo không hiểu sai phạm vi
        self.total_files = 0
        self._viewer = None
        self._overlays = []
        self._day_map = {}
        self._prev_map = {}

        self.setup_ui()
        if os.path.isfile(SURF_STARTUP_CONFIG):
            self.load_startup_pair()
        else:
            self.auto_load_folder()

    # -- giao diện ---------------------------------------------------------
    def setup_ui(self):
        left = tk.Frame(self.root, width=400, bg="#ffffff", relief=tk.RAISED, bd=2)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=8, pady=8)
        left.pack_propagate(False)

        tk.Label(left, text="QUAN TRẮC BỀ MẶT TỔNG QUÁT (M3C2)", font=("Arial", 12, "bold"),
                 bg="#00695c", fg="white", pady=8).pack(fill=tk.X)

        # 1. dữ liệu
        frm = tk.LabelFrame(left, text="1. Dữ liệu file (File 1 là mốc)",
                            font=("Arial", 9, "bold"), bg="white", padx=6, pady=4)
        frm.pack(fill=tk.X, padx=8, pady=4)

        self.lbl_dir = tk.Label(frm, text="", font=("Consolas", 7), fg="#555555",
                                bg="white", anchor="w", justify="left", wraplength=350)
        self.lbl_dir.pack(fill=tk.X)

        lst_frame = tk.Frame(frm, bg="white")
        lst_frame.pack(fill=tk.X, pady=2)
        sb = tk.Scrollbar(lst_frame, orient=tk.VERTICAL)
        self.listbox_files = tk.Listbox(lst_frame, height=4, font=("Consolas", 8),
                                        selectmode=tk.EXTENDED, bg="#e0f2f1", yscrollcommand=sb.set)
        sb.config(command=self.listbox_files.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox_files.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        row = tk.Frame(frm, bg="white")
        row.pack(fill=tk.X, pady=2)
        tk.Button(row, text="+ Thêm file", font=("Arial", 9), bg="#b2dfdb",
                  command=self.add_files_dialog).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(row, text="Xóa bớt file", font=("Arial", 9, "bold"), bg="#ffcdd2", fg="#b71c1c",
                  command=self.remove_selected).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        alg_row = tk.Frame(frm, bg="white")
        alg_row.pack(fill=tk.X, pady=1)
        self.btn_alg = tk.Button(alg_row, text="Gán ALG / ZIP…", font=("Arial", 8, "bold"),
                                 bg="#b2dfdb", command=self.choose_topcon_alg)
        self.btn_alg_info = tk.Button(alg_row, text="Xem ma trận", font=("Arial", 8),
                                      command=self.show_topcon_alg)
        self.btn_alg_clear = tk.Button(alg_row, text="Giữ tọa độ file", font=("Arial", 8),
                                       command=self.clear_topcon_alg)
        for button in (self.btn_alg, self.btn_alg_info, self.btn_alg_clear):
            button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        self.lbl_alg = tk.Label(frm, bg="white", fg="#004d40", font=("Arial", 8),
                                anchor="w", justify="left", wraplength=355)
        self.lbl_alg.pack(fill=tk.X)
        self.listbox_files.bind("<<ListboxSelect>>", self.update_alg_controls)
        self.update_alg_controls()

        order_row = tk.Frame(frm, bg="white")
        order_row.pack(fill=tk.X, pady=1)
        tk.Button(order_row, text="Đặt làm mốc", font=("Arial", 8, "bold"), bg="#b2dfdb",
                  command=self.set_reference_file).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        # 2. tham số
        frm_p = tk.LabelFrame(left, text="2. Tham số phân tích", font=("Arial", 9, "bold"),
                              bg="white", padx=8, pady=4)
        frm_p.pack(fill=tk.X, padx=8, pady=4)

        self.lbl_thr = tk.Label(frm_p, text="Ngưỡng độ lệch: 50 mm",
                                font=("Arial", 9, "bold"), fg="#c62828", bg="white")
        self.lbl_thr.pack(anchor="w")

        self.slider_thr = tk.Scale(frm_p, from_=10, to=200, resolution=5, orient=tk.HORIZONTAL,
                                   length=340, bg="white", command=self.on_threshold_change)
        self.slider_thr.set(int(SURF_THRESHOLD_MM))
        self.slider_thr.pack(fill=tk.X)

        self.var_icp = tk.BooleanVar(value=True)
        tk.Checkbutton(frm_p, text="Tự căn chỉnh ICP khi lệch (chỉ nhận nếu tốt hơn 10%)",
                       variable=self.var_icp, bg="white", font=("Arial", 8),
                       anchor="w").pack(fill=tk.X)

        self.var_filter_obs = tk.BooleanVar(value=False)
        tk.Checkbutton(frm_p, text="Lọc bỏ vật cản tạm thời (người / thiết bị sàn)",
                       variable=self.var_filter_obs, bg="white", font=("Arial", 8),
                       anchor="w", command=self.on_filter_obs_change).pack(fill=tk.X)

        tk.Button(frm_p, text="PHÂN TÍCH LẠI", font=("Arial", 10, "bold"),
                  bg="#004d40", fg="white", pady=5,
                  command=self.run_analysis).pack(fill=tk.X, pady=4)

        # 3. chọn lượt quét để xem bản đồ
        frm_day = tk.Frame(left, bg="white")
        frm_day.pack(fill=tk.X, padx=8, pady=2)
        tk.Label(frm_day, text="Bản đồ file:", bg="white", font=("Arial", 9)).pack(side=tk.LEFT)
        self.var_day = tk.StringVar(value="")
        self.opt_day = tk.OptionMenu(frm_day, self.var_day, "")
        self.opt_day.config(font=("Arial", 9), bg="white", anchor="w")
        self.opt_day.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 3b. So sánh CẶP BẤT KỲ (File i so File j), không chỉ "so File 1" hay "liền kề".
        # Cùng điểm lõi + cùng pháp tuyến nên chỉ là hiệu hai cột của ma trận dists.
        frm_pair = tk.Frame(left, bg="white")
        frm_pair.pack(fill=tk.X, padx=8, pady=(0, 2))
        tk.Label(frm_pair, text="So cặp:", bg="white",
                 font=("Arial", 9)).pack(side=tk.LEFT)
        self.var_pair_a = tk.StringVar(value="File 1")
        self.var_pair_b = tk.StringVar(value="File 2")
        self.cmb_pair_a = ttk.Combobox(frm_pair, textvariable=self.var_pair_a,
                                       state="readonly", width=6, values=[])
        self.cmb_pair_b = ttk.Combobox(frm_pair, textvariable=self.var_pair_b,
                                       state="readonly", width=6, values=[])
        self.cmb_pair_a.bind("<<ComboboxSelected>>", self._refresh_shaft_volume)
        self.cmb_pair_b.bind("<<ComboboxSelected>>", self._refresh_shaft_volume)
        self.cmb_pair_a.pack(side=tk.LEFT, padx=2)
        tk.Label(frm_pair, text="↔", bg="white").pack(side=tk.LEFT)
        self.cmb_pair_b.pack(side=tk.LEFT, padx=2)
        tk.Button(frm_pair, text="Xem", font=("Arial", 8, "bold"), bg="#455a64",
                  fg="white", padx=6, command=self._show_pair).pack(side=tk.LEFT, padx=4)
        tk.Button(frm_pair, text="Chồng mặt cắt", font=("Arial", 8, "bold"), bg="#00796b",
                  fg="white", padx=6, command=self.open_surface_overlay).pack(side=tk.LEFT, padx=2)
        tk.Button(left, text="THỂ TÍCH LÒNG GIẾNG", font=("Arial", 9, "bold"), bg="#00695c",
                  fg="white", pady=3, command=self.open_shaft_volume).pack(fill=tk.X, padx=8, pady=(2, 2))

        # 4. kết quả: 3 tab — báo cáo chữ, BẢNG TỪNG LƯỢT QUÉT (có cả File 1) và
        # MA TRẬN SO SÁNH CẶP. Bảng file luôn có dòng File 1 (mốc gốc) nên người
        # dùng thấy được mốc so sánh, không chỉ lượt quét cuối.
        frm_res = tk.LabelFrame(left, text="3. Kết quả", font=("Arial", 9, "bold"),
                                bg="white", padx=6, pady=4)
        frm_res.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        nb_res = ttk.Notebook(frm_res)
        nb_res.pack(fill=tk.BOTH, expand=True)
        tab_rep = tk.Frame(nb_res, bg="#f8f9fa")
        tab_cyc = tk.Frame(nb_res, bg="white")
        tab_pair = tk.Frame(nb_res, bg="white")
        nb_res.add(tab_rep, text="Báo cáo")
        nb_res.add(tab_cyc, text="Bảng file")
        nb_res.add(tab_pair, text="So sánh cặp")

        sb_rep = tk.Scrollbar(tab_rep, orient=tk.VERTICAL)
        self.txt_report = tk.Text(tab_rep, height=14, width=44, font=("Consolas", 8),
                                  bg="#f8f9fa", relief=tk.FLAT, yscrollcommand=sb_rep.set)
        sb_rep.config(command=self.txt_report.yview)
        sb_rep.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_report.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        cols_cyc = ("ck", "ok", "khop", "doi", "tv", "p90", "mx", "dprev")
        heads_cyc = ("File", "H.lệ %", "≤T %", ">T %", "TV(mm)", "P90", "Max", "Δ trước")
        w_cyc = (52, 46, 46, 44, 46, 40, 40, 52)
        self.tree_cycles = ttk.Treeview(tab_cyc, columns=cols_cyc, show="headings",
                                        height=8)
        for c, h, w in zip(cols_cyc, heads_cyc, w_cyc):
            self.tree_cycles.heading(c, text=h)
            self.tree_cycles.column(c, width=w, anchor="center")
        self.tree_cycles.tag_configure("base", background="#e2e8f0")
        sb_cyc = tk.Scrollbar(tab_cyc, orient=tk.VERTICAL, command=self.tree_cycles.yview)
        self.tree_cycles.configure(yscrollcommand=sb_cyc.set)
        sb_cyc.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_cycles.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree_cycles.bind("<<TreeviewSelect>>", self._on_cycle_row_select)

        self.tree_pairs = ttk.Treeview(tab_pair, columns=("ck", "c0", "c1"),
                                       show="headings", height=8)
        sb_pair = tk.Scrollbar(tab_pair, orient=tk.VERTICAL, command=self.tree_pairs.yview)
        self.tree_pairs.configure(yscrollcommand=sb_pair.set)
        sb_pair.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_pairs.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 5. trạng thái
        self.lbl_status = tk.Label(left, text="ĐANG KIỂM TRA...", font=("Arial", 9, "bold"),
                                   pady=5, bg="#e0e0e0", wraplength=360)
        self.lbl_status.pack(fill=tk.X, padx=8, pady=4)

        # 6. nút
        row2 = tk.Frame(left, bg="white")
        row2.pack(fill=tk.X, padx=8)
        tk.Button(row2, text="XEM 3D", font=("Arial", 9, "bold"), bg="#e1bee7",
                  command=self.view_3d).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(row2, text="XUẤT EXCEL", font=("Arial", 9, "bold"), bg="#1b5e20", fg="white",
                  command=lambda: self.export_excel(open_after=True)).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        tk.Button(left, text="📐 BÓC TÁCH MẶT & TIẾT DIỆN CHUẨN", font=("Arial", 9, "bold"),
                  bg="#a7f3d0", fg="#065f46", pady=4, command=self.open_surface_decomposition_dialog).pack(fill=tk.X, padx=8, pady=(2, 2))

        # Kết quả thể tích nằm cạnh bản đồ trong cùng cửa sổ chính.
        self.plot_tabs = ttk.Notebook(self.root)
        self.plot_tabs.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=8, pady=8)
        plot_frame = ttk.Frame(self.plot_tabs)
        self.volume_tab = ttk.Frame(self.plot_tabs)
        self.volume_panel = None
        self.plot_tabs.add(plot_frame, text="Bản đồ độ lệch")
        self.plot_tabs.add(self.volume_tab, text="Thể tích lòng giếng")
        self.plot_tabs.bind("<<NotebookTabChanged>>", self._refresh_shaft_volume)

        self.fig = plt.figure(figsize=(10.8, 8.0))
        self.axs = None
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.draw_plots()

    # -- dữ liệu -----------------------------------------------------------
    def load_startup_pair(self):
        """Nạp cặp E57 theo thứ tự mốc–so sánh và kiểm tra ALG trước khi tính."""
        try:
            with open(SURF_STARTUP_CONFIG, encoding="utf-8") as handle:
                files = json.load(handle)
            if not isinstance(files, list) or len(files) != 2:
                raise ValueError("Cấu hình cần đúng hai mục tệp E57 và ALG, đặt tệp mốc trước.")
            paths = [os.path.abspath(os.path.join(DATA_DIR, item["e57"])) for item in files]
            if os.path.normcase(paths[0]) == os.path.normcase(paths[1]):
                raise ValueError("Tệp mốc và tệp so sánh phải khác nhau.")
            if not HAS_PYE57:
                raise RuntimeError("Cần cài thư viện pye57 để đọc hai tệp E57 khởi động.")
            alg_entries = {}
            for path, item in zip(paths, files):
                alg_path = os.path.join(DATA_DIR, item["alg"])
                for source in (path, alg_path):
                    if not os.path.isfile(source):
                        raise FileNotFoundError(f"Không tìm thấy tệp {source}")
                validate_topcon_e57(path)
                alg_entries[path] = read_topcon_alg(alg_path)
        except Exception as exc:
            self.refresh_listbox()
            self.lbl_status.config(text="CHƯA NẠP ĐƯỢC CẶP KHỞI ĐỘNG", bg="#fff9c4")
            self.txt_report.delete("1.0", tk.END)
            self.txt_report.insert(tk.END,
                                   f"Lỗi cấu hình cặp khởi động:\n{exc}\n\n"
                                   "Bấm '+ Thêm file' để nạp dữ liệu theo cách thủ công.")
            return

        self.data_dir = os.path.dirname(paths[0])
        self.total_files = len(discover_files_in(self.data_dir))
        self.load_paths(paths)
        self.alg_by_file.update({path: alg_entries[path] for path in self.file_paths})
        self._update_scope_note("cặp mặc định khi khởi động")
        self.refresh_listbox()
        if len(self.file_paths) == len(paths):
            self.run_analysis()
        else:
            self.lbl_status.config(text="CHƯA NẠP ĐỦ CẶP KHỞI ĐỘNG", bg="#fff9c4")

    def auto_load_folder(self):
        self.lbl_dir.config(text="Thư mục: " + self.data_dir)
        paths = discover_files_in(self.data_dir)
        if not paths:
            self.refresh_listbox()
            self.draw_plots()
            self.txt_report.delete("1.0", tk.END)
            self.txt_report.insert(tk.END,
                                   "Chưa thấy file .e57/.las/.csv trong thư mục này.\n"
                                   "Bấm '+ Thêm file' để nạp dữ liệu quét.")
            self.lbl_status.config(text="CHƯA CÓ DỮ LIỆU", bg="#e0e0e0")
            return
        # KHÔNG cắt ngầm. Thư mục thật có thể hàng chục file, mỗi file vài triệu
        # điểm (50 file ≈ 3,6 GB nếu nạp hết), nên vẫn phải giới hạn — nhưng phải
        # HỎI và phải GHI LẠI phạm vi, nếu không người dùng tưởng đã so sánh tất cả.
        total = len(paths)
        if total > 3:
            paths = paths[:self._ask_file_count(total)]
        self.total_files = total
        self.load_paths(paths)
        self._update_scope_note()
        self.refresh_listbox()
        if len(self.file_paths) >= 2:
            self.run_analysis()

    def _update_scope_note(self, suffix=""):
        """Ghi lại ĐÚNG phạm vi file đang dùng (để báo cáo không hiểu sai)."""
        total = max(getattr(self, "total_files", 0), len(self.file_paths))
        if not total:
            self.scope_note = ""
            return
        note = "Dùng %d/%d file" % (len(self.file_paths), total)
        if len(self.file_paths) < total:
            note += " trong thư mục"
        if suffix:
            note += " (%s)" % suffix
        self.scope_note = note

    def _ask_file_count(self, total):
        """Hỏi số file cần nạp. Hủy hộp thoại -> mặc định 3 file đầu (an toàn)."""
        try:
            n = simpledialog.askinteger(
                "Phạm vi so sánh",
                "Thư mục có %d file dữ liệu.\n"
                "Nạp bao nhiêu file ĐẦU TIÊN để so sánh?\n"
                "(mỗi file vài triệu điểm — càng nhiều càng chậm)" % total,
                initialvalue=min(3, total), minvalue=2, maxvalue=total,
                parent=self.root)
        except Exception:
            n = None
        if n is None:
            n = min(3, total)
        return int(min(max(2, int(n)), total))

    def load_paths(self, paths):
        added = False
        for p in paths:
            if p in self.clouds:
                continue
            try:
                t0 = time.perf_counter()
                C = read_point_cloud(p)
                self.clouds[p] = C
                self.file_paths.append(p)
                added = True
                self.load_info[p] = (len(C), time.perf_counter() - t0)
            except Exception as e:
                messagebox.showerror("Lỗi đọc file",
                                     "Không đọc được %s:\n%s" % (os.path.basename(p), e))
        if added:
            self._clear_surface_result()
            self.draw_plots()
            self.lbl_status.config(text="ĐÃ ĐỔI DỮ LIỆU · BẤM PHÂN TÍCH LẠI", bg="#fff9c4")
            self.txt_report.delete("1.0", tk.END)
            self.txt_report.insert(tk.END, "Đã nạp thêm file; bấm PHÂN TÍCH LẠI để cập nhật kết quả.")
        self.refresh_listbox()
        self._rebuild_day_menu()

    def selected_alg_file(self):
        selection = self.listbox_files.curselection()
        if len(selection) == 1:
            path = self.file_paths[selection[0]]
            if path.lower().endswith(".e57"):
                return path
        return None

    def update_alg_controls(self, event=None):
        path = self.selected_alg_file()
        entry = self.alg_by_file.get(path)
        self.btn_alg.config(state=tk.NORMAL if path else tk.DISABLED)
        for button in (self.btn_alg_info, self.btn_alg_clear):
            button.config(state=tk.NORMAL if entry else tk.DISABLED)
        if entry:
            note = "Dùng ALG: " + os.path.basename(entry[0].split("!/", 1)[0])
        elif path:
            note = "Giữ tọa độ trong E57. Gán ALG nếu đây là tệp quét cục bộ."
        else:
            note = "Chọn một tệp E57 để gán ma trận Topcon."
        self.lbl_alg.config(text=note)

    def set_topcon_alg(self, path, alg_path):
        if path not in self.clouds:
            raise ValueError("Hãy nạp tệp E57 vào danh sách trước.")
        if alg_path is not None:
            validate_topcon_e57(path)
            entry = read_topcon_alg(alg_path)
            self.alg_by_file[path] = entry
        else:
            self.alg_by_file.pop(path, None)

        index = self.file_paths.index(path)
        self._clear_surface_result()
        self.refresh_listbox()
        self.listbox_files.selection_set(index)
        self.listbox_files.see(index)
        self.update_alg_controls()
        self.lbl_status.config(text="ĐÃ ĐỔI TỌA ĐỘ ĐẦU VÀO · BẤM PHÂN TÍCH LẠI", bg="#fff9c4")
        self.txt_report.delete("1.0", tk.END)
        self.txt_report.insert(tk.END, "Đã cập nhật cách quy chiếu tệp %s.\n"
                               "Bấm PHÂN TÍCH LẠI để cập nhật bản đồ và báo cáo."
                               % os.path.basename(path))
        self.draw_plots()

    def _close_result_windows(self):
        if self._viewer is not None:
            plt.close(self._viewer.fig)
            self._viewer = None
        for overlay in self._overlays:
            if overlay.window.winfo_exists():
                overlay._close()
        self._overlays.clear()

    def _clear_surface_result(self):
        self.result = self.comp = None
        self._close_result_windows()
        for table in (self.tree_cycles, self.tree_pairs):
            for item in table.get_children():
                table.delete(item)

    def set_reference_file(self):
        selection = self.listbox_files.curselection()
        if len(selection) != 1:
            messagebox.showinfo("Chọn tệp mốc", "Chọn một tệp trong danh sách để đặt làm mốc.",
                                parent=self.root)
            return
        index = selection[0]
        if index == 0:
            return
        path = self.file_paths.pop(index)
        self.file_paths.insert(0, path)
        self._clear_surface_result()
        self.refresh_listbox()
        self._rebuild_day_menu()
        self.listbox_files.selection_set(0)
        self.listbox_files.see(0)
        self.update_alg_controls()
        self.lbl_status.config(text="ĐÃ ĐỔI TỆP MỐC · BẤM PHÂN TÍCH LẠI", bg="#fff9c4")
        self.txt_report.delete("1.0", tk.END)
        self.txt_report.insert(tk.END, f"Mốc tham chiếu: {os.path.basename(path)}.\n"
                               "Bấm PHÂN TÍCH LẠI để tính độ lệch theo mốc mới.")
        self.draw_plots()

    def choose_topcon_alg(self):
        path = self.selected_alg_file()
        if path is None:
            return
        selected = filedialog.askopenfilename(
            parent=self.root, initialdir=os.path.dirname(path),
            title="Chọn ALG cho E57 ở tọa độ cục bộ: " + os.path.basename(path),
            filetypes=[("Ma trận Topcon hoặc gói trạm", "*.alg *.zip"),
                       ("Ma trận Topcon", "*.alg"), ("Gói trạm Topcon", "*.zip")])
        if selected:
            try:
                self.set_topcon_alg(path, selected)
            except Exception as exc:
                messagebox.showerror("Lỗi gán Topcon ALG", str(exc), parent=self.root)

    def show_topcon_alg(self):
        path = self.selected_alg_file()
        if path in self.alg_by_file:
            source, matrix = self.alg_by_file[path]
            rows = ["    ".join("%.10g" % value for value in row) for row in matrix]
            messagebox.showinfo("Ma trận Topcon ALG",
                                os.path.basename(path) + "\n" + source + "\n\n"
                                + "\n".join(rows)
                                + "\n\nCột cuối trong ba hàng đầu là tịnh tiến X, Y, Z (m).",
                                parent=self.root)

    def clear_topcon_alg(self):
        path = self.selected_alg_file()
        if path in self.alg_by_file:
            self.set_topcon_alg(path, None)

    def add_files_dialog(self):
        selected = filedialog.askopenfilenames(
            title="Chọn file dữ liệu (.E57 / .LAS / .CSV)",
            initialdir=self.data_dir,
            filetypes=[("LiDAR Point Cloud", "*.e57 *.las *.csv *.txt"),
                       ("E57 (ASTM E2807)", "*.e57"),
                       ("LAS", "*.las"),
                       ("CSV / TXT", "*.csv *.txt"),
                       ("All Files", "*.*")])
        if selected:
            self.load_paths(list(selected))
            self._update_scope_note("nạp thêm thủ công")
            self.refresh_listbox()
            if len(self.file_paths) >= 2:
                self.run_analysis()

    def remove_selected(self):
        sel = self.listbox_files.curselection()
        if not sel:
            messagebox.showinfo("Hướng dẫn", "Vui lòng click chọn ít nhất 1 file trong danh sách để xóa.\n(Có thể giữ phím Ctrl hoặc Shift để chọn nhiều file cùng lúc)")
            return
        if len(self.file_paths) - len(sel) < 1:
            messagebox.showwarning("Cảnh báo", "Không thể xóa hết tất cả các file! Cần giữ lại ít nhất 1 file.")
            return

        # Sắp xếp các chỉ số từ lớn về bé để pop chính xác không bị lệch index
        indices_to_remove = sorted([int(s) for s in sel], reverse=True)
        removed_count = 0
        for idx in indices_to_remove:
            if 0 <= idx < len(self.file_paths):
                p = self.file_paths.pop(idx)
                self.clouds.pop(p, None)
                self.alg_by_file.pop(p, None)
                self.load_info.pop(p, None)
                removed_count += 1

        self._clear_surface_result()
        self.draw_plots()
        self._update_scope_note("đã bớt thủ công")
        self.refresh_listbox()
        self._rebuild_day_menu()

        # KHÔNG chạy run_analysis() tự động để tránh đơ/lag máy
        self.lbl_status.config(text=f"ĐÃ XÓA {removed_count} FILE. BẤM 'PHÂN TÍCH LẠI' ĐỂ TÍNH TOÁN", bg="#fff9c4")
        self.txt_report.delete("1.0", tk.END)
        self.txt_report.insert(tk.END, f"✅ Đã xóa thành công {removed_count} file khỏi danh sách.\n"
                                      f"Hiện còn lại {len(self.file_paths)} file.\n\n"
                                      f"👉 Vui lòng bấm nút [PHÂN TÍCH LẠI] màu xanh đậm bên dưới\n"
                                      f"để tính chênh lệch hình học.")

    def refresh_listbox(self):
        self.listbox_files.delete(0, tk.END)
        for i, fp in enumerate(self.file_paths, 1):
            reference = " [MỐC]" if i == 1 else ""
            n = len(self.clouds.get(fp, []))
            alg_tag = "[ALG] " if fp in self.alg_by_file else ""
            self.listbox_files.insert(tk.END, f"File {i}{reference} · {alg_tag}{os.path.basename(fp)} ({n:,} điểm)")
        self.update_alg_controls()
        self.lbl_dir.config(text="Thư mục: " + self.data_dir
                                 + ("  —  " + self.scope_note if self.scope_note else ""))
        if self.volume_panel is not None:
            self.root.after_idle(self._refresh_shaft_volume)

    def _rebuild_day_menu(self):
        menu = self.opt_day["menu"]
        menu.delete(0, "end")
        self._day_map = {}
        self._prev_map = {}
        if len(self.file_paths) >= 2:
            all_lbl = "Tất cả file (File 1 là mốc)"
            self._day_map[all_lbl] = -1
            menu.add_command(label=all_lbl, command=lambda lb=all_lbl: self.set_day(lb))

            base_lbl = "File 1 (Mốc) — %s" % os.path.basename(self.file_paths[0])
            self._day_map[base_lbl] = 0
            menu.add_command(label=base_lbl, command=lambda lb=base_lbl: self.set_day(lb))

            for k in range(1, len(self.file_paths)):
                label = "File %d (so với File 1) — %s" % (k + 1, os.path.basename(self.file_paths[k]))
                self._day_map[label] = k
                menu.add_command(label=label, command=lambda lb=label: self.set_day(lb))

            # So sánh LIỀN KỀ: File k so với File k-1. Cần riêng vì "đã đổi bao nhiêu
            # so với lần đo trước" khác "đã đổi bao nhiêu so với mốc".
            for k in range(2, len(self.file_paths)):
                label = ("File %d so với File %d (liền kề) — %s"
                         % (k + 1, k, os.path.basename(self.file_paths[k])))
                self._prev_map[label] = k
                menu.add_command(label=label, command=lambda lb=label: self.set_day(lb))

            self.var_day.set(all_lbl)
            self.cur_day = -1
        elif len(self.file_paths) == 1:
            base_lbl = "File 1 (Mốc) — %s" % os.path.basename(self.file_paths[0])
            self._day_map[base_lbl] = 0
            menu.add_command(label=base_lbl, command=lambda lb=base_lbl: self.set_day(lb))
            self.var_day.set(base_lbl)
            self.cur_day = 0
        else:
            self.var_day.set("")
            self.cur_day = -1
        self.diff_mode = "base"
        self._sync_pair_combos()

    def _sync_pair_combos(self):
        """Cập nhật danh sách lượt quét cho 2 ô chọn cặp."""
        vals = ["File %d" % (k + 1) for k in range(len(self.file_paths))]
        self.cmb_pair_a.config(values=vals)
        self.cmb_pair_b.config(values=vals)
        if vals:
            self.var_pair_a.set(vals[0])
            self.var_pair_b.set(vals[min(1, len(vals) - 1)])

    def _selected_surface_pair(self):
        n = len(self.file_paths)
        if self.result is None or n < 2 or self.result["n_cycle"] != n:
            messagebox.showinfo("Chưa có kết quả",
                                "Hãy bấm PHÂN TÍCH LẠI trước khi so sánh cặp.", parent=self.root)
            return
        a, b = self.cmb_pair_a.current(), self.cmb_pair_b.current()
        if not (0 <= a < n and 0 <= b < n):
            return
        if a == b:
            messagebox.showinfo("Cặp không hợp lệ",
                                "Hãy chọn hai file khác nhau.\n"
                                "Muốn xem hình học một file, chọn ở 'Bản đồ file'.", parent=self.root)
            return
        return (min(a, b), max(a, b))

    def _show_pair(self):
        """Vẽ bản đồ D(b) − D(a), theo thứ tự lượt quét trong danh sách."""
        pair = self._selected_surface_pair()
        if pair is None:
            return
        a, b = pair
        self.diff_mode = "pair"
        self.pair_from = a
        self.cur_day = b
        self.var_day.set("File %d so với File %d (cặp tuỳ chọn)" % (b + 1, a + 1))
        self.draw_plots()
        self.update_report()

    def open_surface_overlay(self):
        pair = self._selected_surface_pair()
        if pair is None:
            return
        clouds, names, notes, stations = [], [], [], []
        for index in pair:
            path = self.file_paths[index]
            day = self.result["days"][index]
            aligned = day["aligned_cloud"]
            clouds.append(self._cloud_before_icp(path) if aligned is None else aligned)
            names.append(f"File {index + 1} · {os.path.basename(path)}")
            alg = self.alg_by_file.get(path)
            source = "tọa độ từ .alg" if alg else "tọa độ trong tệp"
            icp = surface_icp_note(day["icp"]) if index else "mốc gốc"
            notes.append(f"File {index + 1} · {source} · {icp}")
            position = None
            if alg and not np.allclose(alg[1], np.eye(4), rtol=0, atol=1e-9):
                position = alg[1][:3, 3]
                if "icp_transform" in day:
                    rotation, translation = day["icp_transform"]
                    position = rotation @ position + translation
            stations.append(position)
        self._overlays = [dialog for dialog in self._overlays if dialog.window.winfo_exists()]
        dialog = SurfaceOverlayDialog(self.root, clouds, names, notes, self.result, pair, stations=stations)
        self._overlays.append(dialog)
        return dialog

    def open_shaft_volume(self):
        self.plot_tabs.select(self.volume_tab)
        return self._refresh_shaft_volume()

    def _refresh_shaft_volume(self, _event=None):
        if self.plot_tabs.select() != str(self.volume_tab):
            return
        if self.volume_panel is None:
            self.volume_panel = ShaftVolumePanel(self, self.volume_tab)
        a, b = self.cmb_pair_a.current(), self.cmb_pair_b.current()
        pair = (min(a, b), max(a, b)) if 0 <= min(a, b) < max(a, b) < len(self.file_paths) else None
        self.volume_panel.refresh_inputs(pair)
        return self.volume_panel

    def set_day(self, label):
        self.var_day.set(label)
        if label in self._prev_map:
            self.diff_mode = "prev"
            self.cur_day = self._prev_map[label]
        else:
            self.diff_mode = "base"
            self.cur_day = self._day_map.get(label, -1)
        self.draw_plots()
        self.update_report()

    def _fill_cycle_tables(self):
        """Đổ bảng từng lượt quét (có dòng File 1) và ma trận so sánh cặp vào 2 tab."""
        for it in self.tree_cycles.get_children():
            self.tree_cycles.delete(it)
        comp = getattr(self, "comp", None)
        if not comp:
            return
        for row in comp["rows"]:
            vp = row["vs_prev"]
            self.tree_cycles.insert(
                "", "end",
                tags=("base",) if row["i"] == 1 else (),
                values=(row["name"], "%.1f" % row["valid_pct"],
                        "%.1f" % row["match_pct"], "%.1f" % row["changed_pct"],
                        "%.1f" % row["median_abs_mm"], "%.0f" % row["p90_abs_mm"],
                        "%.0f" % row["max_abs_mm"],
                        "-" if not np.isfinite(vp) else "%+.0f" % vp))

        col_ids = ["ck"] + ["c%d" % k for k in range(len(comp["names"]))]
        heads = ["File"] + ["%s (mm)" % nm for nm in comp["names"]]
        self.tree_pairs["columns"] = col_ids
        for c, h in zip(col_ids, heads):
            self.tree_pairs.heading(c, text=h)
            self.tree_pairs.column(c, width=76 if c == "ck" else 58,
                                   anchor="center")
        for it in self.tree_pairs.get_children():
            self.tree_pairs.delete(it)
        for i, nm in enumerate(comp["names"]):
            vals = [nm]
            for j in range(len(comp["names"])):
                val = comp["med"][i, j]
                vals.append("-" if not np.isfinite(val) else "%.0f" % val)
            self.tree_pairs.insert("", "end", values=vals)

    def _on_cycle_row_select(self, event=None):
        """Nhấp một dòng trong bảng lượt quét -> mở đúng bản đồ của lượt quét đó."""
        sel = self.tree_cycles.selection()
        if not sel or self.result is None:
            return
        k = self.tree_cycles.index(sel[0])
        for label, idx in self._day_map.items():
            if idx == k:
                self.var_day.set(label)
                self.diff_mode = "base"
                self.cur_day = k
                self.draw_plots()
                self.update_report()
                return

    # -- phân tích ----------------------------------------------------------
    def on_filter_obs_change(self):
        self.on_threshold_change(self.slider_thr.get())

    def on_threshold_change(self, value):
        thr = float(value)
        self.lbl_thr.config(text="Ngưỡng độ lệch: %d mm" % int(thr))
        if self.result is not None:
            self._close_result_windows()
            filter_obs = bool(self.var_filter_obs.get()) if hasattr(self, "var_filter_obs") else False
            recalc_threshold(self.result, thr, filter_obstacles=filter_obs)
            self.comp = cycle_comparison(self.result, self.file_paths)
            self._fill_cycle_tables()
            self.draw_plots()
            self.update_report()

    def _cloud_before_icp(self, path, stride=1):
        points = self.clouds[path][::stride]
        alg = self.alg_by_file.get(path)
        if alg is None:
            return points
        _, matrix = alg
        return points @ matrix[:3, :3].T + matrix[:3, 3]

    def run_analysis(self):
        self._clear_surface_result()
        self.draw_plots()
        self.txt_report.delete("1.0", tk.END)
        if len(self.file_paths) < 2:
            self.txt_report.delete("1.0", tk.END)
            self.txt_report.insert(tk.END, "Cần ít nhất 2 file để so sánh.")
            self.lbl_status.config(text="CẦN ÍT NHẤT 2 FILE", bg="#fff9c4", fg="#5d4037")
            return
        self.lbl_status.config(text="ĐANG PHÂN TÍCH...", bg="#fff9c4")
        self.root.update_idletasks()
        t0 = time.perf_counter()
        try:
            clouds = [self._cloud_before_icp(path) for path in self.file_paths]
            reference = self.alg_by_file.get(self.file_paths[0])
            filter_obs = bool(self.var_filter_obs.get()) if hasattr(self, "var_filter_obs") else False
            res = analyse_surface(clouds, threshold_mm=float(self.slider_thr.get()),
                                  use_icp=bool(self.var_icp.get()),
                                  filter_obstacles=filter_obs,
                                  reference_alg=reference[1] if reference else None)
        except Exception as e:
            self.txt_report.insert(tk.END, "Phân tích thất bại; kết quả cũ đã được xóa.\n" + str(e))
            messagebox.showerror("Lỗi phân tích", str(e))
            self.lbl_status.config(text="LỖI PHÂN TÍCH", bg="#d32f2f")
            return
        res["total_elapsed"] = time.perf_counter() - t0
        self.result = res
        self.comp = cycle_comparison(res, self.file_paths)
        self.cur_day = -1
        self.diff_mode = "base"
        labels = list(self._day_map)
        if labels:
            self.var_day.set(labels[0])
        self._fill_cycle_tables()
        self.draw_plots()
        self.update_report()

    def update_report(self):
        res = self.result
        if res is None:
            return
        lines = []
        lines.append("=== CHÊNH LỆCH HÌNH HỌC GIỮA CÁC FILE ===")
        lines.append(SURF_ORDER_NOTE)
        base = self.file_paths[0]
        lines.append("File 1 (MỐC THAM CHIẾU): %s" % os.path.basename(base))
        lines.append("  + Điểm: %s | điểm lõi: %s (lưới 10 cm)"
                     % (f"{len(self.clouds[base]):,}", f"{len(res['cores']):,}"))
        lines.append("  + Độ lệch 0 mm theo quy ước mốc | ngưỡng: %g mm" % res["threshold_mm"])
        if self.alg_by_file:
            lines.append("Nguồn tọa độ trước ICP:")
            for k, path in enumerate(self.file_paths, 1):
                entry = self.alg_by_file.get(path)
                source = "ALG " + entry[0] if entry else "giữ tọa độ trong file"
                lines.append("  File %d · %s: %s" % (k, os.path.basename(path), source))
            if len(self.alg_by_file) < len(self.file_paths):
                lines.append("Kiểm tra các lượt giữ tọa độ file có cùng hệ với lượt dùng ALG.")
        if self.scope_note:
            lines.append("Phạm vi dữ liệu: %s" % self.scope_note)
        lines.append("Thời gian phân tích: %.1f s" % res.get("total_elapsed", res["elapsed"]))
        lines.append("Đang xem bản đồ: %s" % (self.var_day.get() or "(chưa chọn)"))
        lines.append("")
        comp = getattr(self, "comp", None)
        for k in range(1, res["n_cycle"]):
            d = res["days"][k]
            lines.append("File %d (so với File 1): %s" % (k + 1, os.path.basename(self.file_paths[k])))
            lines.append("  + Điểm: %s | hợp lệ: %.1f%%"
                         % (f"{d['n_points']:,}", d["valid_pct"]))
            if d["valid_n"]:
                lines.append("  + Vượt ngưỡng: %s/%s điểm lõi hợp lệ (%.1f%%)"
                             % (f"{d['changed_n']:,}", f"{d['valid_n']:,}", d["changed_pct"]))
                lines.append("  + Lệch: trung vị %.1f mm | p90 %.1f | max %.1f mm"
                             % (d["median_abs_mm"], d["p90_abs_mm"], d["max_abs_mm"]))
            else:
                lines.append("  + Chưa có điểm lõi so sánh hợp lệ.")
            if comp and k < len(comp["rows"]):
                vp = comp["rows"][k]["vs_prev"]
                lines.append("  + So file liền trước trong danh sách: %s (trung vị |Δ|)"
                             % ("-" if not np.isfinite(vp) else "%.1f mm" % vp))
            lines.append("  + " + surface_icp_note(d["icp"]))
            lines.append("")
        zones = res["zones"]
        lines.append("VÙNG VƯỢT NGƯỠNG: %d (10 lớn nhất)" % len(zones))
        for z in zones[:10]:
            per = " / ".join("%.0f" % x for x in z["per_cycle_mean"])
            zt = z.get("zone_type", "")
            tag = " [%s]" % zt if zt else ""
            lines.append("  #%-4d %5.2f m² | max %5.0f mm (File %d)%s"
                         % (z["id"], z["area_m2"], z["max_abs_mm"], z["worst_day"], tag))
            lines.append("        tâm (%.1f, %.1f, %.1f) m | TB File 2..%d: %s mm"
                         % (z["centroid"][0], z["centroid"][1], z["centroid"][2],
                            res["n_cycle"], per))
        lines.append("")
        if comp and len(comp["names"]) >= 2:
            lines.append("SO SÁNH CẶP — trung vị |D(i) − D(j)| tại cùng điểm lõi:")
            for i in range(len(comp["names"])):
                for j in range(i + 1, len(comp["names"])):
                    mv, pv = comp["med"][i, j], comp["p99"][i, j]
                    if not (np.isfinite(mv) and np.isfinite(pv)):
                        continue
                    lines.append("  %s ↔ %s : TV %.1f mm | P99 %.0f mm"
                                 % (comp["names"][i], comp["names"][j], mv, pv))
            lines.append("")
        lines.append("Đánh giá biến dạng cần xác nhận ngày đo, vùng chồng phủ và sai số căn chỉnh trên vùng ổn định.")
        self.txt_report.delete("1.0", tk.END)
        self.txt_report.insert(tk.END, "\n".join(lines))

        worst = max((d["changed_pct"] for d in res["days"][1:] if d["valid_n"]), default=None)
        missing = sum(d["valid_n"] == 0 for d in res["days"][1:])
        if missing and worst is not None:
            self.lbl_status.config(
                text="KHÔNG ĐỦ DỮ LIỆU: %d file không có lõi hợp lệ;\n"
                     "các file có dữ liệu: tối đa %.1f%% vượt ngưỡng" % (missing, worst),
                bg="#fff9c4", fg="#5d4037")
        elif worst is None:
            self.lbl_status.config(text="CHƯA CÓ ĐIỂM LÕI SO SÁNH HỢP LỆ", bg="#fff9c4", fg="#5d4037")
        elif worst >= 30.0:
            self.lbl_status.config(text="CẢNH BÁO: %.0f%% điểm lõi hợp lệ vượt ngưỡng\n"
                                        "cần kiểm tra thực địa" % worst,
                                   bg="#d32f2f", fg="white")
        elif worst >= 10.0:
            self.lbl_status.config(text="THEO DÕI: %.0f%% điểm lõi hợp lệ vượt ngưỡng" % worst,
                                   bg="#f57c00", fg="white")
        else:
            self.lbl_status.config(text="%.1f%% điểm lõi hợp lệ vượt ngưỡng" % worst,
                                   bg="#388e3c", fg="white")

    # -- đồ thị -------------------------------------------------------------
    def _draw_change_bars(self, ax, res, thr):
        """Vẽ cột tỷ lệ thay đổi từ File 1 (gốc = 0%) đến File N."""
        names = ["File 1\n(gốc)"] + ["File %d" % (k + 1) for k in range(1, res["n_cycle"])]
        vals = [0.0] + [res["days"][k]["changed_pct"] if res["days"][k]["valid_n"] else 0.0
                        for k in range(1, res["n_cycle"])]
        cols = ["#90a4ae"] + [
            "#ef5350" if x >= 30 else "#ffa726" if x >= 10 else "#66bb6a"
            for x in vals[1:]
        ]
        bars = ax.bar(names, vals, color=cols)
        for i, (b, x) in enumerate(zip(bars, vals)):
            lbl = "0% (gốc)" if i == 0 else "%.1f%%" % x if res["days"][i]["valid_n"] else "—"
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5,
                    lbl, ha="center", fontsize=7.5)
        ax.set_ylim(0, max(10.0, max(vals) * 1.25 if vals else 10.0))
        ax.set_ylabel("% điểm lõi hợp lệ vượt ngưỡng", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.set_title("Tỷ lệ điểm lõi vượt %d mm so với File 1" % thr,
                     fontsize=9, fontweight="bold")

    def draw_plots(self):
        self.fig.clf()

        res = self.result
        if res is None:
            ax = self.fig.add_subplot(111)
            ax.axis("off")
            hint = "Bấm PHÂN TÍCH LẠI để xem kết quả" if len(self.file_paths) >= 2 else "Chưa có dữ liệu"
            ax.text(0.5, 0.5, hint, ha="center", va="center",
                    fontsize=11, color="#888888")
            self.canvas.draw()
            return

        cores = res["cores"]
        dists = comparison_distances(res)
        thr = res["threshold_mm"]
        n_cycle = res["n_cycle"]

        # Khung nhìn theo hộp bao bền vững của lượt quét gốc (phân vị 1–99 %): dữ
        # liệu quét thật luôn có vài phần trăm điểm lạ vọt xa (qua cửa sổ, phản
        # xạ), để nguyên thì trục Z kéo tới 15 m và phòng chỉ còn một vệt mỏng.
        lo_b, hi_b = res["bounds"]
        x_lo, x_hi = float(lo_b[0]), float(hi_b[0])
        y_lo, y_hi = float(lo_b[1]), float(hi_b[1])
        z_lo, z_hi = float(lo_b[2]), float(hi_b[2])

        # --- Chế độ 1: Tất cả lượt quét song song (File 1 gốc + File 2..N) ---
        if self.cur_day < 0 and n_cycle >= 2:
            if n_cycle <= 5:
                cols_idx = list(range(n_cycle))
            else:
                cols_idx = [0] + list(range(n_cycle - 4, n_cycle))
            ncols = len(cols_idx)

            vals_all = dists[:, 1:]
            ok_all = np.isfinite(vals_all)
            vmax = float(np.percentile(np.abs(vals_all[ok_all]), 98)) if ok_all.any() else 50.0
            vmax = max(10.0, float(np.ceil(vmax / 10.0) * 10.0))

            gs_top = self.fig.add_gridspec(
                2, ncols, top=0.92, bottom=0.36, left=0.15, right=0.87,
                hspace=0.38, wspace=0.20,
            )
            gs_bot = self.fig.add_gridspec(
                1, 2, top=0.27, bottom=0.07, left=0.07, right=0.90,
                wspace=0.25,
            )

            sc_diff = None
            for col_pos, k in enumerate(cols_idx):
                ax_xy = self.fig.add_subplot(gs_top[0, col_pos])
                ax_xz = self.fig.add_subplot(gs_top[1, col_pos])

                if k == 0:
                    z_col = np.clip(cores[:, 2], z_lo, z_hi)
                    sc_elevation = ax_xy.scatter(cores[:, 0], cores[:, 1], c=z_col, s=1.4,
                                                  cmap="viridis", vmin=z_lo, vmax=z_hi, linewidths=0)
                    ax_xy.set_title("File 1 (Mốc gốc)\nMặt bằng X–Y",
                                    fontsize=8.5, fontweight="bold", color="#004d40")

                    ax_xz.scatter(cores[:, 0], cores[:, 2], c=z_col, s=1.4,
                                  cmap=sc_elevation.cmap, norm=sc_elevation.norm, linewidths=0)
                    ax_xz.set_title("File 1 (Mốc gốc)\nMặt đứng X–Z",
                                    fontsize=8.5, fontweight="bold", color="#004d40")
                    cax = self.fig.add_axes([0.028, 0.36, 0.016, 0.56])
                    cb_z = self.fig.colorbar(sc_elevation, cax=cax)
                    cb_z.ax.set_title("Cao độ\nZ (m)", fontsize=8, loc="left", pad=6)
                    cb_z.ax.tick_params(labelsize=7)
                else:
                    # Nền xám = bề mặt mốc gốc, để vùng lệch ~0 vẫn thấy hình học.
                    ax_xy.scatter(cores[:, 0], cores[:, 1], c="#e2e8f0", s=1.0,
                                  linewidths=0, zorder=0)
                    ax_xz.scatter(cores[:, 0], cores[:, 2], c="#e2e8f0", s=1.0,
                                  linewidths=0, zorder=0)
                    v = dists[:, k]
                    ok = np.isfinite(v)
                    cvals = np.clip(v, -vmax, vmax)
                    dinfo = res["days"][k]
                    sc_diff = ax_xy.scatter(
                        cores[ok, 0], cores[ok, 1], c=cvals[ok], s=1.4,
                        cmap="RdBu_r", vmin=-vmax, vmax=vmax, linewidths=0,
                    )
                    tv = "TV %.0f mm" % dinfo["median_abs_mm"] if ok.any() else "không đủ giao phủ"
                    ax_xy.set_title(
                        "File %d so với File 1\nMặt bằng (%s)" % (k + 1, tv),
                        fontsize=8.5, fontweight="bold",
                    )

                    ax_xz.scatter(
                        cores[ok, 0], cores[ok, 2], c=cvals[ok], s=1.4,
                        cmap="RdBu_r", vmin=-vmax, vmax=vmax, linewidths=0,
                    )
                    changed = "vượt ngưỡng %.1f%%" % dinfo["changed_pct"] if ok.any() else "không đủ giao phủ"
                    ax_xz.set_title(
                        "File %d so với File 1\nMặt đứng (%s)" % (k + 1, changed),
                        fontsize=8.5, fontweight="bold",
                    )

                ax_xy.set_xlim(x_lo, x_hi)
                ax_xy.set_ylim(y_lo, y_hi)
                ax_xy.set_aspect("equal", adjustable="box")
                ax_xy.set_xlabel("X (m)", fontsize=7)
                if col_pos == 0:
                    ax_xy.set_ylabel("Y (m)", fontsize=7)
                ax_xy.tick_params(labelsize=6.5)

                ax_xz.set_xlim(x_lo, x_hi)
                ax_xz.set_ylim(z_lo, z_hi)
                ax_xz.set_aspect("equal", adjustable="box")
                ax_xz.set_xlabel("X (m)", fontsize=7)
                if col_pos == 0:
                    ax_xz.set_ylabel("Z (m)", fontsize=7)
                ax_xz.tick_params(labelsize=6.5)

            if sc_diff is not None:
                cax = self.fig.add_axes([0.89, 0.36, 0.015, 0.56])
                cb = self.fig.colorbar(sc_diff, cax=cax)
                cb.set_label("Độ lệch Δ (mm) · + vào trong / − ra ngoài", fontsize=7.5)
                cb.ax.tick_params(labelsize=6.5)

            # Hàng dưới trái: phân bố độ lệch chồng tất cả lượt quét
            ax_hist = self.fig.add_subplot(gs_bot[0, 0])
            pal = ["#ff9800", "#1976d2", "#7b1fa2", "#00897b", "#c2185b"]
            has_hist = False
            for k in range(1, n_cycle):
                v = dists[:, k]
                ok = np.isfinite(v)
                a = np.abs(v[ok])
                if a.size:
                    has_hist = True
                    med = res["days"][k]["median_abs_mm"]
                    ax_hist.hist(
                        np.clip(a, 0, vmax * 2), bins=60, histtype="step", lw=1.6,
                        color=pal[(k - 1) % len(pal)],
                        label="File %d so với File 1 (TV %.1f mm)" % (k + 1, med),
                    )
            if has_hist:
                ax_hist.set_yscale("log")
            ax_hist.axvline(thr, color="#d32f2f", ls="--", lw=1.2, label="ngưỡng %d mm" % thr)
            ax_hist.set_xlabel("|lệch| (mm)", fontsize=8)
            ax_hist.set_ylabel("số điểm lõi", fontsize=8)
            ax_hist.tick_params(labelsize=7)
            ax_hist.set_title("Phân bố độ lệch theo file",
                              fontsize=9, fontweight="bold")
            ax_hist.legend(fontsize=6.5, loc="upper right")

            # Hàng dưới phải: tỷ lệ thay đổi gồm cả File 1 (0%)
            ax_bar = self.fig.add_subplot(gs_bot[0, 1])
            self._draw_change_bars(ax_bar, res, thr)

            self.canvas.draw_idle()
            return

        # --- Chế độ 2: Xem phóng to 1 lượt quét cụ thể (File 1 gốc hoặc File k vs File 1) ---
        gs = self.fig.add_gridspec(
            2, 2, left=0.07, right=0.91, top=0.93, bottom=0.07,
            hspace=0.35, wspace=0.26,
        )
        ax_xy = self.fig.add_subplot(gs[0, 0])
        ax_xz = self.fig.add_subplot(gs[0, 1])
        ax_hist = self.fig.add_subplot(gs[1, 0])
        ax_bar = self.fig.add_subplot(gs[1, 1])

        if self.cur_day == 0:
            z_col = np.clip(cores[:, 2], z_lo, z_hi)
            sc = ax_xy.scatter(cores[:, 0], cores[:, 1], c=z_col, s=2.0,
                               cmap="viridis", vmin=z_lo, vmax=z_hi, linewidths=0)
            ax_xy.set_title("Mặt bằng — File 1 (Mốc tham chiếu)", fontsize=9, fontweight="bold")

            ax_xz.scatter(cores[:, 0], cores[:, 2], c=z_col, s=2.0,
                          cmap=sc.cmap, norm=sc.norm, linewidths=0)
            ax_xz.set_title("Mặt đứng (nhìn theo Y) — File 1 (Mốc)",
                            fontsize=9, fontweight="bold")
            cb = self.fig.colorbar(sc, ax=[ax_xy, ax_xz], fraction=0.045, pad=0.03)
            cb.set_label("Cao độ Z (m)", fontsize=7)
            cb.ax.tick_params(labelsize=6)

            # Không vẽ trên z_col đã clip: mọi điểm ngoài hộp bao dồn vào bin cuối
            # và tạo cột giả cao ở mép. Lọc bỏ (không clip) rồi mới vẽ.
            z_in = cores[:, 2]
            z_in = z_in[(z_in >= z_lo) & (z_in <= z_hi)]
            ax_hist.hist(z_in if z_in.size else cores[:, 2], bins=50, color="#00695c")
            ax_hist.set_xlabel("Cao độ Z (m)", fontsize=8)
            ax_hist.set_ylabel("số điểm lõi", fontsize=8)
            ax_hist.tick_params(labelsize=7)
            ax_hist.set_title("Phân bố cao độ điểm lõi — File 1", fontsize=9, fontweight="bold")
        else:
            idx = max(1, min(self.cur_day, n_cycle - 1))
            # "Liền kề": so lượt quét k với lượt quét k-1 thay vì với mốc. Dùng đúng
            # điểm lõi + pháp tuyến của lượt quét 1 nên hiệu hai trường khoảng cách
            # là dịch chuyển tương đối giữa hai lần đo liền nhau.
            adjacent = (getattr(self, "diff_mode", "base") == "prev" and idx > 1)
            is_pair = (getattr(self, "diff_mode", "") == "pair"
                       and 0 <= getattr(self, "pair_from", 0) < idx)
            if is_pair:
                a = self.pair_from
                v = dists[:, idx] - dists[:, a]
                pair_txt = "File %d so với File %d (cặp tuỳ chọn)" % (idx + 1, a + 1)
            elif adjacent:
                v = dists[:, idx] - dists[:, idx - 1]
                pair_txt = "File %d so với File %d (liền kề)" % (idx + 1, idx)
            else:
                v = dists[:, idx]
                pair_txt = "File %d so với File 1" % (idx + 1)
            ok = np.isfinite(v)
            vmax = float(np.percentile(np.abs(v[ok]), 98)) if ok.any() else 50.0
            vmax = max(10.0, float(np.ceil(vmax / 10.0) * 10.0))
            cvals = np.clip(v, -vmax, vmax)
            a = np.abs(v[ok])
            summary = ("TV %.1f mm | vượt ngưỡng %.1f%%"
                       % (float(np.median(a)), float(np.mean(a > thr) * 100.0))
                       if a.size else "Không đủ giao phủ để so sánh")

            # Nền xám = toàn bộ bề mặt mốc gốc, để chỗ lệch ~0 (màu trắng) vẫn
            # thấy hình học -> trả lời được "khác nhau Ở ĐÂU", không chỉ "bao nhiêu".
            ax_xy.scatter(cores[:, 0], cores[:, 1], c="#cbd5e1", s=1.6,
                          alpha=0.55, linewidths=0, zorder=0)
            ax_xz.scatter(cores[:, 0], cores[:, 2], c="#cbd5e1", s=1.6,
                          alpha=0.55, linewidths=0, zorder=0)

            sc = ax_xy.scatter(cores[ok, 0], cores[ok, 1], c=cvals[ok], s=2.0,
                               cmap="RdBu_r", vmin=-vmax, vmax=vmax, linewidths=0,
                               zorder=2)
            ax_xy.set_title("Mặt bằng — %s\n%s" % (pair_txt, summary),
                            fontsize=8.5, fontweight="bold")

            ax_xz.scatter(cores[ok, 0], cores[ok, 2], c=cvals[ok], s=2.0,
                          cmap=sc.cmap, norm=sc.norm, linewidths=0)
            ax_xz.set_title("Mặt đứng (nhìn theo Y) — %s" % pair_txt,
                            fontsize=8.5, fontweight="bold")
            cb = self.fig.colorbar(sc, ax=[ax_xy, ax_xz], fraction=0.045, pad=0.03)
            cb.set_label("Độ lệch Δ (mm) · + vào trong / − ra ngoài", fontsize=7)
            cb.ax.tick_params(labelsize=6)

            if a.size:
                ax_hist.hist(np.clip(a, 0, vmax * 2), bins=60, color="#26a69a")
                ax_hist.set_yscale("log")
            ax_hist.axvline(thr, color="#d32f2f", ls="--", lw=1.2, label="ngưỡng %d mm" % thr)
            ax_hist.set_xlabel("|lệch| (mm)", fontsize=8)
            ax_hist.set_ylabel("số điểm lõi", fontsize=8)
            ax_hist.tick_params(labelsize=7)
            ax_hist.set_title("Phân bố độ lệch — %s" % pair_txt,
                              fontsize=9, fontweight="bold")
            ax_hist.legend(fontsize=7)

        ax_xy.set_xlim(x_lo, x_hi)
        ax_xy.set_ylim(y_lo, y_hi)
        ax_xy.set_aspect("equal", adjustable="box")
        ax_xy.set_xlabel("X (m)", fontsize=8)
        ax_xy.set_ylabel("Y (m)", fontsize=8)
        ax_xy.tick_params(labelsize=7)

        ax_xz.set_xlim(x_lo, x_hi)
        ax_xz.set_ylim(z_lo, z_hi)
        ax_xz.set_aspect("equal", adjustable="box")
        ax_xz.set_xlabel("X (m)", fontsize=8)
        ax_xz.set_ylabel("Z (m)", fontsize=8)
        ax_xz.tick_params(labelsize=7)

        self._draw_change_bars(ax_bar, res, thr)

        self.canvas.draw_idle()

    # -- 3D ------------------------------------------------------------------
    def view_3d(self):
        if self.result is None:
            self.run_analysis()
            if self.result is None:
                return
        res = self.result
        cores = res["cores"]
        dists = comparison_distances(res)
        vals = dists[:, 1:]
        okv = np.isfinite(vals)
        vmax = float(np.percentile(np.abs(vals[okv]), 95)) if okv.any() else 50.0
        vmax = max(10.0, float(np.ceil(vmax / 10.0) * 10.0))
        lo, hi = res["bounds"]
        in_bounds = np.all((cores >= lo) & (cores <= hi), axis=1)
        budget = max(80_000, 450_000 // len(self.file_paths))
        panels = []
        for k, fp in enumerate(self.file_paths):
            ids = np.flatnonzero(in_bounds & np.isfinite(dists[:, k]))
            if len(ids) > budget:
                ids = np.random.default_rng(11).choice(ids, budget, replace=False)
            points = cores[ids]
            panels.append({
                "title": "%s\n%s điểm lõi hợp lệ" % (os.path.basename(fp), f"{len(ids):,}"),
                "x": points[:, 0], "y": points[:, 1], "z": points[:, 2], "c": dists[ids, k],
            })
        if not any(len(panel["c"]) for panel in panels):
            messagebox.showinfo("Không có dữ liệu", "Không có điểm lõi hợp lệ trong phạm vi hiển thị.")
            return

        self._viewer = Fast3DViewer(
            panels,
            suptitle="SO SÁNH BỀ MẶT %d FILE — trường khoảng cách trên điểm lõi mốc"
                     % len(panels),
            note=("Đỏ = bề mặt lấn vào trong (theo pháp tuyến) · Xanh = lùi ra ngoài · "
                  "Vùng thiếu hoặc bị lọc không vẽ. Mốc bằng 0 theo quy ước. Kéo để xoay · lăn để zoom."),
            cbar_label="Độ lệch (mm)",
            vmin=-vmax, vmax=vmax, cmap="RdBu_r", z_up=True,
            azim=-60.0, elev=22.0,
            axis_labels=("X - Ngang", "Y - Dọc", "Z - Cao"),
        )
        self._viewer.show()

    # -- Excel ---------------------------------------------------------------
    def export_excel(self, open_after=True):
        res = self.result
        if res is None:
            messagebox.showinfo("Chưa có kết quả", "Hãy bấm PHÂN TÍCH trước khi xuất Excel.")
            return
        xlsx_path = os.path.join(DATA_DIR, "BaoCao_BeMat_TongQuat.xlsx")

        head_fill = PatternFill("solid", fgColor="00695C")
        head_font = Font(bold=True, color="FFFFFF", size=10)
        thin = Side(style="thin", color="B7B7B7")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
        warn_fill = PatternFill("solid", fgColor="FFCDD2")
        watch_fill = PatternFill("solid", fgColor="FFE0B2")
        ok_fill = PatternFill("solid", fgColor="C8E6C9")

        wb = openpyxl.Workbook()

        # --- Sheet 1: tổng quan ---
        ws = wb.active
        ws.title = "Tong_Quan"
        headers = ["STT", "File", "Tên file", "Số điểm", "Hợp lệ (%)",
                   "Trong ngưỡng (%)", "Lệch trung vị (mm)", "Lệch p90 (mm)",
                   "Lệch max (mm)", "Diện tích ô vượt ngưỡng ước tính (m²)", "Số vùng", "Căn chỉnh",
                   "Δ so file liền trước (mm)", "Điểm lõi hợp lệ vượt ngưỡng (%)"]
        for j, h in enumerate(headers, 1):
            c = ws.cell(row=1, column=j, value=h)
            c.fill = head_fill
            c.font = head_font
            c.alignment = centre
            c.border = border

        comp = getattr(self, "comp", None) or cycle_comparison(res, self.file_paths)
        for k in range(res["n_cycle"]):
            d = res["days"][k]
            if k == 0:
                row = [1, "File 1", os.path.basename(self.file_paths[0]), d["n_points"],
                       100.0, 100.0, 0.0, 0.0, 0.0, 0.0, 0, "mốc tham chiếu"]
            else:
                has_measurement = d["valid_n"] > 0
                row = [k + 1, "File %d" % (k + 1), os.path.basename(self.file_paths[k]),
                       d["n_points"], d.get("valid_pct", 0.0),
                       d["match_pct"] if has_measurement else None,
                       d["median_abs_mm"] if has_measurement else None,
                       d["p90_abs_mm"] if has_measurement else None,
                       d["max_abs_mm"] if has_measurement else None,
                       d["changed_n"] * SURF_CORE_SPACING ** 2 if has_measurement else None,
                       len(res["zones"]), surface_icp_note(d["icp"])]
            vp = comp["rows"][k]["vs_prev"]
            row.append(round(float(vp), 2) if np.isfinite(vp) else None)
            row.append(0.0 if k == 0 else d["changed_pct"] if d["valid_n"] else None)
            for j, val in enumerate(row, 1):
                c = ws.cell(row=k + 2, column=j, value=val)
                c.border = border
                c.alignment = centre
                if j in (7, 8, 9):
                    c.number_format = "0.0"
                elif j in (5, 6):
                    c.number_format = "0.0"
                elif j == 10:
                    c.number_format = "0.00"
                elif j in (13, 14):
                    c.number_format = "0.0"

        for j, w in enumerate([6, 11, 34, 12, 11, 13, 16, 13, 13, 22, 9, 40, 18, 20], 1):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.freeze_panes = "A2"
        # Ghi rõ phạm vi đã so sánh: tránh hiểu nhầm là đã xử lý toàn bộ thư mục.
        ws.cell(row=2 + res["n_cycle"] + 2, column=1,
                value="Phạm vi dữ liệu: " + (getattr(self, "scope_note", "") or "không xác định")
                ).font = Font(italic=True, color="7F7F7F")
        ws.cell(row=res["n_cycle"] + 5, column=1, value=SURF_ORDER_NOTE
                ).font = Font(italic=True, color="7F7F7F")

        ws.cell(row=res["n_cycle"] + 6, column=1,
                value="Ô trống ở chỉ số đo: không có điểm lõi hợp lệ để tính hoặc chưa có file liền trước."
                ).font = Font(italic=True, color="7F7F7F")

        # --- Sheet 2: vùng thay đổi ---
        ws2 = wb.create_sheet("Vung_Thay_Doi")
        h2 = ["STT", "X tâm (m)", "Y tâm (m)", "Z tâm (m)", "Rộng X (m)", "Rộng Y (m)",
              "Cao Z (m)", "Số điểm lõi", "Diện tích ô ước tính (m²)", "Lệch max (mm)",
              "File lệch max", "Phân loại đối tượng"]
        h2 += ["TB File %d (mm)" % (k + 1) for k in range(1, res["n_cycle"])]
        h2 += ["Mức"]
        for j, h in enumerate(h2, 1):
            c = ws2.cell(row=1, column=j, value=h)
            c.fill = head_fill
            c.font = head_font
            c.alignment = centre
            c.border = border

        for i, z in enumerate(res["zones"], 2):
            row = [i - 1, z["centroid"][0], z["centroid"][1], z["centroid"][2],
                   z["size"][0], z["size"][1], z["size"][2], z["n"], z["area_m2"],
                   z["max_abs_mm"], z["worst_day"], z.get("zone_type", "VÙNG VÁCH CẦN KIỂM TRA")]
            row += [float(x) if np.isfinite(x) else None for x in z["per_cycle_mean"]]
            lvl = "LỚN" if z["max_abs_mm"] >= 200 else "TRUNG BÌNH" if z["max_abs_mm"] >= 100 else "NHỎ"
            row += [lvl]
            for j, val in enumerate(row, 1):
                c = ws2.cell(row=i, column=j, value=val)
                c.border = border
                c.alignment = centre
                if j in (2, 3, 4, 5, 6, 7):
                    c.number_format = "0.00"
                elif j == 9:
                    c.number_format = "0.00"
                elif j == 10:
                    c.number_format = "0.0"
                elif j >= 12:
                    c.number_format = "0.0"
                if j == len(h2):
                    c.fill = (warn_fill if lvl == "LỚN" else
                              watch_fill if lvl == "TRUNG BÌNH" else ok_fill)
                    c.font = Font(bold=True)

        for j in range(1, len(h2) + 1):
            ws2.column_dimensions[get_column_letter(j)].width = 13 if j > 1 else 6
        ws2.freeze_panes = "A2"

        # --- Sheet: ma trận so sánh CẶP giữa mọi lượt quét (có cả File 1) ---
        # Bản cũ chỉ có "so với File 1" nên không trả lời được "File 3 khác File 2 ở đâu".
        # Ma trận này đo tại cùng điểm lõi / cùng pháp tuyến nên hiệu hai trường
        # khoảng cách chính là dịch chuyển tương đối giữa hai lượt quét.
        wsp = wb.create_sheet("So_Sanh_Cap")
        names_cmp = comp["names"]
        n_cmp = len(names_cmp)

        def _write_matrix(top, title, mat, note):
            cell = wsp.cell(row=top, column=1, value=title)
            cell.font = Font(bold=True, size=11)
            wsp.cell(row=top + 1, column=1, value=note).font = Font(italic=True, size=9)
            wsp.cell(row=top + 2, column=1, value="Từ \\ Đến").border = border
            wsp.cell(row=top + 2, column=1).font = head_font
            wsp.cell(row=top + 2, column=1).fill = head_fill
            for j, nm in enumerate(names_cmp, 2):
                c = wsp.cell(row=top + 2, column=j, value=nm)
                c.fill = head_fill
                c.font = head_font
                c.alignment = centre
                c.border = border
            for i, nm in enumerate(names_cmp):
                c = wsp.cell(row=top + 3 + i, column=1, value=nm)
                c.fill = head_fill
                c.font = head_font
                c.alignment = centre
                c.border = border
                for j in range(n_cmp):
                    val = mat[i, j]
                    c = wsp.cell(row=top + 3 + i, column=j + 2,
                                 value=None if not np.isfinite(val) else round(float(val), 1))
                    c.alignment = centre
                    c.border = border
                    c.number_format = "0.0"
                    if i != j and np.isfinite(val) and val > res["threshold_mm"]:
                        c.fill = warn_fill if val >= 2 * res["threshold_mm"] else watch_fill

        _write_matrix(1, "TRUNG VỊ |lệch| giữa hai file (mm)",
                      comp["med"], "(đo tại cùng điểm lõi, cùng pháp tuyến)")
        _write_matrix(n_cmp + 6, "PHÂN VỊ 99 |lệch| giữa hai file (mm)",
                      comp["p99"], "(đuôi 1% — dùng để thấy điểm xấu nhất)")
        for j in range(1, n_cmp + 2):
            wsp.column_dimensions[get_column_letter(j)].width = 12
        wsp.column_dimensions["A"].width = 14

        # --- Sheet 3: lưới mặt bằng cho mọi lượt quét File 2..N (max |lệch| mỗi ô 0.25 m) ---
        ws3 = wb.create_sheet("Luoi_Mat_Bang")
        cores = res["cores"]
        dists = comparison_distances(res)
        step = 0.25
        x0, y0 = cores[:, 0].min(), cores[:, 1].min()
        nx = int(np.ceil((cores[:, 0].max() - x0) / step)) + 1
        ny = int(np.ceil((cores[:, 1].max() - y0) / step)) + 1

        row_cur = 1
        for k in range(1, res["n_cycle"]):
            v = np.abs(dists[:, k])
            ok = np.isfinite(v)
            grid = np.full((ny, nx), -np.inf)
            if ok.any():
                ix = np.clip(((cores[ok, 0] - x0) / step).astype(int), 0, nx - 1)
                iy = np.clip(((cores[ok, 1] - y0) / step).astype(int), 0, ny - 1)
                np.maximum.at(grid, (iy, ix), v[ok])
            grid[~np.isfinite(grid)] = np.nan

            ws3.cell(row=row_cur, column=1,
                     value="Max |lệch| (mm) — File %d so với File 1 — ô 0.25 m" % (k + 1)
                     ).font = Font(bold=True, size=11)
            ws3.cell(row=row_cur + 1, column=1, value="Y \\ X").font = Font(bold=True)
            for jx in range(nx):
                c = ws3.cell(row=row_cur + 1, column=jx + 2, value=round(x0 + jx * step, 2))
                c.font = Font(bold=True)
                c.alignment = centre
            for jy in range(ny):
                ws3.cell(row=row_cur + 2 + jy, column=1,
                         value=round(y0 + jy * step, 2)).font = Font(bold=True)
                for jx in range(nx):
                    val = grid[jy, jx]
                    c = ws3.cell(row=row_cur + 2 + jy, column=jx + 2,
                                 value=None if not np.isfinite(val) else round(float(val), 1))
                    c.alignment = centre
                    if np.isfinite(val) and val > res["threshold_mm"]:
                        c.fill = warn_fill if val >= 2 * res["threshold_mm"] else watch_fill
            row_cur += ny + 4

        if self.alg_by_file:
            ws_alg = wb.create_sheet("Thong_Tin_ALG")
            ws_alg.append(["File", "Tên tệp E57", "Nguồn tọa độ trước ICP", "Hàng ma trận",
                           "Cột 1", "Cột 2", "Cột 3", "Cột 4 (m)"])
            for cell in ws_alg[1]:
                cell.fill = head_fill
                cell.font = head_font
                cell.alignment = centre
            for k, path in enumerate(self.file_paths, 1):
                entry = self.alg_by_file.get(path)
                if entry:
                    source, matrix = entry
                    for i, row in enumerate(matrix, 1):
                        ws_alg.append(["File %d" % k, os.path.basename(path), source, i, *map(float, row)])
                else:
                    ws_alg.append(["File %d" % k, os.path.basename(path), "Giữ tọa độ trong file"])
            for column, width in zip("ABCDEFGH", (10, 33, 77, 14, 15, 15, 15, 15)):
                ws_alg.column_dimensions[column].width = width
            ws_alg.freeze_panes = "A2"

        try:
            wb.save(xlsx_path)
        except PermissionError:
            messagebox.showerror("Lỗi xuất Excel", "File đang mở trong Excel hoặc không có quyền ghi.\n"
                                 "Hãy đóng file/kiểm tra thư mục rồi xuất lại:\n" + xlsx_path)
            return
        except OSError as exc:
            messagebox.showerror("Lỗi xuất Excel", "Không ghi được báo cáo:\n" + str(exc))
            return
        if open_after:
            messagebox.showinfo("Xuất Excel thành công",
                                "Đã xuất báo cáo bề mặt:\n%s" % xlsx_path)
            try:
                os.startfile(xlsx_path)
            except Exception:
                pass

    # -- chuyển chế độ -------------------------------------------------------
    def open_surface_decomposition_dialog(self):
        """Mở cửa sổ Hồi quy 3D bóc tách 4 mặt kết cấu & Khớp tiết diện chuẩn."""
        if not self.file_paths:
            messagebox.showwarning("Cảnh báo", "Chưa có file dữ liệu nào được nạp!")
            return
        sel = self.listbox_files.curselection()
        cur_file = self.file_paths[sel[0]] if sel else self.file_paths[0]
        pts = self.clouds.get(cur_file)
        if pts is None:
            pts = read_point_cloud(cur_file)
            self.clouds[cur_file] = pts
        DecompositionDialog(self.root, pts, cur_file, self.file_paths, self.clouds)
