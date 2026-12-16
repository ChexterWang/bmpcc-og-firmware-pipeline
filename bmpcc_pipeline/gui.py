"""Easy-to-use Tkinter front-end for the BMPCC OG firmware patcher."""

import hashlib
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from . import gui_text, settings
from .gui_patchfield import PatchField
from .gui_text import t
from .patcher import CameraSetup, inspect
from .patches import build_selected, get_patch


def _is_writable_dir(path):
    try:
        probe = os.path.join(path, ".bmpcc_write_test")
        with open(probe, "w"):
            pass
        os.remove(probe)
        return True
    except OSError:
        return False


def find_camerasetup(preferred_dir=None):
    cands = []
    if preferred_dir:
        cands.append(os.path.join(preferred_dir, "CameraSetup.exe"))
    cands += [
        r"C:\Program Files\Blackmagic Design\Blackmagic Camera Setup\CameraSetup.exe",
        r"C:\Program Files (x86)\Blackmagic Design\Blackmagic Camera Setup\CameraSetup.exe",
    ]
    for root in (os.path.dirname(sys.executable), os.getcwd()):
        cands.append(os.path.join(root, "CameraSetup.exe"))
    return next((c for c in cands if os.path.isfile(c)), "")


def find_stock_source(folder, chosen=""):
    """The stock firmware to flash back: the backup next to CameraSetup.exe, else
    the image chosen in step 1.  Only a file whose SHA-256 is the known stock
    image counts; returns its path, or "" when there is none."""
    for path in (os.path.join(folder, "data-bd73.stock.bin"), chosen):
        if path and os.path.isfile(path):
            try:
                with open(path, "rb") as f:
                    if inspect(f.read())["stock"]:
                        return os.path.abspath(path)
            except OSError:
                pass
    return ""


DEFAULT_PATCHES = ("fix-time-adjust", "rtc-year-base", "dng-native-res")

# Default split of the two-column window, in percent: the left column of the window, and the
# description pane of the right column (the log gets the rest).  Both sashes can be dragged.
COL_LEFT = 42
ROW_DESC = 51

# Log colours: success green, note amber, error red, section headings blue.
LOG_TAGS = {
    "ok": {"foreground": "#1a7f37"},
    "warn": {"foreground": "#9a6700"},
    "err": {"foreground": "#cf222e", "font": ("Consolas", 9, "bold")},
    "head": {"foreground": "#0969da", "font": ("Consolas", 9, "bold")},
}
_OK_LINE = re.compile(r"\s*(wrote|staged|launched|restored|backed up)")


def log_tag(line):
    """The colour tag for one log line ('' for a plain line)."""
    if line.startswith("ERROR"):
        return "err"
    if re.match(r"\s*note:", line, re.IGNORECASE):
        return "warn"
    if _OK_LINE.match(line) or "digest_ok=True" in line or "digest_ok: True" in line:  # noqa
        return "ok"
    if line[:1].isupper():
        return "head"
    return ""


