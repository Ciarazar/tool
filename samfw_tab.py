# samfw_tab.py — i18n + density-aware UI + unified APK installer with progress
# -*- coding: utf-8 -*-
from __future__ import annotations
import os, sys, shlex, subprocess, time, glob
from typing import Dict, List, Tuple, Optional

from PySide6.QtCore import Qt, QProcess, QProcessEnvironment, QTimer, QSize, QObject
from PySide6.QtGui import QTextCursor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QTextEdit, QFileDialog, QTableWidget, QTableWidgetItem, QGroupBox,
    QCheckBox, QMessageBox, QProgressBar, QHeaderView, QSizePolicy
)

# ---------- helpers ----------
def which_like(name: str) -> Optional[str]:
    from shutil import which as _which
    return _which(name)

def discover_adb_local() -> Optional[str]:
    adb = which_like("adb") or which_like("adb.exe")
    if adb: return adb
    here = os.path.dirname(os.path.abspath(sys.argv[0]))
    for base in [here, os.getcwd()]:
        for rel in ("platform-tools/adb.exe","platform-tools/adb","adb.exe","adb"):
            p = os.path.join(base, rel)
            if os.path.isfile(p): return p
    return None

def human_bytes(b) -> str:
    try: b = int(b)
    except Exception: return str(b)
    units = ["B","KB","MB","GB","TB","PB"]; i = 0; f = float(b)
    while f >= 1024 and i < len(units)-1: f /= 1024.0; i += 1
    return f"{f:.2f} {units[i]}"

def pkg_suffix(pkg: str) -> str:
    return (pkg.split(".")[-1] if pkg else "").strip()

# ---------- reusable ----------
class LogView(QWidget):
    def __init__(self, title: str, parent=None, t=None):
        super().__init__(parent)
        self.t = t or (lambda k, d=None: (d if d is not None else k))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(QLabel(f"<b>{title}</b>"))
        top.addStretch(1)
        b1 = QPushButton(self.t("copy", "Copy"));  b1.clicked.connect(self._copy)
        b2 = QPushButton(self.t("clear", "Clear")); b2.clicked.connect(self._clear)
        for b in (b1, b2):
            top.addWidget(b)
        lay.addLayout(top)

        self.text = QTextEdit(readOnly=True)
        f = QFont("Consolas"); f.setStyleHint(QFont.Monospace)
        self.text.setFont(f)
        lay.addWidget(self.text, 1)

    def pl(self, s: str):
        if not s:
            return
        ts = time.strftime("%H:%M:%S")
        self.text.moveCursor(QTextCursor.End)
        for line in s.splitlines():
            self.text.insertPlainText(f"[{ts}] {line}\n")
        self.text.moveCursor(QTextCursor.End)

    def _copy(self):  self.text.selectAll(); self.text.copy()
    def _clear(self): self.text.clear()

class Runner(QWidget):
    """Logger + QProcess helper."""
    def __init__(self, title: str, t=None):
        super().__init__()
        self.t = t or (lambda k, d=None: (d if d is not None else k))
        lay = QVBoxLayout(self); lay.setContentsMargins(0,0,0,0); lay.setSpacing(6)
        self.log = LogView(title, self, t=self.t); lay.addWidget(self.log, 1)
        self.proc: Optional[QProcess] = None

    def run_args(self, program: str, arguments: List[str], cwd: Optional[str]=None, env: Optional[Dict[str,str]]=None):
        if not program: return
        pretty = " ".join([shlex.quote(program)] + [shlex.quote(a) for a in arguments])
        self.log.pl(f"$ {pretty}")

        if self.proc and self.proc.state() != QProcess.NotRunning:
            try: self.proc.kill()
            except Exception: pass

        self.proc = QProcess(self)
        if cwd: self.proc.setWorkingDirectory(cwd)
        envp = QProcessEnvironment.systemEnvironment()
        envp.insert("PYTHONIOENCODING","utf-8")
        if env:
            for k,v in env.items(): envp.insert(k, str(v))
        self.proc.setProcessEnvironment(envp)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(lambda: self._feed(self.proc.readAllStandardOutput()))
        self.proc.readyReadStandardError.connect(lambda: self._feed(self.proc.readAllStandardError()))
        self.proc.finished.connect(lambda c,s: self.log.pl(f"[exit {c}]"))
        self.proc.start(program, arguments)

    def _feed(self, data):
        s = bytes(data).decode("utf-8","ignore")
        if s: self.log.pl(s)

class GroupBox(QGroupBox):
    """GroupBox không có checkbox ở tiêu đề."""
    def __init__(self, title: str):
        super().__init__(title)
        main = QVBoxLayout(self); main.setContentsMargins(8,8,8,8); main.setSpacing(6)
        self.bodyw = QWidget(self)
        self.bodyl = QVBoxLayout(self.bodyw); self.bodyl.setContentsMargins(6,2,6,4); self.bodyl.setSpacing(6)
        main.addWidget(self.bodyw)
    def body(self) -> QVBoxLayout: return self.bodyl

