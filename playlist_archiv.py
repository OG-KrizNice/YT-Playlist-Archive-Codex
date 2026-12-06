#!/usr/bin/env python3
"""YouTube-Playlist-Archiv mit lokalen Scans und playlistbezogenem TXT-Export."""

import json
import math
import os
import queue
import re
import shutil
import sys
from urllib.parse import parse_qs, urlsplit
import threading
import webbrowser
from urllib.request import Request, urlopen
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from playlist_locale import LANGUAGES, translate

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

APP_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
def documents_directory():
    if sys.platform == "win32":
        from ctypes import create_unicode_buffer, windll

        path = create_unicode_buffer(260)
        if windll.shell32.SHGetFolderPathW(None, 5, None, 0, path) == 0:
            return Path(path.value)
    return Path.home() / "Documents"


ARCHIVE_DIR = documents_directory() / "YT-Playlist-Archiv"
EXPORT_DIR = ARCHIVE_DIR / "Exporte"
DATA_FILE = ARCHIVE_DIR / "playlist_archiv_portable.json"
PORTABLE_FILE = APP_DIR / DATA_FILE.name
LEGACY_FILE = APP_DIR / "playlist_archiv.json"
VERSION = "1.1.9"
REPOSITORY = "OG-KrizNice/YT-Playlist-Archive-Codex"
THEMES = {
    "dark": {
            "background": "#10151e",
            "surface": "#18212e",
            "raised": "#243143",
            "line": "#526179",
            "primary": "#2563eb",
            "text": "#f1f5f9",
            "muted": "#bac7d8",
            "focus": "#fbbf24",
            "error": "#fda4af"
    },
    "light": {
            "background": "#e8eff5",
            "surface": "#f9fbfd",
            "raised": "#e5eef7",
            "line": "#aab9c5",
            "primary": "#2563eb",
            "text": "#17283a",
            "muted": "#40586e",
            "focus": "#1d4ed8",
            "error": "#a61b35"
    },
}
CATALOG = {theme["id"]: theme for theme in json.loads(
    Path(__file__).with_name("Canva-Themes-Katalog.json").read_text(encoding="utf-8-sig")
)["themes"]}

BUILTIN_GRADIENTS = {
    "dark": {
        "angle": 115,
        "stops": [
            {
                "at": 0,
                "color": "#18212e"
            },
            {
                "at": 50,
                "color": "#1a2d50"
            },
            {
                "at": 100,
                "color": "#243143"
            }
        ]
    },
    "light": {
        "angle": 115,
        "stops": [
            {
                "at": 0,
                "color": "#f8fbff"
            },
            {
                "at": 55,
                "color": "#dceaff"
            },
            {
                "at": 100,
                "color": "#d7f0eb"
            }
        ]
    }
}


# ----------------------------------------------------------------- Daten ---

def load_data():
    source = next((path for path in (DATA_FILE, PORTABLE_FILE, LEGACY_FILE)
                   if path.is_file()), None)
    if source is not None:
        try:
            with open(source, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["playlists"] = [p for p in map(clean_playlist, data.get("playlists", [])) if p]
            if not isinstance(data.get("settings"), dict):
                data["settings"] = {}
            data["settings"].setdefault("auto_scan", True)
            if source != DATA_FILE:
                try:
                    save_data(data)
                except OSError as ex:
                    messagebox.showwarning("Archiv konnte nicht übernommen werden", str(ex))
            return data
        except (OSError, ValueError, TypeError, AttributeError) as ex:
            if source != DATA_FILE:
                messagebox.showwarning("Archiv konnte nicht übernommen werden", str(ex))
                return {"playlists": [], "settings": {"auto_scan": True}}
            backup = DATA_FILE.with_suffix(".defekt.json")
            try:
                DATA_FILE.replace(backup)
            except Exception:
                pass
            messagebox.showwarning(
                "Archiv defekt",
                f"Die Datei konnte nicht gelesen werden ({ex}).\n"
                f"Sie wurde als {backup.name} gesichert, es wird neu begonnen.",
            )
    return {"playlists": [], "settings": {"auto_scan": True}}


def export_directory():
    try:
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        return EXPORT_DIR
    except OSError:
        return documents_directory()


def save_data(data):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def playlist_id_from_url(url):
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme not in ("https", "http") or parts.hostname not in (
        "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"
    ):
        return None
    values = parse_qs(parts.query).get("list", [])
    return values[0] if values and ID_RE.fullmatch(values[0]) else None


def system_theme():
    if sys.platform == "win32":
        from winreg import HKEY_CURRENT_USER, OpenKey, QueryValueEx

        try:
            with OpenKey(HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                light, _ = QueryValueEx(key, "AppsUseLightTheme")
                return "light" if light else "dark"
        except OSError:
            pass
    return "light"


def set_title_bar(window, colors, dark):
    if sys.platform == "win32":
        from ctypes import byref, c_int, sizeof, windll, wintypes

        window.update_idletasks()
        widget = wintypes.HWND(window.winfo_id())
        hwnd = windll.user32.GetAncestor(widget, 2) or widget
        enabled = c_int(int(dark))
        if windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(enabled), sizeof(enabled)):
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, byref(enabled), sizeof(enabled))
        for attribute, key in ((35, "background"), (36, "text")):
            rgb = bytes.fromhex(colors[key][1:])
            color = wintypes.DWORD(int.from_bytes(rgb, "little"))
            windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, byref(color), sizeof(color))


def video_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def safe_filename(name):
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip() or "playlist"


