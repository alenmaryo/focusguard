#!/usr/bin/env python3
"""
FocusGuard — Windows Odak Koruyucusu (v2)

Yeni özellikler:
- Chrome için sekme başlığı bazlı izin sistemi
- İzin dışı Chrome sekmesinde / Yeni Sekme'de kesme ekranı
- Kesme ekranından aktif Chrome sekmesini kapatma butonu
- .exe paketlemeyi kolaylaştıran yapı

Gereksinimler:
    pip install pywin32 psutil
"""

import sys
import os
import threading
import time
import json
import winsound

# ── Bağımlılık kontrolü ────────────────────────────────────────────────────────
missing = []
try:
    import win32gui
    import win32process
    import win32con
    import win32api
except ImportError:
    missing.append("pywin32")
try:
    import psutil
except ImportError:
    missing.append("psutil")

if missing:
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Eksik Kütüphane",
        f"Şu kütüphaneler eksik: {', '.join(missing)}\n\n"
        f"Komut istemi'nde çalıştırın:\n"
        f"pip install {' '.join(missing)}"
    )
    sys.exit(1)

import tkinter as tk
from tkinter import messagebox, simpledialog

# ── Sabitler ──────────────────────────────────────────────────────────────────
def get_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_FILE   = os.path.join(get_base_dir(), "focusguard_config.json")
POLL_INTERVAL = 0.5
DEFAULT_GRACE = 3.0

BG          = "#080810"
SURFACE     = "#10101e"
SURFACE2    = "#191928"
BORDER      = "#2a2a40"
ACCENT      = "#7c5cfc"
ACCENT_DIM  = "#4b3a9e"
SUCCESS     = "#22c97a"
DANGER      = "#f05252"
WARNING     = "#f59e0b"
TEXT        = "#e8e8f0"
TEXT_DIM    = "#6b6b8a"
TEXT_MUTED  = "#3d3d55"
OVERLAY_BG  = "#05050e"

CHROME_NAMES = {"chrome.exe", "msedge.exe", "brave.exe", "opera.exe"}
BROWSER_SUFFIXES = [
    " - Google Chrome",
    " - Chrome",
    " - Microsoft Edge",
    " - Edge",
    " - Brave",
    " - Opera",
]
NEW_TAB_TITLES = {
    "new tab",
    "yeni sekme",
    "new tab page",
    "start page",
    "başlangıç sayfası",
}


# ── Yardımcılar ───────────────────────────────────────────────────────────────

def get_running_apps():
    """Görünür pencereleri olan çalışan uygulamaların listesini döndür."""
    apps = {}

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd).strip()
        if not title:
            return
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            name = proc.name().lower()
            if name not in ("explorer.exe", "focusguard.py", "focusguard_v2.py", "python.exe", "pythonw.exe"):
                apps[name] = title
        except Exception:
            pass

    try:
        win32gui.EnumWindows(callback, None)
    except Exception:
        pass
    return apps