# ---------- main tab ----------
class SamfwTab(QWidget):
    """
    - Quét siêu nhanh: chỉ lấy danh sách package (pm list packages), điền tạm tên = hậu tố package.
    - Nút riêng:
        + Hiện tên app: 1 lần 'dumpsys package' -> map label cho tất cả.
        + Lấy đường dẫn APK: 1 lần 'pm list packages -f' -> điền APK path.
        + Hiện dung lượng: stat từng APK cho các hàng đang hiển thị (có progress riêng).
    - Cài APK: gộp 1 & nhiều file thành 1 nút Cài đặt + tiến độ.
    """
    def __init__(self, parent: Optional[QObject]=None, app_dir: Optional[str]=None, adb_path: Optional[str]=None, t=None, **kwargs):
        super().__init__(parent)
        self.t = t or (lambda k, d=None: (d if d is not None else k))
        self.setMinimumSize(QSize(900, 520))
        self.app_dir = app_dir or os.path.dirname(os.path.abspath(sys.argv[0]))
        self._adb_manual = adb_path or None
        self._apk_installer_manual: Optional[str] = None
        self._parent_win: Optional[QObject] = None
        self._ext_combo: Optional[QComboBox] = None
        self._sync_guard = False
        self._last_parent_items: List[str] = []
        self._last_parent_sel: str = ""
        # scan state
        self._scanning = False
        self._scan_cancel = False
        self._scan_list: List[str] = []  # packages only
        self._scan_i = 0
        self._scan_proc: Optional[QProcess] = None
        # detail states
        self._size_running = False
        self._size_list: List[Tuple[int,str]] = []  # (row, apk)
        self._size_i = 0
        self._size_proc: Optional[QProcess] = None
        self._battery_timer: Optional[QTimer] = None
        self._apk_multi: List[str] = []

        # unified-install progress
        self._apk_total = 0
        self._apk_done = 0
        self._apk_progress_hook = None  # used by external installer queue

        self._build_ui()
        self._apply_compact_style()
        self._try_bind_parent()
        self._refresh_tools_status()
        self._mirror_from_parent_or_refresh_devices()
        self._sync_timer = QTimer(self); self._sync_timer.setInterval(1200)
        self._sync_timer.timeout.connect(self._sync_parent_env); self._sync_timer.start()

    # ----- parent/toolbar sync -----
    def _find_parent_window(self) -> Optional[QObject]:
        p = self.parent()
        while p is not None:
            if hasattr(p, "dev_combo") or hasattr(p, "_adb_path") or hasattr(p, "cfg"):
                return p
            p = p.parent()
        return None
    def _try_bind_parent(self):
        self._parent_win = self._find_parent_window()
        if not self._parent_win: return
        ext = getattr(self._parent_win, "dev_combo", None)
        if isinstance(ext, QComboBox):
            self._ext_combo = ext
            self._copy_devices_from_parent()
            ext.currentTextChanged.connect(self._on_parent_serial_changed)
            self.dev_combo.currentTextChanged.connect(self._on_local_serial_changed)
    def _on_parent_serial_changed(self, s: str):
        if self._sync_guard: return
        self._sync_guard = True
        try: self.dev_combo.setCurrentText(s or "")
        finally: self._sync_guard = False
    def _on_local_serial_changed(self, s: str):
        if not self._ext_combo or self._sync_guard: return
        self._sync_guard = True
        try: self._ext_combo.setCurrentText(s or "")
        finally: self._sync_guard = False
    def _list_from_combo(self, cb: QComboBox) -> List[str]:
        return [cb.itemText(i) for i in range(cb.count())]
    def _copy_devices_from_parent(self):
        if not self._ext_combo: return
        items = self._list_from_combo(self._ext_combo); sel = self._ext_combo.currentText()
        self.dev_combo.blockSignals(True); self.dev_combo.clear(); self.dev_combo.addItems(items); self.dev_combo.setCurrentText(sel); self.dev_combo.blockSignals(False)
        self._last_parent_items = items; self._last_parent_sel = sel
    def _call_parent_refresh(self):
        if self._parent_win and hasattr(self._parent_win, "_refresh_devices_toolbar"):
            try: self._parent_win._refresh_devices_toolbar(); return True
            except Exception: pass
        return False
    def _sync_parent_env(self):
        self._refresh_tools_status()
        if self._ext_combo:
            items = self._list_from_combo(self._ext_combo); sel = self._ext_combo.currentText()
            if items != self._last_parent_items or sel != self._last_parent_sel:
                self._copy_devices_from_parent()
    def _mirror_from_parent_or_refresh_devices(self):
        if self._ext_combo: self._copy_devices_from_parent()
        else: self._refresh_devices(local_only=True)

    # ----- adb + ApkInstaller path -----
    def _adb_path(self) -> Optional[str]:
        if self._adb_manual: return self._adb_manual
        p = self._parent_win
        if p:
            try:
                if hasattr(p, "_adb_path"):
                    ap = p._adb_path()
                    if ap: return ap
            except Exception: pass
            ap = getattr(p, "adb", None)
            if ap: return ap
            try:
                ap = (getattr(p, "cfg", {}) or {}).get("paths", {}).get("adb")
                if ap: return ap
            except Exception: pass
        return discover_adb_local()
    def set_adb_path(self, path: Optional[str]): self._adb_manual = path or None

    def _apk_installer_path(self) -> Optional[str]:
        if self._apk_installer_manual and os.path.isfile(self._apk_installer_manual):
            return self._apk_installer_manual
        ap = self._adb_path()
        cands: List[str] = []
        if ap:
            base = os.path.dirname(ap)
            cands += [os.path.join(base, "ApkInstaller.exe"), os.path.join(base, "apkinstaller.exe")]
        cands += [os.path.join(self.app_dir, "ApkInstaller.exe"), os.path.join(self.app_dir, "apkinstaller.exe")]
        for p in cands:
            if os.path.isfile(p): return p
        return None

    def _status_label(self, path: Optional[str]) -> str:
        ok = bool(path); color = "#2ea043" if ok else "#d1242f"; txt = self.t("found","FOUND") if ok else self.t("missing","MISSING")
        return f"<span style='color:{color};font-weight:600'>{txt}</span>"

    def _refresh_tools_status(self):
        adb = self._adb_path()
        self.lbl_adb.setText(self._status_label(adb))

    def _device_arg(self) -> List[str]:
        s = (self.dev_combo.currentText() or "").strip()
        return ["-s", s] if s else []

    # ----- UI -----
    def _build_ui(self):
        L = QVBoxLayout(self); L.setContentsMargins(8,8,8,8); L.setSpacing(6)

        # Bar: ADB + Device + Refresh
        bar = QHBoxLayout()
        bar.addWidget(QLabel("<b>ADB:</b>")); self.lbl_adb = QLabel(self.t("missing","MISSING")); bar.addWidget(self.lbl_adb)
        bar.addSpacing(10); bar.addWidget(QLabel(f"<b>{self.t('device','Device')}:</b>"))
        self.dev_combo = QComboBox(); self.dev_combo.setEditable(True); self.dev_combo.setMinimumWidth(220); self.dev_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); bar.addWidget(self.dev_combo, 1)
        b_ref = QPushButton(self.t("refresh","Refresh")); b_ref.clicked.connect(self._on_refresh_clicked); bar.addWidget(b_ref)
        bar.addStretch(1); L.addLayout(bar)

        # Group: Device + Battery
        g_info = GroupBox(self.t("grp_info", "Thiết bị & Pin")); L.addWidget(g_info)
        grid = QGridLayout(); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(4)
        g_info.body().addLayout(grid)

        ro = lambda: QLineEdit(readOnly=True)
        self.inf_model, self.inf_brand, self.inf_android = ro(), ro(), ro()
        self.inf_oneui, self.inf_fingerprint = ro(), ro()
        self.bat_level, self.bat_health, self.bat_design = ro(), ro(), ro()
        self.bat_full, self.bat_wear = ro(), ro()

        def row(r, pairs):
            c = 0
            for lbl, w in pairs:
                grid.addWidget(QLabel(lbl), r, c); grid.addWidget(w, r, c+1); c += 2

        row(0, [(self.t("model","Model"), self.inf_model),
                (self.t("brand","Brand"), self.inf_brand),
                (self.t("android","Android"), self.inf_android)])
        row(1, [(self.t("oneui","OneUI"), self.inf_oneui),
                (self.t("fingerprint","Fingerprint"), self.inf_fingerprint)])
        row(2, [(self.t("bat_level","Battery level"), self.bat_level),
                (self.t("health","Health"), self.bat_health),
                (self.t("charge_full_design","Charge full design (µAh)"), self.bat_design)])
        row(3, [(self.t("charge_full_now","Charge full now (µAh)"), self.bat_full),
                (self.t("wear_est","Độ chai pin (ước tính)"), self.bat_wear)])
        for c in (1, 3, 5): grid.setColumnStretch(c, 1)

        ax = QHBoxLayout()
        b_info = QPushButton(self.t("read_info", "Đọc thông tin")); b_info.clicked.connect(self._read_all_info)
        self.chk_bat_auto = QCheckBox(self.t("bat_auto", "Theo dõi pin (3s)")); self.chk_bat_auto.toggled.connect(self._toggle_battery_timer)
        ax.addWidget(b_info); ax.addWidget(self.chk_bat_auto); ax.addStretch(1)
        g_info.body().addLayout(ax)

        # Group: APK (unified)
        g_apk = GroupBox(self.t("grp_apk", "Cài APK")); L.addWidget(g_apk)
        gg = QGridLayout()
        gg.setHorizontalSpacing(6); gg.setVerticalSpacing(6)

        # Hàng 0: chọn 1 file
        self.apk_path = QLineEdit()
        self.apk_path.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        pick_apk = QPushButton(self.t("pick_file", "Chọn tệp…"))
        pick_apk.clicked.connect(lambda: self._pick_file(self.apk_path, "APK (*.apk);All (*)"))
        btn_install_unified = QPushButton(self.t("install_unified", "Cài đặt"))
        btn_install_unified.clicked.connect(self._install_apk_unified)

        gg.addWidget(QLabel(self.t("apk_file", "Tệp APK")), 0, 0)
        gg.addWidget(self.apk_path, 0, 1)
        gg.addWidget(pick_apk, 0, 2)
        gg.addWidget(btn_install_unified, 0, 3)

        # Hàng 1: chọn nhiều file / thư mục
        self.apk_multi_info = QLineEdit(readOnly=True)
        self.apk_multi_info.setPlaceholderText(self.t("apk_none","Chưa chọn APK"))
        self.apk_multi_info.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn_pick_multi = QPushButton(self.t("pick_many", "Chọn nhiều…")); btn_pick_multi.clicked.connect(self._pick_multi_apk)
        btn_pick_dir   = QPushButton(self.t("pick_dir", "Chọn thư mục…")); btn_pick_dir.clicked.connect(self._pick_dir_apk)

        gg.addWidget(QLabel(self.t("apk_list", "Danh sách APK")), 1, 0)
        gg.addWidget(self.apk_multi_info, 1, 1)
        gg.addWidget(btn_pick_multi, 1, 2)
        gg.addWidget(btn_pick_dir,   1, 3)

        # Hàng 2: tiến độ (co giãn)
        self.apk_prog = QProgressBar(); self.apk_prog.setRange(0, 1); self.apk_prog.setValue(0)
        self.apk_count = QLabel("0/0")
        gg.addWidget(QLabel(self.t("apk_progress", "Tiến độ")), 2, 0)
        gg.addWidget(self.apk_prog, 2, 1, 1, 2)
        gg.addWidget(self.apk_count, 2, 3)

        gg.setColumnStretch(1, 1)
        g_apk.body().addLayout(gg)

        # Group: Apps
        g_apps = GroupBox(self.t("grp_apps_desc", "Ứng dụng (quét siêu nhanh, tuỳ chọn hiện chi tiết)")); L.addWidget(g_apps)
        top = QHBoxLayout()
        self.app_filter = QLineEdit(); self.app_filter.setPlaceholderText(self.t("filter_placeholder","Lọc theo tên hoặc package…"))
        self.app_filter.textChanged.connect(self._apply_filter)
        self.cb_include_system = QCheckBox(self.t("include_system","Bao gồm app hệ thống"))
        self.btn_scan = QPushButton(self.t("scan", "Quét ứng dụng")); self.btn_scan.clicked.connect(self._scan_apps_start)
        self.btn_stop = QPushButton(self.t("stop_scan", "Dừng quét")); self.btn_stop.clicked.connect(self._scan_apps_stop); self.btn_stop.setEnabled(False)
        self.btn_labels = QPushButton(self.t("labels", "Hiện tên app")); self.btn_labels.clicked.connect(self._resolve_labels_all); self.btn_labels.setEnabled(False)
        self.btn_paths  = QPushButton(self.t("paths", "Lấy đường dẫn APK")); self.btn_paths.clicked.connect(self._resolve_paths_all); self.btn_paths.setEnabled(False)
        self.btn_size   = QPushButton(self.t("sizes", "Hiện dung lượng")); self.btn_size.clicked.connect(self._compute_sizes_start); self.btn_size.setEnabled(False)
        for w in (self.app_filter, self.cb_include_system, self.btn_scan, self.btn_stop, self.btn_labels, self.btn_paths, self.btn_size): top.addWidget(w)
        g_apps.body().addLayout(top)

        # Table: ✓ | Label | Package | Size(bytes) | Human | APK path
        self.app_table = QTableWidget(0,6)
        self.app_table.setHorizontalHeaderLabels([self.t("hdr_select","✓"),
                                                  self.t("hdr_name","Tên app"),
                                                  self.t("hdr_pkg","Package"),
                                                  self.t("hdr_size_bytes","Size (bytes)"),
                                                  self.t("hdr_size","Kích thước"),
                                                  self.t("hdr_apk_path","APK path")])
        self.app_table.setAlternatingRowColors(True)
        self.app_table.setWordWrap(False)
        self.app_table.setTextElideMode(Qt.ElideRight)
        f_tbl = QFont(); f_tbl.setPointSize(10); self.app_table.setFont(f_tbl)
        self.app_table.verticalHeader().setDefaultSectionSize(20)
        self.app_table.horizontalHeader().setDefaultSectionSize(80)
        self.app_table.horizontalHeader().setStretchLastSection(True)
        self.app_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.app_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.app_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.app_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.app_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        g_apps.body().addWidget(self.app_table, 1)

        # Row of actions
        rbtns = QHBoxLayout()
        rbtns.addWidget(QPushButton(self.t("sel_all", "Chọn tất cả"), clicked=lambda: self._select_all(True)))
        rbtns.addWidget(QPushButton(self.t("sel_none", "Bỏ chọn"), clicked=lambda: self._select_all(False)))
        rbtns.addStretch(1)
        rbtns.addWidget(QPushButton(self.t("uninstall_full", "Gỡ cài đặt (user 0)"), clicked=self._uninstall_selected))
        rbtns.addWidget(QPushButton(self.t("disable", "Disable (user 0)"), clicked=self._disable_selected))
        rbtns.addWidget(QPushButton(self.t("enable", "Enable"), clicked=self._enable_selected))
        rbtns.addWidget(QPushButton(self.t("clear_data", "Xoá dữ liệu"), clicked=self._clear_data_selected))
        rbtns.addWidget(QPushButton(self.t("pull_apk", "Pull APK"), clicked=self._pull_apk_selected))
        rbtns.addWidget(QPushButton(self.t("export_csv", "Xuất CSV"), clicked=self._export_csv))
        g_apps.body().addLayout(rbtns)

        # Scan progress
        prow = QHBoxLayout()
        self.scan_prog = QProgressBar(); self.scan_prog.setRange(0,100); self.scan_prog.setValue(0)
        self.scan_txt = QLabel("0%")
        prow.addWidget(QLabel(self.t("prog_scan", "Tiến độ quét:"))); prow.addWidget(self.scan_prog,1); prow.addWidget(self.scan_txt)
        g_apps.body().addLayout(prow)

        # Size progress (riêng)
        srow = QHBoxLayout()
        self.size_prog = QProgressBar(); self.size_prog.setRange(0,100); self.size_prog.setValue(0)
        self.size_txt = QLabel("—")
        srow.addWidget(QLabel(self.t("prog_size", "Tiến độ dung lượng:"))); srow.addWidget(self.size_prog,1); srow.addWidget(self.size_txt)
        g_apps.body().addLayout(srow)

        # Labels/Paths progress (nhanh nên dùng indeterminate)
        drow = QHBoxLayout()
        self.detail_prog = QProgressBar(); self.detail_prog.setRange(0,1); self.detail_prog.setValue(0)
        self.detail_txt = QLabel("—")
        drow.addWidget(QLabel(self.t("prog_detail", "Tiến độ chi tiết:"))); drow.addWidget(self.detail_prog,1); drow.addWidget(self.detail_txt)
        g_apps.body().addLayout(drow)

        self.runner = Runner(self.t("samfw_log","SAMFW Tab Log"), t=self.t); L.addWidget(self.runner, 1)

    def _apply_compact_style(self):
        """Backwards-compat shim – call density style based on parent cfg."""
        self._apply_density_style()

    def _apply_density_style(self, name: str = None):
        # get density from parent if not provided
        if name is None:
            try:
                if self._parent_win and hasattr(self._parent_win, "cfg"):
                    name = self._parent_win.cfg.get("density", "compact")
                else:
                    name = "compact"
            except Exception:
                name = "compact"
        presets = {
            "tiny":        {"font":10, "ctrl_h":20, "row_h":18},
            "compact":     {"font":11, "ctrl_h":22, "row_h":20},
            "cozy":        {"font":12, "ctrl_h":26, "row_h":22},
            "comfortable": {"font":13, "ctrl_h":30, "row_h":24},
            "roomy":       {"font":14, "ctrl_h":34, "row_h":26},
            "spacious":    {"font":15, "ctrl_h":38, "row_h":28},
            "xl":          {"font":16, "ctrl_h":42, "row_h":30},
        }
        d = presets.get(name, presets["compact"])
        self.setStyleSheet(f"""
            * {{ font-size: {d['font']}px; }}
            QLineEdit, QComboBox, QPushButton {{ padding: 2px 6px; min-height: {d['ctrl_h']}px; }}
            QTableWidget {{ gridline-color: palette(mid); }}
            QGroupBox {{
                margin-top: 12px;
                padding-top: 8px;
                border: 1px solid palette(mid);
                border-radius: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 6px;
                margin-top: -2px;
                background-color: transparent;
            }}
            QHeaderView::section {{ padding: 2px 4px; }}
        """)
        try:
            self.app_table.verticalHeader().setDefaultSectionSize(d["row_h"])
        except Exception:
            pass

    # ----- run adb -----
    def _on_refresh_clicked(self):
        if self._call_parent_refresh(): self._copy_devices_from_parent()
        else: self._refresh_devices(local_only=True)
    def _refresh_devices(self, local_only: bool=False):
        if not local_only and self._ext_combo: self._copy_devices_from_parent(); return
        ser = []; ap = self._adb_path()
        if ap:
            try:
                out = subprocess.check_output([ap, "devices"], encoding="utf-8", errors="ignore")
                for line in out.splitlines():
                    if line.strip().endswith("device") and "\t" in line:
                        ser.append(line.split("\t")[0])
            except Exception as e:
                self.runner.log.pl(f"[adb devices error] {e}")
        self.dev_combo.clear(); self.dev_combo.addItems(ser)
    def _run_adb(self, args: str):
        ap = self._adb_path()
        if not ap:
            QMessageBox.warning(self, self.t("apps","ADB"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return
        self.runner.run_args(ap, self._device_arg() + args.split())
    def _pick_file(self, line: QLineEdit, flt="All (*)"):
        f, _ = QFileDialog.getOpenFileName(self, self.t("pick_file","Chọn tệp"), "", flt)
        if f: line.setText(f)

    def _pick_multi_apk(self):
        files, _ = QFileDialog.getOpenFileNames(self, self.t("pick_many","Chọn nhiều APK"), "", "APK (*.apk)")
        if files:
            self._apk_multi = files
            self.apk_multi_info.setText(f"{len(files)} file")

    def _pick_dir_apk(self):
        d = QFileDialog.getExistingDirectory(self, self.t("pick_dir","Chọn thư mục APK"))
        if not d: return
        files = sorted(glob.glob(os.path.join(d, "*.apk")))
        self._apk_multi = files
        self.apk_multi_info.setText(f"{len(files)} file {self.t('in_folder','trong')} {d}")

    # ----- info / battery -----
    def _read_all_info(self):
        self._read_device_info(); self._read_battery_once()
    def _adb_out(self, shell_cmd: List[str], quiet: bool=False) -> str:
        ap = self._adb_path()
        if not ap: return ""
        try:
            base = [ap] + self._device_arg() + ["shell"] + shell_cmd
            return subprocess.check_output(base, encoding="utf-8", errors="ignore")
        except Exception as e:
            if not quiet:
                self.runner.log.pl(f"[adb error] {e}")
            return ""
    def _read_device_info(self):
        getprop = lambda k: self._adb_out(["getprop", k], quiet=True).strip()
        model = getprop("ro.product.model") or getprop("ro.product.name")
        brand = getprop("ro.product.brand")
        android = getprop("ro.build.version.release"); sdk = getprop("ro.build.version.sdk")
        oneui = getprop("ro.build.version.oneui") or getprop("ro.build.version.sem")
        fingerprint = getprop("ro.build.fingerprint")
        self.inf_model.setText(model); self.inf_brand.setText(brand)
        self.inf_android.setText(android + (f" (SDK {sdk})" if sdk else ""))
        self.inf_oneui.setText(oneui); self.inf_fingerprint.setText(fingerprint)
        self.runner.log.pl(self.t("log_read_info_done","Đọc thông tin thiết bị xong."))
    def _read_battery_once(self):
        txt = self._adb_out(["dumpsys","battery"], quiet=True)
        level, scale, health = "", "", ""
        for line in txt.splitlines():
            s = line.strip().lower()
            if s.startswith("level:"): level = line.split(":")[-1].strip()
            elif s.startswith("scale:"): scale = line.split(":")[-1].strip()
            elif s.startswith("health:"): health = line.split(":")[-1].strip()
        if level and scale:
            try:
                pct = int(round(int(level)*100.0/int(scale))); self.bat_level.setText(f"{pct}% ({level}/{scale})")
            except Exception: self.bat_level.setText(f"{level}/{scale}")
        elif level: self.bat_level.setText(f"{level}%")
        else: self.bat_level.setText("—")
        self.bat_health.setText(health or "—")
        full_design = self._read_first_digit([
            "/sys/class/power_supply/battery/charge_full_design",
            "/sys/class/power_supply/max170xx_battery/charge_full_design",
            "/sys/class/power_supply/Battery/charge_full_design",
        ])
        self.bat_design.setText(full_design or "—")
        full_now = self._read_first_digit([
            "/sys/class/power_supply/battery/charge_full",
            "/sys/class/power_supply/max170xx_battery/charge_full",
            "/sys/class/power_supply/Battery/charge_full",
        ])
        self.bat_full.setText(full_now or "—")
        wear_txt = "—"
        if full_design.isdigit() and full_now.isdigit():
            fd, fn = int(full_design), int(full_now)
            if fd > 0:
                wear = max(0.0, (1.0 - (fn/float(fd))) * 100.0)
                wear_txt = f"{wear:.1f}% (≈ {human_bytes(fn*1000)} / {human_bytes(fd*1000)})"
        self.bat_wear.setText(wear_txt)
    def _read_first_digit(self, paths: List[str]) -> str:
        for p in paths:
            val = self._adb_out(["cat", p], quiet=True).strip()
            if val:
                tok = val.strip().split()[0]
                if tok.isdigit(): return tok
        return ""
    def _toggle_battery_timer(self, on: bool):
        if on:
            if not self._battery_timer:
                self._battery_timer = QTimer(self); self._battery_timer.setInterval(3000)
                self._battery_timer.timeout.connect(self._read_battery_once)
            self._battery_timer.start(); self.runner.log.pl(self.t("log_bat_on","Bật theo dõi pin (3s)."))
        else:
            if self._battery_timer: self._battery_timer.stop()
            self.runner.log.pl(self.t("log_bat_off","Tắt theo dõi pin."))

    # ----- ApkInstaller.exe integration -----
    def _queue_exec_external(self, program: str, seq: List[List[str]], done_msg=None):
        if not program or not seq: return False
        done_msg = done_msg or self.t("done","Xong.")
        tasks = list(seq)
        def _run_next():
            if not tasks:
                self.runner.log.pl(done_msg); return
            argv = tasks.pop(0)
            self.runner.run_args(program, argv)
            def _then(*_):
                try: self.runner.proc.finished.disconnect(_then)
                except Exception: pass
                # cập nhật tiến độ nếu có đăng ký (dành cho APK installer)
                if hasattr(self, "_apk_progress_hook") and callable(self._apk_progress_hook):
                    try: self._apk_progress_hook()
                    except Exception: pass
                QTimer.singleShot(0, _run_next)
            try: self.runner.proc.finished.connect(_then)
            except Exception: QTimer.singleShot(0, _run_next)
        _run_next()
        return True

    def _build_installer_argsets(self, apk_path: str) -> List[List[str]]:
        s = (self.dev_combo.currentText() or "").strip()
        base = [
            [apk_path],
            ["-s", s, apk_path] if s else None,
            [apk_path, "-s", s] if s else None,
            [f"/apk:{apk_path}"] + ([f"/serial:{s}"] if s else []),
            [f"--apk={apk_path}"] + ([f"--serial={s}"] if s else []),
        ]
        return [a for a in base if a]

    def _install_with_installer(self, files: List[str]) -> bool:
        exe = self._apk_installer_path()
        if not exe:
            self.runner.log.pl("ApkInstaller.exe: MISSING → dùng adb install.")
            return False
        seq: List[List[str]] = []
        for f in files:
            for a in self._build_installer_argsets(f):
                seq.append(a)
        self.runner.log.pl(self.t("installer_found","ApkInstaller.exe FOUND → ưu tiên dùng để cài {n} file.").format(n=len(files)))
        return self._queue_exec_external(exe, seq, done_msg=self.t("apk_installer_done","Cài APK (ApkInstaller.exe) xong."))

    # ----- Unified APK install + progress -----
    def _reset_apk_progress(self, total: int):
        self._apk_total = max(0, int(total))
        self._apk_done = 0
        self.apk_prog.setRange(0, max(1, self._apk_total))
        self.apk_prog.setValue(0)
        self.apk_count.setText(f"0/{self._apk_total}")

    def _on_apk_step_done(self, *_):
        try:
            self._apk_done += 1
        except Exception:
            self._apk_done = 1
        total = getattr(self, "_apk_total", 1)
        self.apk_prog.setRange(0, max(1, total))
        self.apk_prog.setValue(min(self._apk_done, total))
        self.apk_count.setText(f"{min(self._apk_done, total)}/{total}")
        if self._apk_done >= total:
            self.runner.log.pl(self.t("install_done","Cài đặt xong."))
            self._apk_progress_hook = None  # clear hook

    def _install_via_adb_seq(self, files: list):
        ap = self._adb_path()
        if not ap:
            QMessageBox.warning(self, self.t("grp_apk","Cài APK"),
                                self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar."))
            return

        tasks = list(files)

        def _run_next():
            if not tasks:
                return
            f = tasks.pop(0)
            argv = self._device_arg() + ["install", "-r", "-d", "-g", f]
            self.runner.run_args(ap, argv)

            def _then(*_):
                try: self.runner.proc.finished.disconnect(_then)
                except Exception: pass
                self._on_apk_step_done()
                QTimer.singleShot(0, _run_next)
            try:
                self.runner.proc.finished.connect(_then)
            except Exception:
                QTimer.singleShot(0, _run_next)

        _run_next()

    def _install_apk_unified(self):
        # gom file đơn + danh sách nhiều -> unique, có tồn tại
        files = []
        p = (self.apk_path.text() or "").strip()
        if p and os.path.exists(p):
            files.append(p)
        files.extend(getattr(self, "_apk_multi", []))

        # loại trùng, giữ thứ tự
        seen = set(); uniq = []
        for f in files:
            if f not in seen and os.path.exists(f):
                uniq.append(f); seen.add(f)

        if not uniq:
            QMessageBox.information(self, self.t("grp_apk","Cài APK"),
                                    self.t("no_list_apk","Chưa có danh sách APK."))
            return

        # reset tiến độ
        self._reset_apk_progress(len(uniq))

        # ưu tiên ApkInstaller.exe
        def _hook():
            self._on_apk_step_done()
        self._apk_progress_hook = _hook

        if self._install_with_installer(uniq):
            return

        # fallback: adb install tuần tự
        self._install_via_adb_seq(uniq)

    # giữ tương thích với code cũ (nếu nơi khác còn gọi)
    def _install_apk_one(self):
        self._install_apk_unified()
    def _install_apk_bulk(self):
        self._install_apk_unified()

    # ---------- FAST SCAN (packages only) ----------
    def _apply_filter(self):
        f = (self.app_filter.text() or "").lower().strip()
        for r in range(self.app_table.rowCount()):
            label = (self.app_table.item(r,1).text() if self.app_table.item(r,1) else "").lower()
            pkg   = (self.app_table.item(r,2).text() if self.app_table.item(r,2) else "").lower()
            hide = bool(f) and (f not in label) and (f not in pkg)
            self.app_table.setRowHidden(r, hide)

    def _select_all(self, on: bool):
        for r in range(self.app_table.rowCount()):
            it = self.app_table.item(r,0)
            if it: it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _scan_apps_start(self):
        ap = self._adb_path()
        if not ap: QMessageBox.warning(self, self.t("apps","Ứng dụng"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return
        self._scan_cancel = False; self._scanning = True
        self.btn_scan.setEnabled(False); self.btn_stop.setEnabled(True)
        self.btn_labels.setEnabled(False); self.btn_paths.setEnabled(False); self.btn_size.setEnabled(False)
        self.app_table.setRowCount(0)
        self.scan_prog.setRange(0,0); self.scan_txt.setText(self.t("scan_prog_txt","Đang quét package…"))
        self.detail_prog.setRange(0,1); self.detail_prog.setValue(0); self.detail_txt.setText("—")
        self.size_prog.setRange(0,100); self.size_prog.setValue(0); self.size_txt.setText("—")

        try:
            base = [ap] + self._device_arg() + ["shell","pm","list","packages"]
            if not self.cb_include_system.isChecked(): base.append("-3")
            out = subprocess.check_output(base, encoding="utf-8", errors="ignore")
        except Exception as e:
            self.runner.log.pl(f"[pm list error] {e}"); self._scan_finish(); return

        self._scan_list = []
        for line in (out or "").splitlines():
            s = line.strip()
            if not s.startswith("package:"): continue
            pkg = s[len("package:"):].strip()
            if pkg: self._scan_list.append(pkg)
        self.runner.log.pl(self.t("log_found_pkgs","Đã tìm thấy {n} package.").format(n=len(self._scan_list)))

        self.scan_prog.setRange(0, max(1,len(self._scan_list))); self.scan_prog.setValue(0)
        self._scan_i = 0; self._scan_next()

    def _scan_apps_stop(self):
        self._scan_cancel = True; self.btn_stop.setEnabled(False)
        self.runner.log.pl(self.t("log_stop_scan","Đã yêu cầu dừng quét."))

    def _scan_next(self):
        if self._scan_cancel or not self._scanning or self._scan_i >= len(self._scan_list):
            self._scan_finish(); return
        pkg = self._scan_list[self._scan_i]
        # Thêm hàng rất nhanh: label tạm = hậu tố package; path/size để trống
        r = self.app_table.rowCount()
        self.app_table.insertRow(r)

        it_chk = QTableWidgetItem("")
        it_chk.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
        it_chk.setCheckState(Qt.Unchecked)
        it_chk.setTextAlignment(Qt.AlignCenter)
        self.app_table.setItem(r, 0, it_chk)

        self.app_table.setItem(r, 1, QTableWidgetItem(pkg_suffix(pkg)))  # tạm
        self.app_table.setItem(r, 2, QTableWidgetItem(pkg))
        self.app_table.setItem(r, 3, QTableWidgetItem(""))               # size bytes
        self.app_table.setItem(r, 4, QTableWidgetItem(""))               # human
        self.app_table.setItem(r, 5, QTableWidgetItem(""))               # apk path

        for c,align in [(1, Qt.AlignVCenter|Qt.AlignLeft),
                        (2, Qt.AlignVCenter|Qt.AlignLeft),
                        (3, Qt.AlignVCenter|Qt.AlignRight),
                        (4, Qt.AlignVCenter|Qt.AlignRight),
                        (5, Qt.AlignVCenter|Qt.AlignLeft)]:
            it = self.app_table.item(r,c); it.setTextAlignment(align)

        self._scan_i += 1
        self.scan_prog.setValue(self._scan_i)
        if self._scan_i % 200 == 0:
            QTimer.singleShot(0, self._scan_next)  # yield UI
        else:
            self._scan_next()

    def _scan_finish(self):
        self._scanning = False
        self.btn_scan.setEnabled(True); self.btn_stop.setEnabled(False)
        self.btn_labels.setEnabled(True); self.btn_paths.setEnabled(True); self.btn_size.setEnabled(True)
        self.scan_prog.setRange(0,100); self.scan_prog.setValue(100); self.scan_txt.setText(self.t("done","Hoàn tất"))
        self._apply_filter(); self.app_table.sortItems(2, Qt.AscendingOrder)

    # ---------- LABELS / PATHS (one-shot; fast) ----------
    def _resolve_labels_all(self):
        ap = self._adb_path()
        if not ap:
            QMessageBox.warning(self, self.t("labels","Tên app"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return
        self.detail_prog.setRange(0,0); self.detail_txt.setText(self.t("detail_labels","Đang lấy tên app… (1 lệnh)"))
        # 1 lệnh dumpsys package để map package|label
        cmdsh = """
dumpsys package 2>/dev/null | awk '
BEGIN{pkg=""; lbl=""; inpkg=0}
$1=="Package" && $2 ~ /^\\[.*\\]$/ { pkg=$2; gsub(/\\[|\\]/,"",pkg); inpkg=1; next }
inpkg && index($0,"application-label")>0 {
  lbl=$0;
  sub(/.*application-label[^:]*:[[:space:]]*/,"",lbl);
  gsub(/^\\'|\\'$/,"",lbl);
  print pkg "|" lbl;
  inpkg=0;
}
'
""".strip()
        proc = QProcess(self); self._label_proc = proc
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.finished.connect(lambda c,s: self._labels_done())
        proc.start(ap, self._device_arg() + ["shell","sh","-lc", cmdsh])

    def _labels_done(self):
        out = bytes(self._label_proc.readAll()).decode("utf-8","ignore")
        mapping: Dict[str,str] = {}
        for line in out.splitlines():
            if "|" in line:
                pkg, lbl = line.split("|",1)
                mapping[pkg.strip()] = lbl.strip()
        # cập nhật bảng
        for r in range(self.app_table.rowCount()):
            pkg = self.app_table.item(r,2).text() if self.app_table.item(r,2) else ""
            if pkg and pkg in mapping and mapping[pkg]:
                self.app_table.item(r,1).setText(mapping[pkg])
        self.detail_prog.setRange(0,1); self.detail_prog.setValue(1); self.detail_txt.setText(self.t("names_done","Tên app: xong"))

    def _resolve_paths_all(self):
        ap = self._adb_path()
        if not ap:
            QMessageBox.warning(self, self.t("paths","APK path"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return
        self.detail_prog.setRange(0,0); self.detail_txt.setText(self.t("paths_prog","Đang lấy APK path… (1 lệnh)"))
        # 1 lệnh pm list packages -f để map path|pkg
        args = [ap] + self._device_arg() + ["shell","pm","list","packages","-f"]
        try:
            out = subprocess.check_output(args, encoding="utf-8", errors="ignore")
        except Exception as e:
            self.runner.log.pl(f"[pm list -f error] {e}")
            self.detail_prog.setRange(0,1); self.detail_prog.setValue(1); self.detail_txt.setText(self.t("paths_err","APK path: lỗi"))
            return
        mapping: Dict[str,str] = {}
        for line in out.splitlines():
            s = line.strip()
            if not s.startswith("package:"): continue
            s = s[len("package:"):]
            if "=" in s:
                apk, pkg = s.split("=",1)
                mapping[pkg.strip()] = apk.strip()
        # cập nhật bảng
        for r in range(self.app_table.rowCount()):
            pkg = self.app_table.item(r,2).text() if self.app_table.item(r,2) else ""
            if pkg and pkg in mapping:
                self.app_table.item(r,5).setText(mapping[pkg])
        self.detail_prog.setRange(0,1); self.detail_prog.setValue(1); self.detail_txt.setText(self.t("paths_done","APK path: xong"))

    # ---------- SIZE (on-demand; visible rows) ----------
    def _compute_sizes_start(self):
        if self._size_running:
            return
        ap = self._adb_path()
        if not ap:
            QMessageBox.warning(self, self.t("sizes","Dung lượng"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return

        # 1) Nếu còn hàng chưa có APK path -> tự nạp path trước (giống nút 'Lấy đường dẫn APK')
        need_map = False
        for r in range(self.app_table.rowCount()):
            if self.app_table.isRowHidden(r):  # chỉ xét hàng đang hiển thị
                continue
            apk = self.app_table.item(r,5).text() if self.app_table.item(r,5) else ""
            if not apk:
                need_map = True; break
        if need_map:
            # one-shot map path|pkg
            self.runner.log.pl(self.t("need_paths","Chưa đủ APK path → chạy 'pm list packages -f' để nạp đường dẫn…"))
            try:
                out = subprocess.check_output([ap] + self._device_arg() + ["shell","pm","list","packages","-f"],
                                            encoding="utf-8", errors="ignore")
                mapping = {}
                for line in (out or "").splitlines():
                    s = line.strip()
                    if not s.startswith("package:"): continue
                    s = s[len("package:"):]
                    if "=" in s:
                        apk, pkg = s.split("=",1)
                        mapping[pkg.strip()] = apk.strip()
                for r in range(self.app_table.rowCount()):
                    if self.app_table.isRowHidden(r): continue
                    pkg = self.app_table.item(r,2).text() if self.app_table.item(r,2) else ""
                    if pkg and not (self.app_table.item(r,5).text() if self.app_table.item(r,5) else ""):
                        if pkg in mapping: self.app_table.item(r,5).setText(mapping[pkg])
            except Exception as e:
                self.runner.log.pl(f"[pm list -f error] {e}")

        # 2) Chuẩn bị danh sách cần tính size (chỉ hàng đang hiển thị)
        rows = []
        for r in range(self.app_table.rowCount()):
            if self.app_table.isRowHidden(r): continue
            apk = self.app_table.item(r,5).text() if self.app_table.item(r,5) else ""
            cur = self.app_table.item(r,3).text() if self.app_table.item(r,3) else ""
            if apk and (not cur or not cur.isdigit() or int(cur)==0):
                rows.append((r, apk))

        if not rows:
            QMessageBox.information(self, self.t("sizes","Dung lượng"), self.t("no_need_size","Không có hàng nào cần tính (đã có sẵn hoặc thiếu APK path).")); 
            return

        self._size_running = True
        self.btn_size.setEnabled(False)
        self._size_list = rows
        self._size_i = 0
        total = max(1, len(rows))
        self.size_prog.setRange(0, total); self.size_prog.setValue(0)
        self.size_txt.setText(f"0/{len(rows)}")
        self.runner.log.pl(self.t("size_prepare","Tính dung lượng cho {n} ứng dụng (chỉ hàng đang hiển thị).").format(n=len(rows)))
        self._size_next()

    def _size_next(self):
        if not self._size_running or self._size_i >= len(self._size_list):
            self._compute_sizes_finish(); return
        r, apk = self._size_list[self._size_i]
        ap = self._adb_path()
        if not ap:
            self._compute_sizes_finish(); return

        apk_q = apk.replace('"', '\\"')
        cmdsh = f"""
        S="{apk_q}";
        sz=$(stat -c %s "$S" 2>/dev/null \
        || toybox stat -c %s "$S" 2>/dev/null \
        || busybox stat -c %s "$S" 2>/dev/null \
        || (wc -c < "$S" 2>/dev/null) \
        || (ls -l "$S" 2>/dev/null | tr -s " " | cut -d" " -f5));
        # nếu rỗng/0 -> cộng các *.apk cùng thư mục (split APK)
        if [ -z "$sz" ] || [ "$sz" = "0" ]; then
        D="$(dirname "$S")";
        sz=$(ls -l "$D"/*.apk 2>/dev/null | awk '{{s+=$5}} END{{print s+0}}');
        fi
        echo "${{sz:-0}}"
        """.strip()

        self._size_proc = QProcess(self)
        self._size_proc.setProcessChannelMode(QProcess.MergedChannels)
        self._size_proc.finished.connect(lambda c,s, row=r: self._size_got(row))
        args = self._device_arg() + ["shell", "sh", "-lc", cmdsh]
        self._size_proc.start(ap, args)

    def _size_got(self, row: int):
        out = bytes(self._size_proc.readAll()).decode("utf-8", "ignore") if self._size_proc else ""
        out = (out or "").strip().splitlines()[-1].strip()
        size = int(out) if out.isdigit() else 0
        self.app_table.item(row,3).setText(str(size))
        self.app_table.item(row,4).setText(human_bytes(size))
        self._size_i += 1
        self.size_prog.setValue(self._size_i)
        self.size_txt.setText(f"{self._size_i}/{len(self._size_list)}")
        QTimer.singleShot(0, self._size_next)

    def _compute_sizes_finish(self):
        self._size_running = False
        self.btn_size.setEnabled(True)
        self.size_txt.setText(self.t("done","Hoàn tất"))
        self.app_table.sortItems(3, Qt.DescendingOrder)

    # ---------- Bulk queue (adb) ----------
    def _queue_exec(self, pkgs: List[str], build_args, done_msg=None):
        seq = [build_args(pkg) for pkg in pkgs]; self._queue_exec_raw(seq, done_msg=done_msg)

    def _queue_exec_raw(self, seq: List[List[str]], done_msg=None):
        if not seq: return
        done_msg = done_msg or self.t("done","Xong.")
        ap = self._adb_path()
        if not ap: self.runner.log.pl("adb not found."); return
        tasks = list(seq)
        def _run_next():
            if not tasks:
                self.runner.log.pl(done_msg); return
            argv = tasks.pop(0)
            self.runner.run_args(ap, self._device_arg() + argv)
            def _then(*_):
                try: self.runner.proc.finished.disconnect(_then)
                except Exception: pass
                QTimer.singleShot(0, _run_next)
            try: self.runner.proc.finished.connect(_then)
            except Exception: QTimer.singleShot(0, _run_next)
        _run_next()

    # ---------- App actions ----------
    def _selected_rows_info(self) -> List[Tuple[str,str,str]]:
        rows = []
        for r in range(self.app_table.rowCount()):
            it = self.app_table.item(r,0)
            if it and it.checkState()==Qt.Checked:
                label = self.app_table.item(r,1).text().strip() if self.app_table.item(r,1) else ""
                pkg   = self.app_table.item(r,2).text().strip() if self.app_table.item(r,2) else ""
                apk   = self.app_table.item(r,5).text().strip() if self.app_table.item(r,5) else ""
                if pkg: rows.append((pkg, apk, label))
        return rows
    def _selected_pkgs(self) -> List[str]:
        return [pkg for (pkg, _apk, _label) in self._selected_rows_info()]

    def _uninstall_selected(self):
        if not self._ensure_adb(self.t("uninstall","Gỡ cài đặt")): return
        pkgs = self._selected_pkgs()
        if not pkgs: QMessageBox.information(self,self.t("uninstall","Gỡ cài đặt"),self.t("no_sel","Chưa chọn ứng dụng nào.")); return
        if QMessageBox.question(self,self.t("confirm","Xác nhận"),self.t("confirm_uninstall","Gỡ cài đặt {n} app cho user 0?").format(n=len(pkgs)),
                                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes: return
        self.runner.log.pl(self.t("log_uninstall","Bắt đầu gỡ {n} app...").format(n=len(pkgs)))
        self._queue_exec(pkgs, lambda pkg: ["shell","pm","uninstall","--user","0",pkg], done_msg=self.t("uninstall_done","Gỡ cài đặt xong."))

    def _disable_selected(self):
        if not self._ensure_adb(self.t("disable","Disable")): return
        pkgs = self._selected_pkgs()
        if not pkgs: QMessageBox.information(self,self.t("disable","Disable"),self.t("no_sel","Chưa chọn ứng dụng nào.")); return
        self.runner.log.pl(self.t("log_disable","Disable (user 0) {n} app...").format(n=len(pkgs)))
        self._queue_exec(pkgs, lambda pkg: ["shell","pm","disable-user","--user","0",pkg], done_msg=self.t("disable_done","Disable xong."))

    def _enable_selected(self):
        if not self._ensure_adb(self.t("enable","Enable")): return
        pkgs = self._selected_pkgs()
        if not pkgs: QMessageBox.information(self,self.t("enable","Enable"),self.t("no_sel","Chưa chọn ứng dụng nào.")); return
        self.runner.log.pl(self.t("log_enable","Enable {n} app...").format(n=len(pkgs)))
        self._queue_exec(pkgs, lambda pkg: ["shell","pm","enable",pkg], done_msg=self.t("enable_done","Enable xong."))

    def _clear_data_selected(self):
        if not self._ensure_adb(self.t("clear_data","Xoá dữ liệu")): return
        pkgs = self._selected_pkgs()
        if not pkgs: QMessageBox.information(self,self.t("clear_data","Xoá dữ liệu"),self.t("no_sel","Chưa chọn ứng dụng nào.")); return
        if QMessageBox.question(self,self.t("confirm","Xác nhận"),self.t("confirm_clear","Xoá dữ liệu {n} app?").format(n=len(pkgs)),
                                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes: return
        self.runner.log.pl(self.t("log_clear_data","Clearing data {n} app...").format(n=len(pkgs)))
        self._queue_exec(pkgs, lambda pkg: ["shell","pm","clear",pkg], done_msg=self.t("clear_done","Xoá dữ liệu xong."))

    # ----- Pull APK (requires path) -----
    def _pull_apk_selected(self):
        ap = self._adb_path()
        if not ap: QMessageBox.warning(self, self.t("pull_apk","Pull APK"), self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar.")); return
        rows = self._selected_rows_info()
        if not rows: QMessageBox.information(self,self.t("pull_apk","Pull APK"), self.t("no_sel","Chưa chọn ứng dụng nào.")); return
        # kiểm tra đã có APK path chưa
        need_path = [r for r in rows if not r[1]]
        if need_path:
            QMessageBox.information(self, self.t("pull_apk","Pull APK"), self.t("pull_need_paths","Chưa có APK path. Hãy ấn 'Lấy đường dẫn APK' trước."))
            return

        out_dir = QFileDialog.getExistingDirectory(self,self.t("pick_dir","Chọn thư mục lưu APK"))
        if not out_dir: return
        items = list(rows)
        self.runner.log.pl(self.t("log_pull","Pull {n} APK...").format(n=len(items)))

        def pull_one():
            if not items:
                self.runner.log.pl(self.t("pull_done","Pull APK xong.")); return
            pkg, apk, label = items.pop(0)
            name = (label or pkg_suffix(pkg) or pkg).strip()
            dst = os.path.join(out_dir, f"{name}.apk")
            tmp_on_sd = f"/sdcard/.tmp_{pkg.replace('.', '_')}.apk"

            proc = QProcess(self)
            proc.setProcessChannelMode(QProcess.MergedChannels)
            argv = self._device_arg() + ["pull", apk, dst]
            self.runner.log.pl(self.t("pull_try_direct","[*] Try pull direct: {apk} -> {dst}").format(apk=apk, dst=dst))
            proc.finished.connect(lambda code,st: after_direct(code, dst, pkg, apk, tmp_on_sd, pull_one))
            proc.start(ap, argv)

        def after_direct(code, dst, pkg, apk, tmp_on_sd, cont):
            if code == 0 and os.path.exists(dst):
                self.runner.log.pl(self.t("pull_ok_direct","[OK] direct pull: {dst}").format(dst=dst))
                QTimer.singleShot(0, cont); return
            self.runner.log.pl(self.t("pull_fallback","[!] Direct pull thất bại, dùng fallback qua /sdcard"))
            cmd_copy = (
                f'cp "{apk}" "{tmp_on_sd}" 2>/dev/null || '
                f'cat "{apk}" > "{tmp_on_sd}" 2>/dev/null || '
                f'su -c \'cp "{apk}" "{tmp_on_sd}"\' 2>/dev/null'
            )
            p1 = QProcess(self)
            p1.setProcessChannelMode(QProcess.MergedChannels)
            p1.finished.connect(lambda c,s, dst=dst, tmp=tmp_on_sd, cont=cont: after_copy(c, dst, tmp, cont))
            p1.start(ap, self._device_arg() + ["shell","sh","-lc", cmd_copy])

        def after_copy(code, dst, tmp_on_sd, cont):
            if code != 0:
                self.runner.log.pl(self.t("pull_copy_fail","[x] Fallback copy thất bại."))
                QTimer.singleShot(0, cont); return
            p2 = QProcess(self)
            p2.setProcessChannelMode(QProcess.MergedChannels)
            p2.finished.connect(lambda c,s, tmp=tmp_on_sd, cont=cont: after_pull_tmp(c, tmp, cont))
            p2.start(ap, self._device_arg() + ["pull", tmp_on_sd, dst])

        def after_pull_tmp(code, tmp_on_sd, cont):
            p3 = QProcess(self)
            p3.setProcessChannelMode(QProcess.MergedChannels)
            p3.finished.connect(lambda *_: QTimer.singleShot(0, cont))
            p3.start(ap, self._device_arg() + ["shell","rm","-f", tmp_on_sd])

        pull_one()

    def _export_csv(self):
        path,_ = QFileDialog.getSaveFileName(self,self.t("save_csv","Lưu CSV"),"apps.csv","CSV (*.csv)")
        if not path: return
        try:
            import csv
            with open(path,"w",newline="",encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow([self.t("hdr_name","Label"),self.t("hdr_pkg","Package"),self.t("hdr_size_bytes","Size(bytes)"),
                            self.t("hdr_size","Human size"),self.t("hdr_apk_path","APK path")])
                for r in range(self.app_table.rowCount()):
                    label = self.app_table.item(r,1).text() if self.app_table.item(r,1) else ""
                    pkg   = self.app_table.item(r,2).text() if self.app_table.item(r,2) else ""
                    size  = self.app_table.item(r,3).text() if self.app_table.item(r,3) else ""
                    hum   = self.app_table.item(r,4).text() if self.app_table.item(r,4) else ""
                    apk   = self.app_table.item(r,5).text() if self.app_table.item(r,5) else ""
                    w.writerow([label,pkg,size,hum,apk])
            self.runner.log.pl(self.t("csv_saved","Đã lưu CSV: {p}").format(p=path))
        except Exception as e:
            QMessageBox.critical(self,self.t("csv","CSV"),self.t("csv_err","Lỗi lưu CSV: {e}").format(e=e))

    def _ensure_adb(self, title: str) -> bool:
        if not self._adb_path():
            QMessageBox.warning(self, title, self.t("adb_missing","adb not found — hãy Rescan tools ở toolbar."))
            return False
        return True