class _Tooltip:
    """A small hover hint (``text`` is a callable so it follows the language)."""

    def __init__(self, widget, text):
        self.widget, self.text, self.tip, self.job = widget, text, None, None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e):
        self._hide()
        self.job = self.widget.after(500, self._show)

    def _show(self):
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text(), justify="left", background="#ffffe0", relief="solid",
                 borderwidth=1, font=("Segoe UI", 9), padx=6, pady=3, wraplength=420).pack()

    def _hide(self, _e=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def _names(keys, view="detailed"):
    return ", ".join(get_patch(k).display_name(gui_text.LANG, view) for k in keys)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        saved = settings.load()          # language and view of the last run
        gui_text.set_lang(saved["lang"])
        self.view = saved["view"]
        self.geometry("1280x720")
        self.minsize(1100, 680)
        self.q = queue.Queue()

        self.stock_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.cs_var = tk.StringVar()
        self.force_var = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value=t("status_ready"))
        self._i18n = []        # (widget, option, key): retexted when the language changes
        self._built = None     # what the last build was made from (see _stage)

        self._build_ui()
        self.apply_lang()
        for key in DEFAULT_PATCHES:  # the daily combination; untick what you do not want
            self.field.sel.set_selected(key, True)
        self.field.refresh(structural=True)
        self.after(100, self._poll)
        self.after(50, self._set_sashes)

    # ------------------------------------------------------------------ UI
    def _reg(self, widget, key, option="text"):
        self._i18n.append((widget, option, key))
        widget.configure(**{option: t(key)})
        return widget

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        # the status bar is packed first so a short window never cuts it off
        ttk.Label(self, textvariable=self.status, anchor="w",
                  relief="sunken").pack(fill="x", side="bottom")
        root = ttk.Frame(self, padding=(10, 6, 10, 4))
        root.pack(fill="both", expand=True)

        # title, subtitle and the language links on one line
        head = ttk.Frame(root)
        head.pack(fill="x")
        self.langbar = tk.Frame(head)
        self.langbar.pack(side="right")
        self._reg(ttk.Label(head, font=("Segoe UI", 14, "bold")), "app_title").pack(side="left")
        self._reg(ttk.Label(head, foreground="#444"), "subtitle").pack(
            side="left", padx=(12, 0), anchor="s")
        warn = tk.Label(root, bg="#fff4ce", fg="#6b4e00", justify="left", anchor="w",
                        padx=10, pady=3, font=("Segoe UI", 9), wraplength=1200)
        self._reg(warn, "disclaimer").pack(fill="x", pady=(4, 6))
        warn.bind("<Configure>", lambda e: warn.configure(wraplength=max(e.width - 24, 200)))

        # two columns on a draggable sash: steps 1 to 4 on the left; the description of the
        # focused patch above the log on the right
        self.cols = ttk.PanedWindow(root, orient="horizontal")
        self.cols.pack(fill="both", expand=True)
        left = ttk.Frame(self.cols)
        right = ttk.Frame(self.cols)
        self.cols.add(left, weight=COL_LEFT)
        self.cols.add(right, weight=100 - COL_LEFT)
        self.rows = ttk.PanedWindow(right, orient="vertical")
        self.rows.pack(fill="both", expand=True, padx=(6, 0))
        desc = self._reg(ttk.LabelFrame(self.rows), "desc_title")
        logf = self._reg(ttk.LabelFrame(self.rows), "sec_log")
        self.rows.add(desc, weight=ROW_DESC)
        self.rows.add(logf, weight=100 - ROW_DESC)

        # left column: 1 on top; 4 and 3 are packed from the bottom so a short window
        # squeezes the patch list, not the flash buttons
        lf = self._reg(ttk.LabelFrame(left), "sec_stock")
        lf.pack(side="top", fill="x", pady=(0, 6))
        row = ttk.Frame(lf)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Entry(row, textvariable=self.stock_var).pack(side="left", fill="x", expand=True)
        hint = ttk.Label(row, text="?", width=2, anchor="center", relief="solid",
                         cursor="question_arrow")
        hint.pack(side="left", padx=(6, 0))
        _Tooltip(hint, lambda: t("stock_hint"))
        self._reg(ttk.Button(row, command=self._browse_stock), "browse").pack(
            side="left", padx=(6, 0))

        # 4 flash: path, the checkbox on its own row, then the buttons
        lf = self._reg(ttk.LabelFrame(left), "sec_flash")
        lf.pack(side="bottom", fill="x")
        row = ttk.Frame(lf)
        row.pack(fill="x", padx=8, pady=(6, 0))
        self._reg(ttk.Label(row), "camsetup_label").pack(side="left")
        ttk.Entry(row, textvariable=self.cs_var).pack(side="left", fill="x", expand=True, padx=8)
        self._reg(ttk.Button(row, command=self._browse_cs), "browse").pack(side="left")
        self._reg(ttk.Button(row, command=self._detect_cs), "detect").pack(
            side="left", padx=(6, 0))
        # a Checkbutton cannot wrap: it shows the long text while the column is wide enough
        # and falls back to a short line (the long text is always its tooltip)
        self.allow_row = ttk.Frame(lf)
        self.allow_row.pack(fill="x", padx=8, pady=(4, 0))
        self.allow = ttk.Checkbutton(self.allow_row, variable=self.force_var)
        self.allow.pack(side="left")
        _Tooltip(self.allow, lambda: t("allow_same_version"))
        self.allow_row.bind("<Configure>", lambda e: self._fit_allow())
        row = ttk.Frame(lf)
        row.pack(fill="x", padx=8, pady=6)
        self._reg(ttk.Button(row, command=self._stage), "stage_launch").pack(side="left")
        self._reg(ttk.Button(row, command=self._flash_stock), "flash_stock").pack(
            side="left", padx=6)
        self._reg(ttk.Button(row, command=self._restore_cs), "restore_exe").pack(side="left")

        # 3 output and build (path on the first row, buttons on the second)
        lf = self._reg(ttk.LabelFrame(left), "sec_output")
        lf.pack(side="bottom", fill="x", pady=6)
        row = ttk.Frame(lf)
        row.pack(fill="x", padx=8, pady=(6, 0))
        ttk.Entry(row, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        self._reg(ttk.Button(row, command=self._browse_out), "save_as").pack(
            side="left", padx=(6, 0))
        row = ttk.Frame(lf)
        row.pack(fill="x", padx=8, pady=6)
        self.build_btn = self._reg(ttk.Button(row, command=self._build), "build")
        self.build_btn.pack(side="left")
        self._reg(ttk.Button(row, command=self._verify), "verify").pack(side="left", padx=6)
        self.why = ttk.Label(row, foreground="#777")
        self.why.pack(side="left", padx=4)

        # 2 patches (takes what is left), with "Simple | Detailed" on the title line
        wrap = ttk.Frame(left)
        wrap.pack(side="top", fill="both", expand=True)
        lf = self._reg(ttk.LabelFrame(wrap), "sec_patches")
        lf.pack(fill="both", expand=True)
        self.field = PatchField(lf, detail_parent=desc, on_change=self._on_selection,
                                view=self.view)
        self.field.pack(fill="both", expand=True)
        self.viewbar = tk.Frame(wrap)   # same look as the language links
        self.viewbar.place(relx=1.0, x=-14, y=-3, anchor="ne")

        # log: a header line (hint and Clear), then the coloured text
        head = ttk.Frame(logf)
        head.pack(fill="x", padx=8, pady=(4, 0))
        self._reg(ttk.Label(head, foreground="#666", font=("Segoe UI", 8)), "log_hint").pack(
            side="left")
        self._reg(ttk.Button(head, command=self._clear_log, width=8), "log_clear").pack(
            side="right")
        body = ttk.Frame(logf)
        body.pack(fill="both", expand=True)
        self.log = tk.Text(body, height=4, width=30, wrap="word", state="disabled",
                           font=("Consolas", 9), bg="#fbfbf8", relief="solid", borderwidth=1)
        for tag, opts in LOG_TAGS.items():
            self.log.tag_configure(tag, **opts)
        sb = ttk.Scrollbar(body, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(4, 8))
        sb.pack(side="right", fill="y", padx=(0, 8), pady=(4, 8))

    def _fit_allow(self):
        """Long checkbox text when it fits the row, the short line when it does not."""
        full = t("allow_same_version")
        need = tkfont.nametofont("TkDefaultFont").measure(full) + 36   # box and padding
        self.allow.configure(text=full if self.allow_row.winfo_width() >= need
                             else t("allow_same_version_short"))

    def _set_sashes(self, tries=20):
        """Put the sashes at the default split once the window has its real size (the
        position cannot be set before the panes are mapped)."""
        self.update_idletasks()
        w, h = self.cols.winfo_width(), self.rows.winfo_height()
        if (w < 200 or h < 200) and tries:
            self.after(50, lambda: self._set_sashes(tries - 1))
            return
        self.cols.sashpos(0, int(w * COL_LEFT / 100))
        self.rows.sashpos(0, int(h * ROW_DESC / 100))

    # ------------------------------------------------------------ language
    def set_lang(self, code):
        gui_text.set_lang(code)
        self.apply_lang()
        self.field.refresh(structural=True)
        self._remember()

    def set_view(self, view):
        self.view = view
        self.field.set_view(view)
        self._draw_links(self.viewbar, gui_text.VIEW_NAMES, view, self.set_view)
        self._remember()

    def _remember(self):
        settings.save({"lang": gui_text.LANG, "view": self.view})

    def _draw_links(self, bar, names, current, on_click):
        """``A | B`` on a title line: the current one bold, the others links."""
        for w in bar.winfo_children():
            w.destroy()
        bg = ttk.Style(self).lookup("TFrame", "background") or self.cget("bg")
        bar.configure(bg=bg)
        for i, (code, name) in enumerate(names):
            if i:
                tk.Label(bar, text="|", bg=bg, fg="#666").pack(side="left", padx=4)
            if code == current:
                tk.Label(bar, text=name, bg=bg, font=("Segoe UI", 9, "bold")).pack(side="left")
            else:
                lk = tk.Label(bar, text=name, bg=bg, fg="#0a56c2", cursor="hand2",
                              font=("Segoe UI", 9, "underline"))
                lk.pack(side="left")
                lk.bind("<Button-1>", lambda e, c=code: on_click(c))

    def apply_lang(self):
        self.title(t("app_title"))
        for widget, option, key in self._i18n:
            widget.configure(**{option: t(key)})
        self._draw_links(self.langbar, gui_text.LANG_NAMES, gui_text.LANG, self.set_lang)
        self._draw_links(self.viewbar, gui_text.VIEW_NAMES, self.view, self.set_view)
        self._fit_allow()

    def _on_selection(self, ev):
        self.build_btn.configure(state="normal" if ev.can_build else "disabled")
        self.why.configure(text="" if ev.can_build else t("fix_errors"))

    # ------------------------------------------------------------- helpers
    def _browse_stock(self):
        p = filedialog.askopenfilename(
            title=t("dlg_select_stock"),
            filetypes=[(t("ft_firmware"), "*.bin"), (t("ft_all"), "*.*")])
        if not p:
            return
        self.stock_var.set(p)
        if not self.out_var.get():
            self.out_var.set(os.path.splitext(p)[0] + "-patched.bin")
        sibling = os.path.join(os.path.dirname(os.path.abspath(p)),
                               "CameraSetup.exe")
        if os.path.isfile(sibling):
            self.cs_var.set(sibling)
        if not self.cs_var.get():
            self._detect_cs()

    def _browse_out(self):
        p = filedialog.asksaveasfilename(
            title=t("dlg_save_image"), defaultextension=".bin",
            filetypes=[(t("ft_firmware"), "*.bin")],
            initialfile="data-bd73-patched.bin")
        if p:
            self.out_var.set(p)

    def _browse_cs(self):
        p = filedialog.askopenfilename(
            title=t("dlg_select_camsetup"),
            filetypes=[(t("ft_camsetup"), "CameraSetup.exe"), (t("ft_all"), "*.*")])
        if p:
            self.cs_var.set(p)

    def _detect_cs(self):
        found = find_camerasetup(
            os.path.dirname(self.stock_var.get()) if self.stock_var.get() else None)
        if found:
            self.cs_var.set(found)
            self._log(f"Detected updater: {found}")
        else:
            messagebox.showwarning(t("err_not_found_title"), t("err_not_found"))

    def _log(self, msg):
        self.q.put(("log", msg))

    def _set_status(self, s):
        self.q.put(("status", s))

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.log.configure(state="normal")
                    self.log.insert("end", val + "\n", log_tag(val))
                    self.log.see("end")
                    self.log.configure(state="disabled")
                elif kind == "status":
                    self.status.set(val)
                elif kind in ("info", "error"):  # dialogs must open on the main thread
                    show = messagebox.showinfo if kind == "info" else messagebox.showerror
                    self.after(0, lambda s=show, v=val: s(*v))
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _worker(self, fn):
        def run():
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - shown in the UI
                self._log(f"ERROR: {e}")
                self._set_status(t("status_failed"))
                self.q.put(("error", (t("dlg_failed_title"), str(e))))
        threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------- actions
    def _build(self):
        stock = self.stock_var.get().strip()
        out = self.out_var.get().strip()
        if not os.path.isfile(stock):
            messagebox.showerror(t("err_missing_stock_title"), t("err_missing_stock"))
            return
        ev = self.field.last
        if not ev.can_build:
            return
        if not out:
            out = os.path.splitext(stock)[0] + "-patched.bin"
            self.out_var.set(out)
        keys = list(ev.order)
        params = self.field.sel.customized_params()
        resync = list(ev.resync)
        notices = [i.text(gui_text.LANG) for i in ev.issues if i.level in ("warn", "notice")]
        self._set_status(t("status_building"))
        self._log("Building: " + " -> ".join(keys)
                  + (f"  {params}" if params else ""))

        def work():
            with open(stock, "rb") as f:
                data = f.read()
            rebuilt = build_selected(data, keys, params)
            with open(out, "wb") as f:
                f.write(rebuilt)
            info = inspect(rebuilt)
            self._log(f"  wrote {out} ({len(rebuilt)} bytes)")
            self._log(f"  sha256={hashlib.sha256(rebuilt).hexdigest()}")
            self._log(f"  version={info['version']}  digest_ok={info['digest_ok']}  "
                      f"sections_ok={info['sections_ok']}")
            for n in notices:
                self._log("  note: " + n)
            self._built = {"path": os.path.abspath(out), "resync": resync}
            self._set_status(t("built_ok"))
            self.q.put(("info", (t("dlg_built_title"),
                                 t("dlg_built_body", path=os.path.abspath(out)))))
        self._log("  (this can take a few seconds)")
        self._worker(work)

    def _verify(self):
        path = self.out_var.get().strip()
        if not os.path.isfile(path):
            messagebox.showerror(t("err_missing_image_title"), t("err_need_image"))
            return
        self._set_status(t("status_verifying"))

        def work():
            with open(path, "rb") as f:
                info = inspect(f.read())
            for k, v in info.items():
                self._log(f"  {k}: {v}")
            if not (info["digest_ok"] and info["sections_ok"]):
                raise RuntimeError("integrity verification failed")
            self._set_status(t("status_image_ok"))
        self._worker(work)

    def _resync_keys(self, patched):
        """Patches in the image about to be flashed that need a clock re-sync.

        Taken from the last build when it produced this file; otherwise from
        the current selection (an image picked from disk can't be inspected)."""
        if self._built and self._built["path"] == os.path.abspath(patched):
            return self._built["resync"]
        return list(self.field.last.resync)

    def _stage(self):
        cs = self.cs_var.get().strip()
        patched = self.out_var.get().strip()
        if not os.path.isfile(cs):
            messagebox.showerror(t("err_missing_updater_title"), t("err_need_updater"))
            return
        if not os.path.isfile(patched):
            messagebox.showerror(t("err_missing_image_title"), t("err_need_build"))
            return
        d = os.path.dirname(os.path.abspath(cs))
        if not _is_writable_dir(d):
            messagebox.showerror(t("err_not_writable_title"),
                                 t("err_not_writable", folder=d))
            return
        with open(patched, "rb") as f:
            info = inspect(f.read())
        if not (info["digest_ok"] and info["sections_ok"]):
            messagebox.showerror(t("err_refusing_title"), t("err_image_failed"))
            return
        if not messagebox.askyesno(t("dlg_flash_title"), t("dlg_flash_body")):
            return
        resync = self._resync_keys(patched)
        if resync and not messagebox.askyesno(
                t("dlg_resync_title"), t("dlg_resync_body", names=_names(resync, self.view))):
            return
        self._set_status(t("status_staging"))
        self._log("Staging patched image…")

        def work():
            target = os.path.join(d, "data-bd73.bin")
            backup = os.path.join(d, "data-bd73.stock.bin")
            if not os.path.exists(target):
                raise RuntimeError(f"{target} not found next to CameraSetup.exe")
            if not os.path.exists(backup):
                shutil.copy2(target, backup)
                self._log(f"  backed up stock -> {backup}")
            if self.force_var.get():
                res = CameraSetup.patch(cs)
                self._log(f"  CameraSetup force patch: {res}")
            shutil.copy2(patched, target)
            self._log(f"  staged {target}")
            subprocess.Popen([cs], cwd=d)
            self._log("  launched CameraSetup.exe")
            self._log("  Note: the updater may say 'failed' even when it worked; "
                      "verify by the camera's version/behaviour.")
            self._set_status(t("status_launched"))
        self._worker(work)

    def _flash_stock(self):
        """Put the stock firmware back and launch the updater (no build or Stage first)."""
        cs = self.cs_var.get().strip()
        if not os.path.isfile(cs):
            messagebox.showerror(t("err_missing_updater_title"), t("err_need_updater"))
            return
        d = os.path.dirname(os.path.abspath(cs))
        if not _is_writable_dir(d):
            messagebox.showerror(t("err_not_writable_title"),
                                 t("err_not_writable", folder=d))
            return
        source = find_stock_source(d, self.stock_var.get().strip())
        if not source:
            messagebox.showerror(t("err_no_stock_title"), t("err_no_stock"))
            return
        if not messagebox.askyesno(t("dlg_stock_title"), t("dlg_stock_body", source=source)):
            return
        self._set_status(t("status_staging"))
        self._log(f"Flashing stock firmware from {source}")
        force = self.force_var.get()  # read here: Tk variables belong to the main thread

        def work():
            target = os.path.join(d, "data-bd73.bin")
            if not (os.path.exists(target) and os.path.samefile(source, target)):
                shutil.copy2(source, target)
            self._log(f"  staged {target}")
            if force:
                res = CameraSetup.patch(cs)
                self._log(f"  CameraSetup force patch: {res}")
            subprocess.Popen([cs], cwd=d)
            self._log("  launched CameraSetup.exe")
            self._log("  Note: the updater may say 'failed' even when it worked; "
                      "verify by the camera's version/behaviour.")
            self._set_status(t("status_launched"))
        self._worker(work)

    def _restore_cs(self):
        cs = self.cs_var.get().strip()
        if not os.path.isfile(cs):
            messagebox.showerror(t("err_missing_updater_title"), t("err_need_updater"))
            return
        if not messagebox.askyesno(t("dlg_restore_exe_title"), t("dlg_restore_exe_body")):
            return
        self._set_status(t("status_restoring_exe"))

        def work():
            self._log("  " + CameraSetup.restore(cs))
            self._set_status(t("status_exe_restored"))
        self._worker(work)


def main():
    App().mainloop()
    return 0