def get_active_window():
    """(hwnd, proc_name, window_title) döndürür."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None, None, None
        title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        proc = psutil.Process(pid)
        return hwnd, proc.name().lower(), title
    except Exception:
        return None, None, None


def normalize_browser_title(title: str) -> str:
    title = (title or "").strip()
    for suffix in BROWSER_SUFFIXES:
        if title.endswith(suffix):
            title = title[: -len(suffix)]
            break
    return " ".join(title.split()).strip()


def bring_window_to_front(allowed_apps):
    """İzin listesindeki ilk görünür pencereyi öne çıkar."""
    results = []

    def cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            name = proc.name().lower()
            title = win32gui.GetWindowText(hwnd).lower()
            for app in allowed_apps:
                a = app.lower()
                if a in name or a in title:
                    results.append(hwnd)
                    return False
        except Exception:
            pass

    try:
        win32gui.EnumWindows(cb, None)
    except Exception:
        pass

    if results:
        hwnd = results[0]
        try:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass


def send_ctrl_w():
    """Aktif sekmeyi kapatmak için Ctrl+W gönder."""
    try:
        win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
        win32api.keybd_event(ord("W"), 0, 0, 0)
        time.sleep(0.03)
        win32api.keybd_event(ord("W"), 0, win32con.KEYEVENTF_KEYUP, 0)
        win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)
    except Exception:
        pass


def fmt_seconds(s):
    m, sec = divmod(int(s), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}s {m:02d}d {sec:02d}sn"
    return f"{m:02d}d {sec:02d}sn"


# ── Ana Uygulama ──────────────────────────────────────────────────────────────

class FocusGuard:
    def __init__(self):
        self.allowed_apps: list[str] = []
        self.allowed_chrome_tabs: list[str] = []
        self.grace_period: float = DEFAULT_GRACE
        self.monitoring: bool = False

        self._distraction_start: float | None = None
        self._distraction_count: int = 0
        self._session_start: float | None = None
        self._break_until: float | None = None
        self._overlay: tk.Toplevel | None = None
        self._overlay_visible: bool = False
        self._stats_after_id = None
        self._last_issue: dict | None = None

        self.load_config()
        self._build_main_window()

    # ── Config ────────────────────────────────────────────────────────────────

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.allowed_apps = data.get("allowed_apps", [])
                self.allowed_chrome_tabs = data.get("allowed_chrome_tabs", [])
                self.grace_period = float(data.get("grace_period", DEFAULT_GRACE))
            except Exception:
                pass

    def save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "allowed_apps": self.allowed_apps,
                        "allowed_chrome_tabs": self.allowed_chrome_tabs,
                        "grace_period": self.grace_period,
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except Exception:
            pass

    # ── Ana Pencere ───────────────────────────────────────────────────────────

    def _build_main_window(self):
        self.root = tk.Tk()
        self.root.title("FocusGuard")
        self.root.geometry("500x620")
        self.root.minsize(460, 500)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Stats bar sabit altta
        self._build_stats_bar(self.root)

        # Scrollable içerik
        wrapper = tk.Frame(self.root, bg=BG)
        wrapper.pack(fill="both", expand=True)

        canvas = tk.Canvas(wrapper, bg=BG, highlightthickness=0, bd=0)
        canvas.pack(side="left", fill="both", expand=True)

        sb = tk.Scrollbar(wrapper, orient="vertical", command=canvas.yview,
                          bg=SURFACE2, troughcolor=BG, width=8)
        sb.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=sb.set)

        inner_frame = tk.Frame(canvas, bg=BG)
        inner_win = canvas.create_window((0, 0), window=inner_frame, anchor="nw")

        def _on_inner_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        inner_frame.bind("<Configure>", _on_inner_configure)

        def _on_canvas_resize(e):
            canvas.itemconfig(inner_win, width=e.width)
        canvas.bind("<Configure>", _on_canvas_resize)

        def _on_mousewheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        self._build_header(inner_frame)
        self._build_status_inline(inner_frame)
        self._build_app_section(inner_frame)
        self._build_chrome_tab_section(inner_frame)
        self._build_grace_section(inner_frame)
        self._build_control_buttons(inner_frame)

    def _build_header(self, parent):
        frm = tk.Frame(parent, bg=BG, pady=10)
        frm.pack(fill="x", padx=20)

        row = tk.Frame(frm, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text="◈ FocusGuard", font=("Consolas", 15, "bold"),
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(row, text="   Dikkat koruyucusu",
                 font=("Consolas", 9), bg=BG, fg=TEXT_DIM).pack(side="left", pady=(3, 0))

        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

    def _build_stats_bar(self, parent):
        frm = tk.Frame(parent, bg=SURFACE, pady=7)
        frm.pack(fill="x", side="bottom")
        inner = tk.Frame(frm, bg=SURFACE)
        inner.pack(padx=20, fill="x")
        self._stat_distractions = tk.Label(inner, text="Dağılma: 0",
                                           font=("Consolas", 9), bg=SURFACE, fg=TEXT_DIM)
        self._stat_distractions.pack(side="left")
        self._stat_time = tk.Label(inner, text="",
                                   font=("Consolas", 9), bg=SURFACE, fg=TEXT_DIM)
        self._stat_time.pack(side="right")

    def _build_status_bar(self, parent):
        pass  # legacy — kullanılmıyor

    def _build_status_inline(self, parent):
        frm = tk.Frame(parent, bg=SURFACE, pady=7)
        frm.pack(fill="x")
        inner = tk.Frame(frm, bg=SURFACE)
        inner.pack(padx=20)
        self._status_dot = tk.Label(inner, text="●", font=("Consolas", 10),
                                     bg=SURFACE, fg=TEXT_MUTED)
        self._status_dot.pack(side="left")
        self._status_label = tk.Label(inner, text="  Pasif — İzleme başlatılmadı",
                                       font=("Consolas", 9), bg=SURFACE, fg=TEXT_DIM)
        self._status_label.pack(side="left")

    def _build_app_section(self, parent):
        pad = tk.Frame(parent, bg=BG, pady=8)
        pad.pack(fill="x", padx=20)

        header = tk.Frame(pad, bg=BG)
        header.pack(fill="x")

        tk.Label(header, text="İzin Verilen Uygulamalar", font=("Consolas", 10, "bold"),
                 bg=BG, fg=TEXT).pack(side="left")
        tk.Label(header, text="  (yalnızca bunlar serbest)",
                 font=("Consolas", 8), bg=BG, fg=TEXT_DIM).pack(side="left")

        list_frame = tk.Frame(pad, bg=BORDER, bd=0)
        list_frame.pack(fill="x", pady=(6, 0))

        inner = tk.Frame(list_frame, bg=SURFACE2, padx=1, pady=1)
        inner.pack(fill="x")

        self._app_listbox = tk.Listbox(
            inner,
            font=("Consolas", 9),
            bg=SURFACE2,
            fg=TEXT,
            selectbackground=ACCENT_DIM,
            selectforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            height=3,
            activestyle="none",
        )
        self._app_listbox.pack(fill="x")
        self._refresh_app_listbox()

        btn_row = tk.Frame(pad, bg=BG)
        btn_row.pack(fill="x", pady=(5, 0))

        self._btn("+ Uygulamadan Seç", btn_row, self._pick_running_app,
                  bg=SURFACE2, fg=ACCENT, width=20).pack(side="left")
        self._btn("✕ Kaldır", btn_row, self._remove_selected_app,
                  bg=SURFACE2, fg=DANGER, width=10).pack(side="left", padx=(5, 0))

    def _build_chrome_tab_section(self, parent):
        pad = tk.Frame(parent, bg=BG, pady=8)
        pad.pack(fill="x", padx=20)

        tk.Frame(pad, bg=BORDER, height=1).pack(fill="x", pady=(0, 8))

        header = tk.Frame(pad, bg=BG)
        header.pack(fill="x")

        tk.Label(header, text="Chrome Sekme Kuralları", font=("Consolas", 10, "bold"),
                 bg=BG, fg=TEXT).pack(side="left")
        tk.Label(header, text="  (anahtar kelime yeterli — ör: ChatGPT, Moodle)",
                 font=("Consolas", 8), bg=BG, fg=TEXT_DIM).pack(side="left")

        list_frame = tk.Frame(pad, bg=BORDER, bd=0)
        list_frame.pack(fill="x", pady=(6, 0))

        inner = tk.Frame(list_frame, bg=SURFACE2, padx=1, pady=1)
        inner.pack(fill="x")

        self._tab_listbox = tk.Listbox(
            inner,
            font=("Consolas", 9),
            bg=SURFACE2,
            fg=TEXT,
            selectbackground=ACCENT_DIM,
            selectforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            height=4,
            activestyle="none",
        )
        self._tab_listbox.pack(fill="x")
        self._refresh_tab_listbox()

        btn_row = tk.Frame(pad, bg=BG)
        btn_row.pack(fill="x", pady=(5, 0))
        self._btn("+ Aktif Sekme", btn_row, self._add_current_chrome_tab,
                  bg=SURFACE2, fg=ACCENT, width=14).pack(side="left")
        self._btn("+ Elle Ekle", btn_row, self._add_manual_tab_rule,
                  bg=SURFACE2, fg=ACCENT, width=12).pack(side="left", padx=(4, 0))
        self._btn("✎ Düzenle", btn_row, self._edit_selected_tab_rule,
                  bg=SURFACE2, fg=TEXT, width=10).pack(side="left", padx=(4, 0))
        self._btn("✕ Kaldır", btn_row, self._remove_selected_tab_rule,
                  bg=SURFACE2, fg=DANGER, width=9).pack(side="left", padx=(4, 0))

    def _build_grace_section(self, parent):
        pad = tk.Frame(parent, bg=BG, pady=6)
        pad.pack(fill="x", padx=20)

        tk.Frame(pad, bg=BORDER, height=1).pack(fill="x", pady=(0, 8))

        row = tk.Frame(pad, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text="Tepki Gecikmesi", font=("Consolas", 10, "bold"),
                 bg=BG, fg=TEXT).pack(side="left")
        self._grace_label = tk.Label(row, text=f"  {self.grace_period:.0f}sn",
                                     font=("Consolas", 10), bg=BG, fg=ACCENT)
        self._grace_label.pack(side="left")
        tk.Label(row, text="  (izin dışında bu kadar süre kalınca uyarı)",
                 font=("Consolas", 8), bg=BG, fg=TEXT_DIM).pack(side="left")

        self._grace_var = tk.DoubleVar(value=self.grace_period)
        self._grace_var.trace_add("write", self._on_grace_change)

        slider = tk.Scale(
            pad,
            from_=1, to=10,
            resolution=1,
            orient="horizontal",
            variable=self._grace_var,
            bg=BG,
            fg=TEXT_DIM,
            troughcolor=SURFACE2,
            activebackground=ACCENT,
            highlightthickness=0,
            bd=0,
            sliderrelief="flat",
            showvalue=False,
            length=420,
        )
        slider.pack(fill="x", pady=(4, 0))

    def _build_control_buttons(self, parent):
        pad = tk.Frame(parent, bg=BG, pady=10)
        pad.pack(fill="x", padx=20)

        tk.Frame(pad, bg=BORDER, height=1).pack(fill="x", pady=(0, 10))

        row = tk.Frame(pad, bg=BG)
        row.pack()

        self._start_btn = self._btn("▶  İzlemeyi Başlat", row, self.start_monitoring,
                                     bg=ACCENT, fg="white", width=22,
                                     font=("Consolas", 11, "bold"), pady=8)
        self._start_btn.pack(side="left")

        self._stop_btn = self._btn("■  Durdur", row, self.stop_monitoring,
                                    bg=SURFACE2, fg=TEXT_DIM, width=12,
                                    font=("Consolas", 11), pady=8)
        self._stop_btn.pack(side="left", padx=(8, 0))
        self._stop_btn.config(state="disabled")
        tk.Frame(pad, bg=BG, height=8).pack()



    # ── Widget Yardımcısı ─────────────────────────────────────────────────────

    def _btn(self, text, parent, cmd, bg=SURFACE2, fg=TEXT,
             width=None, font=("Consolas", 10), pady=6, **kw):
        b = tk.Button(
            parent, text=text, command=cmd,
            bg=bg, fg=fg, activebackground=ACCENT, activeforeground="white",
            font=font, relief="flat", bd=0, pady=pady, cursor="hand2",
            **kw,
        )
        if width:
            b.config(width=width)
        return b

    # ── App listbox ───────────────────────────────────────────────────────────

    def _refresh_app_listbox(self):
        self._app_listbox.delete(0, "end")
        for app in self.allowed_apps:
            self._app_listbox.insert("end", f"  {app}")

    def _pick_running_app(self):
        apps = get_running_apps()
        if not apps:
            messagebox.showinfo("Bilgi", "Şu an görünür pencereli uygulama bulunamadı.")
            return

        picker = tk.Toplevel(self.root)
        picker.title("Uygulama Seç")
        picker.geometry("420x430")
        picker.configure(bg=BG)
        picker.grab_set()

        tk.Label(picker, text="Çalışan Uygulamalar",
                 font=("Consolas", 12, "bold"), bg=BG, fg=TEXT).pack(pady=(18, 4))
        tk.Label(picker, text="İzin listesine eklemek istediğini çift tıkla.",
                 font=("Consolas", 8), bg=BG, fg=TEXT_DIM).pack()

        lb = tk.Listbox(picker, font=("Consolas", 10),
                        bg=SURFACE2, fg=TEXT,
                        selectbackground=ACCENT_DIM, selectforeground=TEXT,
                        relief="flat", bd=0, highlightthickness=0,
                        height=15, activestyle="none")
        lb.pack(fill="both", expand=True, padx=16, pady=12)

        name_map = {}
        for proc_name, title in sorted(apps.items()):
            display = f"{proc_name}  —  {title[:46]}"
            lb.insert("end", display)
            name_map[display] = proc_name

        def add(_event=None):
            sel = lb.curselection()
            if not sel:
                return
            display = lb.get(sel[0])
            proc = name_map[display]
            if proc not in self.allowed_apps:
                self.allowed_apps.append(proc)
                self._refresh_app_listbox()
                self.save_config()
            picker.destroy()

        lb.bind("<Double-Button-1>", add)
        self._btn("Ekle", picker, add, bg=ACCENT, fg="white",
                  font=("Consolas", 11, "bold"), width=16, pady=8).pack(pady=(0, 14))

    def _remove_selected_app(self):
        sel = self._app_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self.allowed_apps.pop(idx)
        self._refresh_app_listbox()
        self.save_config()

    # ── Tab rules ─────────────────────────────────────────────────────────────

    def _refresh_tab_listbox(self):
        self._tab_listbox.delete(0, "end")
        for item in self.allowed_chrome_tabs:
            self._tab_listbox.insert("end", f"  {item}")

    def _add_current_chrome_tab(self):
        # FocusGuard butona tıklandığında aktif pencere FocusGuard olur.
        # Çözüm: EnumWindows ile Chrome penceresini arka planda bul.
        chrome_title = None

        def cb(hwnd, _):
            nonlocal chrome_title
            if chrome_title:
                return
            if not win32gui.IsWindowVisible(hwnd):
                return
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc = psutil.Process(pid)
                if proc.name().lower() in CHROME_NAMES:
                    t = win32gui.GetWindowText(hwnd).strip()
                    if t:
                        chrome_title = t
            except Exception:
                pass

        try:
            win32gui.EnumWindows(cb, None)
        except Exception:
            pass

        if not chrome_title:
            messagebox.showwarning(
                "Chrome Bulunamadı",
                "Açık bir Chrome penceresi bulunamadı.\nChrome'u açıp bir sekmeye geçtikten sonra tekrar dene."
            )
            return

        normalized = normalize_browser_title(chrome_title)
        if not normalized or normalized.casefold() in NEW_TAB_TITLES:
            messagebox.showwarning(
                "Sekme Başlığı Yok",
                f"Chrome'daki sekmenin başlığı okunamadı veya Yeni Sekme.\n\nHam başlık: {chrome_title!r}\n\nİzin vermek istediğin sekmeyi Chrome'da aktif yap."
            )
            return

        if normalized not in self.allowed_chrome_tabs:
            self.allowed_chrome_tabs.append(normalized)
            self._refresh_tab_listbox()
            self.save_config()
            messagebox.showinfo("Eklendi", f"Sekme kuralı eklendi:\n{normalized}")
        else:
            messagebox.showinfo("Zaten Var", f"Bu kural zaten listede:\n{normalized}")

    def _add_manual_tab_rule(self):
        value = simpledialog.askstring(
            "Sekme Anahtar Kelimesi",
            "İzin vermek istediğin sekme başlığını / anahtar kelimeyi gir:\n\nÖrnek: ChatGPT, Moodle, Lecture 5",
            parent=self.root,
        )
        if not value:
            return
        value = value.strip()
        if not value:
            return
        if value not in self.allowed_chrome_tabs:
            self.allowed_chrome_tabs.append(value)
            self._refresh_tab_listbox()
            self.save_config()

    def _edit_selected_tab_rule(self):
        sel = self._tab_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        current = self.allowed_chrome_tabs[idx]
        value = simpledialog.askstring(
            "Sekme Kuralını Düzenle",
            "Yeni değer:",
            initialvalue=current,
            parent=self.root,
        )
        if not value:
            return
        value = value.strip()
        if not value:
            return
        self.allowed_chrome_tabs[idx] = value
        self._refresh_tab_listbox()
        self.save_config()

    def _remove_selected_tab_rule(self):
        sel = self._tab_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self.allowed_chrome_tabs.pop(idx)
        self._refresh_tab_listbox()
        self.save_config()

    # ── Grace period ──────────────────────────────────────────────────────────

    def _on_grace_change(self, *_):
        val = self._grace_var.get()
        self.grace_period = float(val)
        self._grace_label.config(text=f"  {val:.0f}sn")
        self.save_config()

    # ── İzleme ────────────────────────────────────────────────────────────────

    def start_monitoring(self):
        if not self.allowed_apps:
            messagebox.showwarning(
                "Uygulama Eklenmemiş",
                "Önce izin listesine en az bir uygulama eklemelisin."
            )
            return
        self.monitoring = True
        self._distraction_count = 0
        self._distraction_start = None
        self._session_start = time.time()
        self._last_issue = None
        self._update_status(True)
        self._update_stats_loop()
        threading.Thread(target=self._monitor_loop, daemon=True).start()

    def stop_monitoring(self):
        self.monitoring = False
        self._break_until = None
        self._last_issue = None
        self._hide_overlay()
        self._update_status(False)
        if self._stats_after_id:
            try:
                self.root.after_cancel(self._stats_after_id)
            except Exception:
                pass

    def _update_status(self, active: bool):
        if active:
            self._status_dot.config(fg=SUCCESS)
            chrome_info = ""
            if "chrome.exe" in [a.lower() for a in self.allowed_apps] and self.allowed_chrome_tabs:
                chrome_info = f" • Chrome sekme kuralı: {len(self.allowed_chrome_tabs)}"
            self._status_label.config(
                text=f"  Aktif — {len(self.allowed_apps)} uygulama izinli{chrome_info}",
                fg=SUCCESS,
            )
            self._start_btn.config(state="disabled", bg=SURFACE2, fg=TEXT_MUTED)
            self._stop_btn.config(state="normal", bg=DANGER, fg="white")
        else:
            self._status_dot.config(fg=TEXT_MUTED)
            self._status_label.config(text="  Pasif — İzleme başlatılmadı", fg=TEXT_DIM)
            self._start_btn.config(state="normal", bg=ACCENT, fg="white")
            self._stop_btn.config(state="disabled", bg=SURFACE2, fg=TEXT_DIM)

    def _update_stats_loop(self):
        if not self.monitoring:
            return
        elapsed = time.time() - (self._session_start or time.time())
        self._stat_distractions.config(
            text=f"Dağılma: {self._distraction_count}",
            fg=WARNING if self._distraction_count > 0 else TEXT_DIM,
        )
        self._stat_time.config(text=f"Süre: {fmt_seconds(elapsed)}")
        self._stats_after_id = self.root.after(1000, self._update_stats_loop)

    # ── İzleme döngüsü ────────────────────────────────────────────────────────

    def _monitor_loop(self):
        while self.monitoring:
            time.sleep(POLL_INTERVAL)

            if self._break_until and time.time() < self._break_until:
                self._distraction_start = None
                self._hide_overlay()
                continue

            hwnd, proc_name, title = get_active_window()
            if proc_name is None:
                continue

            own = ("focusguard" in (title or "").lower()
                   or (proc_name in ("python.exe", "pythonw.exe")
                       and hwnd == self.root.winfo_id()))
            if own:
                self._distraction_start = None
                self._hide_overlay()
                continue

            issue = self._detect_issue(proc_name, title or "")
            if issue is None:
                self._distraction_start = None
                self._last_issue = None
                self._hide_overlay()
                continue

            if self._distraction_start is None:
                self._distraction_start = time.time()
                self._last_issue = issue
                continue

            if time.time() - self._distraction_start >= self.grace_period:
                self._last_issue = issue
                self._trigger_alert(issue)

    def _detect_issue(self, proc_name: str, title: str):
        is_chrome = proc_name in CHROME_NAMES

        # Chrome sekme kuralı aktifse önce sekme kontrolü yap
        if is_chrome and self.allowed_chrome_tabs:
            normalized = normalize_browser_title(title)
            if normalized.casefold() in NEW_TAB_TITLES:
                return {
                    "kind": "chrome_tab",
                    "proc_name": proc_name,
                    "title": title,
                    "tab_title": normalized,
                    "reason": "Yeni Sekme izinli değil",
                }
            if not self._is_allowed_chrome_tab(normalized):
                return {
                    "kind": "chrome_tab",
                    "proc_name": proc_name,
                    "title": title,
                    "tab_title": normalized,
                    "reason": "İzin dışı Chrome sekmesi",
                }
            # Sekme izinli — sorun yok
            return None

        # Chrome sekme kuralı yoksa ya da chrome değilse → uygulama kontrolü
        if not self._is_app_allowed(proc_name, title):
            return {
                "kind": "app",
                "proc_name": proc_name,
                "title": title,
                "reason": "İzin verilmeyen uygulama",
            }

        return None

    def _is_app_allowed(self, proc_name: str, title: str) -> bool:
        for app in self.allowed_apps:
            a = app.lower()
            if a in proc_name.lower() or a in title.lower():
                return True
        return False

    def _is_allowed_chrome_tab(self, normalized_title: str) -> bool:
        title_cf = normalized_title.casefold()
        for rule in self.allowed_chrome_tabs:
            if rule.casefold() in title_cf:
                return True
        return False

    # ── Alarm ─────────────────────────────────────────────────────────────────

    def _trigger_alert(self, issue: dict):
        if not self._overlay_visible:
            self._distraction_count += 1
            self.root.after(0, lambda: self._show_overlay(issue))
            threading.Thread(target=self._play_sound, daemon=True).start()
        else:
            self.root.after(0, lambda: self._update_overlay_info(issue))

    def _play_sound(self):
        try:
            for _ in range(3):
                winsound.Beep(900, 150)
                time.sleep(0.08)
            winsound.Beep(660, 500)
        except Exception:
            pass

    # ── Overlay ───────────────────────────────────────────────────────────────

    def _show_overlay(self, issue: dict):
        if self._overlay and self._overlay.winfo_exists():
            self._update_overlay_info(issue)
            return

        ov = tk.Toplevel(self.root)
        ov.attributes("-fullscreen", True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.93)
        ov.configure(bg=OVERLAY_BG)
        ov.overrideredirect(True)
        self._overlay = ov
        self._overlay_visible = True

        card = tk.Frame(ov, bg=SURFACE, padx=52, pady=44,
                        highlightbackground=ACCENT, highlightthickness=1)
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(card, text="◈", font=("Consolas", 52),
                 bg=SURFACE, fg=ACCENT).pack()
        tk.Label(card, text="DİKKATİN DAĞILDI",
                 font=("Consolas", 26, "bold"),
                 bg=SURFACE, fg=DANGER).pack(pady=(8, 4))

        self._ov_reason_label = tk.Label(
            card,
            text="",
            font=("Consolas", 11, "bold"),
            bg=SURFACE, fg=WARNING,
        )
        self._ov_reason_label.pack(pady=(0, 10))

        self._ov_app_label = tk.Label(
            card,
            text="",
            font=("Consolas", 11),
            bg=SURFACE, fg=TEXT_DIM,
            wraplength=720,
            justify="center",
        )
        self._ov_app_label.pack(pady=(0, 20))

        tk.Label(card,
                 text="Çalışmana geri dön — hedefe bir adım daha.",
                 font=("Consolas", 12),
                 bg=SURFACE, fg=TEXT).pack(pady=(0, 28))

        self._ov_count_label = tk.Label(
            card,
            text=f"Bu oturumda {self._distraction_count}. dağılma",
            font=("Consolas", 9),
            bg=SURFACE, fg=TEXT_MUTED,
        )
        self._ov_count_label.pack(pady=(0, 20))

        btn_row = tk.Frame(card, bg=SURFACE)
        btn_row.pack()

        self._btn("▶  Odağa Dön", btn_row, self._return_to_focus,
                  bg=ACCENT, fg="white",
                  font=("Consolas", 12, "bold"), width=18, pady=10).pack(side="left")

        self._close_tab_btn = self._btn("✕  Sekmeyi Kapat", btn_row, self._close_disallowed_tab,
                                        bg=SURFACE2, fg=DANGER,
                                        font=("Consolas", 12), width=16, pady=10)
        self._close_tab_btn.pack(side="left", padx=(10, 0))

        self._btn("☕  5dk Mola", btn_row, self._take_break,
                  bg=SURFACE2, fg=TEXT_DIM,
                  font=("Consolas", 12), width=14, pady=10).pack(side="left", padx=(10, 0))

        self._update_overlay_info(issue)

    def _format_issue_details(self, issue: dict) -> str:
        if issue["kind"] == "chrome_tab":
            tab_title = issue.get("tab_title") or normalize_browser_title(issue.get("title", ""))
            short_title = (tab_title[:80] + "…") if len(tab_title) > 80 else tab_title
            return f"Sekme: {short_title}"
        title = issue.get("title", "")
        short_title = (title[:80] + "…") if len(title) > 80 else title
        return f"Uygulama: {issue.get('proc_name', '')}  ·  {short_title}"

    def _update_overlay_info(self, issue: dict):
        try:
            if self._ov_reason_label and self._ov_reason_label.winfo_exists():
                self._ov_reason_label.config(text=issue.get("reason", ""))
            if self._ov_app_label and self._ov_app_label.winfo_exists():
                self._ov_app_label.config(text=self._format_issue_details(issue))
            if self._ov_count_label and self._ov_count_label.winfo_exists():
                self._ov_count_label.config(
                    text=f"Bu oturumda {self._distraction_count}. dağılma"
                )
            if self._close_tab_btn and self._close_tab_btn.winfo_exists():
                state = "normal" if issue.get("kind") == "chrome_tab" else "disabled"
                fg = DANGER if state == "normal" else TEXT_MUTED
                self._close_tab_btn.config(state=state, fg=fg)
        except Exception:
            pass

    def _hide_overlay(self):
        if self._overlay_visible:
            self.root.after(0, self._destroy_overlay)

    def _destroy_overlay(self):
        try:
            if self._overlay and self._overlay.winfo_exists():
                self._overlay.destroy()
        except Exception:
            pass
        self._overlay = None
        self._overlay_visible = False

    def _return_to_focus(self):
        self._destroy_overlay()
        self._distraction_start = None
        bring_window_to_front(self.allowed_apps)

    def _close_disallowed_tab(self):
        issue = self._last_issue or {}
        if issue.get("kind") != "chrome_tab":
            return
        try:
            bring_window_to_front(["chrome.exe"])
            time.sleep(0.1)
            send_ctrl_w()
        finally:
            self._destroy_overlay()
            self._distraction_start = None

    def _take_break(self):
        self._destroy_overlay()
        self._distraction_start = None
        self._break_until = time.time() + 300
        self._show_break_window()

    # ── Mola sayacı ───────────────────────────────────────────────────────────

    def _show_break_window(self):
        bw = tk.Toplevel(self.root)
        bw.title("Mola Sayacı")
        bw.geometry("260x130")
        bw.resizable(False, False)
        bw.configure(bg=BG)
        bw.attributes("-topmost", True)

        tk.Label(bw, text="☕  Mola",
                 font=("Consolas", 13, "bold"), bg=BG, fg=ACCENT).pack(pady=(18, 4))

        timer_lbl = tk.Label(bw, text="5:00",
                             font=("Consolas", 22, "bold"), bg=BG, fg=TEXT)
        timer_lbl.pack()

        remaining = [300]

        def tick():
            if remaining[0] <= 0:
                try:
                    bw.destroy()
                except Exception:
                    pass
                return
            m, s = divmod(remaining[0], 60)
            try:
                timer_lbl.config(text=f"{m}:{s:02d}")
            except Exception:
                return
            remaining[0] -= 1
            bw.after(1000, tick)

        tick()

    # ── Kapat ─────────────────────────────────────────────────────────────────

    def _on_close(self):
        self.monitoring = False
        self.save_config()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = FocusGuard()
    app.run()