def fetch_playlist(url):
    """Holt Titel und Videoliste (nur IDs/Titel, kein Download)."""
    opts = {
        "extract_flat": "in_playlist",
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise RuntimeError("Playlist konnte nicht geladen werden (privat oder gelöscht?)")
    entries, seen = [], set()
    for e in info.get("entries") or []:
        if not e or not e.get("id") or e["id"] in seen:
            continue
        seen.add(e["id"])
        entries.append({"id": e["id"], "title": e.get("title") or ""})
    return info.get("title"), entries


ARCHIV_FORMAT = "yt-playlist-archiv"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def as_list(x):
    return x if isinstance(x, list) else []


def clean_video(v):
    if not isinstance(v, dict):
        return None
    vid = v.get("id")
    if not isinstance(vid, str) or not ID_RE.match(vid):
        return None
    title = v.get("title")
    return {"id": vid, "title": title if isinstance(title, str) else ""}


def clean_playlist(p):
    """Prüft eine Playlist aus einer Import-Datei und baut sie sauber neu auf."""
    if not isinstance(p, dict):
        return None
    pid = p.get("id")
    if not isinstance(pid, str) or not ID_RE.match(pid):
        return None
    name = p.get("name")
    has_name = isinstance(name, str) and name.strip() != ""
    links = [x for x in map(clean_video, as_list(p.get("links"))) if x]
    scans = []
    for s in as_list(p.get("scans")):
        if not isinstance(s, dict) or not isinstance(s.get("time"), str):
            continue
        new = [x for x in map(clean_video, as_list(s.get("new"))) if x]
        count, removed = s.get("count"), s.get("removed")
        scans.append({
            "time": s["time"][:19],
            "count": count if isinstance(count, int) else len(links),
            "new": new,
            "removed": removed if isinstance(removed, int) else 0,
            "first": bool(s.get("first")),
        })
    return {
        "id": pid,
        "name": name.strip() if has_name else "Importierte Playlist",
        "auto_name": bool(p.get("auto_name", not has_name)),
        "url": f"https://www.youtube.com/playlist?list={pid}",
        "links": links,
        "scans": scans[-1:] if "pending" in p else [dict(scans[-1], new=[], first=True)] if scans else [],
        "pending": [v for v in map(clean_video, as_list(p.get("pending"))) if v],
    }


def last_scan_time(pl):
    return pl["scans"][-1]["time"] if pl["scans"] else ""


# ------------------------------------------------------------- Dialoge ---

class AddDialog(tk.Toplevel):
    def __init__(self, parent, text, colors, dark, initial_url="", *, foreground=False):
        super().__init__(parent)
        self.withdraw()
        self.title(text("Playlist hinzufügen"))
        self.transient(parent)
        self.resizable(False, False)
        self.result = None

        frm = ttk.Frame(self, padding=12)
        frm.grid(sticky="nsew")
        ttk.Label(frm, text=text("Playlist-Link:")).grid(row=0, column=0, sticky="w")
        self.url = ttk.Entry(frm, width=60)
        self.url.insert(0, initial_url)
        self.url.grid(row=1, column=0, pady=(0, 8))
        ttk.Label(frm, text=text("Name (optional, sonst Titel von YouTube):")).grid(row=2, column=0, sticky="w")
        self.name = ttk.Entry(frm, width=60)
        self.name.grid(row=3, column=0, pady=(0, 10))

        btns = ttk.Frame(frm)
        btns.grid(row=4, column=0, sticky="e")
        ttk.Button(btns, text=text("Hinzufügen"), command=self.ok).pack(side="left", padx=4)
        ttk.Button(btns, text=text("Abbrechen"), command=self.destroy).pack(side="left")

        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = max(0, (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2)
        y = max(0, (self.winfo_screenheight() - self.winfo_reqheight()) // 2)
        self.geometry(f"+{x}+{y}")
        set_title_bar(self, colors, dark)
        self.deiconify()
        field = self.name if initial_url else self.url
        if foreground:
            self.attributes("-topmost", True)
            self.lift()
            field.focus_force()
            parent.after(350, lambda: self.winfo_exists() and self.attributes("-topmost", False))
        else:
            field.focus_set()
        self.grab_set()
        self.wait_window(self)

    def ok(self):
        self.result = (self.url.get().strip(), self.name.get().strip())
        self.destroy()


# ------------------------------------------------------------------ App ---

class App:
    def __init__(self, root):
        self.root = root
        icon = Path(__file__).with_name("playlist_archiv.ico")
        if sys.platform == "win32" and icon.is_file():
            self.root.iconbitmap(default=str(icon))
        self.root.title("YouTube Playlist Archiv")
        self.root.geometry("1150x640")
        self.data = load_data()
        settings = self.data["settings"]
        if settings.get("theme") in ("contrast", "gta", "minecraft", "diablo"):
            settings["theme"] = "system"
        if self.data["settings"].get("auto_update_check", False):
            self.root.after(1500, lambda: self.check_update(automatic=True))
        self.custom_themes, self.custom_index = load_theme_library(self.data["settings"])
        self.imported_theme = self.custom_themes[self.custom_index]["document"] if self.custom_index >= 0 else None
        self.q = queue.Queue()
        self.busy = False
        self.adding_playlist = False
        self.clipboard_url = self.read_clipboard_url()
        self.clipboard_playlists = {}
        self.item_info = {}  # Track-Zeile -> ("link", url)

        self.errors = []
        self.new_total = 0

        self.apply_theme()
        self.build_ui()
        self.refresh_playlists()
        if (self.data["settings"].get("auto_scan") and self.data["playlists"]
                and yt_dlp is not None):
            self.status.set(self.text("Automatischer Scan startet …"))
            self.root.after(600, self.scan_all)
        self.root.after(800, self.watch_clipboard)

    # ---- UI aufbauen
    def text(self, label):
        return translate(self.data["settings"].get("language", "de"), label)

    def build_ui(self):
        self.auto_var = tk.BooleanVar(value=bool(self.data["settings"].get("auto_scan", True)))
        self.menus = []
        self.theme_header = tk.Canvas(self.root, height=28, highlightthickness=0, borderwidth=0)
        self.theme_header.bind("<Configure>", self.draw_theme_header)
        menu_bar = ttk.Frame(self.root, padding=(8, 4), style="Navigation.TFrame")
        menu_bar.pack(fill="x")
        self.theme_header_before = menu_bar
        self.update_theme_header()
        fm = self.add_menu(menu_bar, self.text("Datei"))
        fm.add_command(label=self.text("Archiv exportieren"), command=self.export_archive)
        fm.add_command(label=self.text("Ausgewählte Playlist exportieren (JSON) …"), command=self.export_selected_archive)
        fm.add_command(label=self.text("Alle Playlisten als TXT in einen Ordner …"), command=self.export_all_txt)
        fm.add_separator()
        fm.add_command(label=self.text("Archiv importieren"), command=self.import_archive)
        fm.add_separator()
        fm.add_checkbutton(label=self.text("Beim Start automatisch scannen"), variable=self.auto_var,
                           command=self.toggle_auto)
        fm.add_separator()
        self.update_check_var = tk.BooleanVar(value=self.data["settings"].get("auto_update_check", False))
        fm.add_checkbutton(label=self.text("Archiv beim Start auf Updates prüfen"), variable=self.update_check_var,
                           command=self.toggle_update_check)
        clipboard_menu = tk.Menu(fm, tearoff=0)
        self.menus.append(clipboard_menu)
        self.style_menu(clipboard_menu)
        self.clipboard_mode = tk.StringVar(value=self.data["settings"].get("clipboard_mode", "ask"))
        for mode, label in (("ask", "Hinzufügen-Dialog öffnen"),
                            ("auto", "Automatisch hinzufügen und scannen"),
                            ("off", "Aus")):
            clipboard_menu.add_radiobutton(label=self.text(label), value=mode,
                                           variable=self.clipboard_mode,
                                           command=self.set_clipboard_mode)
        fm.add_cascade(label=self.text("Kopierte Playlist-Links"), menu=clipboard_menu)
        fm.add_command(label=self.text("Beenden"), command=self.root.destroy)
        themes = self.add_menu(menu_bar, self.text("Design"))
        self.theme_var = tk.StringVar(value=self.data["settings"].get("theme", "dark"))
        for key, name in (("system", "System"), ("dark", "Dunkel"), ("light", "Hell")):
            themes.add_radiobutton(label=self.text(name), value=key, variable=self.theme_var,
                                   command=self.select_theme)
        palettes = self.add_submenu(themes, "Canva")
        items = list(CATALOG.items())
        for start in range(0, len(items), 15):
            group = self.add_submenu(palettes, f"{start + 1}–{min(start + 15, len(items))}")
            for theme_id, definition in items[start:start + 15]:
                choices = self.add_submenu(group, definition["name"])
                for mode, name in (("light", "Hell"), ("dark", "Dunkel")):
                    choices.add_radiobutton(label=self.text(name), value=f"{theme_id}:{mode}",
                                            variable=self.theme_var, command=self.select_theme)
        self.custom_theme_menu = themes
        themes.add_radiobutton(label=self.text("Eigenes Design"), value="custom", variable=self.theme_var,
                               command=self.select_theme)
        self.custom_theme_index = themes.index("end")
        themes.entryconfigure(self.custom_theme_index,
                              state="normal" if self.has_custom_theme() else "disabled")
        themes.add_separator()
        themes.add_command(label=self.text("Design-JSON laden …"), command=self.load_theme)
        themes.add_command(label=self.text("Themes verwalten …"), command=self.manage_themes)
        themes.add_command(label=self.text("Design-Beispieldatei speichern …"),
                           command=self.save_theme_template)
        language_menu = self.add_menu(menu_bar, self.text("Sprache"))
        self.language_var = tk.StringVar(value=self.data["settings"].get("language", "de"))
        for code, name in LANGUAGES.items():
            language_menu.add_radiobutton(label=name, value=code, variable=self.language_var,
                                          command=self.select_language)
        ttk.Button(menu_bar, text=self.text("Nach Updates suchen"),
                   command=self.check_update).pack(side="right")

        bar = ttk.Frame(self.root, padding=(8, 8, 8, 2))
        bar.pack(fill="x")
        extra = ttk.Frame(self.root, padding=(8, 0, 8, 4))
        extra.pack(fill="x")
        rtl = self.data["settings"].get("language", "de") == "ar"

        self.buttons = []

        def add_btn(text, cmd, host=bar):
            b = ttk.Button(host, text=text, command=cmd)
            b.pack(side="right" if rtl else "left", padx=2)
            self.buttons.append(b)

        add_btn(self.text("Hinzufügen"), self.add_playlist)
        add_btn(self.text("Umbenennen"), self.rename_playlist)
        add_btn(self.text("Löschen"), self.delete_playlist)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        add_btn(self.text("Scannen"), self.scan_selected)
        add_btn(self.text("Alle scannen"), self.scan_all)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        add_btn(self.text("Alle Links (TXT)"), self.export_all_links, extra)
        add_btn(self.text("Noch nicht exportierte Links (TXT)"), self.export_new_links, extra)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        add_btn(self.text("Archiv exportieren"), self.export_archive, extra)
        add_btn(self.text("Archiv importieren"), self.import_archive, extra)

        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=4)

        # links: Playlisten
        left = ttk.Frame(paned)
        cols = ("name", "links", "scan", "neu", "pending")
        self.tv = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        for c, t, w in (("name", "Playlist", 230), ("links", "Links", 60),
                        ("scan", "Letzter Scan", 130), ("neu", "Neu", 50),
                        ("pending", "Noch nicht exportiert", 145)):
            self.tv.heading(c, text=self.text(t))
            self.tv.column(c, width=w, anchor="w" if c == "name" else "center")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv.bind("<<TreeviewSelect>>", lambda e: self.refresh_pending())

        # rechts: zum Export vorgemerkte Tracks
        right = ttk.Frame(paned)
        self.chron_label = ttk.Label(right, text=self.text("Noch nicht exportiert"), font=("Segoe UI", 10, "bold"))
        self.chron_label.pack(anchor="w", pady=(0, 4))
        box = ttk.Frame(right)
        box.pack(fill="both", expand=True)
        self.ct = ttk.Treeview(box, show="tree", selectmode="browse")
        sb2 = ttk.Scrollbar(box, orient="vertical", command=self.ct.yview)
        sb3 = ttk.Scrollbar(right, orient="horizontal", command=self.ct.xview)
        self.ct.configure(yscrollcommand=sb2.set, xscrollcommand=sb3.set)
        self.ct.column("#0", width=700, stretch=True)
        self.ct.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")
        sb3.pack(fill="x")
        self.ct.bind("<Double-1>", self.open_link)
        ttk.Label(right, text=self.text("Doppelklick auf einen neuen Link öffnet ihn im Browser."),
                  style="Hint.TLabel").pack(anchor="w", pady=(2, 0))
        if rtl:
            paned.add(right, weight=3)
            paned.add(left, weight=2)
        else:
            paned.add(left, weight=2)
            paned.add(right, weight=3)

        self.status = tk.StringVar(value=self.text("Bereit."))
        ttk.Label(self.root, textvariable=self.status, style="Status.TLabel", relief="sunken", anchor="w",
                  padding=(6, 2)).pack(fill="x", side="bottom")

    def select_language(self):
        if self.busy:
            self.language_var.set(self.data["settings"].get("language", "de"))
            return
        selected = self.selected_id()
        self.data["settings"]["language"] = self.language_var.get()
        self.persist()
        for widget in self.root.winfo_children():
            widget.destroy()
        self.build_ui()
        self.refresh_playlists(select=selected)

    def add_menu(self, parent, label):
        button = ttk.Menubutton(parent, text=label)
        menu = tk.Menu(button, tearoff=0)
        button.configure(menu=menu)
        button.pack(side="left", padx=(0, 4))
        self.menus.append(menu)
        self.style_menu(menu)
        return menu

    def style_menu(self, menu):
        colors = self.theme_colors
        menu.configure(background=colors["surface"], foreground=colors["text"],
                       activebackground="#e5eef7", activeforeground="#000000",
                       selectcolor=colors["text"])

    def add_submenu(self, parent, label):
        menu = tk.Menu(parent, tearoff=0)
        self.menus.append(menu)
        self.style_menu(menu)
        parent.add_cascade(label=label, menu=menu)
        return menu

    def has_custom_theme(self):
        return bool(self.custom_themes)

    def selected_theme_mode(self):
        selected = self.data["settings"].get("theme", "dark")
        if selected == "custom" and self.imported_theme:
            return self.imported_theme["mode"]
        theme_id, _, mode = selected.partition(":")
        return mode if theme_id in CATALOG and mode in ("light", "dark") else selected

    def apply_theme(self):
        settings = self.data["settings"]
        selected = settings.get("theme", "dark")
        mode = self.selected_theme_mode()
        self.resolved_theme_mode = system_theme() if mode == "system" else mode
        if selected == "custom" and self.imported_theme:
            overrides = self.imported_theme["palettes"][self.resolved_theme_mode]
        elif selected.partition(":")[0] in CATALOG and self.resolved_theme_mode in ("light", "dark"):
            overrides = CATALOG[selected.partition(":")[0]]["palettes"][self.resolved_theme_mode]
        elif selected == "custom":
            overrides = settings.get("custom_theme", {})
        else:
            overrides = THEMES.get(self.resolved_theme_mode, {})
        colors = {**THEMES["dark"], **valid_colors(overrides)}
        on_primary = overrides.get("onPrimary", "#ffffff")
        self.theme_colors = colors
        self.theme_is_dark = self.resolved_theme_mode != "light"
        set_title_bar(self.root, colors, self.theme_is_dark)
        for window in self.root.winfo_children():
            if isinstance(window, AddDialog):
                set_title_bar(window, colors, self.theme_is_dark)
        for menu in getattr(self, "menus", []):
            self.style_menu(menu)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        self.root.configure(background=colors["background"])
        style.configure(".", background=colors["surface"], foreground=colors["text"],
                        bordercolor=colors["line"], focuscolor=colors["focus"])
        style.configure("TButton", background=colors["raised"], padding=(7, 5))
        style.map("TButton", background=[("active", colors["primary"])],
                  foreground=[("disabled", colors["muted"]), ("active", on_primary)])
        style.configure("Treeview", background=colors["background"], rowheight=26,
                        fieldbackground=colors["background"], foreground=colors["text"])
        style.configure("Treeview.Heading", background=colors["raised"], foreground=colors["text"])
        style.configure("TMenubutton", background=colors["raised"])
        for control in ("TMenubutton", "Treeview.Heading"):
            style.map(control, background=[("active", "#e5eef7"), ("pressed", "#e5eef7")],
                      foreground=[("active", "#000000"), ("pressed", "#000000")])
        style.map("Treeview", background=[("selected", colors["primary"])],
                  foreground=[("selected", on_primary)])
        style.configure("TEntry", fieldbackground=colors["raised"], insertcolor=colors["text"])
        style.configure("Navigation.TFrame", background=overrides.get("navigationBar", colors["surface"]))
        style.configure("Status.TLabel", background=overrides.get("statusBar", colors["surface"]),
                        foreground=overrides.get("onStatusBar", colors["text"]))
        style.configure("Hint.TLabel", foreground=colors["muted"])
        if hasattr(self, "theme_header"):
            self.update_theme_header()

    def update_theme_header(self):
        selected = self.data["settings"].get("theme")
        gradients = (self.imported_theme.get("gradients", {}) if selected == "custom" and self.imported_theme
                     else BUILTIN_GRADIENTS if selected in ("dark", "light", "system") else {})
        self.header_gradient = gradients.get(self.resolved_theme_mode)
        if self.header_gradient:
            if not self.theme_header.winfo_manager():
                self.theme_header.pack(fill="x", before=self.theme_header_before)
            self.draw_theme_header()
        else:
            self.theme_header.pack_forget()
            self.theme_header.delete("all")
            self.header_image = None

    def draw_theme_header(self, event=None):
        width, height = self.theme_header.winfo_width(), self.theme_header.winfo_height()
        if not self.header_gradient or width < 2 or height < 2:
            return
        self.header_image = tk.PhotoImage(data=gradient_ppm(self.header_gradient, width, height), format="PPM")
        self.theme_header.delete("all")
        self.theme_header.create_image(0, 0, image=self.header_image, anchor="nw")
        self.theme_header.create_text(12, height // 2, text="YouTube Playlist Archiv",
                                      anchor="w", fill=self.theme_colors["text"])

    def select_theme(self):
        self.data["settings"]["theme"] = self.theme_var.get()
        self.apply_theme()
        self.persist()

    def save_theme_template(self):
        path = filedialog.asksaveasfilename(
            initialdir=export_directory(),
            parent=self.root, defaultextension=".json", initialfile="playlist-design.json",
            filetypes=[(self.text("Design (JSON)"), "*.json")],
        )
        if path:
            try:
                Path(path).write_text(json.dumps(THEMES["dark"], indent=2) + "\n", encoding="utf-8")
            except OSError as ex:
                messagebox.showerror(self.text("Export fehlgeschlagen"), str(ex), parent=self.root)

    def load_theme(self):
        path = filedialog.askopenfilename(filetypes=[(self.text("Design (JSON)"), "*.json")])
        if not path:
            return
        try:
            if Path(path).stat().st_size > 64 * 1024:
                raise ValueError("Die Design-Datei darf höchstens 64 KB groß sein.")
            value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            if isinstance(value, dict) and "version" in value:
                document = validate_theme(value)
                mode = system_theme() if document["mode"] == "system" else document["mode"]
                colors = valid_colors(document["palettes"][mode])
            else:
                document = None
                colors = valid_colors(value)
                if not colors or set(colors) != (value.keys() & THEMES["dark"].keys()):
                    raise ValueError("Das Design braucht gültige Farben im Format #RRGGBB.")
        except (OSError, ValueError) as ex:
            messagebox.showerror(self.text("Design konnte nicht geladen werden"), str(ex))
            return
        name = (document or {}).get("name") or Path(path).stem[:60] or "Eigenes Design"
        themes = [*self.custom_themes, {"name": name, "colors": colors, "document": document}]
        return self.save_theme_library(themes, len(themes) - 1, "custom")

    def save_theme_library(self, themes, index, mode):
        active = themes[index] if index >= 0 else {}
        settings = {**self.data["settings"], "theme": mode, "custom_themes": themes, "custom_index": index,
                    "custom_theme": active.get("colors", {}), "custom_theme_document": active.get("document")}
        updated = {**self.data, "settings": settings}
        try:
            save_data(updated)
        except OSError as ex:
            messagebox.showerror(self.text("Speichern fehlgeschlagen"), str(ex), parent=self.root)
            return False
        self.data = updated
        self.custom_themes, self.custom_index = themes, index
        self.imported_theme = active.get("document")
        self.theme_var.set(mode)
        self.custom_theme_menu.entryconfigure(self.custom_theme_index, state="normal" if themes else "disabled")
        self.apply_theme()
        return True

    def remove_custom_theme(self, index):
        remaining = self.custom_themes[:index] + self.custom_themes[index + 1:]
        active = self.custom_index
        if index < active:
            active -= 1
        active = min(active, len(remaining) - 1)
        mode = self.theme_var.get()
        if active < 0 and mode == "custom":
            mode = "system"
        return self.save_theme_library(remaining, active, mode)

    def manage_themes(self):
        dialog = tk.Toplevel(self.root)
        dialog.title(self.text("Themes verwalten …"))
        dialog.transient(self.root)
        dialog.grab_set()
        panel = ttk.Frame(dialog, padding=12)
        panel.pack(fill="both", expand=True)
        rows = ttk.Frame(panel)
        rows.pack(fill="both", expand=True)

        def redraw():
            for child in rows.winfo_children():
                child.destroy()
            for index, entry in enumerate(self.custom_themes):
                row = ttk.Frame(rows)
                row.pack(fill="x")
                name = entry["name"]
                ttk.Button(row, text=name, command=lambda i=index: choose(i)).pack(side="left", fill="x", expand=True)
                ttk.Button(row, text="×", width=4, command=lambda i=index: remove(i)).pack(side="right")

        def choose(index):
            if self.save_theme_library(self.custom_themes, index, "custom"):
                dialog.destroy()

        def remove(index):
            if self.remove_custom_theme(index):
                redraw()

        def add():
            if self.load_theme():
                redraw()

        ttk.Button(panel, text=self.text("Design-JSON laden …"), command=add).pack(fill="x")
        redraw()

    def toggle_update_check(self):
        self.data["settings"]["auto_update_check"] = self.update_check_var.get()
        self.persist()

    def check_update(self, *, automatic=False):
        if getattr(self, "_checking_update", False):
            return
        self._checking_update = True
        result = queue.Queue()

        def request_update():
            try:
                request = Request(f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30",
                                  headers={"Accept": "application/vnd.github+json"})
                with urlopen(request, timeout=10) as response:
                    result.put((find_update(json.load(response)), None))
            except (OSError, ValueError, TypeError, AttributeError) as ex:
                result.put((None, str(ex)))

        def poll_update():
            try:
                update, error = result.get_nowait()
            except queue.Empty:
                self.root.after(100, poll_update)
                return
            self._checking_update = False
            if automatic and (error or not update):
                return
            if error:
                messagebox.showerror(self.text("Updateprüfung fehlgeschlagen"), error, parent=self.root)
            elif not update:
                messagebox.showinfo(self.text("Nach Updates suchen"), self.text("Version {version}. Kein Update gefunden.").format(version=VERSION), parent=self.root)
            elif messagebox.askyesno(self.text("Update verfügbar"), self.text("Version {version} herunterladen?").format(version=update[0])):
                webbrowser.open(update[1])

        threading.Thread(target=request_update, daemon=True).start()
        self.root.after(100, poll_update)

    # ---- Hilfen
    def selected_id(self):
        sel = self.tv.selection()
        return sel[0] if sel else None

    def get_pl(self, pid):
        for p in self.data["playlists"]:
            if p["id"] == pid:
                return p
        return None

    def current(self):
        pid = self.selected_id()
        return self.get_pl(pid) if pid else None

    def need_selection(self):
        pl = self.current()
        if not pl:
            messagebox.showinfo(self.text("Hinweis"), self.text("Bitte zuerst links eine Playlist auswählen."))
        return pl

    def persist(self):
        try:
            save_data(self.data)
        except Exception as ex:
            messagebox.showerror(self.text("Speichern fehlgeschlagen"), str(ex))

    def set_busy(self, busy):
        self.busy = busy
        for b in self.buttons:
            b.state(["disabled"] if busy else ["!disabled"])

    # ---- Anzeige
    def refresh_playlists(self, select=None):
        sel = select or self.selected_id()
        self.tv.delete(*self.tv.get_children())
        for pl in self.data["playlists"]:
            last = pl["scans"][-1] if pl["scans"] else None
            if last:
                neu = "–" if last["first"] else f"+{len(last['new'])}"
                vals = (pl["name"], len(pl["links"]), last["time"][:16], neu)
            else:
                vals = (pl["name"], "–", self.text("noch nie"), "–")
            self.tv.insert("", "end", iid=pl["id"], values=(*vals, len(pl.get("pending", []))))
        if sel and self.tv.exists(sel):
            self.tv.selection_set(sel)
        else:
            self.refresh_pending()

    def refresh_pending(self):
        self.ct.delete(*self.ct.get_children())
        self.item_info.clear()
        pl = self.current()
        if not pl:
            self.chron_label.config(text=self.text("Chronik"))
            return
        self.chron_label.config(text=f"{self.text('Noch nicht exportiert')} – {pl['name']}")
        for link in pl.get("pending", []):
            url = video_url(link["id"])
            iid = self.ct.insert("", "end", text=f"{link['title'] or link['id']}  —  {url}")
            self.item_info[iid] = ("link", url)

    def open_link(self, _event):
        sel = self.ct.selection()
        if sel and self.item_info.get(sel[0], (None,))[0] == "link":
            webbrowser.open(self.item_info[sel[0]][1])

    # ---- Playlisten verwalten
    def read_clipboard_url(self):
        try:
            url = self.root.clipboard_get().strip()
        except tk.TclError:
            return ""
        return url if playlist_id_from_url(url) else ""

    def set_clipboard_mode(self):
        mode = self.clipboard_mode.get()
        self.data["settings"]["clipboard_mode"] = mode
        if mode == "off":
            self.clipboard_playlists.clear()
        self.persist()

    def watch_clipboard(self):
        self.root.after(800, self.watch_clipboard)
        if self.selected_theme_mode() == "system" and self.resolved_theme_mode != system_theme():
            self.apply_theme()

        mode = self.data["settings"].get("clipboard_mode", "ask")
        if mode == "off":
            return
        url = self.read_clipboard_url()
        if url != self.clipboard_url:
            self.clipboard_url = url
            pid = playlist_id_from_url(url)
            if pid and not self.get_pl(pid):
                self.clipboard_playlists[pid] = url

        if self.busy or self.adding_playlist or self.root.grab_current():
            return
        if self.clipboard_playlists:
            pid = next(iter(self.clipboard_playlists))
            url = self.clipboard_playlists.pop(pid)
            if self.get_pl(pid):
                return
            if mode == "auto":
                self.save_playlist(pid, "")
                self.start_scan([pid])
            else:
                self.root.deiconify()
                self.root.lift()
                self.add_playlist(url, foreground=True)

    def add_playlist(self, initial_url=None, *, foreground=False):
        if self.busy or self.adding_playlist:
            return
        if initial_url is None:
            initial_url = self.read_clipboard_url()
            self.clipboard_url = initial_url
        self.adding_playlist = True
        try:
            self.prompt_for_playlist(initial_url, foreground=foreground)
        finally:
            self.adding_playlist = False

    def prompt_for_playlist(self, initial_url, *, foreground=False):
        dlg = AddDialog(self.root, self.text, self.theme_colors, self.theme_is_dark, initial_url, foreground=foreground)
        if not dlg.result:
            return
        url, name = dlg.result
        pid = playlist_id_from_url(url)
        if not pid:
            messagebox.showerror(self.text("Ungültiger Link"), self.text("Im Link wurde keine Playlist-ID (list=…) gefunden."))
            return
        if self.get_pl(pid):
            messagebox.showinfo(self.text("Schon vorhanden"), self.text("Diese Playlist ist bereits im Archiv."))
            self.tv.selection_set(pid)
            return
        self.save_playlist(pid, name)
        if messagebox.askyesno(self.text("Scannen?"), self.text("Playlist jetzt direkt scannen?"), parent=self.root):
            self.start_scan([pid])

    def save_playlist(self, pid, name):
        self.data["playlists"].append({
            "id": pid,
            "name": name or "Neue Playlist",
            "auto_name": not name,
            "url": f"https://www.youtube.com/playlist?list={pid}",
            "links": [],
            "scans": [],
            "pending": [],
        })
        self.persist()
        self.refresh_playlists(select=pid)

    def rename_playlist(self):
        pl = self.need_selection()
        if not pl:
            return
        new = simpledialog.askstring(self.text("Umbenennen"), self.text("Neuer Name:"), initialvalue=pl["name"], parent=self.root)
        if new and new.strip():
            pl["name"] = new.strip()
            pl["auto_name"] = False
            self.persist()
            self.refresh_playlists(select=pl["id"])
            self.refresh_pending()

    def delete_playlist(self):
        pl = self.need_selection()
        if not pl:
            return
        if messagebox.askyesno(self.text("Löschen"), self.text("„{name}“ wirklich löschen?").format(name=pl["name"])):
            self.data["playlists"] = [p for p in self.data["playlists"] if p["id"] != pl["id"]]
            self.persist()
            self.refresh_playlists(select="")

    # ---- Scannen
    def scan_selected(self):
        pl = self.need_selection()
        if pl:
            self.start_scan([pl["id"]])

    def scan_all(self):
        ids = [p["id"] for p in self.data["playlists"]]
        if not ids:
            messagebox.showinfo(self.text("Hinweis"), self.text("Es sind noch keine Playlisten vorhanden."))
            return
        self.start_scan(ids)

    def start_scan(self, ids):
        if self.busy:
            return
        if yt_dlp is None:
            messagebox.showerror(self.text("yt-dlp fehlt"), self.text("Bitte installieren:\n\npip install yt-dlp"))
            return
        jobs = [(p["id"], p["url"], p["name"]) for p in map(self.get_pl, ids) if p]
        self.errors = []
        self.new_total = 0
        self.set_busy(True)
        threading.Thread(target=self.worker, args=(jobs,), daemon=True).start()
        self.root.after(100, self.poll)

    def worker(self, jobs):
        for i, (pid, url, name) in enumerate(jobs, 1):
            self.q.put(("status", name, i, len(jobs)))
            try:
                title, entries = fetch_playlist(url)
                self.q.put(("ok", pid, title, entries))
            except Exception as ex:
                self.q.put(("err", pid, str(ex)))
        self.q.put(("done",))

    def poll(self):
        finished = False
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "status":
                    self.status.set(f"{msg[2]}/{msg[3]} · {self.text('Scannen')}: {msg[1]}")
                elif kind == "ok":
                    self.apply_scan(msg[1], msg[2], msg[3])
                elif kind == "err":
                    pl = self.get_pl(msg[1])
                    self.errors.append(f"{pl['name'] if pl else msg[1]}: {msg[2][:300]}")
                elif kind == "done":
                    finished = True
        except queue.Empty:
            pass
        if finished:
            self.set_busy(False)
            self.status.set(self.text("Scan abgeschlossen – {count} neue Links insgesamt.").format(count=self.new_total))
            if self.errors:
                messagebox.showwarning(self.text("Probleme beim Scan"), "\n\n".join(self.errors))
        else:
            self.root.after(100, self.poll)

    def apply_scan(self, pid, title, entries):
        pl = self.get_pl(pid)
        if not pl:
            return
        first = not pl["scans"]
        if not entries and pl["links"]:
            self.errors.append(f"{pl['name']}: {self.text('Probleme beim Scan')} (0 / {len(pl['links'])})")
            return
        old_ids = {l["id"] for l in pl["links"]}
        new_ids = {e["id"] for e in entries}
        new = [] if first else [e for e in entries if e["id"] not in old_ids]
        removed = 0 if first else len(old_ids - new_ids)
        self.new_total += len(new)
        if pl.get("auto_name") and title:
            pl["name"] = title
        pl["links"] = entries
        pending = {link["id"]: link for link in pl.get("pending", [])}
        pending.update((link["id"], link) for link in new)
        pl["pending"] = list(pending.values())
        pl["scans"] = [{
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "count": len(entries),
            "new": new,
            "removed": removed,
            "first": first,
        }]
        self.persist()
        self.refresh_playlists(select=pid)
        self.refresh_pending()

    # ---- Export
    def write_txt(self, default_name, links):
        path = filedialog.asksaveasfilename(
            initialdir=export_directory(),
            defaultextension=".txt", initialfile=default_name,
            filetypes=[(self.text(self.text("Textdatei")), "*.txt")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(video_url(l["id"]) for l in links) + "\n")
        except OSError as ex:
            messagebox.showerror(self.text("Export fehlgeschlagen"), str(ex))
            return False
        self.status.set(self.text("{count} Links exportiert: {path}").format(count=len(links), path=path))
        return True

    def export_all_links(self):
        pl = self.need_selection()
        if not pl:
            return
        if not pl["scans"]:
            messagebox.showinfo(self.text("Hinweis"), self.text("Diese Playlist wurde noch nicht gescannt."))
            return
        stamp = datetime.now().strftime("%Y-%m-%d")
        self.write_txt(f"{safe_filename(pl['name'])}_{stamp}.txt", pl["links"])

    def export_new_links(self):
        pl = self.need_selection()
        if not pl:
            return
        pending = pl.get("pending", [])
        if not pending:
            messagebox.showinfo(self.text("TXT-Export"), self.text("Diese Playlist hat keine unexportierten Links."))
            return
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        if not self.write_txt(f"{safe_filename(pl['name'])}_neu_{stamp}.txt", pending):
            return
        pl["pending"] = []
        try:
            save_data(self.data)
        except OSError as ex:
            pl["pending"] = pending
            messagebox.showerror(self.text("Exportstatus konnte nicht gespeichert werden"), str(ex))
            return
        self.refresh_playlists()
        self.refresh_pending()

    # ---- Einstellungen
    def toggle_auto(self):
        self.data["settings"]["auto_scan"] = bool(self.auto_var.get())
        self.persist()
        self.status.set(self.text("Automatischer Scan ist eingeschaltet." if self.auto_var.get()
                                  else "Automatischer Scan ist ausgeschaltet."))

    # ---- Archiv exportieren
    def write_archive(self, path, playlists):
        payload = {
            "format": ARCHIV_FORMAT,
            "version": 1,
            "exportiert": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "playlists": playlists,
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as ex:
            messagebox.showerror(self.text("Export fehlgeschlagen"), str(ex))
            return
        self.status.set(self.text("{count} Playlisten exportiert: {path}").format(count=len(playlists), path=path))

    def export_archive(self):
        if not self.data["playlists"]:
            messagebox.showinfo(self.text("Hinweis"), self.text("Es sind noch keine Playlisten vorhanden."))
            return
        path = filedialog.asksaveasfilename(
            initialdir=export_directory(),
            defaultextension=".json",
            initialfile=f"playlist_archiv_{datetime.now():%Y-%m-%d}.json",
            filetypes=[(self.text("Archiv (JSON)"), "*.json")])
        if path:
            self.write_archive(path, self.data["playlists"])

    def export_selected_archive(self):
        pl = self.need_selection()
        if not pl:
            return
        path = filedialog.asksaveasfilename(
            initialdir=export_directory(),
            defaultextension=".json",
            initialfile=f"{safe_filename(pl['name'])}_{datetime.now():%Y-%m-%d}.json",
            filetypes=[(self.text("Archiv (JSON)"), "*.json")])
        if path:
            self.write_archive(path, [pl])

    def export_all_txt(self):
        scanned = [p for p in self.data["playlists"] if p["scans"]]
        if not scanned:
            messagebox.showinfo(self.text("Hinweis"), self.text("Es gibt noch keine gescannte Playlist."))
            return
        folder = filedialog.askdirectory(initialdir=export_directory(),
                                         title=self.text("Ordner für die TXT-Dateien wählen"))
        if not folder:
            return
        stamp = datetime.now().strftime("%Y-%m-%d")
        used = set()
        try:
            for pl in scanned:
                base = safe_filename(pl["name"])
                if base.lower() in used:
                    base = f"{base}_{pl['id'][:8]}"
                used.add(base.lower())
                with open(Path(folder) / f"{base}_{stamp}.txt", "w", encoding="utf-8", newline="\n") as f:
                    f.write("\n".join(video_url(l["id"]) for l in pl["links"]) + "\n")
        except Exception as ex:
            messagebox.showerror(self.text("Export fehlgeschlagen"), str(ex))
            return
        skipped = len(self.data["playlists"]) - len(scanned)
        msg = self.text("{count} TXT-Dateien gespeichert: {path}").format(count=len(scanned), path=folder)
        if skipped:
            msg += "\n" + self.text("{count} Playlisten ohne Scan übersprungen.").format(count=skipped)
        self.status.set(msg.replace("\n", " "))
        messagebox.showinfo(self.text("Export fertig"), msg)

    # ---- Archiv importieren
    def import_archive(self):
        if self.busy:
            messagebox.showinfo(self.text("Hinweis"), self.text("Bitte warten, bis der laufende Scan fertig ist."))
            return
        path = filedialog.askopenfilename(
            initialdir=export_directory(), title=self.text("Archiv-Datei wählen"),
            filetypes=[(self.text("Archiv (JSON)"), "*.json"), (self.text("Alle Dateien"), "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception as ex:
            messagebox.showerror(self.text("Import fehlgeschlagen"), self.text("Datei konnte nicht gelesen werden.") + "\n" + str(ex))
            return
        if not isinstance(raw, dict) or not isinstance(raw.get("playlists"), list):
            messagebox.showerror(self.text("Import fehlgeschlagen"), self.text("Das ist keine gültige Archiv-Datei."))
            return
        incoming = [x for x in map(clean_playlist, raw["playlists"]) if x]
        if not incoming:
            messagebox.showinfo(self.text("Import"), self.text("In der Datei wurden keine gültigen Playlisten gefunden."))
            return

        existing = {p["id"]: p for p in self.data["playlists"]}
        conflicts = [p for p in incoming if p["id"] in existing]
        overwrite = False
        if conflicts:
            ans = messagebox.askyesnocancel(
                self.text("Schon vorhandene Playlisten"),
                self.text("{conflicts} von {total} Playlisten sind schon vorhanden.\n\n"
                          "Ja: Nur durch neuere Daten ersetzen.\n"
                          "Nein: Nur neue Playlisten hinzufügen.\n"
                          "Abbrechen: Nichts importieren.").format(conflicts=len(conflicts), total=len(incoming)))
            if ans is None:
                return
            overwrite = ans

        if DATA_FILE.exists():  # Sicherung des bisherigen Archivs
            try:
                shutil.copy2(DATA_FILE, DATA_FILE.with_suffix(".vor-import.json"))
            except Exception:
                pass

        added = replaced = kept = 0
        for p in incoming:
            old = existing.get(p["id"])
            if old is None:
                self.data["playlists"].append(p)
                added += 1
            elif overwrite and last_scan_time(p) > last_scan_time(old):
                self.data["playlists"][self.data["playlists"].index(old)] = p
                replaced += 1
            else:
                kept += 1
        self.persist()
        self.refresh_playlists(select=incoming[0]["id"])
        msg = self.text("{added} hinzugefügt, {replaced} ersetzt, {kept} unverändert.").format(added=added, replaced=replaced, kept=kept)
        self.status.set(self.text("Import") + ": " + msg)
        messagebox.showinfo(self.text("Import fertig"), msg)


def valid_colors(value):
    if not isinstance(value, dict):
        return {}
    return {key: color for key, color in value.items()
            if key in THEMES["dark"] and isinstance(color, str)
            and re.fullmatch(r"#[0-9a-fA-F]{6}", color)}


def validate_theme(value):
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        raise ValueError("Diese Theme-Version wird nicht unterstützt.")
    if value.get("mode") not in ("light", "dark", "system"):
        raise ValueError("Der Theme-Modus ist ungültig.")
    keys = {*THEMES["dark"], "onPrimary", "statusBar", "onStatusBar", "navigationBar", "onNavigationBar"}
    palettes = value.get("palettes")
    if not isinstance(palettes, dict):
        raise ValueError("Die Theme-Paletten fehlen.")
    result = {"version": 1, "mode": value["mode"], "palettes": {}}
    if isinstance(value.get("name"), str) and value["name"].strip():
        result["name"] = value["name"].strip()[:60]
    if "gradients" in value:
        result["gradients"] = validate_gradients(value["gradients"])
    for mode in ("light", "dark"):
        palette = palettes.get(mode)
        if not isinstance(palette, dict):
            raise ValueError(f"Die Palette „{mode}“ fehlt.")
        colors = {key: palette.get(key) for key in keys}
        if not all(isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color)
                   for color in colors.values()):
            raise ValueError(f"Die Palette „{mode}“ braucht gültige Farben im Format #RRGGBB.")
        result["palettes"][mode] = colors
    return result


def validate_gradients(gradients):
    if not isinstance(gradients, dict):
        raise ValueError("Die Verläufe sind ungültig.")
    valid = {}
    for mode in ("light", "dark"):
        if mode not in gradients:
            continue
        value = gradients[mode]
        if not isinstance(value, dict) or type(value.get("angle")) is not int or not 0 <= value["angle"] < 360:
            raise ValueError("Der Verlaufswinkel muss zwischen 0 und 359 liegen.")
        stops = value.get("stops")
        if not isinstance(stops, list) or not 2 <= len(stops) <= 5:
            raise ValueError("Der Verlauf braucht zwei bis fünf Farbstopps.")
        previous = -1
        for stop in stops:
            if (not isinstance(stop, dict) or type(stop.get("at")) is not int
                    or not previous < stop["at"] <= 100 or not isinstance(stop.get("color"), str)
                    or not re.fullmatch(r"#[0-9a-fA-F]{6}", stop["color"])):
                raise ValueError("Ein Verlaufsstopp ist ungültig.")
            previous = stop["at"]
        if stops[0]["at"] != 0 or stops[-1]["at"] != 100:
            raise ValueError("Der Verlauf beginnt bei 0 und endet bei 100.")
        valid[mode] = {"angle": value["angle"], "stops": [{"at": s["at"], "color": s["color"].lower()} for s in stops]}
    return valid


def load_theme_library(settings):
    saved = settings.get("custom_themes")
    if not isinstance(saved, list):
        saved = [{"name": "Eigenes Design", "colors": settings.get("custom_theme"),
                  "document": settings.get("custom_theme_document")}]
    themes = []
    for item in saved:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        colors = valid_colors(item.get("colors"))
        try:
            document = validate_theme(item.get("document"))
        except ValueError:
            document = None
        if colors or document:
            themes.append({"name": name[:60] if isinstance(name, str) and name else "Eigenes Design",
                           "colors": colors, "document": document})
    index = settings.get("custom_index")
    if type(index) is not int:
        index = 0
    return themes, min(max(0, index), len(themes) - 1)


def gradient_ppm(gradient, width, height):
    stops = [(stop["at"], bytes.fromhex(stop["color"][1:])) for stop in gradient["stops"]]
    lookup = []
    for (start, first), (end, last) in zip(stops, stops[1:]):
        for position in range(start, end):
            weight = (position - start) / (end - start)
            lookup.append(bytes(round(a + (b - a) * weight) for a, b in zip(first, last)))
    lookup.append(stops[-1][1])
    angle = math.radians(gradient["angle"])
    dx, dy = math.sin(angle), -math.cos(angle)
    span = abs((width - 1) * dx) + abs((height - 1) * dy) or 1
    x_values = [(x - (width - 1) / 2) * dx * 100 / span for x in range(width)]
    data = bytearray(f"P6\n{width} {height}\n255\n".encode("ascii"))
    for y in range(height):
        offset = 50 + (y - (height - 1) / 2) * dy * 100 / span
        data.extend(b"".join(lookup[min(100, max(0, round(x + offset)))] for x in x_values))
    return bytes(data)


def find_update(releases):
    latest = tuple(map(int, VERSION.split(".")))
    update = None
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name", "")
        if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
            continue
        version = tuple(map(int, tag[1:].split(".")))
        if version <= latest:
            continue
        name = f"YT-Playlist-Archive-{tag[1:]}.exe"
        url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{name}"
        if any(asset.get("name") == name and asset.get("browser_download_url") == url
               for asset in release.get("assets", [])):
            latest, update = version, (tag, url)
    return update


def main():
    if "--self-test" in sys.argv:
        icon = Path(__file__).with_name("playlist_archiv.ico")
        codes = {"de", "en", "zh-CN", "hi", "es", "ar", "fr", "bn", "pt", "id"}
        return 0 if codes <= LANGUAGES.keys() and icon.is_file() and yt_dlp is not None else 1

    if sys.platform == "win32":
        try:
            from ctypes import windll
            windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kriz.YTPlaylistArchiv")
            windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    if yt_dlp is None:
        messagebox.showwarning(
            "yt-dlp fehlt",
            "yt-dlp ist nicht installiert.\n\nBitte in der Eingabeaufforderung ausführen:\n"
            "pip install yt-dlp\n\nDanach das Programm neu starten.")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    raise SystemExit(main())
