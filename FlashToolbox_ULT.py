# -*- coding: utf-8 -*-
import os, sys, json, subprocess
from samfw_tab import SamfwTab
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QToolBar, QLabel, QLineEdit, QPushButton, QComboBox, QTextEdit,
    QFileDialog, QTableWidget, QTableWidgetItem, QGroupBox, QCheckBox, QMessageBox,
    QProgressBar, QScrollArea, QDialog, QHeaderView, QProgressBar
)
from PySide6.QtCore import Qt, QProcess, QProcessEnvironment, Qt, QProcess, QProcessEnvironment, QTimer, QObject
from PySide6.QtGui import QTextCursor
# === Density presets (font/padding/heights) ===
DENSITY_PRESETS = {
    "tiny":         {"font": 10, "pad": 2,  "ctrl_h": 20, "prog_h": 10, "row_h": 18},
    "compact":      {"font": 11, "pad": 4,  "ctrl_h": 22, "prog_h": 12, "row_h": 20},
    "cozy":         {"font": 12, "pad": 6,  "ctrl_h": 26, "prog_h": 14, "row_h": 22},
    "comfortable":  {"font": 13, "pad": 8,  "ctrl_h": 30, "prog_h": 16, "row_h": 24},
    "roomy":        {"font": 14, "pad": 10, "ctrl_h": 34, "prog_h": 18, "row_h": 26},
    "spacious":     {"font": 15, "pad": 12, "ctrl_h": 38, "prog_h": 20, "row_h": 28},
    "xl":           {"font": 16, "pad": 14, "ctrl_h": 42, "prog_h": 22, "row_h": 30},
}

def _dens_lookup(name: str):
    return DENSITY_PRESETS.get(name, DENSITY_PRESETS["compact"])

CONFIG_NAME = "config.json"
LANGS = {
    "vi": ["i18n_vi.json", "samfw_i18n_vi.json"],
    "en": ["i18n_en.json", "samfw_i18n_en.json"],
}



# === Density presets (font/padding/heights) ===
DENSITY_PRESETS = {
    "tiny":         {"font": 10, "pad": 2,  "ctrl_h": 20, "prog_h": 10, "row_h": 18},
    "compact":      {"font": 11, "pad": 4,  "ctrl_h": 22, "prog_h": 12, "row_h": 20},
    "cozy":         {"font": 12, "pad": 6,  "ctrl_h": 26, "prog_h": 14, "row_h": 22},
    "comfortable":  {"font": 13, "pad": 8,  "ctrl_h": 30, "prog_h": 16, "row_h": 24},
    "roomy":        {"font": 14, "pad": 10, "ctrl_h": 34, "prog_h": 18, "row_h": 26},
    "spacious":     {"font": 15, "pad": 12, "ctrl_h": 38, "prog_h": 20, "row_h": 28},
    "xl":           {"font": 16, "pad": 14, "ctrl_h": 42, "prog_h": 22, "row_h": 30},
}

def _dens_lookup(name: str):
    return DENSITY_PRESETS.get(name, DENSITY_PRESETS["compact"])
def _deep_merge(dst: dict, src: dict):
    if not isinstance(dst, dict) or not isinstance(src, dict):
        return dst
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _deep_merge(dst[k], v)
        else:
            dst[k] = v
    return dst

def load_i18n(app_dir, code):
    import os, json
    out = {}
    names = LANGS.get(code) or ["i18n_vi.json", "samfw_i18n_vi.json"]
    # chấp nhận cả str / PathLike / list
    if isinstance(names, (str, os.PathLike)):
        names = [names]
    for name in names:
        p = os.path.join(app_dir, name)
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                _deep_merge(out, data)
            except Exception as e:
                print("[i18n] skip", p, e)
    if not out:
        print("[i18n] WARNING: no i18n data loaded, fallback to defaults")
    return out

# (tuỳ chọn) helper cho key phẳng (không có dấu chấm)
def tr_any(L, key, default=""):
    node = L
    try:
        if "." in key:
            for part in key.split("."):
                node = node[part]
            return node if isinstance(node, str) else (default or key)
        return node.get(key, default or key)
    except Exception:
        return default or key

# ---------------------- Utils ----------------------
def _walk_find_names(base, names, max_depth=6):
    base = os.path.abspath(base)
    for root, dirs, files in os.walk(base):
        depth = os.path.relpath(root, base).count(os.sep)
        if depth > max_depth:
            dirs[:] = []
            continue
        fl = [f.lower() for f in files]
        for n in names:
            ln = n.lower()
            if ln in fl:
                return os.path.join(root, files[fl.index(ln)])
    return None

def find_tool_many(names, roots, deep=False, max_depth=6):
    # 1) thử PATH trước
    for n in names:
        p = which_like(n)
        if p:
            return p
    # 2) thử các thư mục chuẩn (nông)
    for n in names:
        p = find_tool(n, roots)
        if p:
            return p
    # 3) quét sâu (tuỳ chọn)
    if deep:
        for r in roots:
            if r and os.path.isdir(r):
                p = _walk_find_names(r, names, max_depth=max_depth)
                if p:
                    return p
    return None

def load_i18n(app_dir, code):
    files = LANGS.get(code, ["i18n_vi.json","samfw_i18n_vi.json"])
    def _deep_merge(dst, src):
        for k, v in (src or {}).items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                _deep_merge(dst[k], v)
            else:
                dst[k] = v
        return dst
    out = {}
    for name in files:
        p = os.path.join(app_dir, name)
        if os.path.exists(p):
            try:
                _deep_merge(out, json.load(open(p, "r", encoding="utf-8")))
            except Exception:
                pass
    return out

def which_like(name):
    from shutil import which as _which
    return _which(name)

def find_tool(name, roots):
    """Tìm exe theo các roots (đào 2 tầng), ưu tiên PATH."""
    hit = which_like(name)
    if hit:
        return hit
    if os.name == "nt" and not name.lower().endswith(".exe"):
        candidates = [name, name + ".exe"]
    else:
        candidates = [name]
    for r in roots:
        if not r:
            continue
        r = os.path.abspath(r)
        for sub in ["", "platform-tools", "tools", "bin", "edl", "mtkclient", "adb"]:
            p = os.path.join(r, sub)
            if not os.path.isdir(p):
                continue
            for c in candidates:
                fp = os.path.join(p, c)
                if os.path.exists(fp):
                    return fp
    # Đào nông (<=2 tầng)
    for r in roots:
        if not r or not os.path.isdir(r):
            continue
        for root, dirs, files in os.walk(r):
            depth = os.path.relpath(root, r).count(os.sep)
            if depth > 2:
                dirs[:] = []
                continue
            for f in files:
                if f.lower() == name.lower() or f.lower() == (name.lower() + ".exe"):
                    return os.path.join(root, f)
    return None

# ---------------------- Log & Runner ----------------------
class LogView(QWidget):
    def __init__(self, title, log_file_getter=None, parent=None):
        super().__init__(parent)
        self._log_file_getter = log_file_getter
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        top = QHBoxLayout()
        lay.addLayout(top)
        top.addWidget(QLabel(f"<b>{title}</b>"))
        top.addStretch(1)
        btn_copy = QPushButton("Copy"); btn_copy.clicked.connect(self._copy)
        btn_clear_view = QPushButton("Clear view"); btn_clear_view.clicked.connect(self._clear_view)
        btn_clear_log  = QPushButton("Clear log file"); btn_clear_log.clicked.connect(self._clear_log_file)
        top.addWidget(btn_copy); top.addWidget(btn_clear_view); top.addWidget(btn_clear_log)

        self.text = QTextEdit(readOnly=True)
        # monospace cho dễ đọc
        from PySide6.QtGui import QFont
        f = QFont("Consolas"); f.setStyleHint(QFont.Monospace)
        self.text.setFont(f)
        lay.addWidget(self.text, 1)

    def pl(self, s: str):
        """In có dấu thời gian cho từng dòng."""
        if not s:
            return
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        lines = s.splitlines()
        self.text.moveCursor(QTextCursor.End)
        for line in lines:
            self.text.insertPlainText(f"[{ts}] {line}\n")
        self.text.moveCursor(QTextCursor.End)
        # ghi file nếu bật
        if self._log_file_getter:
            path = self._log_file_getter()
            if path:
                try:
                    with open(path, "a", encoding="utf-8") as f:
                        for line in lines:
                            f.write(f"[{ts}] {line}\n")
                except Exception:
                    pass
    def _copy(self):
        QApplication.clipboard().setText(self.text.toPlainText())

    def _clear_view(self):
        self.text.clear()

    def _clear_log_file(self):
        p = self._log_file_getter() if self._log_file_getter else None
        if p and os.path.exists(p):
            try:
                open(p, "w").close()
                self.pl(f"[log cleared] {p}")
            except Exception as e:
                self.pl(f"[cannot clear log] {e}")
        else:
            self.pl("[no log file configured]")

