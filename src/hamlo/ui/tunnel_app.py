"""Legacy horizontal tunnel analysis window."""

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from hamlo.io.dependencies import openpyxl
from openpyxl.styles import Alignment
from openpyxl.styles import Border
from openpyxl.styles import Font
from openpyxl.styles import PatternFill
from openpyxl.styles import Side
from openpyxl.utils import get_column_letter
from tkinter import filedialog
from tkinter import messagebox
import glob
import laspy
import matplotlib.cm as cm
import matplotlib.pyplot as plt
import numpy as np
import os
import re
import tkinter as tk
from hamlo.analysis.tunnel import (
    build_radius_grid,
    register_ransac,
    robust_peak,
    robust_peak_grid,
)
from hamlo.config import DATA_DIR, INPUT_EXTS, R0, STD_THETA, Z_LEVELS
from hamlo.geometry.axes import evaluate_tunnel_data
from hamlo.io.point_cloud import read_point_cloud
from hamlo.ui.section_dialog import DecompositionDialog
from hamlo.ui.viewer import Fast3DViewer



class MultiDayTunnelApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PHẦN MỀM QUAN TRẮC HẦM LÒ ĐA CHU KỲ & XUẤT BÁO CÁO EXCEL CHUẨN (.XLSX)")
        self.root.geometry("1460x860")
        self.root.configure(bg="#f0f2f5")

        self.file_paths = []
        self.point_clouds = {}
        self.global_shifts = {}
        self.clean_grids = {}  # Lưu ma trận bán kính đã lọc nhiễu 2 chiều (Z, Theta)
        self.reg_quality = {}  # (tỉ lệ inlier, số điểm vùng neo) của bước đăng ký RANSAC
        self.data_quality = {}  # kết quả evaluate_tunnel_data(): dữ liệu có giống hầm tròn không
        self.switch_to = None   # đặt = "be_mat" để main() mở lại ở chế độ bề mặt tổng quát

        self.setup_ui()
        self.auto_load_folder()

    def setup_ui(self):
        ctrl_frame = tk.Frame(self.root, width=365, bg="#ffffff", relief=tk.RAISED, bd=2)
        ctrl_frame.pack(side=tk.LEFT, fill=tk.Y, padx=8, pady=8)
        ctrl_frame.pack_propagate(False)

        tk.Label(ctrl_frame, text="QUẢN LÝ DỮ LIỆU & XUẤT EXCEL", font=("Arial", 12, "bold"),
                 bg="#1565c0", fg="white", pady=8).pack(fill=tk.X)

        # 1. Quản lý danh sách file ngày đo
        frm_files = tk.LabelFrame(ctrl_frame, text="1. Danh sách file ngày đo (File 1 là Mốc Gốc)",
                                  font=("Arial", 9, "bold"), bg="white", padx=6, pady=4)
        frm_files.pack(fill=tk.X, padx=8, pady=4)

        self.listbox_files = tk.Listbox(frm_files, height=5, font=("Consolas", 9), selectmode=tk.EXTENDED, bg="#f1f8e9")
        self.listbox_files.pack(fill=tk.X, pady=2)

        btn_row1 = tk.Frame(frm_files, bg="white")
        btn_row1.pack(fill=tk.X, pady=2)
        tk.Button(btn_row1, text="+ Thêm file (.LAS/.E57/.CSV)", font=("Arial", 9, "bold"), bg="#bbdefb",
                  command=self.add_files_dialog).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(btn_row1, text="Xem 3D tất cả ngày", font=("Arial", 9), bg="#e1bee7",
                  command=self.view_all_3d).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        btn_row2 = tk.Frame(frm_files, bg="white")
        btn_row2.pack(fill=tk.X, pady=2)
        tk.Button(btn_row2, text="📐 Bóc tách mặt & Tiết diện chuẩn", font=("Arial", 9, "bold"), bg="#a7f3d0", fg="#065f46",
                  command=self.open_surface_decomposition_dialog).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(btn_row2, text="Xóa bớt file", font=("Arial", 9), bg="#ffcdd2",
                  command=self.remove_selected_file).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        # 2. Chọn lý trình Z
        frm_z = tk.LabelFrame(ctrl_frame, text="2. Chọn vị trí mặt cắt dọc hầm (Z)", font=("Arial", 9, "bold"), bg="white", padx=8, pady=4)
        frm_z.pack(fill=tk.X, padx=8, pady=4)

        self.lbl_z_val = tk.Label(frm_z, text="Lý trình hiện tại: Z = 10.00 m", font=("Arial", 10, "bold"), fg="#d32f2f", bg="white")
        self.lbl_z_val.pack(anchor="w")

        self.slider_z = tk.Scale(frm_z, from_=0.0, to=20.0, resolution=0.25, orient=tk.HORIZONTAL,
                                 length=310, bg="white", command=self.on_slider_change)
        self.slider_z.set(10.0)
        self.slider_z.pack(pady=2)

        btn_quick = tk.Frame(frm_z, bg="white")
        btn_quick.pack(fill=tk.X, pady=2)
        tk.Button(btn_quick, text="Đầu hầm (2m)", command=lambda: self.set_z(2.0)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(btn_quick, text="Giữa hầm (10m)", command=lambda: self.set_z(10.0)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(btn_quick, text="Cuối hầm (18m)", command=lambda: self.set_z(18.0)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        # 3. Kết quả tính toán
        frm_res = tk.LabelFrame(ctrl_frame, text="3. Thông số chi tiết tại mặt cắt", font=("Arial", 9, "bold"), bg="white", padx=6, pady=4)
        frm_res.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self.txt_report = tk.Text(frm_res, height=10, width=38, font=("Consolas", 8), bg="#f8f9fa", relief=tk.FLAT)
        self.txt_report.pack(fill=tk.BOTH, expand=True)

        # 4. Đèn cảnh báo
        frm_status = tk.LabelFrame(ctrl_frame, text="4. Trạng thái an toàn", font=("Arial", 9, "bold"), bg="white", padx=6, pady=4)
        frm_status.pack(fill=tk.X, padx=8, pady=4)

        self.lbl_status = tk.Label(frm_status, text="ĐANG KIỂM TRA...", font=("Arial", 10, "bold"), pady=6, bg="#e0e0e0")
        self.lbl_status.pack(fill=tk.X)

        # 5. Nút Xuất Bảng Excel (.XLSX) rõ ràng từng cột
        tk.Button(ctrl_frame, text="XUẤT BẢNG EXCEL CHUẨN (.XLSX)", font=("Arial", 10, "bold"),
                  bg="#1b5e20", fg="white", pady=8, command=lambda: self.export_formatted_excel(open_after=True)).pack(fill=tk.X, padx=8, pady=6)

        # 6. Chuyển sang chế độ quét bề mặt tổng quát (E57 phòng/công trình)
        tk.Button(ctrl_frame, text="→ Chế độ bề mặt tổng quát (E57 phòng/công trình)",
                  font=("Arial", 9, "bold"), bg="#b2dfdb",
                  command=self.switch_to_surface).pack(fill=tk.X, padx=8, pady=(0, 8))

        # Khung đồ thị
        plot_frame = tk.Frame(self.root, bg="white", relief=tk.SUNKEN, bd=1)
        plot_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.fig, self.axs = plt.subplots(2, 2, figsize=(10.5, 7.8))
        self.fig.subplots_adjust(left=0.07, right=0.97, top=0.94, bottom=0.07, hspace=0.32, wspace=0.25)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def natural_key(self, text):
        return [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', os.path.basename(text))]

    def discover_data_files(self):
        """Quét DATA_DIR tìm dữ liệu ngày đo: HamLo_Ngay*.las / .e57 / .csv / .txt.

        Mỗi tên gốc chỉ nạp 1 file; thứ tự ưu tiên theo INPUT_EXTS (.las trước .e57).
        Nhờ vậy bỏ thêm bản .e57 mà vẫn còn bản .las thì không bị nạp trùng 2 lần.
        """
        picked = {}
        for ext in INPUT_EXTS:
            for path in glob.glob(os.path.join(DATA_DIR, "HamLo_Ngay*" + ext)):
                stem = os.path.splitext(os.path.basename(path))[0].lower()
                picked.setdefault(stem, path)
        return sorted(picked.values(), key=self.natural_key)

    def auto_load_folder(self):
        for fpath in self.discover_data_files():
            self.load_single_file(fpath)
        self.refresh_listbox()
        if self.file_paths:
            self.update_analysis(self.slider_z.get())
            self.export_formatted_excel(open_after=False)

    def switch_to_surface(self):
        """Chuyển sang chế độ quan trắc bề mặt tổng quát (dữ liệu E57 phòng/công trình)."""
        self.switch_to = "be_mat"
        self.root.destroy()

    def load_single_file(self, fpath):
        if fpath in self.file_paths:
            return
        ext = os.path.splitext(fpath)[1].lower()
        try:
            if ext not in INPUT_EXTS:
                return
            pts = read_point_cloud(fpath)

            # Đăng ký (registration) bền vững bằng RANSAC ràng buộc bán kính thiết kế
            shift, inlier_frac, n_stable = register_ransac(pts)

            # Xây dựng lưới bán kính 2D đã quy tâm và lọc mượt theo cả góc Theta và trục Z
            grid_r = build_radius_grid(pts, shift)

            self.file_paths.append(fpath)
            self.point_clouds[fpath] = pts
            self.global_shifts[fpath] = shift
            self.clean_grids[fpath] = grid_r
            self.reg_quality[fpath] = (inlier_frac, n_stable)
            self.data_quality[fpath] = evaluate_tunnel_data(pts)
        except Exception as e:
            messagebox.showerror("Lỗi đọc file", f"Không thể đọc file {os.path.basename(fpath)}:\n{e}")

    def refresh_listbox(self):
        self.listbox_files.delete(0, tk.END)
        for i, fp in enumerate(self.file_paths, 1):
            tag = "[MỐC GỐC]" if i == 1 else f"[Ngày {i}]"
            self.listbox_files.insert(tk.END, f"{i}. {tag:10s} {os.path.basename(fp)}")

    def add_files_dialog(self):
        selected = filedialog.askopenfilenames(
            title="Chọn các file dữ liệu ngày đo (.LAS / .E57 / .CSV)",
            initialdir=DATA_DIR,
            filetypes=[
                ("LiDAR Point Cloud", "*.las *.e57 *.csv *.txt"),
                ("LAS", "*.las"),
                ("E57 (ASTM E2807)", "*.e57"),
                ("CSV / TXT", "*.csv *.txt"),
                ("All Files", "*.*"),
            ]
        )
        if selected:
            for fp in selected:
                self.load_single_file(fp)
            self.refresh_listbox()
            self.update_analysis(self.slider_z.get())

    def remove_selected_file(self):
        sel = self.listbox_files.curselection()
        if not sel:
            messagebox.showinfo("Hướng dẫn", "Vui lòng chọn ít nhất 1 file trong danh sách để xóa.\n(Có thể giữ phím Ctrl hoặc Shift để chọn nhiều file)")
            return
        if len(self.file_paths) - len(sel) < 1:
            messagebox.showwarning("Cảnh báo", "Không thể xóa hết tất cả các file! Cần giữ lại ít nhất 1 file.")
            return

        indices = sorted([int(s) for s in sel], reverse=True)
        for idx in indices:
            if 0 <= idx < len(self.file_paths):
                fp = self.file_paths.pop(idx)
                self.point_clouds.pop(fp, None)
                self.global_shifts.pop(fp, None)
                self.clean_grids.pop(fp, None)
                self.reg_quality.pop(fp, None)

        self.refresh_listbox()
        if self.file_paths:
            self.update_analysis(self.slider_z.get())

    def create_extra_day_las(self):
        next_day_num = len(self.file_paths) + 1
        new_fname = f"HamLo_Ngay{next_day_num}.las"
        new_fpath = os.path.join(DATA_DIR, new_fname)

        deform_mm = 25.0 + (next_day_num - 2) * 20.0
        np.random.seed(100 + next_day_num)
        angles_rad = np.deg2rad(STD_THETA)
        shift_xy = (np.random.uniform(-0.015, 0.015), np.random.uniform(-0.012, 0.012))

        pts_list = []
        for z in Z_LEVELS:
            z_factor = np.exp(-((z - 10.0) ** 2) / (2 * (2.2 ** 2))) if 5.0 <= z <= 15.0 else 0.0
            angle_factor = np.exp(-((STD_THETA - 90.0) ** 2) / (2 * (25.0 ** 2)))
            delta_r = (deform_mm / 1000.0) * z_factor * angle_factor
            r_meas = R0 - delta_r + np.random.normal(0, 0.004, size=len(angles_rad))
            x = r_meas * np.cos(angles_rad) + shift_xy[0]
            y = r_meas * np.sin(angles_rad) + shift_xy[1]
            z_arr = np.full_like(x, z)
            intensity = np.random.randint(150, 220, size=len(x))
            pts_list.append(np.column_stack((x, y, z_arr, intensity)))

        pts_all = np.vstack(pts_list)
        header = laspy.LasHeader(point_format=3, version="1.2")
        header.offsets = [0.0, 0.0, 0.0]
        header.scales = [0.0001, 0.0001, 0.0001]
        las = laspy.LasData(header)
        las.x, las.y, las.z = pts_all[:, 0], pts_all[:, 1], pts_all[:, 2]
        las.intensity = pts_all[:, 3].astype(np.uint16)
        las.write(new_fpath)

        self.load_single_file(new_fpath)
        self.refresh_listbox()
        self.update_analysis(self.slider_z.get())
        messagebox.showinfo("Thành công", f"Đã tạo thêm {new_fname} (Độ lún cực đại: {deform_mm:.1f} mm)")

    def open_surface_decomposition_dialog(self):
        """Mở cửa sổ Hồi quy 3D bóc tách 4 mặt kết cấu & Khớp tiết diện chuẩn."""
        if not self.file_paths:
            messagebox.showwarning("Cảnh báo", "Chưa có file dữ liệu nào được nạp!")
            return
        sel = self.listbox_files.curselection()
        cur_file = self.file_paths[sel[0]] if sel else self.file_paths[0]
        pts = self.point_clouds[cur_file]
        DecompositionDialog(self.root, pts, cur_file, self.file_paths, self.point_clouds)

    def view_all_3d(self):
        """Xem 3D TẤT CẢ các ngày trên cùng một hình để so sánh trực quan.

        - Màu = độ lệch tức thời của từng điểm so với mặt hầm ĐÃ LÀM SẠCH của
          Ngày 1 (cùng định nghĩa với panel báo cáo), không phải so với R0.
        - Toạ độ đã trừ lệch tâm máy nên các ngày chồng khít lên nhau.
        - Mọi ô dùng chung giới hạn trục và chung thang màu -> so sánh được.
        - Số mm ghi trên tiêu đề lấy từ MẶT ĐÃ LỌC NHIỄU, không lấy từ điểm rời,
          vì đỉnh của điểm rời bị đuôi nhiễu đẩy lên ~2 mm (Ngày 1 sẽ báo sai
          thành 8 mm dù thực chất bằng 0).
        """
        if not self.file_paths:
            return

        n = len(self.file_paths)
        base_grid = self.clean_grids[self.file_paths[0]]

        # Giới hạn tổng số điểm vẽ: nhiều hơn thì xoay bị giật (dữ liệu thật rất nặng)
        per_day = max(20_000, 300_000 // n)

        days = []
        for i, fp in enumerate(self.file_paths, 1):
            pts = self.point_clouds[fp]
            stride = max(1, len(pts) // per_day)
            p = pts[::stride]

            aligned = p[:, :2] - self.global_shifts[fp]
            th = np.rad2deg(np.arctan2(aligned[:, 1], aligned[:, 0]))
            th = np.where(th < -90.0, th + 360.0, th)
            r = np.hypot(aligned[:, 0], aligned[:, 1])

            zi = np.clip(np.rint(p[:, 2] / 0.25).astype(np.int64), 0, len(Z_LEVELS) - 1)
            ti = np.clip(np.floor(th / 0.5).astype(np.int64), 0, len(STD_THETA) - 1)
            deform = np.maximum(0.0, (base_grid[zi, ti] - r) * 1000.0)
            deform[deform < 1.5] = 0.0

            # Đỉnh lún toàn tuyến: tính trên lưới đã lọc, giống số liệu bảng Excel
            dg = np.maximum(0.0, (base_grid - self.clean_grids[fp]) * 1000.0)
            dg[dg < 1.5] = 0.0

            days.append({
                "idx": i, "name": os.path.basename(fp),
                "x": aligned[:, 0], "y": aligned[:, 1], "z": p[:, 2],
                "deform": deform, "peak": robust_peak_grid(dg),
            })

        vmax = max(30.0, max(d["peak"] for d in days) * 1.05)

        Fast3DViewer(
            [{"title": f"Ngày {d['idx']}: {d['name']}\nLún cực đại {d['peak']:.1f} mm",
              "x": d["x"], "y": d["y"], "z": d["z"], "c": d["deform"]}
             for d in days],
            suptitle=(f"SO SÁNH 3D {n} NGÀY ĐO — màu: độ lệch từng điểm "
                      f"so với mặt Ngày 1 (mốc gốc)"),
            note=("Số mm trên tiêu đề = độ lún cực đại trên mặt hầm đã lọc nhiễu (khớp bảng Excel). "
                  "Kéo chuột trái để xoay · lăn chuột để zoom · nhấp đúp về góc ban đầu."),
            cbar_label="Độ hội tụ / lún vòm (mm)",
            vmin=0.0, vmax=vmax,
        ).show()

    def get_slice_metrics(self, fp, z_idx):
        pts = self.point_clouds[fp]
        target_z = Z_LEVELS[z_idx]
        slice_xy = pts[np.abs(pts[:, 2] - target_z) < 0.05, :2]

        theta_raw = np.rad2deg(np.arctan2(slice_xy[:, 1], slice_xy[:, 0]))
        theta_raw = np.where(theta_raw < -90.0, theta_raw + 360.0, theta_raw)
        r_raw_unaligned = np.sqrt(slice_xy[:, 0]**2 + slice_xy[:, 1]**2)
        if slice_xy.shape[0] < 10:
            # Dữ liệu thật thường thiếu hẳn điểm ở một số cao độ (máy quét không
            # với tới / bị che). np.interp nổ "array of sample points is empty"
            # và làm chết cả lần xuất Excel -> trả NaN, phần "trước xử lý" để trống.
            r_raw_interp = np.full(STD_THETA.shape, np.nan)
        else:
            idx_raw = np.argsort(theta_raw)
            r_raw_interp = np.interp(STD_THETA, theta_raw[idx_raw], r_raw_unaligned[idx_raw])

        r_clean = self.clean_grids[fp][z_idx, :]
        rad = np.deg2rad(STD_THETA)
        x_c, y_c = r_clean * np.cos(rad), r_clean * np.sin(rad)
        px, py = np.append(x_c, x_c[0]), np.append(y_c, y_c[0])
        area_m2 = 0.5 * np.abs(np.dot(px[:-1], py[1:]) - np.dot(py[:-1], px[1:]))

        return {
            "r_raw": r_raw_interp,
            "r_clean": r_clean,
            "area_m2": area_m2,
            "shift_mm": self.global_shifts[fp] * 1000.0
        }

    def set_z(self, z_val):
        self.slider_z.set(z_val)
        self.update_analysis(z_val)

    def on_slider_change(self, val):
        if self.file_paths:
            self.update_analysis(float(val))

    def update_analysis(self, z_val):
        if not self.file_paths:
            return
        z_idx = int(round(z_val / 0.25))
        self.lbl_z_val.config(text=f"Lý trình hiện tại: Z = {z_val:.2f} m ({len(self.file_paths)} ngày đo)")
        res_all = {fp: self.get_slice_metrics(fp, z_idx) for fp in self.file_paths}

        base_fp = self.file_paths[0]
        r_base = res_all[base_fp]["r_clean"]
        r_raw_base = res_all[base_fp]["r_raw"]
        area_base = res_all[base_fp]["area_m2"]

        report_lines = [f"=== LÝ TRÌNH Z = {z_val:.2f} m ===\n"]
        calc_max_list = []
        day_labels = []
        prev_max = 0.0          # để tính mức TĂNG THÊM so ngày liền trước

        for i, fp in enumerate(self.file_paths, 1):
            fname = os.path.basename(fp)
            day_labels.append(f"Ngày {i}")
            r_c = res_all[fp]["r_clean"]
            deform_mm = np.maximum(0.0, (r_base - r_c) * 1000.0) if i > 1 else np.zeros_like(STD_THETA)
            raw_diff_mm = (r_raw_base - res_all[fp]["r_raw"]) * 1000.0 if i > 1 else np.zeros_like(STD_THETA)

            # Khử nhiễu nền dưới ngưỡng độ phân giải cảm biến (1.5mm)
            deform_mm = np.where(deform_mm < 1.5, 0.0, deform_mm)

            res_all[fp]["deform_mm"] = deform_mm
            res_all[fp]["raw_diff_mm"] = raw_diff_mm

            max_d = robust_peak(deform_mm) if i > 1 else 0.0
            calc_max_list.append(max_d)
            d_area_cm2 = max(0.0, (area_base - res_all[fp]["area_m2"]) * 10000.0) if max_d > 0 else 0.0
            sx, sy = res_all[fp]["shift_mm"]
            q_frac, q_n = self.reg_quality.get(fp, (0.0, 0))

            report_lines.append(f"[Ngày {i}] {fname}")
            report_lines.append(f" + Lệch máy : ({sx:+.1f}, {sy:+.1f}) mm | Khớp neo: {q_frac*100:4.1f}% ({q_n} đ)")
            if q_n and q_frac < 0.30:
                report_lines.append(" + [!] Ít điểm khớp neo: kiểm tra trục hầm & bán kính R0")
            qd = self.data_quality.get(fp)
            if qd is not None and not qd["ok"]:
                report_lines.append(
                    " + [!] KHÔNG giống hầm tròn: R≈%.2f m, loe %.0f%%, sai số khớp %.0f%%"
                    % (qd["r"], 100 * qd["spread"], 100 * qd["res_rel"])
                )
                report_lines.append("     -> số liệu bên dưới chỉ để tham khảo, đừng dùng làm kết quả đo")
            report_lines.append(f" + Độ lún CĐ: {max_d:5.2f} mm | Hẹp: {d_area_cm2:5.1f} cm2")
            report_lines.append(f" + Tăng thêm so ngày trước: {max_d - prev_max:+5.2f} mm"
                                f"  (lũy kế so mốc: {max_d:5.2f} mm)\n")
            prev_max = max_d

        self.txt_report.delete(1.0, tk.END)
        self.txt_report.insert(tk.END, "\n".join(report_lines))

        latest_max = calc_max_list[-1]
        if latest_max >= 30.0:
            self.lbl_status.config(text=f"NGUY HIỂM: ĐỘ LÚN {latest_max:.2f} mm\nCẦN GIA CỐ VÌ CHỐNG KHẨN CẤP!", bg="#d32f2f", fg="white")
        elif latest_max >= 15.0:
            self.lbl_status.config(text=f"CẢNH BÁO: ĐỘ LÚN {latest_max:.2f} mm\nTHEO DÕI CHẶT CHẼ", bg="#f57c00", fg="white")
        else:
            self.lbl_status.config(text=f"AN TOÀN: ĐỘ LÚN {latest_max:.2f} mm\nTRONG GIỚI HẠN CHO PHÉP", bg="#388e3c", fg="white")

        for ax in self.axs.flat:
            ax.clear()

        n_files = len(self.file_paths)
        colors = [cm.turbo(x) for x in np.linspace(0.12, 0.92, n_files)]
        colors[0] = "blue"

        ax1 = self.axs[0, 0]
        for i, (fp, c) in enumerate(zip(self.file_paths, colors), 1):
            ax1.plot(STD_THETA, res_all[fp]["raw_diff_mm"], color=c, alpha=0.75, label=f"Ngày {i}")
        ax1.set_title(f"1. TRƯỚC XỬ LÝ tại Z={z_val}m (Nhiễu & Lệch tâm máy)", fontsize=10, fontweight="bold")
        ax1.set_xlim(0, 180)
        ax1.set_xlabel("Góc quét vòm hầm (0° -> 180°)")
        ax1.set_ylabel("Độ lệch thô (mm)")
        ax1.grid(True, linestyle="--", alpha=0.6)
        ax1.legend(loc="upper right", fontsize=8)

        ax2 = self.axs[0, 1]
        for i, (fp, c) in enumerate(zip(self.file_paths, colors), 1):
            ax2.plot(STD_THETA, res_all[fp]["deform_mm"], color=c, linewidth=2.0, label=f"Ngày {i}")
        ax2.axhline(30.0, color="darkred", linestyle=":", linewidth=1.5, label="Ngưỡng nguy hiểm (30mm)")
        ax2.set_title(f"2. SAU XỬ LÝ tại Z={z_val}m (Đã Quy tâm & Lọc nhiễu)", fontsize=10, fontweight="bold")
        ax2.set_xlim(0, 180)
        ax2.set_ylim(-3, max(65, max(calc_max_list) + 12))
        ax2.set_xlabel("Góc quét vòm hầm (0° -> 180°)")
        ax2.set_ylabel("Độ lún hội tụ (mm)")
        ax2.grid(True, linestyle="--", alpha=0.6)
        ax2.legend(loc="upper right", fontsize=8)

        ax3 = self.axs[1, 0]
        rad = np.deg2rad(STD_THETA)
        for i, (fp, c) in enumerate(zip(self.file_paths, colors), 1):
            r_exag = R0 - (res_all[fp]["deform_mm"] / 1000.0) * 10.0
            ax3.plot(r_exag * np.cos(rad), r_exag * np.sin(rad), color=c, linewidth=1.8, label=f"Ngày {i}")
        ax3.set_title(f"3. Biên dạng mặt cắt Z={z_val}m (Phóng đại biến dạng x10)", fontsize=10, fontweight="bold")
        ax3.set_xlabel("Trục ngang X (m)")
        ax3.set_ylabel("Trục cao Y (m)")
        ax3.axis("equal")
        ax3.set_ylim(-0.2, 2.8)
        ax3.grid(True, linestyle="--", alpha=0.6)
        ax3.legend(loc="lower center", ncol=min(4, n_files), fontsize=8)

        ax4 = self.axs[1, 1]
        x_pos = np.arange(n_files)
        ax4.bar(x_pos, calc_max_list, width=0.45, color=colors, alpha=0.85, label="Độ lún cực đại")
        ax4.plot(x_pos, calc_max_list, "k--o", linewidth=1.8, label="Xu hướng hội tụ")
        ax4.axhline(30.0, color="darkred", linestyle=":", linewidth=1.5, label="Ngưỡng 30mm")
        for idx, c_v in enumerate(calc_max_list):
            ax4.text(idx, c_v + 1.5, f"{c_v:.1f}mm", ha="center", fontsize=8, fontweight="bold")
        ax4.set_xticks(x_pos)
        ax4.set_xticklabels(day_labels)
        ax4.set_ylim(0, max(68, max(calc_max_list) + 15))
        ax4.set_title(f"4. Diễn biến độ lún qua {n_files} ngày đo tại Z={z_val}m", fontsize=10, fontweight="bold")
        ax4.set_ylabel("Độ lún cực đại (mm)")
        ax4.grid(True, axis="y", linestyle="--", alpha=0.6)
        ax4.legend(loc="upper left", fontsize=8)

        self.canvas.draw()

    def export_formatted_excel(self, open_after=True):
        """Xuất trực tiếp ra bảng Excel (.xlsx) chia cột rõ ràng, kẻ khung và tô màu chuyên nghiệp"""
        if len(self.file_paths) < 2:
            return

        xlsx_path = os.path.join(DATA_DIR, "BaoCao_ToanTuyen_HamLo.xlsx")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Bang_So_Lieu_Toan_Tuyen"

        n_days = len(self.file_paths)
        # Định nghĩa các cột rõ ràng. Ngày 1 (mốc gốc) cũng có cột riêng = 0 để
        # bảng không bị hiểu nhầm là chỉ có chu kỳ cuối; cột "Tăng thêm" là so
        # LIỀN KỀ (ngày d so ngày d−1), khác cột "Độ lún" (lũy kế so mốc).
        headers = ["STT", "Lý trình Z (m)", "Diện tích gốc Ngày 1 (m²)",
                   "Độ lún Ngày 1 (mốc = 0) (mm)"]
        for d in range(2, n_days + 1):
            headers.append(f"Độ lún Ngày {d} (mm)")
        for d in range(2, n_days + 1):
            headers.append(f"Tăng thêm so Ngày {d-1} (mm)")
        headers.extend([
            f"Tốc độ lún TB (mm/ngày)",
            f"Diện tích còn lại Ngày {n_days} (m²)",
            f"Tiết diện thu hẹp ΔS (cm²)",
            "Mức độ cảnh báo"
        ])

        total_cols = len(headers)

        # 1. Tiêu đề lớn của bảng báo cáo
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_cols)
        title_cell = ws.cell(row=1, column=1, value="BÁO CÁO KẾT QUẢ QUAN TRẮC & PHÂN TÍCH BIẾN DẠNG HẦM LÒ BẰNG LIDAR QUA CÁC NGÀY")
        title_cell.font = Font(name="Times New Roman", size=13, bold=True, color="FFFFFF")
        title_cell.fill = PatternFill(start_color="1565C0", end_color="1565C0", fill_type="solid")
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=total_cols)
        sub_cell = ws.cell(row=2, column=1, value=f"Tổng số chu kỳ so sánh: {n_days} ngày | Chiều dài tuyến khảo sát: 20.0 m (81 mặt cắt, bước cắt 0.25 m) | Bán kính thiết kế: R = 2.50 m")
        sub_cell.font = Font(name="Times New Roman", size=10, italic=True)
        sub_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 20

        # 2. Định dạng dòng Header (Dòng 4)
        thin_border = Border(
            left=Side(style="thin", color="888888"),
            right=Side(style="thin", color="888888"),
            top=Side(style="thin", color="888888"),
            bottom=Side(style="thin", color="888888")
        )
        header_fill = PatternFill(start_color="283593", end_color="283593", fill_type="solid")
        header_font = Font(name="Times New Roman", size=11, bold=True, color="FFFFFF")

        ws.row_dimensions[4].height = 26
        for col_idx, h_text in enumerate(headers, 1):
            c = ws.cell(row=4, column=col_idx, value=h_text)
            c.font = header_font
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = thin_border

        # 3. Tính toán và ghi dữ liệu từng mặt cắt vào từng cột riêng biệt
        base_fp = self.file_paths[0]
        last_fp = self.file_paths[-1]

        fill_safe = PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid")
        fill_warn = PatternFill(start_color="FFF3E0", end_color="FFF3E0", fill_type="solid")
        fill_danger = PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid")

        font_safe = Font(name="Times New Roman", size=11, bold=True, color="2E7D32")
        font_warn = Font(name="Times New Roman", size=11, bold=True, color="EF6C00")
        font_danger = Font(name="Times New Roman", size=11, bold=True, color="C62828")
        font_data = Font(name="Times New Roman", size=11)

        for idx, z_val in enumerate(Z_LEVELS):
            row_num = 5 + idx
            ws.row_dimensions[row_num].height = 19

            m_base = self.get_slice_metrics(base_fp, idx)
            r_base = m_base["r_clean"]
            area_base = m_base["area_m2"]

            day_max_deforms = []
            area_last = area_base

            for d_idx in range(1, n_days):
                fp_d = self.file_paths[d_idx]
                m_d = self.get_slice_metrics(fp_d, idx)
                diff_mm = np.maximum(0.0, (r_base - m_d["r_clean"]) * 1000.0)
                diff_mm = np.where(diff_mm < 1.5, 0.0, diff_mm)
                day_max_deforms.append(robust_peak(diff_mm))
                if d_idx == n_days - 1:
                    area_last = m_d["area_m2"]

            latest_deform = day_max_deforms[-1]
            rate_mm_day = latest_deform / max(1, (n_days - 1))
            loss_cm2 = max(0.0, (area_base - area_last) * 10000.0) if latest_deform > 0.0 else 0.0
            area_remain = area_base - (loss_cm2 / 10000.0)

            if latest_deform >= 30.0:
                status_str = "NGUY HIỂM (Cần gia cố)"
                row_fill, status_font = fill_danger, font_danger
            elif latest_deform >= 15.0:
                status_str = "CẢNH BÁO SỚM"
                row_fill, status_font = fill_warn, font_warn
            else:
                status_str = "AN TOÀN"
                row_fill, status_font = fill_safe, font_safe

            # Ngày 1 là mốc: độ lún = 0. Cột "tăng thêm" = hiệu so ngày liền trước
            # (ngày 2 so ngày 1, ngày 3 so ngày 2...) → biết mỗi chu kỳ tăng bao nhiêu.
            row_values = [idx + 1, round(float(z_val), 2), round(float(area_base), 4), 0.0]
            for d_val in day_max_deforms:
                row_values.append(round(d_val, 2))
            prev_d = 0.0
            for d_val in day_max_deforms:
                row_values.append(round(d_val - prev_d, 2))
                prev_d = d_val
            row_values.extend([
                round(rate_mm_day, 2),
                round(float(area_remain), 4),
                round(float(loss_cm2), 1),
                status_str
            ])

            for col_idx, val in enumerate(row_values, 1):
                cell = ws.cell(row=row_num, column=col_idx, value=val)
                cell.border = thin_border
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if col_idx == total_cols:
                    cell.font = status_font
                    cell.fill = row_fill
                else:
                    cell.font = font_data
                    if latest_deform >= 30.0:
                        cell.fill = fill_danger

                # Định dạng số thập phân chuẩn trong Excel
                if col_idx == 2:
                    cell.number_format = "0.00"
                elif col_idx in [3, total_cols - 2]:
                    cell.number_format = "0.0000"
                elif 4 <= col_idx <= total_cols - 3:
                    cell.number_format = "0.00"
                elif col_idx == total_cols - 1:
                    cell.number_format = "0.0"

        # 4. Căn chỉnh độ rộng từng cột rộng rãi, tuyệt đối không đè chữ
        col_widths = [8, 16, 24] + [20] * (2 * n_days - 1) + [24, 26, 25, 26]
        for col_idx, width in enumerate(col_widths, 1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = width

        # Cố định dòng tiêu đề khi cuộn chuột
        ws.freeze_panes = "A5"

        wb.save(xlsx_path)
        if open_after:
            messagebox.showinfo("Xuất Excel thành công", f"Đã xuất bảng Excel chuẩn (.xlsx) tại:\n{xlsx_path}\n\nBảng Excel sẽ tự động mở ngay bây giờ!")
            try:
                os.startfile(xlsx_path)
            except Exception:
                pass
