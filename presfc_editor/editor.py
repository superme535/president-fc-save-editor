"""President FC 存档修改器 / President FC Save Editor（图形界面）。

运行：  python editor.py
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import GAME_LANG_FILE, LANGS, default_lang, get_lang, set_lang, t  # noqa: E402
from savefile import (CONTRACT_DATE_MAX, CONTRACT_DATE_MIN, KNOWN_SCHEMAS, POS_KEYS, POSITIONS,  # noqa: E402
                      YOUTH_HEIGHT_RANGE, ProPlayer, SaveError, SaveFile, YouthPlayer, date_to_day,
                      day_to_date, BIRTH_DAY_RANGE, FACILITY_KEYS, FACILITY_LEVEL_RANGE,
                      MONEY_CENTS_RANGE, XP_RANGE, STADIUM_CAP_RANGE, STADIUM_CAP_STEP,
                      CONSTRUCTION_MAX_DAYS, MANAGER_TRAITS, MANAGER_ABI_RANGE)

APP_VERSION = "1.0.4"
APP_ID = "5129200"          # President FC 的 Steam appid

# 打包成 exe 后，附带的数据文件在 sys._MEIPASS 里
HERE = os.path.dirname(os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", HERE)
# 配置与备份放在用户目录：exe 可能位于创意工坊下载目录，Steam 更新时会清空那里
USER_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "PresidentFC-SaveEditor")
CONFIG = os.path.join(USER_DIR, "config.json")
BACKUP_ROOT = os.path.join(USER_DIR, "backups")
SAVE_DIR = os.path.join(os.path.expanduser("~"), "AppData", "LocalLow", "Komochigame",
                        "President", "saves")
MAX_ROWS = 1500

# ---- 配色（参照游戏界面：深蓝底 + 酒红标题栏 + 绿色强调）----
C = dict(
    bg="#121722", panel="#181e2b", card="#1f2636", field="#151b27", border="#2d3648",
    header="#5a1d2c", header_fg="#f4e9ec", text="#e6eaf2", muted="#8c95a8",
    accent="#2fb86e", accent_hi="#38d07e", accent_fg="#06150d",
    blue="#3b82d6", warn="#e0a43a", danger="#d9534f",
    sel="#2a5aa8", edited="#4a3c12", stripe="#1b2231",
)
FONT_FAMILY = "Microsoft YaHei UI"


def F(size=10, weight="normal"):
    return (FONT_FAMILY, size, weight)


# --------------------------------------------------------------------------- #
# 配置
# --------------------------------------------------------------------------- #
def load_config() -> dict:
    try:
        return json.load(open(CONFIG, encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: dict):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        json.dump(cfg, open(CONFIG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except OSError:
        pass


# --------------------------------------------------------------------------- #
# 自动查找游戏目录
# --------------------------------------------------------------------------- #
def _is_game_dir(p) -> bool:
    return bool(p) and os.path.isdir(os.path.join(p, "President_Data"))


def _steam_libraries() -> list[str]:
    roots = []
    try:
        import winreg
        for hive, key, val in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                               (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    roots.append(os.path.normpath(winreg.QueryValueEx(k, val)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    roots.append(r"C:\Program Files (x86)\Steam")
    libs = []
    for r in roots:
        libs.append(r)
        vdf = os.path.join(r, "steamapps", "libraryfolders.vdf")
        try:
            import re
            for m in re.finditer(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf-8", errors="ignore").read()):
                libs.append(os.path.normpath(m.group(1).replace("\\\\", "\\")))
        except OSError:
            pass
    seen, out = set(), []
    for lib in libs:
        k = os.path.normcase(lib)
        if k not in seen:
            seen.add(k)
            out.append(lib)
    return out


def find_game_dir() -> str | None:
    cfg = load_config()
    if _is_game_dir(cfg.get("game_dir")):
        return cfg["game_dir"]
    # 1) 从创意工坊目录运行时：<库>\steamapps\workshop\content\5129200\<id>\
    exe_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    parts = os.path.normpath(exe_dir).split(os.sep)
    low = [x.lower() for x in parts]
    if "workshop" in low:
        i = low.index("workshop")
        lib_steamapps = os.sep.join(parts[:i])
        cand = os.path.join(lib_steamapps, "common", "President FC")
        if _is_game_dir(cand):
            return cand
    # 2) 所有 Steam 库：按 appmanifest 里的 installdir
    import re
    for lib in _steam_libraries():
        sa = os.path.join(lib, "steamapps")
        man = os.path.join(sa, f"appmanifest_{APP_ID}.acf")
        installdir = "President FC"
        try:
            m = re.search(r'"installdir"\s+"([^"]+)"', open(man, encoding="utf-8", errors="ignore").read())
            if m:
                installdir = m.group(1)
        except OSError:
            pass
        cand = os.path.join(sa, "common", installdir)
        if _is_game_dir(cand):
            return cand
    return None


# --------------------------------------------------------------------------- #
# 游戏文本（特点 / 国家 / 位置名称，从玩家本机游戏目录读取）
# --------------------------------------------------------------------------- #
class Texts:
    def __init__(self, lang: str):
        self.lang = lang
        self.s = {}
        self.trait_ids = {int(k): v for k, v in
                          json.load(open(os.path.join(RES_DIR, "traits.json"), encoding="utf-8")).items()}
        gd = self.game_dir = find_game_dir()
        if gd:
            p = os.path.join(gd, "President_Data", "StreamingAssets", "data", "strings",
                             GAME_LANG_FILE.get(lang, "en.json"))
            try:
                self.s = json.load(open(p, encoding="utf-8"))
            except Exception:
                self.s = {}

    def trait(self, tid: int) -> str:
        en = self.trait_ids.get(tid, f"#{tid}")
        return self.s.get(f"trait.p.{en}", en)

    def trait_desc(self, tid: int) -> str:
        return self.s.get(f"trait.pd.{self.trait_ids.get(tid, '')}", "")

    def mtrait(self, i: int) -> str:
        en = MANAGER_TRAITS[i] if 0 <= i < len(MANAGER_TRAITS) else f"#{i}"
        return self.s.get(f"trait.m.{en}", en)

    def mtrait_desc(self, i: int) -> str:
        return self.s.get(f"trait.md.{MANAGER_TRAITS[i]}", "") if 0 <= i < len(MANAGER_TRAITS) else ""

    def nation(self, code: str, fallback: str) -> str:
        return self.s.get(f"ui.natname.{code}", fallback)

    def pos(self, p: int, long: bool = False) -> str:
        if not 0 <= p < len(POSITIONS):
            return f"#{p}"
        code = POSITIONS[p]
        name = self.s.get(f"ui.pos.{POS_KEYS[p]}")
        if not name or name.upper() == code:
            return code
        if self.lang == "zh":
            return f"{code} {name}"
        return f"{code} · {name}" if long else code


def game_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq President.exe"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "President.exe" in out
    except Exception:
        return False


def list_saves():
    files = glob.glob(os.path.join(SAVE_DIR, "*.sav")) + glob.glob(os.path.join(SAVE_DIR, "auto", "*.sav"))
    res = []
    for f in sorted(files, key=os.path.getmtime, reverse=True):
        rel = os.path.relpath(f, SAVE_DIR)
        try:
            m = json.load(open(f + ".meta", encoding="utf-8"))
            label = t("top.save_label", file=rel, team=m.get("team", ""), date=m.get("date", ""))
        except Exception:
            label = rel
        res.append((label, f))
    return res


# --------------------------------------------------------------------------- #
# 主题
# --------------------------------------------------------------------------- #
def apply_theme(root: tk.Tk):
    st = ttk.Style(root)
    st.theme_use("clam")
    root.configure(bg=C["bg"])
    root.option_add("*Font", F())
    root.option_add("*TCombobox*Listbox.background", C["field"])
    root.option_add("*TCombobox*Listbox.foreground", C["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", C["sel"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", F())

    st.configure(".", background=C["bg"], foreground=C["text"], fieldbackground=C["field"],
                 bordercolor=C["border"], lightcolor=C["border"], darkcolor=C["border"],
                 troughcolor=C["panel"], focuscolor=C["blue"], insertcolor=C["text"], font=F())
    for name, bg in (("TFrame", C["bg"]), ("Panel.TFrame", C["panel"]), ("Card.TFrame", C["card"])):
        st.configure(name, background=bg)
    st.configure("TLabel", background=C["bg"], foreground=C["text"])
    st.configure("Panel.TLabel", background=C["panel"])
    st.configure("Muted.Panel.TLabel", background=C["panel"], foreground=C["muted"])
    st.configure("Card.TLabel", background=C["card"])
    st.configure("Muted.Card.TLabel", background=C["card"], foreground=C["muted"], font=F(9))
    st.configure("Section.Card.TLabel", background=C["card"], foreground=C["text"], font=F(10, "bold"))
    st.configure("Name.Panel.TLabel", background=C["panel"], font=F(17, "bold"))
    st.configure("Big.Muted.Panel.TLabel", background=C["panel"], foreground=C["muted"], font=F(12))

    st.configure("TButton", background=C["card"], foreground=C["text"], borderwidth=1,
                 bordercolor=C["border"], padding=(12, 5), focusthickness=0)
    st.map("TButton", background=[("disabled", C["panel"]), ("pressed", C["border"]), ("active", "#2a3347")],
           foreground=[("disabled", C["muted"])])
    st.configure("Accent.TButton", background=C["accent"], foreground=C["accent_fg"],
                 bordercolor=C["accent"], font=F(10, "bold"), padding=(16, 6))
    st.map("Accent.TButton", background=[("disabled", C["card"]), ("pressed", C["accent"]),
                                         ("active", C["accent_hi"])],
           foreground=[("disabled", C["muted"])], bordercolor=[("disabled", C["border"])])

    for w in ("TEntry", "TSpinbox", "TCombobox"):
        st.configure(w, fieldbackground=C["field"], foreground=C["text"], background=C["card"],
                     bordercolor=C["border"], arrowcolor=C["text"], padding=4,
                     selectbackground=C["sel"], selectforeground="#ffffff")
        st.map(w, bordercolor=[("focus", C["blue"])], fieldbackground=[("readonly", C["field"])],
               foreground=[("readonly", C["text"])], background=[("active", "#2a3347")])
    st.configure("TCheckbutton", background=C["panel"], foreground=C["text"], indicatorbackground=C["field"],
                 indicatorforeground=C["accent"])
    st.map("TCheckbutton", background=[("active", C["panel"])],
           indicatorbackground=[("selected", C["field"])])

    st.configure("TNotebook", background=C["panel"], borderwidth=0, tabmargins=(0, 4, 0, 0))
    st.configure("TNotebook.Tab", background=C["panel"], foreground=C["muted"], padding=(18, 7),
                 borderwidth=0, font=F(10, "bold"))
    st.map("TNotebook.Tab", background=[("selected", C["bg"])], foreground=[("selected", C["text"])],
           lightcolor=[("selected", C["accent"])])

    st.configure("Treeview", background=C["bg"], fieldbackground=C["bg"], foreground=C["text"],
                 rowheight=28, borderwidth=0, font=F())
    st.map("Treeview", background=[("selected", C["sel"])], foreground=[("selected", "#ffffff")])
    st.configure("Treeview.Heading", background=C["panel"], foreground=C["muted"], relief="flat",
                 borderwidth=0, padding=(6, 6), font=F(9, "bold"))
    st.map("Treeview.Heading", background=[("active", C["card"])])
    for o in ("Vertical", "Horizontal"):
        st.configure(f"{o}.TScrollbar", background=C["card"], troughcolor=C["bg"], bordercolor=C["bg"],
                     arrowcolor=C["muted"], gripcount=0)
    st.configure("TPanedwindow", background=C["bg"])
    st.configure("Sash", sashthickness=6, background=C["bg"])


# --------------------------------------------------------------------------- #
# 主窗口
# --------------------------------------------------------------------------- #
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        cfg = load_config()
        set_lang(cfg.get("lang") or default_lang())
        self.minsize(1080, 640)
        self.geometry("1280x780")
        try:
            self.state("zoomed")
        except tk.TclError:
            pass
        apply_theme(self)

        self.save: SaveFile | None = None
        self.game_date = dt.date.today()
        self.cur = None
        self.edited_ids: set[str] = set()
        self.rowmap = {}
        self.saves = []
        self.only_mine = tk.BooleanVar(value=True)
        self.search = tk.StringVar()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build()
        self._refresh_save_list()

    # ================= 构建 / 重建 =================
    def _build(self):
        self.tx = Texts(get_lang())
        self.trait_ids_sorted = sorted(self.tx.trait_ids)
        self.trait_choices = [self.tx.trait(i) for i in self.trait_ids_sorted]
        self.vars: dict[str, object] = {}
        self.trait_boxes: list[ttk.Combobox] = []
        self._update_title()
        self._build_header()
        self._build_toolbar()
        self.banner_box = tk.Frame(self, bg=C["bg"])
        self.banner_box.pack(fill="x")
        self._build_bottom()
        self._build_body()
        self._update_banner()

    def _rebuild(self):
        state = dict(tab=self.nb.index("current") if hasattr(self, "nb") else 0,
                     cur=(self.cur.kind, self.cur.off) if self.cur else None)
        for w in self.winfo_children():
            w.destroy()
        self._build()
        self._refresh_save_list(keep=self.save.path if self.save else None)
        if self.save:
            self._show_loaded_info()
            self.status.config(text=t("status.loaded", path=self.save.path))
            self._fill_tables()
            self.nb.select(state["tab"])
            if state["cur"]:
                iid = f"{state['cur'][0]}:{state['cur'][1]}"
                tv = self.ytree if state["cur"][0] == "youth" else self.ptree
                if tv.exists(iid):
                    tv.selection_set(iid)
                    tv.see(iid)
        self._update_save_btn()

    def _update_title(self):
        dirty = bool(self.save and self.save.modified)
        self.title(t("app.title") + (t("app.unsaved_suffix") if dirty else ""))

    # ---------------- 顶部标题栏 ----------------
    def _build_header(self):
        h = tk.Frame(self, bg=C["header"], padx=16, pady=10)
        h.pack(fill="x")
        tk.Label(h, text=t("app.title"), bg=C["header"], fg=C["header_fg"], font=F(15, "bold")).pack(side="left")
        tk.Label(h, text="  " + t("about.version", v=APP_VERSION), bg=C["header"], fg="#d8b9c1",
                 font=F(9)).pack(side="left")
        tk.Label(h, text="   " + t("app.subtitle"), bg=C["header"], fg="#d8b9c1", font=F(10)).pack(side="left")
        box = tk.Frame(h, bg=C["header"])
        box.pack(side="right")
        tk.Label(box, text=t("top.language"), bg=C["header"], fg=C["header_fg"]).pack(side="left", padx=(0, 6))
        self.lang_combo = ttk.Combobox(box, state="readonly", width=9, values=list(LANGS.values()))
        self.lang_combo.current(list(LANGS).index(get_lang()))
        self.lang_combo.pack(side="left")
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_lang)

    def _update_banner(self):
        for w in self.banner_box.winfo_children():
            w.destroy()
        msgs = []
        if self.save and not self.save.writable:
            msgs.append((t("ro.banner", schema=self.save.schema) if not self.save.version_known else t("ro.banner_struct"),
                         C["danger"]))
        if not self.tx.game_dir:
            msgs.append((t("gd.missing"), C["warn"]))
        for text, color in msgs:
            tk.Label(self.banner_box, text=text, bg=color, fg="#111111", anchor="w",
                     padx=16, pady=6, font=F(10, "bold")).pack(fill="x")

    def _pick_game_dir(self):
        p = filedialog.askdirectory(title=t("gd.pick_title"))
        if not p:
            return
        p = os.path.normpath(p)
        if not _is_game_dir(p):
            messagebox.showerror(t("dlg.bad_input"), t("gd.invalid"))
            return
        cfg = load_config()
        cfg["game_dir"] = p
        save_config(cfg)
        self._rebuild()

    def _open_backups(self):
        os.makedirs(BACKUP_ROOT, exist_ok=True)
        os.startfile(BACKUP_ROOT)

    def _on_lang(self, _e=None):
        lang = list(LANGS)[self.lang_combo.current()]
        if lang == get_lang():
            return
        set_lang(lang)
        cfg = load_config()
        cfg["lang"] = lang
        save_config(cfg)
        self._rebuild()

    # ---------------- 工具栏 ----------------
    def _build_toolbar(self):
        f = ttk.Frame(self, style="Panel.TFrame", padding=(16, 10))
        f.pack(fill="x")
        ttk.Label(f, text=t("top.save"), style="Panel.TLabel", font=F(10, "bold")).pack(side="left")
        self.save_combo = ttk.Combobox(f, state="readonly", width=64)
        self.save_combo.pack(side="left", padx=8)
        ttk.Button(f, text=t("top.open"), style="Accent.TButton", command=self._open_selected).pack(side="left")
        ttk.Button(f, text=t("top.refresh"), command=self._refresh_save_list).pack(side="left", padx=(6, 0))
        ttk.Button(f, text=t("top.browse"), command=self._browse).pack(side="left", padx=(6, 0))
        ttk.Button(f, text=t("top.backups"), command=self._open_backups).pack(side="right")
        ttk.Button(f, text=t("top.game_dir"), command=self._pick_game_dir).pack(side="right", padx=(0, 6))
        ttk.Button(f, text=t("top.guide"), command=self._trait_guide).pack(side="right", padx=(0, 6))
        self.info = ttk.Label(f, text="", style="Muted.Panel.TLabel")
        self.info.pack(side="left", padx=16)

    # ---------------- 主体 ----------------
    def _build_body(self):
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        self.pw = pw

        left = ttk.Frame(pw, style="Panel.TFrame")
        pw.add(left, weight=1)
        flt = ttk.Frame(left, style="Panel.TFrame", padding=(10, 8))
        flt.pack(fill="x")
        # 先放右侧按钮：窗口窄时它保留位置，压缩的是搜索框
        ttk.Button(flt, text=t("btn.club"), command=self._club_panel).pack(side="right")
        ttk.Checkbutton(flt, text=t("filter.mine"), variable=self.only_mine,
                        command=self._fill_tables).pack(side="left")
        ttk.Label(flt, text="   " + t("filter.search"), style="Muted.Panel.TLabel").pack(side="left")
        e = ttk.Entry(flt, textvariable=self.search, width=18)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda _e: self._fill_tables())
        ttk.Button(flt, text=t("filter.apply"), command=self._fill_tables).pack(side="left")
        self.count_lbl = ttk.Label(flt, text="", style="Muted.Panel.TLabel")
        self.count_lbl.pack(side="left", padx=10)

        self.nb = ttk.Notebook(left)
        self.nb.pack(fill="both", expand=True)
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._update_count())

        ycols = [("name", 150), ("age", 48), ("pos", 95), ("nat", 90), ("club", 130), ("abi", 52),
                 ("pot", 52), ("t", 62), ("tr", 66), ("k", 62), ("kr", 66)]
        pcols = [("name", 150), ("age", 48), ("pos", 95), ("nat", 90), ("club", 130), ("abi", 52),
                 ("pot", 52), ("traits", 190), ("wage", 90), ("con", 100)]
        self.ytree = self._make_tree(ycols, t("tab.youth"))
        self.ptree = self._make_tree(pcols, t("tab.pro"))

        # 右侧：可滚动的编辑面板
        holder = ttk.Frame(pw, style="Panel.TFrame")
        pw.add(holder, weight=0)
        self.canvas = tk.Canvas(holder, bg=C["panel"], highlightthickness=0, width=480)
        vsb = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.right = ttk.Frame(self.canvas, style="Panel.TFrame", padding=(18, 14))
        self._rwin = self.canvas.create_window(0, 0, anchor="nw", window=self.right)
        self.right.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._rwin, width=e.width))
        self.canvas.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))
        self._show_placeholder()
        self.after(200, self._place_sash)

    def _wheel(self, e):
        self.canvas.yview_scroll(int(-e.delta / 120), "units")

    def _place_sash(self):
        self.update_idletasks()
        w = self.pw.winfo_width()
        panel = int(500 * float(self.tk.call("tk", "scaling")) / 1.333)
        if w > panel + 400:
            self.pw.sashpos(0, w - panel)

    def _make_tree(self, cols, title):
        fr = ttk.Frame(self.nb)
        self.nb.add(fr, text=title)
        tv = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        for key, w in cols:
            tv.heading(key, text=t(f"col.{key}"), command=lambda k=key, tt=tv: self._sort(tt, k))
            tv.column(key, width=w, minwidth=36, stretch=key in ("name", "traits"),
                      anchor="w" if key in ("name", "club", "traits", "nat", "pos") else "center")
        sb = ttk.Scrollbar(fr, orient="vertical", command=tv.yview)
        hb = ttk.Scrollbar(fr, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=sb.set, xscrollcommand=hb.set)
        tv.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        hb.grid(row=1, column=0, sticky="ew")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)
        tv.bind("<<TreeviewSelect>>", lambda _e, tt=tv: self._on_select(tt))
        tv.tag_configure("odd", background=C["stripe"])
        tv.tag_configure("edited", background=C["edited"], foreground="#ffe9a8")
        return tv

    # ---------------- 底部 ----------------
    def _build_bottom(self):
        f = ttk.Frame(self, style="Panel.TFrame", padding=(16, 8))
        f.pack(side="bottom", fill="x")
        self.status = ttk.Label(f, text=t("status.pick"), style="Panel.TLabel")
        self.status.pack(side="left")
        self.save_btn = ttk.Button(f, text=t("btn.save"), style="Accent.TButton",
                                   command=self._do_save, state="disabled")
        self.save_btn.pack(side="right")
        ttk.Label(f, text=t("bottom.backup_hint") + "   ", style="Muted.Panel.TLabel").pack(side="right")

    # ================= 存档 =================
    def _refresh_save_list(self, keep: str | None = None):
        self.saves = list_saves()
        self.save_combo["values"] = [s[0] for s in self.saves] or [t("top.no_saves")]
        idx = 0
        if keep:
            for i, (_l, p) in enumerate(self.saves):
                if os.path.normcase(p) == os.path.normcase(keep):
                    idx = i
        if self.save_combo["values"]:
            self.save_combo.current(idx)

    def _browse(self):
        p = filedialog.askopenfilename(initialdir=SAVE_DIR if os.path.isdir(SAVE_DIR) else None,
                                       filetypes=[(t("dlg.file_type"), "*.sav")])
        if p:
            self._open(p)

    def _open_selected(self):
        i = self.save_combo.current()
        if 0 <= i < len(self.saves):
            self._open(self.saves[i][1])

    def _err(self, title_key, e):
        msg = t(e.key, **e.params) if isinstance(e, SaveError) else str(e)
        messagebox.showerror(t(title_key), msg)

    def _open(self, path):
        if self.save and self.save.modified:
            if not messagebox.askyesno(t("dlg.unsaved.title"), t("dlg.unsaved.switch")):
                return
        self.status.config(text=t("status.loading", file=os.path.basename(path)))
        self.config(cursor="watch")
        result = {}

        def work():
            try:
                result["s"] = SaveFile(path)
            except Exception as e:  # noqa: BLE001
                result["e"] = e

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def poll():
            if th.is_alive():
                self.after(100, poll)
                return
            self.config(cursor="")
            if "e" in result:
                self._err("dlg.load_failed", result["e"])
                self.status.config(text=t("status.load_failed"))
                return
            self.save = result["s"]
            try:
                self.game_date = dt.date.fromisoformat(self.save.meta.get("date", ""))
            except ValueError:
                self.game_date = dt.date.today()
            self.edited_ids = set()
            self.cur = None
            self._show_loaded_info()
            self.status.config(text=t("status.loaded", path=path))
            self._show_placeholder()
            self._fill_tables()
            self._update_save_btn()
            self._update_banner()
            if not self.save.version_known:
                messagebox.showwarning(t("ro.dialog_title"), t(
                    "ro.dialog_body", schema=self.save.schema,
                    known=", ".join(map(str, sorted(KNOWN_SCHEMAS)))))

        poll()

    def _show_loaded_info(self):
        m = self.save.meta
        self.info.config(text=t("info.loaded", team=m.get("team", "?"), date=m.get("date", "?"),
                                pros=f"{len(self.save.pros):,}", youth=f"{len(self.save.youth):,}"))

    # ================= 表格 =================
    def _age(self, birth):
        b = day_to_date(birth)
        g = self.game_date
        return g.year - b.year - ((g.month, g.day) < (b.month, b.day))

    @staticmethod
    def _years_before(d: dt.date, years: int) -> dt.date:
        try:
            return d.replace(year=d.year - years)
        except ValueError:          # 2 月 29 日
            return d.replace(year=d.year - years, day=28)

    def _birth_bounds(self, kind):
        """允许的出生日期范围（含两端）：游戏日期时 15–45 岁。目前只开放职业球员。"""
        lo, hi = (day_to_date(x) for x in BIRTH_DAY_RANGE[kind])
        g = self.game_date
        lo = max(lo, self._years_before(g, 46) + dt.timedelta(days=1))
        hi = min(hi, self._years_before(g, 15))
        return lo, hi

    def _birth_entry(self, card, p):
        lo, hi = self._birth_bounds(p.kind)
        self._entry(card, t("f.birth"), "birth", day_to_date(p.birth).isoformat(),
                    t("h.birth", earliest=lo, latest=hi, age_lo=self._age(date_to_day(hi)),
                      age_hi=self._age(date_to_day(lo))))

    def _read_birth(self, p):
        s = self.vars["birth"].get().strip()
        try:
            d = dt.date.fromisoformat(s)
        except ValueError:
            raise ValueError(t("v.birth_date"))
        if date_to_day(d) == p.birth:   # 未改动：即使原值在范围外也不拦其他修改
            return p.birth
        lo, hi = self._birth_bounds(p.kind)
        if not lo <= d <= hi:
            raise ValueError(t("v.birth_range", earliest=lo, latest=hi))
        return date_to_day(d)

    def _nat(self, idx):
        return self.tx.nation(self.save.nation_code(idx), self.save.nation_name(idx))

    def _filtered(self, items):
        q = self.search.get().strip().lower()
        out = []
        for p in items:
            if self.only_mine.get() and p.club != self.save.my_club:
                continue
            if q and q not in p.name.lower() and q not in self.save.club_name(p.club).lower():
                continue
            out.append(p)
        return out

    def _youth_row(self, y: YouthPlayer):
        return (y.name, self._age(y.birth), self.tx.pos(y.pos), self._nat(y.nat), self.save.club_name(y.club),
                y.abi, y.pot, y.t_true, f"{y.t_lo}–{y.t_hi}", y.k_true, f"{y.k_lo}–{y.k_hi}")

    def _pro_row(self, p: ProPlayer):
        con = day_to_date(p.contract).isoformat() if p.contract else "-"
        return (p.name, self._age(p.birth), self.tx.pos(p.pos), self._nat(p.nat), self.save.club_name(p.club),
                p.abi, p.pot, t("list.sep").join(self.tx.trait(x) for x in p.traits),
                f"{p.wage * 52 / 100:,.0f}", con)

    def _fill_tables(self):
        if not self.save:
            return
        self.rowmap = {}
        for tv, items, rowf in ((self.ytree, self.save.youth, self._youth_row),
                                (self.ptree, self.save.pros, self._pro_row)):
            tv.delete(*tv.get_children())
            rows = self._filtered(items)
            tv.total = len(rows)
            for n, p in enumerate(rows[:MAX_ROWS]):
                iid = f"{p.kind}:{p.off}"
                self.rowmap[iid] = p
                tags = ("edited",) if iid in self.edited_ids else (("odd",) if n % 2 else ())
                tv.insert("", "end", iid=iid, values=rowf(p), tags=tags)
        self._update_count()

    def _update_count(self):
        if not self.save:
            return
        tv = self.ytree if self.nb.index("current") == 0 else self.ptree
        n = getattr(tv, "total", 0)
        txt = t("filter.count", n=f"{n:,}")
        if n > MAX_ROWS:
            txt += t("filter.truncated", max=MAX_ROWS)
        self.count_lbl.config(text=txt)

    def _sort(self, tv, col):
        rows = [(tv.set(k, col), k) for k in tv.get_children("")]
        rev = getattr(tv, "_rev", {}).get(col, False)

        def key(v):
            s = v[0].replace(",", "").split("–")[0]
            try:
                return (0, float(s))
            except ValueError:
                return (1, s.lower())

        rows.sort(key=key, reverse=rev)
        for i, (_v, k) in enumerate(rows):
            tv.move(k, "", i)
            if k not in self.edited_ids:
                tv.item(k, tags=("odd",) if i % 2 else ())
        tv._rev = {col: not rev}

    def _refresh_row(self, p):
        iid = f"{p.kind}:{p.off}"
        tv = self.ytree if p.kind == "youth" else self.ptree
        if tv.exists(iid):
            tv.item(iid, values=self._youth_row(p) if p.kind == "youth" else self._pro_row(p),
                    tags=("edited",))

    # ================= 编辑面板 =================
    def _clear_right(self):
        for w in self.right.winfo_children():
            w.destroy()
        self.vars = {}
        self.trait_boxes = []
        self.canvas.yview_moveto(0)

    def _show_placeholder(self):
        self._clear_right()
        ttk.Label(self.right, text=t("panel.empty"), style="Big.Muted.Panel.TLabel", font=F(12)).pack(pady=(60, 6))
        if not self.save:
            ttk.Label(self.right, text=t("panel.empty_hint"), style="Muted.Panel.TLabel").pack()

    def _on_select(self, tv):
        sel = tv.selection()
        if not sel or sel[0] not in self.rowmap:
            return
        p = self.rowmap[sel[0]]
        self.cur = p
        if p.kind == "youth":
            self._youth_panel(p)
        else:
            self._pro_panel(p)

    def _badge(self, parent, label, value, color):
        b = tk.Frame(parent, bg=C["panel"])
        b.pack(side="left", padx=(0, 10))
        tk.Label(b, text=label, bg=C["panel"], fg=C["muted"], font=F(9)).pack()
        tk.Label(b, text=str(value), bg=color, fg="#ffffff", font=F(13, "bold"),
                 width=6, pady=2).pack()

    def _header(self, p, badges):
        ttk.Label(self.right, text=p.name, style="Name.Panel.TLabel", font=F(17, "bold")).pack(anchor="w")
        b = day_to_date(p.birth)
        ttk.Label(self.right, style="Muted.Panel.TLabel", wraplength=440,
                  text=t("panel.meta", nat=self._nat(p.nat), birth=b.isoformat(), age=self._age(p.birth),
                         club=self.save.club_name(p.club), id=p.id)).pack(anchor="w", pady=(2, 10))
        row = tk.Frame(self.right, bg=C["panel"])
        row.pack(anchor="w", pady=(0, 12))
        for label, value, color in badges:
            self._badge(row, label, value, color)

    def _section(self, title):
        card = ttk.Frame(self.right, style="Card.TFrame", padding=(14, 10))
        card.pack(fill="x", pady=(0, 10))
        head = tk.Frame(card, bg=C["card"])
        head.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        tk.Frame(head, bg=C["accent"], width=3, height=16).pack(side="left", padx=(0, 8))
        ttk.Label(head, text=title, style="Section.Card.TLabel").pack(side="left")
        card.columnconfigure(2, weight=1)
        card._row = 1
        return card

    def _spin(self, card, label, key, value, lo, hi, hint="", inc=1):
        r = card._row
        card._row += 1
        ttk.Label(card, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=3)
        v = tk.StringVar(value=str(value))
        ttk.Spinbox(card, from_=lo, to=hi, increment=inc, textvariable=v, width=7).grid(
            row=r, column=1, sticky="w", padx=10)
        if hint:
            ttk.Label(card, text=hint, style="Muted.Card.TLabel").grid(row=r, column=2, sticky="w")
        self.vars[key] = v

    def _entry(self, card, label, key, value, hint=""):
        r = card._row
        card._row += 1
        ttk.Label(card, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=3)
        v = tk.StringVar(value=value)
        ttk.Entry(card, textvariable=v, width=12).grid(row=r, column=1, sticky="w", padx=10)
        if hint:
            ttk.Label(card, text=hint, style="Muted.Card.TLabel").grid(row=r, column=2, sticky="w")
        self.vars[key] = v

    def _pos_combo(self, card, value):
        r = card._row
        card._row += 1
        ttk.Label(card, text=t("f.pos"), style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=3)
        cb = ttk.Combobox(card, state="readonly", width=26,
                          values=[self.tx.pos(i, long=True) for i in range(len(POSITIONS))])
        cb.current(value if 0 <= value < len(POSITIONS) else 0)
        cb.grid(row=r, column=1, columnspan=2, sticky="w", padx=10)
        self.vars["pos"] = cb

    def _note(self, card, text):
        r = card._row
        card._row += 1
        ttk.Label(card, text=text, style="Muted.Card.TLabel", wraplength=400).grid(
            row=r, column=0, columnspan=3, sticky="w", pady=(2, 2))

    def _youth_panel(self, y: YouthPlayer):
        self._clear_right()
        self._header(y, [(t("badge.abi"), y.abi, C["accent"]), (t("badge.pot"), y.pot, C["blue"]),
                         (t("badge.talent"), f"T{y.t_true}", "#6b4fb3")])
        c = self._section(t("sec.ability"))
        self._spin(c, t("f.abi"), "abi", y.abi, 1, 100)
        self._spin(c, t("f.pot_youth"), "pot", y.pot, 1, 100, t("h.pot_youth"))

        c = self._section(t("sec.talent"))
        self._spin(c, t("f.t_true"), "t_true", y.t_true, 1, 15)
        self._spin(c, t("f.t_lo"), "t_lo", y.t_lo, 1, 15)
        self._spin(c, t("f.t_hi"), "t_hi", y.t_hi, 1, 15)
        self._spin(c, t("f.k_true"), "k_true", y.k_true, 1, 12)
        self._spin(c, t("f.k_lo"), "k_lo", y.k_lo, 1, 12)
        self._spin(c, t("f.k_hi"), "k_hi", y.k_hi, 1, 12)
        ttk.Button(c, text=t("btn.collapse"), command=self._collapse_ranges).grid(
            row=c._row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        c._row += 1

        c = self._section(t("sec.body"))
        self._pos_combo(c, y.pos)
        self._spin(c, t("f.h_now"), "h", y.h, *YOUTH_HEIGHT_RANGE)
        self._spin(c, t("f.w_now"), "w", y.w, 15, 130)
        self._spin(c, t("f.h_adult"), "adult_h", y.adult_h, 140, 215)
        self._spin(c, t("f.w_adult"), "adult_w", y.adult_w, 30, 130)
        self._actions()

    def _collapse_ranges(self):
        for k, lo, hi in (("t_true", "t_lo", "t_hi"), ("k_true", "k_lo", "k_hi")):
            v = self.vars[k].get()
            self.vars[lo].set(v)
            self.vars[hi].set(v)

    def _pro_panel(self, p: ProPlayer):
        self._clear_right()
        self._header(p, [(t("badge.abi"), p.abi, C["accent"]), (t("badge.pot"), p.pot, C["blue"])])
        c = self._section(t("sec.ability"))
        self._spin(c, t("f.abi"), "abi", p.abi, 1, 100)
        self._spin(c, t("f.pot_pro"), "pot", p.pot, 1, 100, t("h.pot_pro"))
        rep = self.save.scout_report(p)
        if rep:
            lo, hi, beyond = rep
            self._note(c, t("n.scout_beyond", cap=lo) if beyond else
                       t("n.scout", lo=max(lo, p.abi), hi=hi))
            self._note(c, t("n.scout_sync", cap=self.save.scout_cap))
        else:
            self._note(c, t("n.scout_none"))

        c = self._section(t("sec.body"))
        self._birth_entry(c, p)
        self._pos_combo(c, p.pos)
        if p.pos2:
            self._note(c, t("f.pos2", list=t("list.sep").join(self.tx.pos(x, long=True) for x in p.pos2)))
        self._spin(c, t("f.h"), "h", p.h, 140, 215)
        self._spin(c, t("f.w"), "w", p.w, 40, 130)

        c = self._section(t("sec.contract"))
        self._entry(c, t("f.wage"), "wage", f"{p.wage / 100:g}", t("h.wage", yearly=f"{p.wage * 52 / 100:,.0f}"))
        self._entry(c, t("f.contract"), "contract",
                    day_to_date(p.contract).isoformat() if p.contract else "",
                    t("h.contract", earliest=CONTRACT_DATE_MIN, latest=CONTRACT_DATE_MAX))

        c = self._section(t("sec.traits", n=len(p.traits)))
        if not p.traits:
            self._note(c, t("traits.none"))
        ids = self.trait_ids_sorted
        for tid in p.traits:
            cb = ttk.Combobox(c, state="readonly", width=34, values=self.trait_choices)
            cb.current(ids.index(tid) if tid in ids else 0)
            cb.grid(row=c._row, column=0, columnspan=3, sticky="w", pady=(4, 0))
            c._row += 1
            desc = ttk.Label(c, text=self.tx.trait_desc(tid), style="Muted.Card.TLabel", wraplength=400)
            desc.grid(row=c._row, column=0, columnspan=3, sticky="w", pady=(0, 4))
            c._row += 1
            cb.bind("<<ComboboxSelected>>",
                    lambda _e, cc=cb, d=desc: d.config(text=self.tx.trait_desc(ids[cc.current()])))
            self.trait_boxes.append(cb)
        self._actions()

    # ================= 特质说明 =================
    def _trait_guide(self):
        """只展示游戏语言文件里的特质名称和说明原文，不做任何效果推测。"""
        old = getattr(self, "_guide", None)
        if old is not None and old.winfo_exists():
            old.deiconify()
            old.lift()
            return
        gd = self.tx.game_dir
        if not gd:
            messagebox.showinfo(t("guide.title"), t("guide.no_game"))
            return
        texts = self.tx.s              # 只用当前界面语言对应的游戏语言文件
        if not texts:
            messagebox.showinfo(t("guide.title"), t("guide.no_game"))
            return

        win = tk.Toplevel(self)
        self._guide = win
        win.title(t("guide.title"))
        win.configure(bg=C["bg"])
        win.geometry("1000x700")
        win.minsize(760, 480)
        outer = ttk.Frame(win, style="Panel.TFrame", padding=(14, 10))
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=t("guide.note"), style="Muted.Panel.TLabel", wraplength=940).pack(anchor="w", pady=(0, 8))
        nb = ttk.Notebook(outer)
        nb.pack(fill="both", expand=True)
        groups = [
            (t("guide.tab_coach"), [(str(i), k) for i, k in enumerate(MANAGER_TRAITS)], "trait.m.", "trait.md."),
            (t("guide.tab_player"), [(str(i), self.tx.trait_ids[i]) for i in sorted(self.tx.trait_ids)],
             "trait.p.", "trait.pd."),
        ]
        for title, items, name_pre, desc_pre in groups:
            self._guide_tab(nb, title, items, name_pre, desc_pre, texts)

    def _guide_tab(self, nb, title, items, name_pre, desc_pre, texts):
        rows = [dict(num=num, name=texts.get(name_pre + key, key), desc=texts.get(desc_pre + key, ""))
                for num, key in items]
        tab = ttk.Frame(nb, style="Panel.TFrame", padding=(10, 8))
        nb.add(tab, text=f"{title} ({len(rows)})")
        top = ttk.Frame(tab, style="Panel.TFrame")
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text=t("guide.search"), style="Muted.Panel.TLabel").pack(side="left")
        q = tk.StringVar()
        ttk.Entry(top, textvariable=q, width=30).pack(side="left", padx=6)
        count = ttk.Label(top, text="", style="Muted.Panel.TLabel")
        count.pack(side="left", padx=8)

        body = ttk.Frame(tab, style="Panel.TFrame")
        body.pack(fill="both", expand=True)
        lf = ttk.Frame(body, style="Panel.TFrame")
        lf.pack(side="left", fill="y")
        tv = ttk.Treeview(lf, columns=("name",), show="headings", selectmode="browse")
        tv.heading("name", text=t("guide.col_name"))
        tv.column("name", width=260, anchor="w", stretch=False)
        tv.tag_configure("odd", background=C["stripe"])
        sb = ttk.Scrollbar(lf, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)

        rf = ttk.Frame(body, style="Panel.TFrame")
        rf.pack(side="left", fill="both", expand=True)
        txt = tk.Text(rf, wrap="word", bg=C["card"], fg=C["text"], relief="flat", padx=14, pady=12,
                      font=F(11), insertbackground=C["text"], highlightthickness=0)
        txt.pack(fill="both", expand=True, padx=(8, 0))
        txt.tag_configure("h", font=F(14, "bold"))
        txt.tag_configure("sub", foreground=C["muted"], font=F(10))
        txt.tag_configure("lbl", foreground=C["accent"], font=F(10, "bold"))

        def show(r):
            txt.config(state="normal")
            txt.delete("1.0", "end")
            txt.insert("end", r["name"] + "\n", "h")
            txt.insert("end", "\n" + t("guide.desc") + "\n", "lbl")
            txt.insert("end", (r["desc"] or t("guide.no_desc")) + "\n\n")
            txt.insert("end", t("guide.num", num=r["num"]), "sub")
            txt.config(state="disabled")

        def fill(*_a):
            needle = q.get().strip().lower()
            tv.delete(*tv.get_children())
            n = 0
            for i, r in enumerate(rows):
                if needle and needle not in r["name"].lower() and needle not in r["desc"].lower():
                    continue
                tv.insert("", "end", iid=str(i), values=(r["name"],), tags=("odd",) if n % 2 else ())
                n += 1
            count.config(text=t("guide.count", n=n))
            kids = tv.get_children()
            if kids:
                tv.selection_set(kids[0])
                tv.see(kids[0])
            else:
                txt.config(state="normal"); txt.delete("1.0", "end"); txt.config(state="disabled")

        tv.bind("<<TreeviewSelect>>", lambda _e: tv.selection() and show(rows[int(tv.selection()[0])]))
        q.trace_add("write", fill)
        fill()

    def _club_panel(self):
        if not self.save:
            messagebox.showinfo(t("btn.club"), t("panel.empty_hint"))
            return
        s = self.save
        self.cur = None
        for tv in (self.ytree, self.ptree):
            tv.selection_remove(tv.selection())
        self._clear_right()
        m = s.meta
        ttk.Label(self.right, text=m.get("team", "?"), style="Name.Panel.TLabel",
                  font=F(17, "bold")).pack(anchor="w")
        ttk.Label(self.right, style="Muted.Panel.TLabel", wraplength=440,
                  text=t("club.meta", president=m.get("president", "?"), level=m.get("level", "?"),
                         date=m.get("date", "?"))).pack(anchor="w", pady=(2, 12))

        c = self._section(t("sec.money"))
        if s.money is None:
            self._note(c, t("club.missing"))
        else:
            self._entry(c, t("f.money"), "money", f"{s.money / 100:.2f}",
                        t("h.money", max=f"{MONEY_CENTS_RANGE[1] // 100:,}"))
            self._note(c, t("n.money"))

        c = self._section(t("sec.facilities"))
        if s.facilities is None:
            self._note(c, t("club.missing"))
        else:
            for k, v in zip(FACILITY_KEYS, s.facilities):
                self._spin(c, t("fac." + k), "fac_" + k, v, *FACILITY_LEVEL_RANGE)
            self._note(c, t("n.facilities", lo=FACILITY_LEVEL_RANGE[0], hi=FACILITY_LEVEL_RANGE[1]))

        c = self._section(t("sec.stadium"))
        if s.stadium_cap is None:
            self._note(c, t("club.missing"))
        else:
            lo, hi = STADIUM_CAP_RANGE
            self._spin(c, t("f.stadium_cap"), "stadium_cap", s.stadium_cap, lo, hi,
                       t("h.cap", lo=f"{lo:,}", hi=f"{hi:,}", step=STADIUM_CAP_STEP), inc=STADIUM_CAP_STEP)
            self._note(c, t("n.stadium_cap"))
        con = s.construction
        today = s.game_day()
        if not s.cons_known:
            self._note(c, t("cons.unknown"))
        elif con is None:
            self._note(c, t("cons.none"))
        else:
            what = (t("cons.stadium", target=f"{con['target']:,}") if con["kind"] is None
                    else t("cons.facility", name=t("fac." + FACILITY_KEYS[con["kind"]]), target=con["target"]))
            self._note(c, t("cons.current", what=what, date=day_to_date(con["completes"]).isoformat(),
                            cost=f"{con['cost'] / 100:,.0f}"))
            self._spin(c, t("f.cons_days"), "cons_days", max(1, con["completes"] - today), 1,
                       CONSTRUCTION_MAX_DAYS, t("h.cons_days"))
            if con["kind"] is None:
                lo, hi = STADIUM_CAP_RANGE
                self._spin(c, t("f.cons_target"), "cons_target", con["target"], lo, hi,
                           t("h.cap", lo=f"{lo:,}", hi=f"{hi:,}", step=STADIUM_CAP_STEP), inc=STADIUM_CAP_STEP)
                self._note(c, t("n.cons_stadium"))
            else:
                self._note(c, t("n.cons_facility"))

        c = self._section(t("sec.manager"))
        mg = s.manager
        self.mgr_boxes = []
        if mg is None:
            self._note(c, t("manager.missing"))
        else:
            self._note(c, t("manager.name", name=mg["name"]))
            self._spin(c, t("f.mgr_abi"), "mgr_abi", mg["abi"], *MANAGER_ABI_RANGE)
            self._spin(c, t("f.mgr_pot"), "mgr_pot", mg["pot"], *MANAGER_ABI_RANGE)
            choices = [self.tx.mtrait(i) for i in range(len(MANAGER_TRAITS))]
            for tid in mg["traits"]:
                cb = ttk.Combobox(c, state="readonly", width=34, values=choices)
                cb.current(tid if 0 <= tid < len(MANAGER_TRAITS) else 0)
                cb.grid(row=c._row, column=0, columnspan=3, sticky="w", pady=(4, 0))
                c._row += 1
                desc = ttk.Label(c, text=self.tx.mtrait_desc(tid), style="Muted.Card.TLabel", wraplength=400)
                desc.grid(row=c._row, column=0, columnspan=3, sticky="w", pady=(0, 4))
                c._row += 1
                cb.bind("<<ComboboxSelected>>",
                        lambda _e, cc=cb, dd=desc: dd.config(text=self.tx.mtrait_desc(cc.current())))
                self.mgr_boxes.append(cb)
            self._note(c, t("n.manager"))

        c = self._section(t("sec.president"))
        if s.xp is None:
            self._note(c, t("president.missing"))
        else:
            self._spin(c, t("f.xp"), "xp", s.xp, *XP_RANGE)
            self._note(c, t("n.xp"))

        f = ttk.Frame(self.right, style="Panel.TFrame")
        f.pack(fill="x", pady=(4, 6))
        ok = s.writable and not (s.money is None and s.facilities is None and s.xp is None
                                 and s.stadium_cap is None and s.manager is None)
        ttk.Button(f, text=t("btn.apply"), style="Accent.TButton", command=self._apply_club,
                   state="normal" if ok else "disabled").pack(side="left")
        ttk.Button(f, text=t("btn.revert"), command=self._club_panel).pack(side="left", padx=8)
        ttk.Label(self.right, text=t("panel.apply_hint"), style="Muted.Panel.TLabel",
                  wraplength=440).pack(anchor="w")

    def _apply_club(self):
        s = self.save
        ch = {}
        try:
            if s.money is not None:
                try:
                    money = round(float(self.vars["money"].get().replace(",", "").strip()) * 100)
                except (ValueError, OverflowError):
                    raise ValueError(t("v.money_num"))
                lo, hi = MONEY_CENTS_RANGE
                if not lo <= money <= hi:
                    raise ValueError(t("err.money_range", lo=f"{lo // 100:,}", hi=f"{hi // 100:,}"))
                if money != s.money:
                    ch["money"] = money
            if s.facilities is not None:
                fac = [self._int("fac_" + k, *FACILITY_LEVEL_RANGE, t("fac." + k)) for k in FACILITY_KEYS]
                if fac != s.facilities:
                    ch["facilities"] = fac
            if s.xp is not None:
                xp = self._int("xp", *XP_RANGE, t("f.xp"))
                if xp != s.xp:
                    ch["xp"] = xp
            if s.stadium_cap is not None:
                cap = self._int("stadium_cap", *STADIUM_CAP_RANGE, t("f.stadium_cap"))
                if cap % STADIUM_CAP_STEP:
                    raise ValueError(t("v.cap_step", label=t("f.stadium_cap"), step=STADIUM_CAP_STEP))
                if cap != s.stadium_cap:
                    ch["stadium_cap"] = cap
            con = s.construction
            if con is not None:
                today = s.game_day()
                days = self._int("cons_days", 1, CONSTRUCTION_MAX_DAYS, t("f.cons_days"))
                if days != max(1, con["completes"] - today):
                    ch["cons_completes"] = today + days
                if con["kind"] is None:
                    target = self._int("cons_target", *STADIUM_CAP_RANGE, t("f.cons_target"))
                    if target % STADIUM_CAP_STEP:
                        raise ValueError(t("v.cap_step", label=t("f.cons_target"), step=STADIUM_CAP_STEP))
                    if target != con["target"]:
                        ch["cons_target"] = target
            mg = s.manager
            mch = {}
            if mg is not None:
                a = self._int("mgr_abi", *MANAGER_ABI_RANGE, t("f.mgr_abi"))
                p = self._int("mgr_pot", *MANAGER_ABI_RANGE, t("f.mgr_pot"))
                if a > p:
                    raise ValueError(t("v.mgr_abi_gt_pot"))
                if a != mg["abi"]:
                    mch["abi"] = a
                if p != mg["pot"]:
                    mch["pot"] = p
                tr = [cb.current() for cb in self.mgr_boxes]
                if any(x < 0 for x in tr):
                    raise ValueError(t("v.pick_trait"))
                if tr != mg["traits"]:
                    mch["traits"] = tr
        except ValueError as e:
            messagebox.showerror(t("dlg.bad_input"), str(e))
            return
        if "traits" in mch and len(set(mch["traits"])) != len(mch["traits"]):
            if not messagebox.askyesno(t("dlg.confirm"), t("dlg.confirm_body", list=t("w.trait_dup"))):
                return
        if "xp" in ch and ch["xp"] < s.xp and not messagebox.askyesno(t("dlg.confirm"), t("w.xp_lower")):
            return
        if not ch and not mch:
            self.status.config(text=t("status.no_change"))
            return
        try:
            if ch:
                s.set_club(**ch)
            if mch:
                s.set_manager(**mch)
        except SaveError as e:
            self._err("dlg.edit_failed", e)
            return
        self.status.config(text=t("status.edited", name=s.meta.get("team", "?"), n=len(ch) + len(mch)))
        self._update_save_btn()
        self._club_panel()

    def _actions(self):
        f = ttk.Frame(self.right, style="Panel.TFrame")
        f.pack(fill="x", pady=(4, 6))
        ttk.Button(f, text=t("btn.apply"), style="Accent.TButton", command=self._apply,
                   state="normal" if self.save.writable else "disabled").pack(side="left")
        ttk.Button(f, text=t("btn.revert"), command=lambda: self._on_select(
            self.ytree if self.cur.kind == "youth" else self.ptree)).pack(side="left", padx=8)
        ttk.Label(self.right, text=t("panel.apply_hint"), style="Muted.Panel.TLabel",
                  wraplength=440).pack(anchor="w")

    # ================= 应用 =================
    def _int(self, key, lo, hi, label):
        try:
            v = int(str(self.vars[key].get()).strip())
        except ValueError:
            raise ValueError(t("v.int", label=label))
        if not lo <= v <= hi:
            raise ValueError(t("v.range", label=label, lo=lo, hi=hi))
        return v

    def _apply(self):
        p = self.cur
        if not p:
            return
        try:
            pos = self.vars["pos"].current()
            if not 0 <= pos < len(POSITIONS):
                raise ValueError(t("v.pick_pos"))
            ch = {"abi": self._int("abi", 1, 100, t("f.abi")),
                  "pot": self._int("pot", 1, 100, t("badge.pot")), "pos": pos}
            if p.kind == "pro":
                ch["birth"] = self._read_birth(p)
            warn = []
            if p.kind == "youth":
                ch.update(t_true=self._int("t_true", 1, 15, t("f.t_true")),
                          t_lo=self._int("t_lo", 1, 15, t("f.t_lo")),
                          t_hi=self._int("t_hi", 1, 15, t("f.t_hi")),
                          k_true=self._int("k_true", 1, 12, t("f.k_true")),
                          k_lo=self._int("k_lo", 1, 12, t("f.k_lo")),
                          k_hi=self._int("k_hi", 1, 12, t("f.k_hi")),
                          h=self._int("h", *YOUTH_HEIGHT_RANGE, t("f.h_now")),
                          w=self._int("w", 15, 130, t("f.w_now")),
                          adult_h=self._int("adult_h", 140, 215, t("f.h_adult")),
                          adult_w=self._int("adult_w", 30, 130, t("f.w_adult")))
                if not ch["t_lo"] <= ch["t_true"] <= ch["t_hi"]:
                    warn.append(t("w.t_out"))
                if not ch["k_lo"] <= ch["k_true"] <= ch["k_hi"]:
                    warn.append(t("w.k_out"))
                if ch["h"] > ch["adult_h"]:
                    warn.append(t("w.h_adult"))
            else:
                ch.update(h=self._int("h", 140, 215, t("f.h")), w=self._int("w", 40, 130, t("f.w")))
                try:
                    wage = round(float(self.vars["wage"].get().replace(",", "")) * 100)
                except ValueError:
                    raise ValueError(t("v.wage_num"))
                if not 0 <= wage < 2 ** 31:
                    raise ValueError(t("v.wage_range"))
                ch["wage"] = wage
                cs = self.vars["contract"].get().strip()
                if cs:
                    try:
                        cd = dt.date.fromisoformat(cs)
                    except ValueError:
                        raise ValueError(t("v.date"))
                    if not CONTRACT_DATE_MIN <= cd <= CONTRACT_DATE_MAX:
                        raise ValueError(t("err.contract_range", earliest=CONTRACT_DATE_MIN,
                                           latest=CONTRACT_DATE_MAX))
                    if cd < self.game_date:
                        warn.append(t("w.contract_past"))
                    ch["contract"] = date_to_day(cd)
                if any(cb.current() < 0 for cb in self.trait_boxes):
                    raise ValueError(t("v.pick_trait"))
                ch["traits"] = [self.trait_ids_sorted[cb.current()] for cb in self.trait_boxes]
                if len(set(ch["traits"])) != len(ch["traits"]):
                    warn.append(t("w.trait_dup"))
            if ch["abi"] > ch["pot"]:
                warn.append(t("w.abi_gt_pot"))
        except ValueError as e:
            messagebox.showerror(t("dlg.bad_input"), str(e))
            return
        if warn and not messagebox.askyesno(t("dlg.confirm"),
                                            t("dlg.confirm_body", list=t("w.join").join(warn))):
            return

        changes = {}
        for k, v in ch.items():
            old = getattr(p, k)
            if (list(old) if k == "traits" else old) != v:
                changes[k] = v
        if p.kind == "pro" and "pot" not in changes and self.save.scout_stale(p):
            changes["pot"] = p.pot      # 潜力没改但球探报告对不上：顺便同步
        if not changes:
            self.status.config(text=t("status.no_change"))
            return
        try:
            if p.kind == "youth":
                self.save.set_youth(p, **changes)
            else:
                self.save.set_pro(p, **changes)
        except SaveError as e:
            self._err("dlg.edit_failed", e)
            return
        self.edited_ids.add(f"{p.kind}:{p.off}")
        self._refresh_row(p)
        if "birth" in changes:          # 刷新面板顶部的年龄
            self._pro_panel(p)
        self.status.config(text=t("status.edited", name=p.name, n=len(changes)))
        self._update_save_btn()
        self._on_select(self.ytree if p.kind == "youth" else self.ptree)  # 刷新徽章

    def _update_save_btn(self):
        dirty = bool(self.save and self.save.modified and self.save.writable)
        self.save_btn.config(state="normal" if dirty else "disabled")
        self._update_title()

    def _do_save(self):
        if not self.save:
            return
        msg = t("dlg.save.body", path=self.save.path, backup=BACKUP_ROOT)
        if game_running():
            msg += t("dlg.save.running")
        if not messagebox.askokcancel(t("dlg.save.title"), msg):
            return
        try:
            bdir = self.save.save(BACKUP_ROOT)
        except (OSError, SaveError) as e:
            self._err("dlg.save_failed", e)
            return
        self.edited_ids = set()
        self._fill_tables()
        self._update_save_btn()
        self.status.config(text=t("status.saved", dir=bdir))
        messagebox.showinfo(t("dlg.saved.title"), t("dlg.saved.body", dir=bdir))

    def _on_close(self):
        if self.save and self.save.modified:
            if not messagebox.askyesno(t("dlg.unsaved.title"), t("dlg.unsaved.quit")):
                return
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