class Runner(QWidget):
    def __init__(self, title, log_file_getter=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.logw = LogView(title, log_file_getter, self)
        lay.addWidget(self.logw, 1)
        self.proc = None
        self._log_file_getter = log_file_getter
        self._tap_cb = None  # <- callback nhận text mỗi lần có output

    def set_tap(self, cb):
        """Đăng ký hàm cb(text) để bắt output song song với log."""
        self._tap_cb = cb

    def _append_file(self, text: str):
        if not self._log_file_getter:
            return
        path = self._log_file_getter()
        if not path:
            return
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(text if text.endswith("\n") else text + "\n")
        except Exception:
            pass

    def run(self, cmd, cwd=None, env=None):
        if not cmd:
            return
        self.logw.pl(f"$ {cmd}")
        self._append_file(f"$ {cmd}")
        self.proc = QProcess(self)
        if cwd:
            self.proc.setWorkingDirectory(cwd)
        envp = QProcessEnvironment.systemEnvironment()
        if env:
            for k, v in env.items():
                envp.insert(k, str(v))
        envp.insert("PYTHONIOENCODING", "utf-8")
        self.proc.setProcessEnvironment(envp)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(
            lambda: self._feed(self.proc.readAllStandardOutput())
        )
        self.proc.readyReadStandardError.connect(
            lambda: self._feed(self.proc.readAllStandardError())
        )
        self.proc.finished.connect(
            lambda c, s: (self.logw.pl(f"[exit {c}]"), self._append_file(f"[exit {c}]"))
        )
        self.proc.start(cmd)

    def _feed(self, data):
        s = bytes(data).decode("utf-8", "ignore")
        if s:
            self.logw.pl(s)
            self._append_file(s)
            if self._tap_cb:
                try:
                    self._tap_cb(s)
                except Exception:
                    pass
class MultiSideloadDialog(QDialog):
    """
    Sideload nhiều thiết bị song song.
    - Liệt kê thiết bị (state: device/sideload)
    - Tick chọn, chọn ROM .zip
    - Run: với mỗi serial -> nếu chưa ở sideload thì reboot sideload rồi chờ, sau đó adb -s <serial> sideload <zip>.
    - Mỗi thiết bị có progress & log state riêng.
    - Refresh không ảnh hưởng tiến trình đang chạy.
    """
    class Job(QObject):
        def __init__(self, serial, row):
            super().__init__()
            self.serial = serial
            self.row = row
            self.proc = None
            self.state = "idle"     # idle | rebooting | waiting | sending | done | error
            self.timer = None       # QTimer dùng khi chờ vào sideload

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("ADB sideload (multi-device)")
        self.setModal(False)
        self.parent = parent                  # ULT
        self.jobs = {}                        # serial -> Job

        # UI
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.zip_line = QLineEdit()
        btn_pick = QPushButton("Chọn ROM .zip", clicked=self._pick_zip)
        btn_refresh = QPushButton("Làm mới thiết bị", clicked=self.refresh_devices)
        top.addWidget(QLabel("Tệp .zip:")); top.addWidget(self.zip_line, 1); top.addWidget(btn_pick); top.addSpacing(12); top.addWidget(btn_refresh)
        lay.addLayout(top)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["✓","Serial","Trạng thái","Tiến độ","%","Ghi chú"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        lay.addWidget(self.table, 1)

        btns = QHBoxLayout()
        self.btn_run_sel = QPushButton("Chạy cho thiết bị đã chọn", clicked=self.run_selected)
        self.btn_cancel_sel = QPushButton("Huỷ thiết bị đã chọn", clicked=self.cancel_selected)
        self.btn_close = QPushButton("Đóng", clicked=self.close)
        btns.addWidget(self.btn_run_sel); btns.addWidget(self.btn_cancel_sel); btns.addStretch(1); btns.addWidget(self.btn_close)
        lay.addLayout(btns)

        # refresh lần đầu
        self.refresh_devices()

        # timer tự động cập nhật trạng thái (không đụng tiến trình)
        self.auto_timer = QTimer(self)
        self.auto_timer.setInterval(2500)
        self.auto_timer.timeout.connect(self._tick_auto)
        self.auto_timer.start()

    # ---------- helpers ----------
    def _adb_path(self):
        return getattr(self.parent, "adb", None) or self.parent.cfg.get("paths", {}).get("adb")

    def _adb_devices(self):
        path = self._adb_path()
        if not path: return []
        try:
            out = subprocess.check_output([path, "devices"], encoding="utf-8", errors="ignore")
            devs = []
            for line in out.splitlines():
                line=line.strip()
                if not line or line.startswith("List of devices"): continue
                p = line.split()
                if len(p)>=2:
                    devs.append((p[0], p[1]))
            return devs
        except Exception:
            return []

    def _find_row(self, serial):
        for r in range(self.table.rowCount()):
            if self.table.item(r,1) and self.table.item(r,1).text()==serial:
                return r
        return -1

    def _ensure_row(self, serial, state=""):
        r = self._find_row(serial)
        if r >= 0:
            return r
        r = self.table.rowCount()
        self.table.insertRow(r)
        chk = QTableWidgetItem(); chk.setCheckState(Qt.Checked)
        self.table.setItem(r, 0, chk)
        self.table.setItem(r, 1, QTableWidgetItem(serial))
        self.table.setItem(r, 2, QTableWidgetItem(state or ""))
        bar = QProgressBar(); bar.setRange(0,100); bar.setValue(0); bar.setTextVisible(False); bar.setFixedHeight(16)
        self.table.setCellWidget(r, 3, bar)
        self.table.setItem(r, 4, QTableWidgetItem("0%"))
        self.table.setItem(r, 5, QTableWidgetItem(""))
        return r

    def _pick_zip(self):
        f, _ = QFileDialog.getOpenFileName(self, "Chọn ROM .zip", "", "ZIP (*.zip)")
        if f: self.zip_line.setText(f)

    # ---------- device refresh ----------
    def refresh_devices(self):
        keep_checks = {}
        for r in range(self.table.rowCount()):
            if self.table.item(r,1):
                keep_checks[self.table.item(r,1).text()] = (self.table.item(r,0).checkState()==Qt.Checked)

        seen = set()
        for serial, st in self._adb_devices():
            seen.add(serial)
            r = self._ensure_row(serial, st)
            self.table.item(r, 2).setText(st)
            # khôi phục tick
            if serial in keep_checks:
                self.table.item(r,0).setCheckState(Qt.Checked if keep_checks[serial] else Qt.Unchecked)

        # bỏ row đã biến mất nhưng ĐANG chạy thì giữ lại
        rows_to_del = []
        for r in range(self.table.rowCount()):
            serial = self.table.item(r,1).text() if self.table.item(r,1) else ""
            if serial and serial not in seen and serial not in self.jobs:
                rows_to_del.append(r)
        for r in reversed(rows_to_del):
            self.table.removeRow(r)

    # ---------- run/cancel ----------
    def selected_serials(self):
        out = []
        for r in range(self.table.rowCount()):
            it = self.table.item(r,0)
            if it and it.checkState()==Qt.Checked and self.table.item(r,1):
                out.append(self.table.item(r,1).text())
        return out

    def run_selected(self):
        zipf = self.zip_line.text().strip()
        if not zipf or not os.path.exists(zipf):
            QMessageBox.warning(self, "ADB", "Chưa chọn ROM .zip hợp lệ")
            return
        path = self._adb_path()
        if not path:
            QMessageBox.warning(self, "ADB", "Không tìm thấy adb. Hãy Rescan tools.")
            return

        for serial in self.selected_serials():
            if serial in self.jobs and self.jobs[serial].state in ("rebooting","waiting","sending"):
                # đang chạy rồi
                continue
            r = self._find_row(serial)
            job = MultiSideloadDialog.Job(serial, r)
            self.jobs[serial] = job

            # nếu chưa ở sideload -> reboot sideload rồi chờ
            st = self.table.item(r,2).text().strip().lower() if self.table.item(r,2) else ""
            if st != "sideload":
                self._set_note(r, "Reboot vào sideload…")
                self._indet(r, True)
                cmd = f'"{path}" -s "{serial}" reboot sideload'
                job.state = "rebooting"
                self._run_process(job, cmd, on_done=lambda code: self._after_reboot(job, zipf, code))
            else:
                # vào thẳng sideload
                self._start_sideload(job, zipf)

    def cancel_selected(self):
        for serial in self.selected_serials():
            job = self.jobs.get(serial)
            if not job: continue
            if job.proc and job.proc.state()!=QProcess.NotRunning:
                try: job.proc.kill()
                except Exception: pass
            # không xóa hàng; chỉ đổi state
            job.state = "idle"
            self._indet(job.row, False); self._set_progress(job.row, 0); self._set_note(job.row, "Đã huỷ")

    # ---------- run steps ----------
    def _after_reboot(self, job, zipf, code):
        # bắt đầu poll chờ vào sideload
        if code != 0:
            self._set_note(job.row, f"Lỗi reboot (exit {code})")
            job.state = "error"; self._indet(job.row, False)
            return
        job.state = "waiting"
        self._set_note(job.row, "Đang chờ trạng thái sideload…")
        if not job.timer:
            job.timer = QTimer(self)
            job.timer.setInterval(1500)
            job.timer.timeout.connect(lambda j=job, z=zipf: self._poll_sideload(j, z))
        job.timer.start()

    def _poll_sideload(self, job, zipf):
        for serial, st in self._adb_devices():
            if serial == job.serial and st.strip().lower()=="sideload":
                job.timer.stop()
                self._start_sideload(job, zipf)
                return
        # vẫn chưa vào -> cập nhật UI nhẹ
        self._set_note(job.row, "Đang chờ 'sideload'…")

    def _start_sideload(self, job, zipf):
        path = self._adb_path()
        job.state = "sending"
        self._indet(job.row, False)
        self._set_progress(job.row, 0)
        self._set_note(job.row, "Đang gửi gói…")
        cmd = f'"{path}" -s "{job.serial}" sideload "{zipf}"'
        self._run_process(job, cmd, on_output=lambda s, j=job: self._parse_pct(j, s),
                          on_done=lambda code, j=job: self._finish(j, code))

    # ---------- proc ----------
    def _run_process(self, job, cmd, on_output=None, on_done=None):
        p = QProcess(self)
        envp = QProcessEnvironment.systemEnvironment()
        envp.insert("PYTHONIOENCODING", "utf-8")
        p.setProcessEnvironment(envp)
        p.setProcessChannelMode(QProcess.MergedChannels)
        if on_output:
            p.readyReadStandardOutput.connect(lambda: on_output(bytes(p.readAllStandardOutput()).decode("utf-8","ignore")))
            p.readyReadStandardError.connect(lambda: on_output(bytes(p.readAllStandardError()).decode("utf-8","ignore")))
        if on_done:
            p.finished.connect(lambda code, _st: on_done(code))
        job.proc = p
        # log sang panel ADB chung (nếu có)
        if hasattr(self.parent, "adb_runner"):
            self.parent.adb_runner.logw.pl(f"$ {cmd}")
        p.start(cmd)

    # ---------- ui updates ----------
    def _set_progress(self, row, pct):
        pct = max(0, min(100, int(pct)))
        bar = self.table.cellWidget(row, 3)
        if isinstance(bar, QProgressBar):
            bar.setRange(0,100); bar.setValue(pct)
        if self.table.item(row,4):
            self.table.setItem(row,4, QTableWidgetItem(f"{pct}%"))

    def _indet(self, row, on=True):
        bar = self.table.cellWidget(row, 3)
        if isinstance(bar, QProgressBar):
            bar.setRange(0,0 if on else 100)

    def _set_note(self, row, text):
        if self.table.item(row,5):
            self.table.setItem(row,5, QTableWidgetItem(text))

    def _parse_pct(self, job, chunk):
        # bắt % xuất hiện cuối cùng trong block
        import re
        m = None
        for m in re.finditer(r"(\d{1,3})\s*%", chunk):
            pass
        if m:
            self._set_progress(job.row, int(m.group(1)))

    def _finish(self, job, code):
        if code == 0:
            self._set_progress(job.row, 100); self._set_note(job.row, "Hoàn tất")
            job.state = "done"
        else:
            self._set_note(job.row, f"Lỗi (exit {code})"); job.state = "error"

    # ---------- auto tick ----------
    def _tick_auto(self):
        # chỉ cập nhật cột trạng thái (không động vào tiến trình)
        devs = dict(self._adb_devices())
        for r in range(self.table.rowCount()):
            s = self.table.item(r,1).text() if self.table.item(r,1) else ""
            st = devs.get(s, "")
            if self.table.item(r,2):
                self.table.item(r,2).setText(st)

# ---------------------- Collapsible ----------------------
class Collapsible(QGroupBox):
    def __init__(self, title):
        super().__init__(title)
        self.setCheckable(True)
        self.setChecked(True)
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 4, 8, 8)
        self.bodyw = QWidget()
        self.bodyl = QVBoxLayout(self.bodyw)
        self.bodyl.setContentsMargins(8, 4, 8, 8)
        self.bodyl.setSpacing(6)
        main.addWidget(self.bodyw)

    def body(self):
        return self.bodyl

# ---------------------- Main Window ----------------------
class ULT(QMainWindow):
    def __init__(self, app_dir):
        super().__init__()
        self.app_dir = app_dir
        self.cfg = self._load_cfg()
        self.L = load_i18n(app_dir, self.cfg.get("lang", "vi"))
        self._build_ui()
        self._apply_theme()
    def _is_ascii(self, s: str) -> bool:
        try:
            s.encode("ascii")
            return True
        except Exception:
            return False

    def _prep_ascii_paths(self, payload: str, outdir: str):
        """
        Trả về (payload_use, out_use, movers)
        - payload_use: đường dẫn payload an toàn ASCII (copy nếu cần)
        - out_use    : thư mục xuất an toàn ASCII (tạm nếu cần)
        - movers     : list các tác vụ (src_dir, dst_dir) để di chuyển về đích sau khi xong
        """
        app_tmp = os.path.join(self.app_dir, "tmp")
        os.makedirs(app_tmp, exist_ok=True)
        payload_use = payload
        out_use = outdir
        movers = []

        # Nếu payload có unicode -> copy sang .\tmp\payload.bin
        if not self._is_ascii(payload):
            dst = os.path.join(app_tmp, "payload.bin")
            try:
                import shutil
                shutil.copy2(payload, dst)
                payload_use = dst
                self.rom_runner.logw.pl(f"[i] Copied payload to ASCII path: {dst}")
            except Exception as e:
                QMessageBox.warning(self, "ROM", f"Không thể copy payload sang ASCII:\n{e}")
                return None, None, []

        # Nếu thư mục xuất có unicode -> dùng .\tmp_out tạm, rồi sẽ move về outdir
        if not self._is_ascii(outdir):
            tmp_out = os.path.join(self.app_dir, "tmp_out")
            os.makedirs(tmp_out, exist_ok=True)
            movers.append((tmp_out, outdir))
            out_use = tmp_out
            self.rom_runner.logw.pl(f"[i] Output is non-ASCII. Will extract to: {tmp_out} then move to: {outdir}")

        return payload_use, out_use, movers
    
    def _move_results_back(self, movers):
        """Di chuyển kết quả từ thư mục tạm về thư mục đích sau khi trích xong."""
        import shutil
        for src_dir, dst_dir in movers:
            try:
                os.makedirs(dst_dir, exist_ok=True)
                for name in os.listdir(src_dir):
                    s = os.path.join(src_dir, name)
                    d = os.path.join(dst_dir, name)
                    if os.path.isdir(s):
                        if os.path.exists(d):
                            shutil.rmtree(d, ignore_errors=True)
                        shutil.move(s, d)
                    else:
                        if os.path.exists(d):
                            try: os.remove(d)
                            except Exception: pass
                        shutil.move(s, d)
                self.rom_runner.logw.pl(f"[i] Moved results {src_dir} -> {dst_dir}")
            except Exception as e:
                self.rom_runner.logw.pl(f"[!] Move failed {src_dir} -> {dst_dir}: {e}")

    # i18n helper
    def tr_(self, path, default=""):
        p = self.L
        for part in path.split("."):
            if not isinstance(p, dict) or part not in p:
                return default or path
            p = p[part]
        return p if isinstance(p, str) else default or path

    def tr_samfw(self, key, default=""):
        v = self.L.get(key)
        return v if isinstance(v, str) else (default or key)

    # cfg
    def _load_cfg(self):
        p = os.path.join(self.app_dir, CONFIG_NAME)
        if os.path.exists(p):
            try:
                return json.load(open(p, "r", encoding="utf-8"))
            except Exception:
                pass
        return {
            "lang": "vi",
            "theme": "dark",
            "density": "compact",
            "sdk_root": "",
            "paths": {},
            "log_enable": False,
            "log_path": "",
        }

    def _save_cfg(self):
        json.dump(
            self.cfg,
            open(os.path.join(self.app_dir, CONFIG_NAME), "w", encoding="utf-8"),
            ensure_ascii=False,
            indent=2,
        )

    # theme
    def _apply_theme(self):
        d = _dens_lookup(self.cfg.get("density", "compact"))
        pad_px  = d["pad"]
        ctrl_h  = d["ctrl_h"]
        font_px = d["font"]
        prog_h  = d["prog_h"]
        theme   = str(self.cfg.get("theme", "dark")).lower()

        common = f"""
        QWidget {{ font-size:{font_px}px; }}
        QLineEdit, QComboBox, QTextEdit, QTableWidget, QPushButton {{
            padding: {max(0, pad_px-2)}px {pad_px}px;
            min-height: {ctrl_h}px;
        }}
        QHeaderView::section {{ padding:{max(0, pad_px-3)}px {max(2, pad_px//2)}px; }}
        QProgressBar {{ height:{prog_h}px; }}
        """

        if theme == "dark":
            css = f"""
            QWidget {{ background:#0f0f10; color:#e8e8e8; }}
            QLineEdit, QComboBox, QTextEdit, QTableWidget {{ background:#17171a; border:1px solid #333; }}
            QPushButton {{ background:#1f1f22; border:1px solid #3a3a3a; border-radius:4px; }}
            QPushButton:hover {{ background:#2a2a2d; }}
            QGroupBox {{ border:1px solid #333; margin-top:8px; }}
            QGroupBox::title {{ subcontrol-origin: margin; left:8px; padding:0 4px; }}
            QTabBar::tab {{ background:#17171a; padding:{pad_px}px {pad_px+6}px; }}
            QTabBar::tab:selected {{ background:#232327; }}
            """ + common
        else:
            css = f"""
            QWidget {{ background:#ffffff; color:#111; }}
            QLineEdit, QComboBox, QTextEdit, QTableWidget {{ background:#ffffff; border:1px solid #cfcfcf; }}
            QPushButton {{ background:#f5f5f5; border:1px solid #cfcfcf; border-radius:4px; }}
            QPushButton:hover {{ background:#ebebeb; }}
            QGroupBox {{ border:1px solid #cfcfcf; margin-top:8px; }}
            QGroupBox::title {{ subcontrol-origin: margin; left:8px; padding:0 4px; }}
            QTabBar::tab {{ background:#f6f6f6; padding:{pad_px}px {pad_px+6}px; }}
            QTabBar::tab:selected {{ background:#eaeaea; }}
            """ + common

        self.setStyleSheet(css)

        # Áp row-height cho tất cả QTableWidget theo preset density
        try:
            from PySide6.QtWidgets import QTableWidget
            for tbl in self.findChildren(QTableWidget):
                try:
                    tbl.verticalHeader().setDefaultSectionSize(d["row_h"])
                except Exception:
                    pass
        except Exception:
            pass

    def _get_log_path_if_enabled(self):
        return (
            self.cfg.get("log_path", "")
            if self.cfg.get("log_enable", False) and self.cfg.get("log_path", "")
            else None
        )

    # UI skeleton
    def _build_ui(self):
        self.setWindowTitle(self.tr_("app_title", "Flash Toolbox ULT"))

        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)

        # Toolbar
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["VI", "EN"])
        self.lang_combo.setCurrentIndex(0 if self.cfg.get("lang", "vi") == "vi" else 1)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.setCurrentText(self.cfg.get("theme", "dark"))
        self.density_combo = QComboBox()
        self.density_combo.addItems(list(DENSITY_PRESETS.keys()))
        self.density_combo.setCurrentText(self.cfg.get("density", "compact"))
        for w, label in [(self.lang_combo, "Lang"), (self.theme_combo, "Theme"), (self.density_combo, "Density")]:
            tb.addWidget(QLabel(label + ": "))
            tb.addWidget(w)
        tb.addWidget(QPushButton(self.tr_("toolbar.apply", "Apply"), clicked=self._apply_toolbar))
        tb.addSeparator()

        tb.addWidget(QLabel("SDK:"))
        self.sdk_line = QLineEdit(self.cfg.get("sdk_root", ""))
        self.sdk_line.setFixedWidth(260)
        tb.addWidget(self.sdk_line)
        tb.addWidget(QPushButton(self.tr_("toolbar.pick", "Pick"), clicked=self._pick_folder))
        tb.addWidget(QPushButton(self.tr_("toolbar.rescan", "Rescan tools"), clicked=self._rescan_tools))
        tb.addSeparator()

        tb.addWidget(QLabel("Device:"))
        self.dev_combo = QComboBox()
        self.dev_combo.setEditable(True)
        self.dev_combo.setFixedWidth(220)
        tb.addWidget(self.dev_combo)
        tb.addWidget(QPushButton(self.tr_("settings_extra.refresh", "Refresh"), clicked=self._refresh_devices_toolbar))
        tb.addSeparator()

        tb.addWidget(QLabel("ADB:"))
        tb.addWidget(QPushButton(self.tr_("settings_extra.start", "Start"), clicked=lambda: self._run_adb("start-server")))
        tb.addWidget(QPushButton(self.tr_("settings_extra.kill", "Kill"), clicked=lambda: self._run_adb("kill-server")))

        # Tabs
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.tabs.addTab(self._tab_adb(), "ADB")
        self.tabs.addTab(self._tab_fastboot(), "Fastboot")
        self.tabs.addTab(self._tab_mtk(), "MTK")
        self.tabs.addTab(self._tab_edl(), "Qualcomm")
        self.tabs.addTab(self._tab_scrcpy(), self.tr_("tabs.scrcpy", "Screen Cast"))
        self.tabs.addTab(self._tab_rom(), "ROM")
        self.tabs.addTab(
            SamfwTab(self, t=lambda k,d="": tr_any(self.L, k, d)),
            tr_any(self.L, "apps", "Apps+")
        )
        self.tabs.addTab(self._tab_settings(), self.tr_("tabs.settings", "Settings"))


    def _prompt_out_dir(self):
        """Bắt buộc chọn thư mục xuất mỗi lần chạy Extract."""
        hint = self.payload_out.text().strip() or os.path.join(self.app_dir, "payload_out")
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục để giải nén", hint)
        if not d:
            QMessageBox.information(self, "ROM", "Đã huỷ: chưa chọn thư mục xuất.")
            return None

        # Tạo nếu chưa có + kiểm tra quyền ghi
        try:
            os.makedirs(d, exist_ok=True)
            testfile = os.path.join(d, ".write_test.tmp")
            with open(testfile, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(testfile)
        except Exception as e:
            QMessageBox.warning(self, "ROM", f"Không thể ghi vào thư mục:\n{d}\n\nLỗi: {e}")
            return None

        # Cập nhật ô hiển thị để lần sau gợi ý đúng
        self.payload_out.setText(d)
        return d

    def _adb_path(self):
        return getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")

    def _adb_devices_list(self):
        path = self._adb_path()
        if not path: return []
        try:
            out = subprocess.check_output([path, "devices"], encoding="utf-8", errors="ignore")
            devs = []
            for line in out.splitlines():
                line = line.strip()
                if not line or line.startswith("List of devices"): continue
                parts = line.split()
                if len(parts) >= 2:
                    devs.append((parts[0], parts[1]))
            return devs
        except Exception:
            return []

    def _has_device_normal(self):
        return any(st == "device" for _, st in self._adb_devices_list())

    def _has_device_sideload(self):
        return any(st == "sideload" for _, st in self._adb_devices_list())

    def _wait_for_sideload_state_then_sideload(self, zipf):
        # poll adb devices mỗi 2s tối đa ~5 phút
        self._sd_poll_count = 0
        if not hasattr(self, "_sd_timer"):
            self._sd_timer = QTimer(self)
            self._sd_timer.setInterval(2000)
            self._sd_timer.timeout.connect(lambda: self._on_poll_sideload(zipf))
        self._sd_timer.start()

    def _on_poll_sideload(self, zipf):
        self._sd_poll_count += 1
        if self._has_device_sideload():
            self._sd_timer.stop()
            self.adb_runner.logw.pl("[ADB] Đã thấy thiết bị ở trạng thái 'sideload'. Bắt đầu adb sideload...")
            self._start_sideload_proc(zipf)
            return
        if self._sd_poll_count >= 150:  # ~5 phút
            self._sd_timer.stop()
            self._set_sideload_ui_busy(False)
            self.adb_runner.logw.pl("[ADB] Hết thời gian chờ vào 'sideload'.")
            QMessageBox.warning(self, "ADB", "Không vào được chế độ sideload trong thời gian chờ.")
            return
        self.adb_runner.logw.pl("[ADB] Đang chờ thiết bị vào 'sideload'...")

    def _start_sideload_proc(self, zipf):
        path = self._adb_path()
        if not path:
            QMessageBox.warning(self, "ADB", "adb not found — Rescan tools")
            self._set_sideload_ui_busy(False)
            return

        # reset tiến độ
        self.sd_prog.setRange(0,100); self.sd_prog.setValue(0); self.sd_prog_label.setText("0%")
        self.sd_part_prog.setRange(0,0); self.sd_part_label.setText("Chuẩn bị...")

        # QProcess riêng để parse %
        self.adb_sd_proc = QProcess(self)
        envp = QProcessEnvironment.systemEnvironment()
        envp.insert("PYTHONIOENCODING", "utf-8")
        self.adb_sd_proc.setProcessEnvironment(envp)
        self.adb_sd_proc.setProcessChannelMode(QProcess.MergedChannels)

        # build cmd
        serial_arg = self._device_arg("adb")  # có thể rỗng
        cmd = f'"{path}" {serial_arg}sideload "{zipf}"'
        self.adb_runner.logw.pl(f"$ {cmd}")

        # connect signal
        self.adb_sd_proc.readyReadStandardOutput.connect(
            lambda: self._on_sideload_output(self.adb_sd_proc.readAllStandardOutput()))
        self.adb_sd_proc.readyReadStandardError.connect(
            lambda: self._on_sideload_output(self.adb_sd_proc.readAllStandardError()))
        self.adb_sd_proc.finished.connect(self._on_sideload_done)

        # start
        self.adb_sd_proc.start(cmd)

    def _cancel_sideload(self):
        p = getattr(self, "adb_sd_proc", None)
        if p and p.state() != QProcess.NotRunning:
            self.adb_runner.logw.pl("[ADB] Huỷ sideload (kill process)...")
            try:
                p.kill()
            except Exception:
                pass

    def _on_sideload_output(self, data):
        s = bytes(data).decode("utf-8", "ignore")
        if s:
            self.adb_runner.logw.pl(s)

        # parse % tổng (adb thường in ... 47% ... )
        import re
        for m in re.finditer(r'(\d{1,3})\s*%', s):
            pct = max(0, min(100, int(m.group(1))))
            self.sd_prog.setRange(0,100)
            self.sd_prog.setValue(pct)
            self.sd_prog_label.setText(f"{pct}%")

        # best-effort: phát hiện “bước/partition” qua keyword
        keys = ["system", "system_ext", "product", "vendor", "vendor_dlkm", "system_dlkm",
                "odm", "boot", "dtbo", "vbmeta", "recovery", "modem"]
        lower = s.lower()
        hit = None
        for k in keys:
            if k in lower:
                hit = k; break
        if hit:
            self.sd_part_prog.setRange(0,0)  # indeterminate cho từng bước
            self.sd_part_label.setText(f"{hit}")

    def _on_sideload_done(self, code, status):
        self.sd_prog.setRange(0,100)
        if code == 0:
            self.sd_prog.setValue(100); self.sd_prog_label.setText("100%")
            self.sd_part_prog.setRange(0,100); self.sd_part_prog.setValue(100)
            self.sd_part_label.setText("Hoàn tất")
            self.adb_runner.logw.pl("[ADB] Sideload hoàn tất.")
        else:
            self.adb_runner.logw.pl(f"[ADB] Sideload kết thúc với mã lỗi {code}.")
        self._set_sideload_ui_busy(False)

    def _apply_toolbar(self):
        self.cfg["lang"] = "vi" if self.lang_combo.currentIndex() == 0 else "en"
        self.cfg["theme"] = self.theme_combo.currentText()
        self.cfg["density"] = self.density_combo.currentText()
        self.cfg["sdk_root"] = self.sdk_line.text().strip()
        self._save_cfg()
        self.L = load_i18n(self.app_dir, self.cfg["lang"])
        self._apply_theme()
        self.tabs.deleteLater()
        for tb in self.findChildren(QToolBar):
            tb.deleteLater()
        self._build_ui()

    def _pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Pick SDK folder", self.sdk_line.text() or os.getcwd())
        if d:
            self.sdk_line.setText(d)

    def _status_label(self, path):
        ok = bool(path)
        color = "#79d279" if ok else "#ff6b6b"
        txt = self.tr_("common.found", "FOUND") if ok else self.tr_("common.missing", "MISSING")
        return f"<span style='color:{color}'>{txt}</span>"

    def _rescan_tools(self):
        # Ưu tiên thư mục SDK root do bạn chọn trên toolbar
        roots = [self.sdk_line.text(), os.path.join(self.app_dir, "tools"), self.app_dir, os.getcwd()]

        # ADB/Fastboot/scrcpy/MTK/EDL (dò nhanh + quét sâu)
        self.adb      = find_tool_many(["adb.exe","adb"], roots, deep=True)
        self.fastboot = find_tool_many(["fastboot.exe","fastboot"], roots, deep=True)
        self.scrcpy   = find_tool_many(["scrcpy.exe","scrcpy"], roots, deep=True)
        self.mtk      = find_tool_many(["mtkclient.exe","mtkclient","mtk.exe","mtk"], roots, deep=True)
        self.edl      = find_tool_many(["edl.exe","edl.py","edl"], roots, deep=True)

        # ROM tools:
        #  - payload-dumper-go
        self.payload_go = find_tool_many(
            ["payload-dumper-go.exe","payload-dumper-go"], roots, deep=True
        )
        #  - console script: cả 2 tên (gạch dưới và gạch nối)
        self.payload_cons = find_tool_many(
            ["payload_dumper.exe","payload_dumper","payload-dumper.exe","payload-dumper"],
            roots, deep=True
        )
        #  - wrapper python (fallback cho --list nếu không có go)
        self.payload_py = find_tool_many(["payload_wrapper.py","payload_dumper.py"], roots, deep=True)

        self.cfg["paths"] = {
            "adb": self.adb, "fastboot": self.fastboot, "scrcpy": self.scrcpy,
            "mtk": self.mtk, "edl": self.edl,
            "payload_go": self.payload_go,
            "payload_cons": self.payload_cons,
            "payload_py": self.payload_py,
        }
        self._save_cfg()

        # cập nhật label trạng thái (nếu có)
        for lab, path in [
            (getattr(self, "lbl_adb", None), self.adb),
            (getattr(self, "lbl_fb", None), self.fastboot),
            (getattr(self, "lbl_mtk", None), self.mtk),
            (getattr(self, "lbl_edl", None), self.edl),
            (getattr(self, "lbl_scrcpy", None), self.scrcpy),
            (getattr(self, "lbl_payload", None), (self.payload_go or self.payload_cons or self.payload_py)),
        ]:
            if lab: lab.setText(self._status_label(path))

    def _rescan_tools_near_payload(self):
        """Ưu tiên dò tool ở cùng thư mục payload.bin (user muốn 'tự nhận cùng thư mục')."""
        roots = [self.sdk_line.text(), os.path.join(self.app_dir, "tools"), self.app_dir, os.getcwd()]
        p = getattr(self, "payload_file", None)
        if isinstance(p, QLineEdit):
            pf = p.text().strip()
            if pf:
                roots.insert(0, os.path.dirname(pf))
        self.payload_go = find_tool("payload-dumper-go.exe" if os.name == "nt" else "payload-dumper-go", roots)
        self.payload_py = (find_tool("payload_wrapper.py", roots) or find_tool("payload_dumper.py", roots))
        if hasattr(self, "lbl_payload"):
            self.lbl_payload.setText(self._status_label(self.payload_go or self.payload_py))

    def _refresh_devices_toolbar(self):
        ser = []
        path = getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")
        if path:
            try:
                out = subprocess.check_output([path, "devices"], encoding="utf-8", errors="ignore")
                for line in out.splitlines():
                    if line.strip().endswith("device") and "\t" in line:
                        ser.append(line.split("\t")[0])
            except Exception:
                pass
        pathfb = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        if pathfb:
            try:
                out = subprocess.check_output([pathfb, "devices"], encoding="utf-8", errors="ignore")
                for line in out.splitlines():
                    if line.strip() and "fastboot" in line:
                        s = line.split()[0]
                        if s not in ser:
                            ser.append(s)
            except Exception:
                pass
        self.dev_combo.clear()
        self.dev_combo.addItems(ser)

    def _device_arg(self, which):
        serial = self.dev_combo.currentText().strip()
        return f'-s "{serial}" ' if serial else ""

    # ---------------------- ADB TAB ----------------------
    def _tab_adb(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(8, 8, 8, 8)
        l.setSpacing(6)

        # Hàng trạng thái ADB (FOUND/MISSING)
        row = QHBoxLayout()
        self.lbl_adb = QLabel(self._status_label(None))
        row.addWidget(QLabel(self.tr_("adb.status") + ": "))
        row.addWidget(self.lbl_adb)
        row.addStretch(1)
        l.addLayout(row)

        # ==== ADB qua Wi-Fi (gọn) ====
        wifi = Collapsible(self.tr_("adb.wireless", "ADB over Wi-Fi (easy)"))
        l.addWidget(wifi)
        g = QGridLayout(); wifi.body().addLayout(g)
        self.wifi_port = QLineEdit("5555")
        self.wifi_ipport = QLineEdit("192.168.0.100:5555")
        self.wifi_code = QLineEdit("000000")
        g.addWidget(QLabel(self.tr_("adb.tcpip", "Open TCPIP")), 0, 0)
        g.addWidget(self.wifi_port, 0, 1)
        g.addWidget(QPushButton(self.tr_("common.run", "Run"),
                                clicked=lambda: self._run_adb(f"tcpip {self.wifi_port.text().strip()}")), 0, 2)
        g.addWidget(QLabel(self.tr_("adb.ipport", "IP:Port")), 1, 0)
        g.addWidget(self.wifi_ipport, 1, 1)
        g.addWidget(QPushButton(self.tr_("adb.connect", "Connect"),
                                clicked=lambda: self._run_adb(f"connect {self.wifi_ipport.text().strip()}")), 1, 2)
        g.addWidget(QLabel(self.tr_("adb.pair_code", "Pair code")), 2, 0)
        g.addWidget(self.wifi_code, 2, 1)
        g.addWidget(QPushButton(self.tr_("adb.pair", "Pair"),
                                clicked=lambda: self._run_adb(f"pair {self.wifi_ipport.text().strip()} {self.wifi_code.text().strip()}")), 2, 2)
        g.addWidget(QPushButton(self.tr_("adb.forget_pair", "Forget pair (pair --forget)"),
                                clicked=self._wifi_forget), 3, 0)
        g.addWidget(QPushButton(self.tr_("adb.disconnect", "Disconnect"),
                                clicked=lambda: self._run_adb(f"disconnect {self.wifi_ipport.text().strip()}")), 3, 1)
        g.addWidget(QPushButton(self.tr_("adb.disconnect_all", "Disconnect all Wi-Fi"),
                                clicked=lambda: self._run_adb("disconnect")), 3, 2)

        # ==== Sideload ====
        sl = Collapsible(self.tr_("adb.sideload", "Sideload Update (OTA/ROM)"))
        l.addWidget(sl)
        sg = QGridLayout(); sl.body().addLayout(sg)

        self.sd_zip = QLineEdit()
        btn_pick = QPushButton(self.tr_("adb.choose_zip", "Pick ROM .zip"))
        btn_pick.clicked.connect(lambda: self._pick_file(self.sd_zip, "ZIP (*.zip)"))
        sg.addWidget(QLabel(self.tr_("adb.zip", "ROM file (.zip)")), 0, 0)
        sg.addWidget(self.sd_zip, 0, 1)
        sg.addWidget(btn_pick, 0, 2)

        # Nút chạy
        row = QHBoxLayout()
        self.sd_run_flow = QPushButton(self.tr_("adb.run_flow", "Run chain (devices → reboot sideload → sideload)"))
        self.sd_run_only = QPushButton(self.tr_("adb.just_sideload", "Only 'adb sideload'"))
        self.sd_cancel   = QPushButton(self.tr_("adb.cancel", "Cancel sideload"))
        self.sd_cancel.setEnabled(False)
        row.addWidget(self.sd_run_flow)
        row.addWidget(self.sd_run_only)
        row.addWidget(self.sd_cancel)
        sl.body().addLayout(row)
        # ngay sau sl.body().addLayout(row)
        multi_row = QHBoxLayout()
        btn_multi = QPushButton(self.tr_("adb.multi_sideload","Sideload nhiều máy…"), clicked=self._open_multi_sideload)
        multi_row.addWidget(btn_multi)
        multi_row.addStretch(1)
        sl.body().addLayout(multi_row)

        # Hàng 1: Tiến độ (tổng)
        pr = QHBoxLayout()
        self.sd_prog = QProgressBar()
        self.sd_prog.setRange(0, 100)
        self.sd_prog.setValue(0)
        self.sd_prog.setTextVisible(False)     # không hiển thị 0% mặc định
        self.sd_prog.setFixedHeight(16)

        self.sd_pct = QLabel("0%")
        self.sd_pct.setMinimumWidth(44)
        self.sd_pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        pr.addWidget(QLabel(self.tr_("adb.progress", "Tiến độ") + ":"))
        pr.addWidget(self.sd_prog, 1)
        pr.addWidget(self.sd_pct)
        sl.body().addLayout(pr)

        # Hàng 2: Đang xử lý (NGẮN – CHỈ HIỆN KHI CHẠY)
        self.sd_proc_row = QWidget()                 # bọc riêng để ẩn/hiện
        pr2 = QHBoxLayout(self.sd_proc_row)
        pr2.setContentsMargins(0, 0, 0, 0)

        self.sd_part_prog = QProgressBar()           # LUÔN 0..100 (không indeterminate)
        self.sd_part_prog.setRange(0, 100)
        self.sd_part_prog.setValue(0)
        self.sd_part_prog.setTextVisible(False)
        self.sd_part_prog.setFixedHeight(16)
        self.sd_part_prog.setMaximumWidth(360)       # ngắn – dễ nhìn
        self.sd_part_prog.setMinimumWidth(240)

        self.sd_part_label = QLabel("—")
        self.sd_part_label.setMinimumWidth(160)

        pr2.addWidget(QLabel(self.tr_("adb.processing", "Đang xử lý") + ":"))
        pr2.addWidget(self.sd_part_prog, 0)          # không giãn hết chiều ngang
        pr2.addSpacing(8)
        pr2.addWidget(self.sd_part_label, 1)

        self.sd_proc_row.setVisible(False)           # ẨN mặc định
        sl.body().addWidget(self.sd_proc_row)

        # (tùy chọn) style cho 2 thanh
        bar_css = """
        QProgressBar { border: 1px solid #444; border-radius: 4px; height: 12px; background: #202020; }
        QProgressBar::chunk { background: #2d8cff; }
        """
        self.sd_prog.setStyleSheet(bar_css)
        self.sd_part_prog.setStyleSheet(bar_css)

        # Gắn handler
        self.sd_run_flow.clicked.connect(self._run_sideload_flow)
        self.sd_run_only.clicked.connect(self._run_sideload_only)
        self.sd_cancel.clicked.connect(self._cancel_sideload)

        # ==== Quick actions ====
        quick = Collapsible(self.tr_("adb.quick", "Quick actions"))
        l.addWidget(quick)
        hb = QHBoxLayout(); quick.body().addLayout(hb)
        def b(txt, cmd): hb.addWidget(QPushButton(txt, clicked=lambda _, c=cmd: self._run_adb(c)))
        for txt, cmd in [
            (self.tr_("adb.devices", "List devices"), "devices"),
            (self.tr_("adb.reboot", "Reboot"), "reboot"),
            (self.tr_("adb.bootloader", "Bootloader"), "reboot bootloader"),
            (self.tr_("adb.recovery", "Recovery"), "reboot recovery"),
            (self.tr_("adb.userspace", "Userspace"), "reboot userspace"),
            (self.tr_("adb.fastbootd", "Fastbootd"), "reboot fastboot"),
            (self.tr_("adb.root", "ADB Root"), "root"),
            (self.tr_("adb.unroot", "ADB Unroot"), "unroot"),
            ("disable-verity", "disable-verity"),
            ("remount", "remount"),
        ]: b(txt, cmd)

        self.adb_runner = Runner("ADB", log_file_getter=self._get_log_path_if_enabled)
        l.addWidget(self.adb_runner, 1)
        return w
    def _open_multi_sideload(self):
        dlg = MultiSideloadDialog(self)
        dlg.resize(900, 520)
        dlg.show()   # modeless, không chặn app; refresh toolbar sẽ không làm dừng sideload

    def _wifi_forget(self):
        ip = self.wifi_ipport.text().strip()
        path = getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")
        if not path:
            return
        cmd = f'"{path}" {self._device_arg("adb")}pair --forget {ip}'
        self.adb_runner.run(cmd)

    def _run_adb(self, args):
        path = getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")
        if not path:
            self.statusBar().showMessage("adb not found — Rescan tools", 3000)
            return
        self.adb_runner.run(f'"{path}" {self._device_arg("adb")}{args}')

    def _pick_file(self, line: QLineEdit, flt="All (*)"):
        f, _ = QFileDialog.getOpenFileName(self, self.tr_("common.pick_file", "Pick file"), "", flt)
        if f:
            line.setText(f)

    def _run_chain(self, runner: Runner, cmds: list):
        if not cmds:
            return
        idx = {"i": 0}
        def step():
            if idx["i"] >= len(cmds):
                return
            runner.run(cmds[idx["i"]])
            def on_done(code, status):
                try:
                    runner.proc.finished.disconnect(on_done)
                except Exception:
                    pass
                idx["i"] += 1
                step()
            runner.proc.finished.connect(on_done)
        step()
    # ---------- Sideload helpers ----------
    def _set_sideload_ui_busy(self, busy: bool):
        busy = bool(busy)
        self.sd_run_flow.setEnabled(not busy)
        self.sd_run_only.setEnabled(not busy)
        self.sd_cancel.setEnabled(busy)


    def _reset_sideload_ui(self, indeterminate=False):
        # Tổng
        if indeterminate:
            self.sd_prog.setRange(0, 0)      # chỉ dùng khi đang reboot vào sideload
            self.sd_pct.setText("...")
        else:
            self.sd_prog.setRange(0, 100)
            self.sd_prog.setValue(0)
            self.sd_pct.setText("0%")

        # Hàng “Đang xử lý”: LUÔN định mức 0..100, ẨN khi chưa chạy
        self.sd_part_prog.setRange(0, 100)
        self.sd_part_prog.setValue(0)
        self.sd_part_label.setText("—")
        self.sd_proc_row.setVisible(False)    # ẨN mặc định

        # tắt parser khi chưa sideload
        self.adb_runner.set_tap(None)

    def _sideload_tap(self, chunk: str):
        """Bắt % của adb sideload; cập nhật thanh tổng và thanh 'đang xử lý' (mirror %)."""
        import re
        if not self.sd_proc_row.isVisible():
            self.sd_proc_row.setVisible(True)     # chỉ hiện khi bắt đầu có output
            self.sd_part_label.setText(self.tr_("adb.sending", "Sending package..."))

        # lấy số % cuối cùng trong block (47%, (~47%), 47 % ...)
        m = None
        for m in re.finditer(r"(\d{1,3})\s*%", chunk):
            pass
        if m:
            p = max(0, min(100, int(m.group(1))))
            # Tổng
            self.sd_prog.setRange(0, 100)
            self.sd_prog.setValue(p)
            self.sd_pct.setText(f"{p}%")
            # Processing: KHÔNG indeterminate, mirror % tổng
            self.sd_part_prog.setValue(p)

        # đoán tên bước cho label (best-effort)
        low = chunk.lower()
        for key in ["system","system_ext","product","vendor","vendor_dlkm","system_dlkm",
                    "odm","boot","dtbo","vbmeta","recovery","modem","payload","updating"]:
            if key in low:
                self.sd_part_label.setText(key)
                break

    def _cancel_sideload(self):
        p = getattr(self, "adb_runner", None)
        if p and p.proc:
            try: p.proc.kill()
            except Exception: pass
        # reset giao diện
        self.sd_prog.setRange(0, 100)
        self.sd_prog.setValue(0)
        self.sd_pct.setText("0%")
        self.sd_part_prog.setValue(0)
        self.sd_part_label.setText(self.tr_("adb.cancelled", "Cancelled"))
        self.sd_proc_row.setVisible(False)
        self.sd_cancel.setEnabled(False)

    def _run_sideload_flow(self):
        path = getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")
        zipf = self.sd_zip.text().strip()
        if not path or not zipf:
            QMessageBox.warning(self, "ADB", "Missing adb or ROM .zip")
            return

        self._reset_sideload_ui(indeterminate=False)
        self.sd_proc_row.setVisible(True)         # <- CHỈ hiện khi bắt đầu sideload
        self.sd_part_prog.setValue(0)
        self.sd_part_label.setText(self.tr_("adb.sending", "Sending package..."))
        self.adb_runner.set_tap(self._sideload_tap)

        # B1: devices
        cmd1 = f'"{path}" {self._device_arg("adb")}devices'
        self.adb_runner.run(cmd1)

        def _b2(_c, _s):
            try: self.adb_runner.proc.finished.disconnect(_b2)
            except Exception: pass
            self._reset_sideload_ui(indeterminate=True)
            self.adb_runner.run(f'"{path}" {self._device_arg("adb")}reboot sideload')
            self.adb_runner.proc.finished.connect(_b3)

        def _b3(_c, _s):
            try: self.adb_runner.proc.finished.disconnect(_b3)
            except Exception: pass
            self._reset_sideload_ui(indeterminate=False)
            self.adb_runner.set_tap(self._sideload_tap)
            self.adb_runner.run(f'"{path}" {self._device_arg("adb")}sideload "{zipf}"')
            self.adb_runner.proc.finished.connect(_done)

        def _done(code, _s):
            try: self.adb_runner.proc.finished.disconnect(_done)
            except Exception: pass
            self.adb_runner.set_tap(None)
            self.sd_prog.setRange(0, 100); self.sd_prog.setValue(100); self.sd_pct.setText("100%")
            self.sd_part_prog.setValue(100)
            self.sd_part_label.setText(self.tr_("adb.done", "Done"))
            self.sd_proc_row.setVisible(False)        # <- ẨN lại sau khi xong
            self._set_sideload_ui_busy(False)

            if code == 0:
                self.sd_prog.setRange(0, 100); self.sd_prog.setValue(100); self.sd_pct.setText("100%")
                self.sd_part_prog.setRange(0, 100); self.sd_part_prog.setValue(100)
                self.sd_part_label.setText(self.tr_("adb.done", "Done"))
            else:
                self.sd_part_label.setText(f"exit {code}")
            self._set_sideload_ui_busy(False)

        self.adb_runner.proc.finished.connect(_b2)

    def _run_sideload_only(self):
        path = getattr(self, "adb", None) or self.cfg.get("paths", {}).get("adb")
        zipf = self.sd_zip.text().strip()
        if not path or not zipf:
            QMessageBox.warning(self, "ADB", "Missing adb or ROM .zip")
            return
        self._set_sideload_ui_busy(True)
        self._reset_sideload_ui(indeterminate=False)
        self.adb_runner.set_tap(self._sideload_tap)
        self.adb_runner.run(f'"{path}" {self._device_arg("adb")}sideload "{zipf}"')
        def _done(code, _s):
            try: self.adb_runner.proc.finished.disconnect(_done)
            except Exception: pass
            self.adb_runner.set_tap(None)
            if code == 0:
                self.sd_prog.setValue(100); self.sd_pct.setText("100%")
                self.sd_part_prog.setRange(0, 100); self.sd_part_prog.setValue(100)
                self.sd_part_label.setText(self.tr_("adb.done", "Done"))
            else:
                self.sd_part_label.setText(f"exit {code}")
            self._set_sideload_ui_busy(False)
        self.adb_runner.proc.finished.connect(_done)
    def _fastboot_path(self):
        return getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot") or "fastboot"

    def _pick_fastboot_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục ROM/raw", os.getcwd())
        if not d: return
        self.fb_dir.setText(d)
        self._scan_fastboot()

    def _scan_fastboot(self):
        """Quét thư mục: script .cmd chuẩn + .img/.bin..."""
        base = self.fb_dir.text().strip()
        self.fb_script.clear()
        if not base or not os.path.isdir(base):
            QMessageBox.information(self, "Fastboot", "Chưa chọn thư mục hợp lệ.")
            return

        # ưu tiên các tên quen thuộc
        prefer = [
            "flash_raw_and_wipe_data.cmd","flash_raw.cmd",
            "flash_all.cmd","flashall_FTM.cmd","flashall_AFT.cmd"
        ]
        found = []
        for n in prefer:
            p = os.path.join(base, n)
            if os.path.isfile(p): found.append(p)

        # thêm các .cmd khác có chữ 'fastboot'
        for f in os.listdir(base):
            if f.lower().endswith(".cmd"):
                p = os.path.join(base, f)
                try:
                    with open(p, "r", encoding="utf-8", errors="ignore") as fh:
                        txt = fh.read().lower()
                    if "fastboot" in txt and p not in found:
                        found.append(p)
                except Exception:
                    pass

        if not found:
            QMessageBox.information(self, "Fastboot", "Không tìm thấy script .cmd trong thư mục.")
            return

        for p in found:
            self.fb_script.addItem(os.path.basename(p), p)

        # tự parse script đầu tiên
        self._parse_script_to_table()

    def _resolve_cmd_path_tokens(self, path_in_cmd, script_dir):
        """Xử lý %~dp0, trỏ về absolute; loại dấu nháy."""
        s = (path_in_cmd or "").strip().strip('"').strip()
        if not s: return s
        s = s.replace("%~dp0", script_dir + os.sep).replace("%cd%", script_dir)
        if not os.path.isabs(s):
            s = os.path.normpath(os.path.join(script_dir, s))
        return s

    def _parse_script_to_table(self):
        """Đọc script hiện tại và điền bảng phân vùng."""
        self.fb_table.setRowCount(0)
        idx = self.fb_script.currentIndex()
        if idx < 0: return
        path = self.fb_script.itemData(idx)
        if not path or not os.path.isfile(path): return
        script_dir = os.path.dirname(path)

        steps = []  # list of dict: {part, file, size, cmd}
        wipe_hint = False

        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for raw in f:
                    line = raw.strip()
                    if not line or line.startswith("::") or line.startswith("REM "):
                        continue
                    low = line.lower()
                    # Các mẫu lệnh phổ biến
                    # fastboot [opt] flash <part> <file>
                    if "fastboot" in low and " flash " in low:
                        # cắt "fastboot" ... "flash" "part" "file"
                        try:
                            tokens = line.replace("\t"," ").split()
                            # tìm chỉ số "flash"
                            fi = [i for i,t in enumerate(tokens) if t.lower()=="flash"]
                            if not fi: continue
                            i = fi[0]
                            part = tokens[i+1]
                            fpath = " ".join(tokens[i+2:])  # phòng file có khoảng trắng đã để trong ""
                            fpath = fpath.strip().strip('"')
                            fpath = self._resolve_cmd_path_tokens(fpath, script_dir)
                            size = os.path.getsize(fpath) if os.path.exists(fpath) else 0
                            steps.append({"part": part, "file": fpath, "size": size, "cmd": line})
                        except Exception:
                            pass
                    # erase/format (tuỳ chọn hiển thị)
                    elif "fastboot" in low and (" erase " in low or " format " in low):
                        if "userdata" in low or "cache" in low: wipe_hint = True
                        # vẫn thêm vào bảng để có thể tick chạy
                        try:
                            tokens = line.replace("\t"," ").split()
                            pi = [i for i,t in enumerate(tokens) if t.lower() in ("erase","format")]
                            if not pi: continue
                            i = pi[0]; part = tokens[i+1] if len(tokens)>i+1 else "unknown"
                            steps.append({"part": f"{tokens[i]}:{part}", "file": "", "size": 0, "cmd": line})
                        except Exception:
                            pass
        except Exception as e:
            QMessageBox.warning(self, "Fastboot", f"Không đọc được script:\n{path}\n\n{e}")
            return

        # điền bảng
        for st in steps:
            r = self.fb_table.rowCount(); self.fb_table.insertRow(r)
            it = QTableWidgetItem(st["part"]); it.setCheckState(Qt.Checked)
            it.setData(Qt.UserRole, st)  # lưu dict bước
            self.fb_table.setItem(r, 0, it)
            self.fb_table.setItem(r, 1, QTableWidgetItem(st["file"]))
            self.fb_table.setItem(r, 2, QTableWidgetItem(str(st["size"])))
            self.fb_table.setItem(r, 3, QTableWidgetItem(self._human(st["size"])))

        if wipe_hint:
            self.fb_wipe_data.setChecked(True)
    def _fb_sel_all(self, val: bool):
        from PySide6.QtCore import Qt as _Qt
        for r in range(self.fb_table.rowCount()):
            it = self.fb_table.item(r, 0)
            if it: it.setCheckState(_Qt.Checked if val else _Qt.Unchecked)

    def _fb_sel_inv(self):
        from PySide6.QtCore import Qt as _Qt
        for r in range(self.fb_table.rowCount()):
            it = self.fb_table.item(r, 0)
            if it:
                it.setCheckState(_Qt.Unchecked if it.checkState()==_Qt.Checked else _Qt.Checked)

    def _fb_export_selected(self):
        if self.fb_table.rowCount()==0:
            QMessageBox.information(self, "Fastboot", "Không có mục để xuất.")
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Lưu script .cmd", os.path.join(self.fb_dir.text().strip() or os.getcwd(), "flash_selected.cmd"), "CMD (*.cmd)")
        if not fn: return
        lines = ["@echo off", "setlocal EnableExtensions EnableDelayedExpansion", "cd /d \"%~dp0\"", ""]
        fb = self._fastboot_path()
        slot = self.fb_slot.currentText().strip()
        if slot in ("a","b"): lines.append(f"\"{fb}\" --set-active={slot}")
        for r in range(self.fb_table.rowCount()):
            it = self.fb_table.item(r, 0)
            if it and it.checkState()==Qt.Checked:
                st = it.data(Qt.UserRole) or {}
                cmd = st.get("cmd","").strip()
                if cmd:
                    # thay đường dẫn abs về tương đối nếu nằm trong thư mục fb_dir
                    base = self.fb_dir.text().strip()
                    if base and os.path.isabs(base):
                        fpath = st.get("file","")
                        if fpath and fpath.lower().startswith(base.lower()):
                            rel = os.path.relpath(fpath, base).replace(os.sep, "\\")
                            cmd = cmd.replace(fpath, rel)
                    lines.append(cmd)
        if self.fb_after_reboot.isChecked():
            lines.append(f"\"{fb}\" reboot")
        try:
            with open(fn, "w", encoding="utf-8") as f:
                f.write("\r\n".join(lines) + "\r\n")
            QMessageBox.information(self, "Fastboot", f"Đã xuất:\n{fn}")
        except Exception as e:
            QMessageBox.warning(self, "Fastboot", f"Lỗi khi lưu:\n{e}")
    def _collect_fastboot_queue(self):
        """Tạo queue lệnh fastboot từ bảng đã tick."""
        fb = self._fastboot_path()
        slot = self.fb_slot.currentText().strip()

        queue = []
        total_bytes = 0

        # set-active nếu chọn
        if slot in ("a","b"):
            queue.append({"desc":"set-active", "cmd": f"\"{fb}\" --set-active={slot}", "size":0, "part":"(slot)"})

        for r in range(self.fb_table.rowCount()):
            it = self.fb_table.item(r, 0)
            if not it or it.checkState()!=Qt.Checked: continue
            st = it.data(Qt.UserRole) or {}
            part = st.get("part","")
            fpath = st.get("file","")
            size = int(st.get("size") or 0)
            # Nếu là erase/format
            low = part.lower()
            if low.startswith("erase:") or low.startswith("format:"):
                verb, p = part.split(":",1)
                queue.append({"desc":part, "cmd": f"\"{fb}\" {verb} {p}", "size":0, "part":p})
                continue
            # Flash
            if fpath:
                queue.append({"desc":f"flash {part}", "cmd": f"\"{fb}\" flash {part} \"{fpath}\"", "size":size, "part":part})
                total_bytes += max(0,size)

        # wipe data nếu bật và chưa có trong script
        if self.fb_wipe_data.isChecked():
            queue.append({"desc":"erase userdata", "cmd": f"\"{fb}\" erase userdata", "size":0, "part":"userdata"})

        if self.fb_after_reboot.isChecked():
            queue.append({"desc":"reboot", "cmd": f"\"{fb}\" reboot", "size":0, "part":"(reboot)"})

        return queue, total_bytes

    def _start_fastboot_flash(self):
        fb = self._fastboot_path()
        if not fb:
            QMessageBox.warning(self, "Fastboot", "Không tìm thấy fastboot. Hãy Rescan tools.")
            return
        queue, total = self._collect_fastboot_queue()
        if not queue:
            QMessageBox.information(self, "Fastboot", "Chưa chọn mục nào để flash.")
            return
        self.fb_total_bytes = total
        self.fb_done_bytes = 0
        self.fb_prog.setRange(0,100); self.fb_prog.setValue(0); self.fb_pct.setText("0%")
        self.fb_part_prog.setRange(0,100); self.fb_part_prog.setValue(0); self.fb_part_label.setText("—")

        self.fb_run.setEnabled(False); self.fb_cancel.setEnabled(True)

        self.fastboot_queue = queue
        self._run_next_fastboot_cmd()

    def _run_next_fastboot_cmd(self):
        if not getattr(self, "fastboot_queue", None):
            self._finish_fastboot_flash()
            return
        step = self.fastboot_queue.pop(0)
        self.fb_current_step = step
        # Cập nhật nhãn
        part = step.get("part","—")
        self.fb_part_label.setText(part)
        # Hiển thị tiến độ phân vùng: nếu biết size -> reset 0; nếu 0 -> giữ 0
        self.fb_part_prog.setValue(0)

        # Hook parser output để bắt mốc "sending/writing/OKAY" và cập nhật theo bước
        self.fastboot_runner.set_tap(self._on_fastboot_output)

        cmd = step["cmd"]
        self.fastboot_runner.run(cmd)

    def _on_fastboot_output(self, text: str):
        """Log đã có; ở đây chỉ cập nhật tiến độ theo mốc."""
        if not text: return
        low = text.lower()
        st = getattr(self, "fb_current_step", {}) or {}
        size = int(st.get("size") or 0)

        # Mốc "sending" -> set 50% phần hiện tại
        if "sending '" in low or "sending '" in text:
            self.fb_part_prog.setValue(40 if size>0 else 10)
        # Mốc "writing" -> 80%
        if "writing '" in low or "writing '" in text:
            self.fb_part_prog.setValue(80 if size>0 else 50)
        # OKAY/finished -> 100% phần hiện tại + dồn tổng
        if "okay" in low or "finished" in low or "total time" in low:
            self.fb_part_prog.setValue(100)
            # dồn tổng (stepwise)
            if size>0:
                self.fb_done_bytes = min(self.fb_total_bytes, self.fb_done_bytes + size)
                pct = int(round((self.fb_done_bytes*100.0)/(self.fb_total_bytes or 1)))
                self.fb_prog.setRange(0,100); self.fb_prog.setValue(pct); self.fb_pct.setText(f"{pct}%")

    def _on_fastboot_done(self, code, _status):
        # chuyển bước
        self.fastboot_runner.set_tap(None)
        if code != 0:
            self.fastboot_runner.logw.pl(f"[!] Lệnh lỗi, dừng tại: {self.fb_current_step.get('desc','')}")
            self.fb_cancel.setEnabled(False); self.fb_run.setEnabled(True)
            return
        # tiếp
        self._run_next_fastboot_cmd()

    def _finish_fastboot_flash(self):
        self.fb_prog.setRange(0,100); self.fb_prog.setValue(100); self.fb_pct.setText("100%")
        self.fb_part_prog.setValue(100); self.fb_part_label.setText("Hoàn tất")
        self.fb_cancel.setEnabled(False); self.fb_run.setEnabled(True)

    def _cancel_fastboot(self):
        p = getattr(self.fastboot_runner, "proc", None)
        if p:
            try: p.kill()
            except Exception: pass
        self.fastboot_runner.set_tap(None)
        self.fb_cancel.setEnabled(False); self.fb_run.setEnabled(True)

    # ---------------------- FASTBOOT TAB ----------------------
    def _tab_fastboot(self):
        from PySide6.QtWidgets import QSplitter
        w = QWidget()
        L = QVBoxLayout(w); L.setContentsMargins(8,8,8,8); L.setSpacing(8)

        # Hàng trạng thái tool
        row = QHBoxLayout()
        self.lbl_fb = QLabel(self._status_label(None))
        row.addWidget(QLabel("Fastboot:"))
        row.addWidget(self.lbl_fb)
        row.addStretch(1)
        # nút tiện ích
        btn_dev = QPushButton("fastboot devices", clicked=lambda: self._run_fastboot("devices"))
        btn_reb = QPushButton("Reboot bootloader", clicked=lambda: self._run_adb("reboot bootloader"))
        btn_fb_reb = QPushButton("Reboot system", clicked=lambda: self._run_fastboot("reboot"))
        row.addWidget(btn_dev); row.addWidget(btn_reb); row.addWidget(btn_fb_reb)
        L.addLayout(row)

        # Splitter: trên (cấu hình + bảng), dưới (log)
        split = QSplitter(Qt.Vertical, w); L.addWidget(split, 1)

        top = QWidget(); split.addWidget(top)
        tL = QVBoxLayout(top); tL.setContentsMargins(0,0,0,0); tL.setSpacing(8)

        # Chọn thư mục raw/script
        box = Collapsible("Chạy ROM (raw / script .cmd)")
        tL.addWidget(box)
        g = QGridLayout(); box.body().addLayout(g)

        self.fb_dir = QLineEdit()
        btn_pick = QPushButton("Chọn thư mục", clicked=self._pick_fastboot_dir)
        btn_scan = QPushButton("Quét", clicked=self._scan_fastboot)
        g.addWidget(QLabel("Thư mục ROM"), 0, 0)
        g.addWidget(self.fb_dir, 0, 1)
        g.addWidget(btn_pick, 0, 2)
        g.addWidget(btn_scan, 0, 3)

        self.fb_script = QComboBox()
        self.fb_script.currentIndexChanged.connect(self._parse_script_to_table)
        g.addWidget(QLabel("Script .cmd"), 1, 0)
        g.addWidget(self.fb_script, 1, 1, 1, 3)

        # Tùy chọn
        opt = QHBoxLayout(); box.body().addLayout(opt)
        self.fb_after_reboot = QCheckBox("Reboot khi xong"); self.fb_after_reboot.setChecked(True)
        self.fb_wipe_data = QCheckBox("Wipe data (nếu script có)")
        self.fb_slot = QComboBox(); self.fb_slot.addItems(["auto","a","b"])
        opt.addWidget(self.fb_after_reboot); opt.addWidget(self.fb_wipe_data)
        opt.addWidget(QLabel("Slot:")); opt.addWidget(self.fb_slot)
        opt.addStretch(1)

        # Thanh công cụ chọn nhanh + export
        sel = QHBoxLayout(); box.body().addLayout(sel)
        btn_all  = QPushButton("Chọn tất cả", clicked=lambda: self._fb_sel_all(True))
        btn_none = QPushButton("Bỏ chọn", clicked=lambda: self._fb_sel_all(False))
        btn_inv  = QPushButton("Đảo chọn", clicked=self._fb_sel_inv)
        btn_exp  = QPushButton("Xuất script đã chọn", clicked=self._fb_export_selected)
        sel.addWidget(btn_all); sel.addWidget(btn_none); sel.addWidget(btn_inv)
        sel.addStretch(1); sel.addWidget(btn_exp)

        # Bảng: [✓] Phân vùng | Tệp | Size (bytes) | Kích thước
        self.fb_table = QTableWidget(0, 4)
        self.fb_table.setHorizontalHeaderLabels(["Phân vùng","Tệp","Size","Kích thước"])
        self.fb_table.horizontalHeader().setStretchLastSection(True)
        self.fb_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.fb_table.setMinimumHeight(360)
        box.body().addWidget(self.fb_table, 1)

        # Tiến độ
        pr1 = QHBoxLayout()
        self.fb_prog = QProgressBar(); self.fb_prog.setRange(0,100); self.fb_prog.setValue(0); self.fb_prog.setTextVisible(False); self.fb_prog.setFixedHeight(16)
        self.fb_pct  = QLabel("0%"); self.fb_pct.setMinimumWidth(48); self.fb_pct.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        pr1.addWidget(QLabel("Tiến độ:")); pr1.addWidget(self.fb_prog, 1); pr1.addWidget(self.fb_pct)
        box.body().addLayout(pr1)

        # Đang xử lý (ngắn)
        pr2 = QHBoxLayout()
        self.fb_part_prog = QProgressBar(); self.fb_part_prog.setRange(0,100); self.fb_part_prog.setValue(0); self.fb_part_prog.setTextVisible(False); self.fb_part_prog.setFixedHeight(16); self.fb_part_prog.setMaximumWidth(360); self.fb_part_prog.setMinimumWidth(240)
        self.fb_part_label = QLabel("—"); self.fb_part_label.setMinimumWidth(160)
        pr2.addWidget(QLabel("Đang xử lý:")); pr2.addWidget(self.fb_part_prog, 0); pr2.addSpacing(8); pr2.addWidget(self.fb_part_label, 1)
        box.body().addLayout(pr2)

        # Nút chạy
        runrow = QHBoxLayout()
        self.fb_run = QPushButton("Flash Selected", clicked=self._start_fastboot_flash)
        self.fb_cancel = QPushButton("Huỷ", clicked=self._cancel_fastboot); self.fb_cancel.setEnabled(False)
        runrow.addWidget(self.fb_run); runrow.addWidget(self.fb_cancel); runrow.addStretch(1)
        box.body().addLayout(runrow)

        # Log
        if not hasattr(self, "fastboot_runner"):
            self.fastboot_runner = Runner("Fastboot", log_file_getter=self._get_log_path_if_enabled)
        split.addWidget(self.fastboot_runner)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        # Style nhẹ
        bar_css = "QProgressBar{border:1px solid #444;border-radius:4px;height:12px;background:#202020;}QProgressBar::chunk{background:#2d8cff;}"
        self.fb_prog.setStyleSheet(bar_css); self.fb_part_prog.setStyleSheet(bar_css)

        return w

    def _run_fastboot(self, args):
        path = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        if not path:
            self.statusBar().showMessage("fastboot not found — Rescan tools", 3000)
            return
        self.fastboot_runner.run(f'"{path}" {self._device_arg("fb")}{args}')

    def _do_fastboot_flash(self):
        path = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        p = self.fb_part.text().strip()
        img = self.fb_img.text().strip()
        if not path or not p or not img:
            return
        self.fastboot_runner.run(f'"{path}" {self._device_arg("fb")}flash {p} "{img}"')

    def _do_fastboot_boot(self):
        path = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        img = self.fb_img.text().strip()
        if not path or not img:
            return
        self.fastboot_runner.run(f'"{path}" {self._device_arg("fb")}boot "{img}"')

    def _queue_add(self):
        r = self.queue.rowCount()
        self.queue.insertRow(r)
        self.queue.setItem(r, 0, QTableWidgetItem(self.fb_part.text()))
        self.queue.setItem(r, 1, QTableWidgetItem(self.fb_img.text()))

    def _queue_flash(self):
        path = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        if not path:
            return
        cmds = []
        for r in range(self.queue.rowCount()):
            part = self.queue.item(r, 0).text().strip() if self.queue.item(r, 0) else ""
            img = self.queue.item(r, 1).text().strip() if self.queue.item(r, 1) else ""
            if part and img:
                cmds.append(f'"{path}" {self._device_arg("fb")}flash {part} "{img}"')
        self._run_chain(self.fastboot_runner, cmds)

    def _pick_script(self, line: QLineEdit):
        f, _ = QFileDialog.getOpenFileName(self, "Pick script", "", "Scripts (*.txt *.bat *.cmd *.sh);;All (*)")
        if f:
            line.setText(f)

    def _run_fastboot_script(self):
        path = getattr(self, "fastboot", None) or self.cfg.get("paths", {}).get("fastboot")
        if not path:
            QMessageBox.warning(self, "Fastboot", "fastboot not found")
            return
        sp = self.script_path.text().strip()
        if not sp or not os.path.exists(sp):
            QMessageBox.warning(self, "Fastboot", "Missing script file")
            return
        lines = []
        for raw in open(sp, "r", encoding="utf-8", errors="ignore").read().splitlines():
            s = raw.strip()
            if not s or s.startswith("#") or s.lower().startswith("rem") or s.startswith("::"):
                continue
            if s.lower() == "pause":
                continue
            if s.lower().startswith("cd "):
                continue
            if s.lower().startswith("fastboot "):
                parts = s.split(" ", 1)
                if len(parts) == 2:
                    lines.append(f'fastboot {self._device_arg("fb")}{parts[1]}')
                else:
                    lines.append(s)
            else:
                lines.append(f'"{path}" {self._device_arg("fb")}{s}')
        self._run_chain(self.fastboot_runner, lines)

    def _pick_dir_auto(self):
        d = QFileDialog.getExistingDirectory(self, "Pick image folder", self.auto_dir.text() or os.getcwd())
        if d:
            self.auto_dir.setText(d)

    def _auto_detect_folder(self):
        d = self.auto_dir.text().strip()
        if not d or not os.path.isdir(d):
            return
        mapping = {
            "boot.img": "boot",
            "vendor_boot.img": "vendor_boot",
            "dtbo.img": "dtbo",
            "vbmeta.img": "vbmeta",
            "vbmeta_system.img": "vbmeta_system",
            "vbmeta_vendor.img": "vbmeta_vendor",
            "recovery.img": "recovery",
            "system.img": "system",
            "product.img": "product",
            "vendor.img": "vendor",
            "odm.img": "odm",
            "super.img": "super",
        }
        self.queue.setRowCount(0)
        for fname, part in mapping.items():
            p = os.path.join(d, fname)
            if os.path.exists(p):
                r = self.queue.rowCount()
                self.queue.insertRow(r)
                self.queue.setItem(r, 0, QTableWidgetItem(part))
                self.queue.setItem(r, 1, QTableWidgetItem(p))

    # ---------------------- MTK TAB ----------------------
    def _tab_mtk(self):
        w = QWidget()
        l = QVBoxLayout(w)

        row = QHBoxLayout()
        self.lbl_mtk = QLabel(self._status_label(None))
        row.addWidget(QLabel(self.tr_("mtk.status", "MTK status") + ": "))
        row.addWidget(self.lbl_mtk)
        row.addStretch(1)
        l.addLayout(row)

        quick = Collapsible(self.tr_("mtk.quick", "Quick actions"))
        l.addWidget(quick)
        hb = QHBoxLayout()
        quick.body().addLayout(hb)
        def bm(txt, cmd):
            hb.addWidget(QPushButton(txt, clicked=lambda _, c=cmd: self._run_mtk(c)))
        for txt, cmd in [
            (self.tr_("mtk.info", "Read info"), "gui r --info"),
            (self.tr_("mtk.reboot", "Reboot"), "reboot"),
        ]:
            bm(txt, cmd)

        io = Collapsible(self.tr_("mtk.io", "Partition I/O"))
        l.addWidget(io)
        grid = QGridLayout()
        io.body().addLayout(grid)
        self.mtk_part = QLineEdit()
        self.mtk_file = QLineEdit()
        grid.addWidget(QLabel(self.tr_("mtk.part", "Partition")), 0, 0)
        grid.addWidget(self.mtk_part, 0, 1)
        grid.addWidget(QLabel(self.tr_("mtk.file", "File")), 1, 0)
        grid.addWidget(self.mtk_file, 1, 1)
        grid.addWidget(QPushButton(self.tr_("mtk.read", "Read"), clicked=lambda: self._run_mtk(f'r {self.mtk_part.text()} "{self.mtk_file.text()}"')), 2, 0)
        grid.addWidget(QPushButton(self.tr_("mtk.write", "Write"), clicked=lambda: self._run_mtk(f'w {self.mtk_part.text()} "{self.mtk_file.text()}"')), 2, 1)

        self.mtk_runner = Runner("MTK", log_file_getter=self._get_log_path_if_enabled)
        l.addWidget(self.mtk_runner, 1)
        return w

    def _run_mtk(self, args):
        path = getattr(self, "mtk", None) or self.cfg.get("paths", {}).get("mtk")
        if not path:
            self.statusBar().showMessage("mtkclient not found — Rescan tools", 3000)
            return
        self.mtk_runner.run(f'"{path}" {args}')
    def _edl_path(self):
        return getattr(self, "edl", None) or self.cfg.get("paths", {}).get("edl") or "edl"

    def _pick_dir(self, lineedit):
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục", os.getcwd())
        if d: lineedit.setText(d)

    # ---------- RAWPROGRAM LOAD ----------
    def _qcom_pick_rawdir(self):
        self._pick_dir(self.q_raw_dir)

    def _qcom_scan_rawprograms(self):
        base = self.q_raw_dir.text().strip()
        if not base or not os.path.isdir(base):
            QMessageBox.information(self, "Qualcomm", "Chưa chọn thư mục rawprogram hợp lệ.")
            return
        raws, patch = [], {}
        for i in range(0, 6):
            rp = os.path.join(base, f"rawprogram{i}.xml")
            pt = os.path.join(base, f"patch{i}.xml")
            if os.path.isfile(rp):
                raws.append((i, rp))
            if os.path.isfile(pt):
                patch[i] = pt
        if not raws:
            for f in os.listdir(base):
                if f.lower().startswith("rawprogram") and f.lower().endswith(".xml"):
                    rp = os.path.join(base, f)
                    n = ''.join(ch for ch in os.path.splitext(f)[0] if ch.isdigit())
                    idx = int(n) if n else 0
                    raws.append((idx, rp))
            raws.sort(key=lambda x: x[0])
        if not raws:
            QMessageBox.information(self, "Qualcomm", "Không tìm thấy rawprogram*.xml.")
            return
        self._q_fill_raw_table(base, raws, patch)

    def _q_fill_raw_table(self, base, raws, patchmap):
        import xml.etree.ElementTree as ET
        self.q_table.setRowCount(0)
        for idx, rp in raws:
            try:
                tree = ET.parse(rp); root = tree.getroot()
            except Exception as e:
                self.qcom_runner.logw.pl(f"[!] Lỗi đọc {rp}: {e}")
                continue
            ssize = 512
            try:
                v = root.attrib.get("SECTOR_SIZE_IN_BYTES") or root.attrib.get("sector_size_in_bytes") or ""
                if v: ssize = int(v)
            except Exception:
                pass
            for pr in root.findall(".//program"):
                label = pr.attrib.get("label") or pr.attrib.get("partition_name") or ""
                fname = pr.attrib.get("file_name") or pr.attrib.get("filename") or ""
                if not label or not fname: 
                    continue
                start = pr.attrib.get("start_sector") or "0"
                nsec  = pr.attrib.get("num_partition_sectors") or "0"
                try: nsec_i = int(nsec)
                except Exception: nsec_i = 0
                bytes_i = nsec_i * ssize if nsec_i>0 else 0
                apath = os.path.normpath(os.path.join(base, fname))
                r = self.q_table.rowCount(); self.q_table.insertRow(r)
                it = QTableWidgetItem(label); it.setCheckState(Qt.Checked)
                it.setData(Qt.UserRole, {"part": label, "file": apath, "size": bytes_i, "raw": rp, "start": start, "sectors": nsec})
                self.q_table.setItem(r, 0, it)
                self.q_table.setItem(r, 1, QTableWidgetItem(apath))
                self.q_table.setItem(r, 2, QTableWidgetItem(str(nsec)))
                self.q_table.setItem(r, 3, QTableWidgetItem(self._human(bytes_i)))
                self.q_table.setItem(r, 4, QTableWidgetItem(os.path.basename(rp)))

    def _q_sel_all(self, val: bool):
        from PySide6.QtCore import Qt as _Qt
        for r in range(self.q_table.rowCount()):
            it = self.q_table.item(r, 0)
            if it: it.setCheckState(_Qt.Checked if val else _Qt.Unchecked)

    def _q_sel_inv(self):
        from PySide6.QtCore import Qt as _Qt
        for r in range(self.q_table.rowCount()):
            it = self.q_table.item(r, 0)
            if it:
                it.setCheckState(_Qt.Unchecked if it.checkState()==_Qt.Checked else _Qt.Checked)

    # ---------- CHUẨN BỊ THAM SỐ EDL ----------
    def _q_args_common(self):
        args = []
        loader = (self.q_loader.text().strip() or "")
        if loader:
            args += ["-loader", f'"{loader}"']
        mem = self.q_mem.currentText().strip().lower()
        if mem in ("ufs","emmc"):
            args += [f"--memory={mem}"]
        lun = int(self.q_lun.value())
        if lun >= 0:
            args += [f"--lun={lun}"]
        return " ".join(args)

    # ---------- FLASH SELECTED ----------
    def _q_build_flash_queue(self):
        edl = self._edl_path()
        args = self._q_args_common()
        q, total = [], 0
        for r in range(self.q_table.rowCount()):
            it = self.q_table.item(r, 0)
            if not it or it.checkState()!=Qt.Checked: continue
            st = it.data(Qt.UserRole) or {}
            part, fpath, sz = st.get("part",""), st.get("file",""), int(st.get("size") or 0)
            if not os.path.isfile(fpath):
                self.qcom_runner.logw.pl(f"[!] Thiếu file: {fpath}")
                continue
            cmd = f'"{edl}" w {part} "{fpath}" {args}'.strip()
            q.append({"desc": f"flash {part}", "cmd": cmd, "size": sz, "part": part})
            total += max(0, sz)
        if self.q_after_reboot.isChecked():
            q.append({"desc":"reboot", "cmd": f'"{edl}" reset {args}'.strip(), "size":0, "part":"(reboot)"})
        return q, total

    def _qcom_start_flash(self):
        edl = self._edl_path()
        if not edl:
            QMessageBox.warning(self, "Qualcomm", "Không tìm thấy edl. Hãy Rescan tools.")
            return
        queue, total = self._q_build_flash_queue()
        if not queue:
            QMessageBox.information(self, "Qualcomm", "Chưa có mục nào để flash.")
            return
        self.q_total = total; self.q_done = 0
        self.q_prog.setRange(0,100); self.q_prog.setValue(0); self.q_pct.setText("0%")
        self.q_part_prog.setRange(0,100); self.q_part_prog.setValue(0); self.q_part_label.setText("—")
        self.q_btn_flash.setEnabled(False); self.q_btn_backup.setEnabled(False)
        self.q_queue = queue
        self._q_run_next()

    def _q_run_next(self):
        if not getattr(self, "q_queue", None):
            self._q_finish_ok()
            return
        step = self.q_queue.pop(0)
        self.q_cur = step
        self.q_part_label.setText(step.get("part","—"))
        self.q_part_prog.setValue(0)

        self.qcom_runner.set_tap(self._q_on_output)
        self.qcom_runner.run(step["cmd"])
        try:
            self.qcom_runner.proc.finished.connect(self._q_on_done)
        except Exception:
            pass

    def _q_on_output(self, text: str):
        if not text: return
        low = text.lower()
        if "sending '" in low: self.q_part_prog.setValue(40)
        if "writing '" in low: self.q_part_prog.setValue(80)
        if "okay" in low or "finished" in low or "total time" in low:
            self.q_part_prog.setValue(100)

    def _q_on_done(self, code, _st):
        self.qcom_runner.set_tap(None)
        st = getattr(self, "q_cur", {}) or {}
        sz = int(st.get("size") or 0)
        if code == 0:
            if sz > 0 and getattr(self, "q_total", 0) > 0:
                self.q_done = min(self.q_total, getattr(self, "q_done", 0) + sz)
                pct = int(round(self.q_done*100.0/(self.q_total or 1)))
                self.q_prog.setRange(0,100); self.q_prog.setValue(pct); self.q_pct.setText(f"{pct}%")
            self._q_run_next()
        else:
            self.q_btn_flash.setEnabled(True); self.q_btn_backup.setEnabled(True)
            self.qcom_runner.logw.pl(f"[!] Dừng do lỗi (exit {code}) ở bước: {st.get('desc','')}")

    def _q_finish_ok(self):
        self.q_prog.setRange(0,100); self.q_prog.setValue(100); self.q_pct.setText("100%")
        self.q_part_prog.setValue(100); self.q_part_label.setText("Hoàn tất")
        self.q_btn_flash.setEnabled(True); self.q_btn_backup.setEnabled(True)

    # ---------- FACTORY RESET / GPT ----------
    def _qcom_factory_reset(self):
        edl = self._edl_path()
        if not edl:
            QMessageBox.warning(self, "Qualcomm", "Không tìm thấy edl.")
            return
        args = self._q_args_common()
        for p in ["userdata","metadata","cache"]:
            self.qcom_runner.run(f'"{edl}" e {p} {args}'.strip())

    def _qcom_printgpt(self):
        edl = self._edl_path()
        if not edl:
            QMessageBox.warning(self, "Qualcomm", "Không tìm thấy edl.")
            return
        args = self._q_args_common()
        self.q_gpt_table.setRowCount(0)
        self.qcom_runner.set_tap(lambda s: self._q_parse_printgpt_to_table(s))
        self.qcom_runner.run(f'"{edl}" printgpt {args}'.strip())
        try:
            self.qcom_runner.proc.finished.connect(lambda *_: self.qcom_runner.set_tap(None))
        except Exception:
            pass

    def _q_parse_printgpt_to_table(self, chunk: str):
        import re
        for line in chunk.splitlines():
            s = line.strip()
            m = re.search(r"^\s*\d+\s+([a-zA-Z0-9_\-]+)\s+.*?(?:\s+lun\s*:?|\s+LUN\s*:?)*\s*(\d+)?", s)
            if not m:
                m2 = re.search(r"^\s*\d+\s+([a-zA-Z0-9_\-]+)", s)
                if not m2: 
                    continue
                name = m2.group(1); size_txt=""; lun=""
            else:
                name = m.group(1); lun = m.group(2) or ""; size_txt = ""
            exists = False
            for r in range(self.q_gpt_table.rowCount()):
                if self.q_gpt_table.item(r,0) and self.q_gpt_table.item(r,0).text()==name:
                    exists = True; break
            if not exists:
                r = self.q_gpt_table.rowCount(); self.q_gpt_table.insertRow(r)
                it = QTableWidgetItem(name); it.setCheckState(Qt.Checked)
                self.q_gpt_table.setItem(r, 0, it)
                self.q_gpt_table.setItem(r, 1, QTableWidgetItem(size_txt))
                self.q_gpt_table.setItem(r, 2, QTableWidgetItem(lun))

    def _q_gpt_sel_all(self, val: bool):
        from PySide6.QtCore import Qt as _Qt
        for r in range(self.q_gpt_table.rowCount()):
            it = self.q_gpt_table.item(r, 0)
            if it: it.setCheckState(_Qt.Checked if val else _Qt.Unchecked)

    # ---------- BACKUP ----------
    def _q_build_backup_queue_from_raw(self):
        edl = self._edl_path()
        args = self._q_args_common()
        outdir = self.q_bak_out.text().strip() or os.path.join(self.app_dir, "qcom_backup")
        os.makedirs(outdir, exist_ok=True)
        q, total = [], 0
        for r in range(self.q_table.rowCount()):
            it = self.q_table.item(r, 0)
            if not it or it.checkState()!=Qt.Checked: continue
            st = it.data(Qt.UserRole) or {}
            name = st.get("part","")
            sz   = int(st.get("size") or 0)
            out  = os.path.join(outdir, f"{name}.img")
            q.append({"desc": f"read {name}", "cmd": f'"{edl}" r {name} "{out}" {args}'.strip(), "size": sz, "part": name})
            total += max(0, sz)
        return q, total

    def _q_build_backup_queue_from_gpt(self):
        edl = self._edl_path()
        args = self._q_args_common()
        outdir = self.q_bak_out.text().strip() or os.path.join(self.app_dir, "qcom_backup")
        os.makedirs(outdir, exist_ok=True)
        q = []
        for r in range(self.q_gpt_table.rowCount()):
            it = self.q_gpt_table.item(r, 0)
            if not it or it.checkState()!=Qt.Checked: continue
            name = it.text().strip()
            out  = os.path.join(outdir, f"{name}.img")
            q.append({"desc": f"read {name}", "cmd": f'"{edl}" r {name} "{out}" {args}'.strip(), "size": 0, "part": name})
        return q, 0

    def _qcom_start_backup(self):
        queue, total = self._q_build_backup_queue_from_raw()
        if not queue:
            QMessageBox.information(self, "Qualcomm", "Chưa chọn phân vùng trong bảng rawprogram để backup.")
            return
        self._q_start_generic(queue, total)

    def _qcom_start_backup_gpt(self):
        queue, total = self._q_build_backup_queue_from_gpt()
        if not queue:
            QMessageBox.information(self, "Qualcomm", "Chưa tick phân vùng trong bảng GPT.")
            return
        self._q_start_generic(queue, total)

    def _q_start_generic(self, queue, total):
        self.q_total = total; self.q_done = 0
        self.q_prog.setRange(0,100); self.q_prog.setValue(0); self.q_pct.setText("0%")
        self.q_part_prog.setRange(0,100); self.q_part_prog.setValue(0); self.q_part_label.setText("—")
        self.q_btn_flash.setEnabled(False); self.q_btn_backup.setEnabled(False)
        self.q_queue = queue
        self._q_run_next()
    def _run_edl(self, args):
        path = getattr(self, "edl", None) or self.cfg.get("paths", {}).get("edl")
        if not path:
            self.statusBar().showMessage("edl not found — Rescan tools", 3000)
            return
        # dùng chung runner Qualcomm
        if not hasattr(self, "qcom_runner"):
            self.qcom_runner = Runner("Qualcomm EDL", log_file_getter=self._get_log_path_if_enabled)
        self.qcom_runner.run(f'"{path}" {args}')

    # ---------------------- EDL TAB ----------------------
    def _tab_edl(self):
        from PySide6.QtWidgets import QSplitter, QSpinBox
        w = QWidget()
        L = QVBoxLayout(w); L.setContentsMargins(8,8,8,8); L.setSpacing(8)

        # Hàng trạng thái tool
        row = QHBoxLayout()
        self.lbl_edl = QLabel(self._status_label(None))
        row.addWidget(QLabel("EDL:"))
        row.addWidget(self.lbl_edl)
        row.addStretch(1)

        # Tiện ích nhanh
        btn_printgpt = QPushButton("Đọc GPT", clicked=self._qcom_printgpt)
        btn_factory  = QPushButton("Factory reset (erase userdata/metadata/cache)", clicked=self._qcom_factory_reset)
        row.addWidget(btn_printgpt); row.addWidget(btn_factory)
        L.addLayout(row)

        split = QSplitter(Qt.Vertical, w); L.addWidget(split, 1)

        # ===== Khối trên: cấu hình + bảng rawprogram =====
        top = QWidget(); split.addWidget(top)
        tL = QVBoxLayout(top); tL.setContentsMargins(0,0,0,0); tL.setSpacing(8)

        box = Collapsible("Chạy ROM kiểu QFIL (rawprogram/patch)")
        tL.addWidget(box)
        g = QGridLayout(); box.body().addLayout(g)

        # Firehose (programmer) + thư mục rawprogram
        self.q_loader = QLineEdit()
        btn_loader = QPushButton("Chọn firehose (.mbn/.elf)", clicked=lambda: self._pick_file(self.q_loader, "Firehose (*.mbn *.elf);;Tất cả (*)"))
        g.addWidget(QLabel("Firehose (programmer)"), 0, 0)
        g.addWidget(self.q_loader, 0, 1)
        g.addWidget(btn_loader, 0, 2)

        self.q_raw_dir = QLineEdit()
        btn_rawdir = QPushButton("Chọn thư mục rawprogram", clicked=self._qcom_pick_rawdir)
        btn_scan   = QPushButton("Nạp rawprogram0..5", clicked=self._qcom_scan_rawprograms)
        g.addWidget(QLabel("Thư mục rawprogram"), 1, 0)
        g.addWidget(self.q_raw_dir, 1, 1)
        g.addWidget(btn_rawdir, 1, 2)
        g.addWidget(btn_scan,   1, 3)

        # Tuỳ chọn: memory, LUN, reboot
        opt = QHBoxLayout(); box.body().addLayout(opt)
        self.q_mem = QComboBox(); self.q_mem.addItems(["auto","ufs","emmc"])
        self.q_lun = QSpinBox(); self.q_lun.setRange(-1, 7); self.q_lun.setValue(-1)
        self.q_after_reboot = QCheckBox("Khởi động lại khi xong"); self.q_after_reboot.setChecked(True)
        opt.addWidget(QLabel("Bộ nhớ:")); opt.addWidget(self.q_mem)
        opt.addWidget(QLabel("LUN:")); opt.addWidget(self.q_lun)
        opt.addSpacing(12); opt.addWidget(self.q_after_reboot); opt.addStretch(1)

        # Bảng rawprogram: [✓] Phân vùng | Tệp | Sectors | Bytes | Nguồn
        self.q_table = QTableWidget(0, 5)
        self.q_table.setHorizontalHeaderLabels(["Phân vùng","Tệp","Sectors","Bytes","Nguồn"])
        self.q_table.horizontalHeader().setStretchLastSection(True)
        self.q_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.q_table.setMinimumHeight(340)
        box.body().addWidget(self.q_table, 1)

        # Chọn nhanh + nút
        sel = QHBoxLayout(); box.body().addLayout(sel)
        sel.addWidget(QPushButton("Chọn tất cả", clicked=lambda: self._q_sel_all(True)))
        sel.addWidget(QPushButton("Bỏ chọn",     clicked=lambda: self._q_sel_all(False)))
        sel.addWidget(QPushButton("Đảo chọn",    clicked=self._q_sel_inv))
        sel.addStretch(1)
        self.q_btn_flash  = QPushButton("Flash Selected", clicked=self._qcom_start_flash)
        self.q_btn_backup = QPushButton("Backup Selected", clicked=self._qcom_start_backup)
        sel.addWidget(self.q_btn_flash); sel.addWidget(self.q_btn_backup)

        # Tiến độ
        pr1 = QHBoxLayout()
        self.q_prog = QProgressBar(); self.q_prog.setRange(0,100); self.q_prog.setValue(0); self.q_prog.setTextVisible(False); self.q_prog.setFixedHeight(16)
        self.q_pct  = QLabel("0%"); self.q_pct.setMinimumWidth(48); self.q_pct.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        pr1.addWidget(QLabel("Tiến độ:")); pr1.addWidget(self.q_prog, 1); pr1.addWidget(self.q_pct)
        box.body().addLayout(pr1)

        pr2 = QHBoxLayout()
        self.q_part_prog = QProgressBar(); self.q_part_prog.setRange(0,100); self.q_part_prog.setTextVisible(False); self.q_part_prog.setFixedHeight(16); self.q_part_prog.setMaximumWidth(360); self.q_part_prog.setMinimumWidth(240)
        self.q_part_label = QLabel("—"); self.q_part_label.setMinimumWidth(160)
        pr2.addWidget(QLabel("Đang xử lý:")); pr2.addWidget(self.q_part_prog, 0); pr2.addSpacing(8); pr2.addWidget(self.q_part_label, 1)
        box.body().addLayout(pr2)

        # ===== Khối dưới: GPT/Backup riêng =====
        bak = Collapsible("Đọc bảng phân vùng & Backup (GPT)")
        tL.addWidget(bak)
        g2 = QGridLayout(); bak.body().addLayout(g2)

        self.q_gpt_btn = QPushButton("Đọc GPT", clicked=self._qcom_printgpt)
        self.q_bak_out = QLineEdit(os.path.join(self.app_dir, "qcom_backup"))
        g2.addWidget(self.q_gpt_btn, 0, 0)
        g2.addWidget(QLabel("Thư mục backup"), 0, 1)
        g2.addWidget(self.q_bak_out, 0, 2)
        g2.addWidget(QPushButton("Chọn...", clicked=lambda: self._pick_dir(self.q_bak_out)), 0, 3)

        self.q_gpt_table = QTableWidget(0, 3)
        self.q_gpt_table.setHorizontalHeaderLabels(["Phân vùng","Kích thước","LUN"])
        self.q_gpt_table.horizontalHeader().setStretchLastSection(True)
        self.q_gpt_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.q_gpt_table.setMinimumHeight(240)
        bak.body().addWidget(self.q_gpt_table, 1)

        bak_btns = QHBoxLayout(); bak.body().addLayout(bak_btns)
        bak_btns.addWidget(QPushButton("Chọn tất cả", clicked=lambda: self._q_gpt_sel_all(True)))
        bak_btns.addWidget(QPushButton("Bỏ chọn",     clicked=lambda: self._q_gpt_sel_all(False)))
        bak_btns.addStretch(1)
        bak_btns.addWidget(QPushButton("Backup Selected", clicked=self._qcom_start_backup_gpt))

        # Log
        if not hasattr(self, "qcom_runner"):
            self.qcom_runner = Runner("Qualcomm EDL", log_file_getter=self._get_log_path_if_enabled)
        split.addWidget(self.qcom_runner)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        bar_css = "QProgressBar{border:1px solid #444;border-radius:4px;height:12px;background:#202020;}QProgressBar::chunk{background:#2d8cff;}"
        self.q_prog.setStyleSheet(bar_css); self.q_part_prog.setStyleSheet(bar_css)

        return w

    # ---------------------- SCRCPY TAB (gọn + 120FPS) ----------------------
    def _tab_scrcpy(self):
        w = QWidget()
        l = QVBoxLayout(w)

        row = QHBoxLayout()
        self.lbl_scrcpy = QLabel(self._status_label(None))
        row.addWidget(QLabel(self.tr_("scrcpy.status", "Scrcpy status") + ": "))
        row.addWidget(self.lbl_scrcpy)
        row.addStretch(1)
        l.addLayout(row)

        opts = Collapsible(self.tr_("scrcpy.simple_opts", "Essential options"))
        l.addWidget(opts)
        form = QGridLayout()
        opts.body().addLayout(form)

        # Presets (có 120FPS)
        self.preset = QComboBox()
        self.preset.addItems([
            "120FPS siêu mượt (16Mbps)",
            "60FPS mượt (8Mbps)",
            "45FPS cân bằng (5Mbps)",
            "30FPS tiết kiệm (2Mbps)",
            "Chỉ xem (no control)"
        ])
        self.preset.currentIndexChanged.connect(self._apply_preset)

        def make_combo(items, default=""):
            cb = QComboBox()
            cb.setEditable(True)
            cb.addItems(items)
            if default:
                cb.setCurrentText(default)
            return cb

        self.sc_vbit_combo = make_combo(["2","4","5","8","12","16","24"], "8")        # Mbps
        self.sc_abits_combo = make_combo(["96","128","160","192","256","320"], "128") # kbps
        self.sc_size_combo = make_combo(["", "1024", "1280", "1600", "1920", "2560", "3840"], "1280")
        self.sc_fps_combo  = make_combo(["30", "45", "60", "90", "120"], "60")

        self.sc_audio_src_combo = QComboBox()
        self.sc_audio_src_combo.addItem(self.tr_("scrcpy.audio_off", "Off"), "off")
        self.sc_audio_src_combo.addItem(self.tr_("scrcpy.audio_output", "Output"), "output")
        self.sc_audio_src_combo.addItem(self.tr_("scrcpy.audio_mic", "Mic"), "mic")
        self.sc_audio_src_combo.setCurrentIndex(1)

        self.sc_record = QLineEdit("")
        btn_pick_rec = QPushButton("...")
        btn_pick_rec.clicked.connect(lambda: self._pick_record(self.sc_record))
        self.sc_title = QLineEdit("scrcpy ULT")
        self.sc_view  = QCheckBox(self.tr_("scrcpy.no_control", "View-only"))
        self.sc_full  = QCheckBox(self.tr_("scrcpy.fullscreen", "Fullscreen"))
        self.sc_tcpip = QLineEdit("")

        r = 0
        form.addWidget(QLabel(self.tr_("scrcpy.preset", "Presets")), r, 0); form.addWidget(self.preset, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.video_bitrate", "Video bitrate (Mbps)")), r, 0); form.addWidget(self.sc_vbit_combo, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.audio_source", "Audio source")), r, 0); form.addWidget(self.sc_audio_src_combo, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.audio_bitrate", "Audio bitrate (kbps)")), r, 0); form.addWidget(self.sc_abits_combo, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.maxsize", "Max size (px)")), r, 0); form.addWidget(self.sc_size_combo, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.fps", "Max FPS")), r, 0); form.addWidget(self.sc_fps_combo, r, 1); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.title", "Window title")), r, 0); form.addWidget(self.sc_title, r, 1); r += 1

        form.addWidget(QLabel(self.tr_("scrcpy.record", "Record to file")), r, 0)
        rec_row = QHBoxLayout(); rec_row.addWidget(self.sc_record, 1); rec_row.addWidget(btn_pick_rec)
        form.addLayout(rec_row, r, 1); r += 1

        form.addWidget(self.sc_view, r, 0, 1, 2); r += 1
        form.addWidget(self.sc_full, r, 0, 1, 2); r += 1
        form.addWidget(QLabel(self.tr_("scrcpy.tcpip", "TCPIP (IP:Port)")), r, 0); form.addWidget(self.sc_tcpip, r, 1); r += 1

        hb = QHBoxLayout()
        opts.body().addLayout(hb)
        hb.addWidget(QPushButton(self.tr_("scrcpy.build", "Build command"), clicked=self._build_scrcpy_cmd))
        hb.addWidget(QPushButton(self.tr_("scrcpy.run", "Run scrcpy"), clicked=self._run_scrcpy_cmd))

        self.scrcpy_runner = Runner("SCRCPY", log_file_getter=self._get_log_path_if_enabled)
        l.addWidget(self.scrcpy_runner, 1)
        return w

    def _pick_record(self, line: QLineEdit):
        f, _ = QFileDialog.getSaveFileName(self, "Record to", "", "Video (*.mp4 *.mkv *.m4v *.avi);;All (*)")
        if f:
            line.setText(f)

    def _apply_preset(self):
        i = self.preset.currentIndex()
        def set_combo(cb, val): cb.setCurrentText(str(val))
        self.sc_audio_src_combo.setCurrentIndex(1)  # output
        self.sc_view.setChecked(False)

        if i == 0:  # 120FPS / 16Mbps / 1920
            set_combo(self.sc_vbit_combo, "16"); set_combo(self.sc_fps_combo, "120"); set_combo(self.sc_size_combo, "1920")
        elif i == 1:  # 60FPS / 8Mbps / 1280
            set_combo(self.sc_vbit_combo, "8"); set_combo(self.sc_fps_combo, "60"); set_combo(self.sc_size_combo, "1280")
        elif i == 2:  # 45FPS / 5Mbps / 1280
            set_combo(self.sc_vbit_combo, "5"); set_combo(self.sc_fps_combo, "45"); set_combo(self.sc_size_combo, "1280")
        elif i == 3:  # 30FPS / 2Mbps / 1024
            set_combo(self.sc_vbit_combo, "2"); set_combo(self.sc_fps_combo, "30"); set_combo(self.sc_size_combo, "1024")
        elif i == 4:  # view-only
            set_combo(self.sc_vbit_combo, "4"); set_combo(self.sc_fps_combo, "30"); set_combo(self.sc_size_combo, "1280")
            self.sc_view.setChecked(True)

    def _build_scrcpy_cmd(self):
        path = getattr(self, "scrcpy", None) or self.cfg.get("paths", {}).get("scrcpy")
        if not path:
            self.statusBar().showMessage("scrcpy not found — Rescan tools", 3000)
            return

        args = []
        vbit = self.sc_vbit_combo.currentText().strip()
        if vbit:
            args += ["--video-bit-rate", f"{vbit}M"]
        maxsize = self.sc_size_combo.currentText().strip()
        if maxsize:
            args += ["--max-size", maxsize]
        fps = self.sc_fps_combo.currentText().strip()
        if fps:
            args += ["--max-fps", fps]

        src = self.sc_audio_src_combo.currentData()  # "off" | "output" | "mic"
        if src == "off":
            args += ["--no-audio"]
        else:
            args += ["--audio-source", src]
            abit = self.sc_abits_combo.currentText().strip()
            if abit:
                args += ["--audio-bit-rate", f"{abit}K"]

        title = self.sc_title.text().strip()
        if title:
            args += ["--window-title", f'"{title}"']
        if self.sc_view.isChecked():
            args += ["--no-control"]
        if self.sc_full.isChecked():
            args += ["--fullscreen"]

        rec = self.sc_record.text().strip()
        if rec:
            args += ["--record", rec]

        tcpip = self.sc_tcpip.text().strip()
        if tcpip:
            args += ["--tcpip", tcpip]

        self._scrcpy_cmd = f'"{path}" ' + " ".join(args)
        self.scrcpy_runner.logw.pl(self._scrcpy_cmd)

    def _run_scrcpy_cmd(self):
        if not getattr(self, "_scrcpy_cmd", None):
            self._build_scrcpy_cmd()
        cmd = getattr(self, "_scrcpy_cmd", None)
        if cmd:
            self.scrcpy_runner.run(cmd)

    # ---------------------- ROM TAB (list + extract selected) ----------------------
    def _tab_rom(self):
        from PySide6.QtWidgets import QSplitter
        w = QWidget()

        # Dùng splitter để phần trên (bảng) chiếm nhiều hơn phần log
        splitter = QSplitter(Qt.Vertical, w)

        # ===== Khu trên: payload + bảng + progress =====
        top = QWidget()
        topL = QVBoxLayout(top)
        topL.setContentsMargins(8, 8, 8, 8)
        topL.setSpacing(8)

        # status tool
        row = QHBoxLayout()
        self.lbl_payload = QLabel(self._status_label(None))
        row.addWidget(QLabel(self.tr_("rom.tool", "Tool (auto)") + ": "))
        row.addWidget(self.lbl_payload)
        row.addStretch(1)
        topL.addLayout(row)

        # khối chọn file/thư mục + nút
        pay = Collapsible(self.tr_("rom.payload", "Extract payload.bin"))
        topL.addWidget(pay)
        g = QGridLayout()
        pay.body().addLayout(g)

        self.payload_file = QLineEdit()
        pickp = QPushButton(self.tr_("rom.pick_payload", "Pick payload.bin"))
        pickp.clicked.connect(lambda: self._pick_file(self.payload_file, "payload.bin (payload.bin);;All (*)"))

        self.payload_out = QLineEdit(os.path.join(self.app_dir, "payload_out"))
        picko = QPushButton(self.tr_("rom.pick_out", "Pick folder"))
        picko.clicked.connect(self._pick_out_dir)

        listbtn = QPushButton(self.tr_("rom.list_parts", "List partitions"))
        listbtn.clicked.connect(self._list_payload)

        runsel = QPushButton(self.tr_("rom.extract_sel", "Extract selected"))
        runsel.clicked.connect(self._extract_selected_parts)

        g.addWidget(QLabel(self.tr_("rom.payload_file", "payload.bin file")), 0, 0)
        g.addWidget(self.payload_file, 0, 1)
        g.addWidget(pickp, 0, 2)

        g.addWidget(QLabel(self.tr_("rom.out_dir", "Output folder")), 1, 0)
        g.addWidget(self.payload_out, 1, 1)
        g.addWidget(picko, 1, 2)

        g.addWidget(listbtn, 2, 1)
        g.addWidget(runsel, 2, 2)

        # dãy nút chọn nhanh cho bảng
        selbar = QHBoxLayout()
        btn_all   = QPushButton("Chọn tất cả")
        btn_none  = QPushButton("Bỏ chọn")
        btn_inv   = QPushButton("Đảo chọn")
        selbar.addWidget(btn_all); selbar.addWidget(btn_none); selbar.addWidget(btn_inv)
        selbar.addStretch(1)
        pay.body().addLayout(selbar)

        # Bảng phân vùng: 3 cột (tick/tên, size bytes, size đọc dễ)
        self.payload_table = QTableWidget(0, 3)
        self.payload_table.setAlternatingRowColors(True)
        self.payload_table.setHorizontalHeaderLabels([
            self.tr_("rom.part_name", "Partition"),
            self.tr_("rom.part_size", "Size (bytes)"),
            "Kích thước"
        ])
        self.payload_table.horizontalHeader().setStretchLastSection(True)
        self.payload_table.setSelectionBehavior(QTableWidget.SelectRows)
        pay.body().addWidget(self.payload_table, 1)

        

        # gán sự kiện chọn nhanh
        def _sel_all(): 
            from PySide6.QtCore import Qt as _Qt
            for r in range(self.payload_table.rowCount()):
                it = self.payload_table.item(r, 0)
                if it: it.setCheckState(_Qt.Checked)
        def _sel_none():
            from PySide6.QtCore import Qt as _Qt
            for r in range(self.payload_table.rowCount()):
                it = self.payload_table.item(r, 0)
                if it: it.setCheckState(_Qt.Unchecked)
        def _sel_inv():
            from PySide6.QtCore import Qt as _Qt
            for r in range(self.payload_table.rowCount()):
                it = self.payload_table.item(r, 0)
                if it: it.setCheckState(_Qt.Unchecked if it.checkState()==_Qt.Checked else _Qt.Checked)
        btn_all.clicked.connect(_sel_all)
        btn_none.clicked.connect(_sel_none)
        btn_inv.clicked.connect(_sel_inv)

        # Progress (%)
        pr = QHBoxLayout()
        self.payload_prog = QProgressBar()
        self.payload_prog.setRange(0, 100)
        self.payload_prog.setValue(0)
        self.payload_prog_label = QLabel("0%")# Thanh tiến độ cho phân vùng đang trích
        pr2 = QHBoxLayout()
        self.payload_part_prog = QProgressBar(); self.payload_part_prog.setRange(0, 100); self.payload_part_prog.setValue(0)
        self.payload_part_label = QLabel("—")  # hiển thị: tên phân vùng + % + dung lượng
        pr2.addWidget(QLabel("Đang trích:"))
        pr2.addWidget(self.payload_part_prog, 1)
        pr2.addWidget(self.payload_part_label)
        pay.body().addLayout(pr2)
        pr.addWidget(QLabel("Tiến độ:"))
        pr.addWidget(self.payload_prog, 1)
        pr.addWidget(self.payload_prog_label)
        pay.body().addLayout(pr)

        # thêm khu trên vào splitter
        splitter.addWidget(top)

        # ===== Khu dưới: Log ROM =====
        if not hasattr(self, "rom_runner"):
            self.rom_runner = Runner("ROM", log_file_getter=self._get_log_path_if_enabled)
        splitter.addWidget(self.rom_runner)

        # set tỉ lệ: bảng/phần trên to hơn log
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        # lắp splitter vào layout chính
        L = QVBoxLayout(w)
        L.setContentsMargins(0,0,0,0)
        L.addWidget(splitter)

        return w

    def _pick_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, self.tr_("rom.pick_out", "Pick folder"), self.payload_out.text() or os.getcwd())
        if d:
            self.payload_out.setText(d)

    def _list_payload(self):
        import subprocess, sys, os
        payload = self.payload_file.text().strip()
        if not payload or not os.path.exists(payload):
            QMessageBox.warning(self, "ROM", "Chưa chọn payload.bin hợp lệ")
            return

        # Lấy tool đã nhận ở toolbar (sau khi Rescan tools)
        go   = self.cfg.get("paths", {}).get("payload_go")
        cons = self.cfg.get("paths", {}).get("payload_cons")
        pypy = self.cfg.get("paths", {}).get("payload_py")

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        # 1) Nếu có Go: dùng --list/-l
        if go:
            for args in (["-l"], ["--list"]):
                res = subprocess.run([go] + args + [payload],
                                    capture_output=True, text=True, encoding="utf-8",
                                    errors="ignore", env=env)
                if hasattr(self, "rom_runner"):
                    if res.stdout.strip(): self.rom_runner.logw.pl(res.stdout.strip())
                    if res.stderr.strip(): self.rom_runner.logw.pl("[stderr] " + res.stderr.strip())
                if res.returncode == 0 and res.stdout.strip():
                    self._fill_payload_table(res.stdout)
                    return
            QMessageBox.warning(self, "ROM", "payload-dumper-go không hỗ trợ --list trên bản này.")
            # fallback xuống python

        # 2) Fallback: wrapper python --list (đọc manifest bằng protobuf)
        if pypy:
            res = subprocess.run([sys.executable, pypy, "--list", payload],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="ignore", env=env)
            if hasattr(self, "rom_runner"):
                if res.stdout.strip(): self.rom_runner.logw.pl(res.stdout.strip())
                if res.stderr.strip(): self.rom_runner.logw.pl("[stderr] " + res.stderr.strip())
            if res.returncode == 0 and res.stdout.strip():
                self._fill_payload_table(res.stdout)
                return
            QMessageBox.warning(self, "ROM",
                f"Liệt kê thất bại (mã {res.returncode}). Hãy cài protobuf/payload-dumper hoặc dùng payload-dumper-go.")
            return

        # 3) Nếu không có gì cả
        QMessageBox.information(self, "ROM",
            "Chưa tìm thấy công cụ liệt kê. Hãy đặt payload-dumper-go.exe hoặc payload_wrapper.py trong SDK root/tools, rồi bấm Rescan tools.")
        
    def _human(self, b):
        try:
            b = int(b)
        except Exception:
            return str(b)
        units = ["B","KB","MB","GB","TB"]
        i = 0
        f = float(b)
        while f >= 1024 and i < len(units)-1:
            f /= 1024.0; i += 1
        return f"{f:.2f} {units[i]}"

    def _build_progress_context(self, outdir, parts_expect):
        """
        parts_expect: dict {name: expected_bytes}
        """
        import time
        ctx = {
            "outdir": outdir,
            "expect": {k:int(v) for k,v in parts_expect.items()},
            "candidates": {},      # name -> [paths...]
            "part_last": {},       # name -> last observed size
            "part_state": {},      # name -> "pending"|"extracting"|"done"
            "active_part": None,   # hiện đang tăng size
            "last_total": 0,       # bytes cho tính tốc độ
            "last_ts": time.time(),
            "speed_bps": 0.0
        }
        for name in parts_expect:
            cand = [
                os.path.join(outdir, f"{name}.img"),
                os.path.join(outdir, f"{name}.bin"),
                os.path.join(outdir, f"{name}"),
                os.path.join(outdir, f"{name}.new.dat"),
                os.path.join(outdir, f"{name}.new.dat.br"),
                os.path.join(outdir, f"{name}.img.ext4"),
            ]
            ctx["candidates"][name] = cand
            ctx["part_last"][name] = 0
            ctx["part_state"][name] = "pending"
        return ctx

    def _start_payload_progress_timer(self, ctx):
        from PySide6.QtCore import QTimer
        self._payload_ctx = ctx
        if not hasattr(self, "_payload_timer"):
            self._payload_timer = QTimer(self)
            self._payload_timer.setInterval(500)  # 0.5s
            self._payload_timer.timeout.connect(self._update_payload_progress)
        # reset hiển thị
        self.payload_prog.setRange(0, 100); self.payload_prog.setValue(0)
        self.payload_prog_label.setText("0%")
        self.payload_part_prog.setRange(0, 100); self.payload_part_prog.setValue(0)
        self.payload_part_label.setText("—")
        self._payload_timer.start()

    def _stop_payload_progress_timer(self):
        if hasattr(self, "_payload_timer"):
            self._payload_timer.stop()
        self.payload_prog.setRange(0, 100)
        self.payload_prog.setValue(100)
        self.payload_prog_label.setText("100%")
        self.payload_part_prog.setRange(0, 100)
        self.payload_part_prog.setValue(100)
        self.payload_part_label.setText("Hoàn tất")
        self._payload_ctx = None

    def _update_payload_progress(self):
        import os, time
        ctx = getattr(self, "_payload_ctx", None)
        if not ctx:
            return

        total = sum(max(0, int(v)) for v in ctx["expect"].values())
        got = 0

        active_name = None
        active_delta = 0

        # quét kích thước hiện tại của từng part
        for name, exp in ctx["expect"].items():
            exp = max(0, int(exp))
            cur = 0
            for p in ctx["candidates"].get(name, []):
                try:
                    if os.path.exists(p):
                        cur = max(cur, os.path.getsize(p))
                except Exception:
                    pass

            # mốc trạng thái để log
            last = ctx["part_last"].get(name, 0)
            state = ctx["part_state"].get(name, "pending")

            if state == "pending" and cur > 0:
                ctx["part_state"][name] = "extracting"
                if hasattr(self, "rom_runner"):
                    self.rom_runner.logw.pl(f"[ROM] Bắt đầu trích: {name}")

            # nếu đạt/ vượt kích thước mong đợi => done (cho phép sai số nhỏ)
            if state in ("pending","extracting") and exp > 0 and cur >= max(exp-1024, 0):
                ctx["part_state"][name] = "done"
                # chỉ log 1 lần khi chuyển sang done
                if state != "done" and hasattr(self, "rom_runner"):
                    self.rom_runner.logw.pl(f"[ROM] Hoàn tất: {name} ({self._human(cur)})")

            # theo dõi part đang tăng nhanh nhất
            delta = max(0, cur - last)
            if delta > active_delta:
                active_delta = delta
                active_name = name

            ctx["part_last"][name] = cur
            got += min(cur, exp) if exp > 0 else cur  # nếu không có exp, cứ cộng cur

        # Xác định "part đang trích"
        if active_name:
            ctx["active_part"] = active_name

        # Tổng %
        if total <= 0:
            # không biết tổng -> quay vô hạn
            self.payload_prog.setRange(0, 0)
            self.payload_prog_label.setText("Đang chạy...")
        else:
            pct = int(round(got * 100.0 / total))
            pct = max(0, min(100, pct))
            self.payload_prog.setRange(0, 100)
            self.payload_prog.setValue(pct)

            # Tốc độ & ETA (smoothing nhẹ)
            now = time.time()
            dt = max(1e-3, now - ctx["last_ts"])
            inst_speed = (got - ctx["last_total"]) / dt  # bytes/s
            ctx["speed_bps"] = (0.7 * ctx["speed_bps"]) + (0.3 * inst_speed) if ctx["speed_bps"] else inst_speed
            ctx["last_total"] = got
            ctx["last_ts"] = now

            speed_txt = f"{self._human(ctx['speed_bps'])}/s" if ctx["speed_bps"] > 0 else "—"
            eta_txt = "—"
            if ctx["speed_bps"] > 1:
                remain = max(0.0, total - got)
                secs = int(remain / ctx["speed_bps"])
                mm, ss = divmod(secs, 60)
                eta_txt = f"{mm:02d}:{ss:02d}"
            self.payload_prog_label.setText(f"{pct}%  {self._human(got)}/{self._human(total)}  @ {speed_txt}  ETA {eta_txt}")

        # Thanh của phân vùng đang chạy
        cur_name = ctx.get("active_part")
        if cur_name:
            exp = max(0, int(ctx["expect"].get(cur_name, 0)))
            cur = ctx["part_last"].get(cur_name, 0)
            if exp > 0:
                p = int(round(min(cur / exp, 1.0) * 100))
                self.payload_part_prog.setRange(0, 100); self.payload_part_prog.setValue(p)
                self.payload_part_label.setText(f"{cur_name} — {p}%  {self._human(cur)}/{self._human(exp)}")
            else:
                self.payload_part_prog.setRange(0, 0)
                self.payload_part_label.setText(f"{cur_name} — đang trích...")
        else:
            self.payload_part_prog.setRange(0, 0)
            self.payload_part_label.setText("—")

    def _fill_payload_table(self, stdout_text):
        from PySide6.QtCore import Qt as _Qt
        self.payload_table.setRowCount(0)
        for line in stdout_text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split("\t") if "\t" in s else s.split()
            name = parts[0]
            size = parts[1] if len(parts) > 1 else "0"
            try:
                sz = int(size)
            except Exception:
                sz = 0

            r = self.payload_table.rowCount()
            self.payload_table.insertRow(r)

            it = QTableWidgetItem(name)
            it.setCheckState(_Qt.Unchecked)
            it.setData(_Qt.UserRole, sz)  # lưu size để tính %
            self.payload_table.setItem(r, 0, it)

            self.payload_table.setItem(r, 1, QTableWidgetItem(str(sz)))
            self.payload_table.setItem(r, 2, QTableWidgetItem(self._human(sz)))
            self.payload_table.setItem(r, 3, QTableWidgetItem("0%"))

    def _extract_selected_parts(self):
        import os, sys, shutil
        from PySide6.QtCore import Qt as _Qt

        payload = self.payload_file.text().strip()
        if not payload or not os.path.exists(payload):
            QMessageBox.warning(self, "ROM", "Chưa chọn payload.bin hợp lệ")
            return

        # BẮT BUỘC chọn thư mục xuất mỗi lần
        outdir = self._prompt_out_dir()
        if not outdir:
            return
        os.makedirs(outdir, exist_ok=True)

        # Lấy danh sách được tick + kích thước mong đợi
        parts = []
        expect = {}
        for r in range(self.payload_table.rowCount()):
            it = self.payload_table.item(r, 0)
            if not it:
                continue
            name = (it.text() or "").strip()
            sz = int(it.data(_Qt.UserRole) or 0)
            if it.checkState() == _Qt.Checked:
                parts.append(name)
                expect[name] = sz

        # Nếu không tick gì -> coi như chọn hết
        if not parts:
            for r in range(self.payload_table.rowCount()):
                it = self.payload_table.item(r, 0)
                if not it:
                    continue
                name = (it.text() or "").strip()
                sz = int(it.data(_Qt.UserRole) or 0)
                if name:
                    parts.append(name)
                    expect[name] = sz

        # Cảnh báo dung lượng trống (chừa 10%)
        needed = sum(expect.values()) or 0
        if needed > 0:
            total, used, free = shutil.disk_usage(outdir)
            if free < needed * 1.1:
                ret = QMessageBox.question(
                    self, "Dung lượng thấp",
                    f"Thư mục xuất còn {self._human(free)} trống, cần khoảng {self._human(needed)}.\n"
                    "Vẫn tiếp tục giải nén?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                )
                if ret != QMessageBox.Yes:
                    return

        parts_arg = ",".join(parts)

        # Chuẩn hoá đường dẫn ASCII an toàn (tránh Unicode gây lỗi tool)
        payload_use, out_use, movers = self._prep_ascii_paths(payload, outdir)
        if not payload_use or not out_use:
            return

        # Chọn công cụ: ưu tiên GO, không có thì qua wrapper Python
        go   = self.cfg.get("paths", {}).get("payload_go")
        pypy = self.cfg.get("paths", {}).get("payload_py")
        if not pypy:
            pypy = os.path.join(self.app_dir, "payload_wrapper.py")  # fallback local

        if go:
            cmd = f'"{go}" -o "{out_use}" ' + (f'-p "{parts_arg}" ' if parts_arg else "") + f'"{payload_use}"'
        else:
            cmd = f'"{sys.executable}" "{pypy}" -o "{out_use}" ' + (f'-p "{parts_arg}" ' if parts_arg else "") + f'"{payload_use}"'

        # Bắt đầu theo dõi tiến độ %
        ctx = self._build_progress_context(out_use, expect)
        self._start_payload_progress_timer(ctx)

        # Chạy và gắn sự kiện hoàn tất
        if not hasattr(self, "rom_runner"):
            self.rom_runner = Runner("ROM", log_file_getter=self._get_log_path_if_enabled)
        self.rom_runner.run(cmd, env={"PYTHONIOENCODING": "utf-8"})

        def _done(_code, _status):
            # dừng progress timer
            self._stop_payload_progress_timer()
            # nếu có thư mục tạm -> move kết quả về đúng chỗ
            try:
                if movers:
                    self._move_results_back(movers)
            finally:
                self.payload_prog.setRange(0, 100)
                self.payload_prog.setValue(100)
                self.payload_prog_label.setText("100%")

        try:
            self.rom_runner.proc.finished.connect(_done)
        except Exception:
            pass

                
        # Nếu không tick gì -> coi như chọn hết
        if not parts:
            for r in range(self.payload_table.rowCount()):
                it = self.payload_table.item(r, 0)
                if it:
                    name = it.text().strip()
                    sz = int(it.data(_Qt.UserRole) or 0)
                    parts.append(name)
                    expect[name] = sz

        parts_arg = ",".join(parts)

        go   = self.cfg.get("paths", {}).get("payload_go")
        cons = self.cfg.get("paths", {}).get("payload_cons")
        pypy = self.cfg.get("paths", {}).get("payload_py")

        if go:
            cmd = f'"{go}" -o "{outdir}" ' + (f'-p "{parts_arg}" ' if parts_arg else "") + f'"{payload}"'
        elif cons:
            if parts_arg:
                cmd = f'"{cons}" --out "{outdir}" --partitions "{parts_arg}" "{payload}"'
            else:
                cmd = f'"{cons}" --out "{outdir}" "{payload}"'
        elif pypy:
            cmd = f'"{sys.executable}" "{pypy}" -o "{outdir}" ' + (f'-p "{parts_arg}" ' if parts_arg else "") + f'"{payload}"'
        else:
            QMessageBox.warning(self, "ROM",
                "Không tìm thấy công cụ giải nén. Hãy đặt payload-dumper-go.exe hoặc cài payload_dumper, rồi bấm Rescan tools.")
            return

        # Khởi động theo dõi % trước khi chạy
        ctx = self._build_progress_context(outdir, expect)
        self._start_payload_progress_timer(ctx)

        if not hasattr(self, "rom_runner"):
            self.rom_runner = Runner("ROM", log_file_getter=self._get_log_path_if_enabled)
        self.rom_runner.run(cmd, env={"PYTHONIOENCODING": "utf-8"})

        # Khi xong thì chốt 100% và dừng timer
        def _done(_code, _status):
            self._stop_payload_progress_timer()
        try:
            self.rom_runner.proc.finished.connect(_done)
        except Exception:
            pass

    # ---------------------- SETTINGS & ABOUT ----------------------
    def _tab_settings(self):
        w = QWidget()
        l = QVBoxLayout(w)
        g = QGridLayout()
        l.addLayout(g)

        self.set_lang_combo = QComboBox()
        self.set_lang_combo.addItems(["VI", "EN"])
        self.set_lang_combo.setCurrentIndex(0 if self.cfg.get("lang", "vi") == "vi" else 1)
        self.set_theme_combo = QComboBox()
        self.set_theme_combo.addItems(["dark", "light"])
        self.set_theme_combo.setCurrentText(self.cfg.get("theme", "dark"))
        self.set_density_combo = QComboBox()
        self.set_density_combo.addItems(list(DENSITY_PRESETS.keys()))
        self.set_density_combo.setCurrentText(self.cfg.get("density", "compact"))
        self.set_sdk_line = QLineEdit(self.cfg.get("sdk_root", ""))

        self.log_enable = QCheckBox(self.tr_("settings_extra.log_enable", "Log to file"))
        self.log_enable.setChecked(bool(self.cfg.get("log_enable", False)))
        self.log_path = QLineEdit(self.cfg.get("log_path", ""))
        picklog = QPushButton(self.tr_("settings_extra.pick", "Pick file"))
        picklog.clicked.connect(self._pick_log_file)

        g.addWidget(QLabel("Lang"), 0, 0); g.addWidget(self.set_lang_combo, 0, 1)
        g.addWidget(QLabel("Theme"), 1, 0); g.addWidget(self.set_theme_combo, 1, 1)
        g.addWidget(QLabel("Density"), 2, 0); g.addWidget(self.set_density_combo, 2, 1)
        g.addWidget(QLabel("SDK root"), 3, 0); g.addWidget(self.set_sdk_line, 3, 1)
        g.addWidget(self.log_enable, 4, 0)
        g.addWidget(QLabel(self.tr_("settings_extra.log_path", "Log file path")), 5, 0)
        g.addWidget(self.log_path, 5, 1)
        g.addWidget(picklog, 5, 2)

        btns = QHBoxLayout()
        l.addLayout(btns)
        btns.addWidget(QPushButton(self.tr_("toolbar.apply", "Apply"), clicked=self._apply_settings_page))
        btns.addWidget(QPushButton(self.tr_("toolbar.rescan", "Rescan tools"), clicked=self._rescan_tools))
        return w

    def _pick_log_file(self):
        f, _ = QFileDialog.getSaveFileName(self, self.tr_("settings_extra.pick", "Pick file"), self.log_path.text() or os.path.join(self.app_dir, "toolbox.log"), "Log (*.log *.txt);;All (*)")
        if f:
            self.log_path.setText(f)

    def _apply_settings_page(self):
        self.cfg["lang"] = "vi" if self.set_lang_combo.currentIndex() == 0 else "en"
        self.cfg["theme"] = self.set_theme_combo.currentText()
        self.cfg["density"] = self.set_density_combo.currentText()
        self.cfg["sdk_root"] = self.set_sdk_line.text().strip()
        self.cfg["log_enable"] = self.log_enable.isChecked()
        self.cfg["log_path"] = self.log_path.text().strip()
        self._save_cfg()
        self.L = load_i18n(self.app_dir, self.cfg["lang"])
        self._apply_theme()
        self.tabs.deleteLater()
        for tb in self.findChildren(QToolBar):
            tb.deleteLater()
        self._build_ui()

# ---------------------- main ----------------------
def main():
    app = QApplication(sys.argv)
    win = ULT(os.path.dirname(os.path.abspath(__file__)))
    win.resize(1240, 780)
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
