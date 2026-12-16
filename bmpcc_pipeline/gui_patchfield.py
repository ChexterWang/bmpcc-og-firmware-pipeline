"""The "Patches" block of the GUI: the tick list, then the messages and the equivalent
command line.  The description of the focused patch is drawn into ``detail_parent``,
which the window puts in its right column.

Layout follows ``task_gui-html-mock/mock-v6``.  All state lives in a
:class:`gui_model.PatchSelection`; this module only draws it and forwards clicks.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from . import gui_text, patches
from .gui_model import PatchSelection
from .gui_text import t

FONT = ("Segoe UI", 9)
FONT_B = ("Segoe UI", 9, "bold")
MONO = ("Consolas", 9)

BADGE = {  # kind -> (background, foreground)
    "verified": ("#dff0d8", "#2d6a2d"),
    "test": ("#e6e6e6", "#444444"),
    "experimental": ("#fdecc8", "#8a5a00"),
    "fix": ("#d9e8fb", "#0a4a9a"),
    "preference": ("#ece4f7", "#5a3a8a"),
    "compat": ("#d8f0ee", "#1f6b66"),
}
# message boxes (same colours as the mock): left stripe, background, text
LEVEL_STYLE = {
    "error": ("#d13438", "#fdecec", "#7a1417"),
    "warn": ("#e0a100", "#fff6d9", "#5c4300"),
    "notice": ("#1a6fd1", "#e8f1fd", "#123e73"),
    "info": ("#9e9a91", "#f4f3f1", "#444444"),
}
MSG_PAD = 3 + 2 * 8 + 4   # stripe, label padding on both sides, a little slack
FOCUS_BG = "#cfe0f7"


def _badge(parent, kind, text, bg=None):
    b, f = BADGE.get(kind, BADGE["test"])
    return tk.Label(parent, text=text, bg=b, fg=f, font=("Segoe UI", 8), padx=4, pady=0)


def ask_experimental(names):
    return messagebox.askyesno(t("dlg_exp_title"), t("dlg_exp_body", names=names))


def is_test(p):
    """Test and experimental patches: the ones only the Detailed view lists."""
    return p.category in ("test", "experimental")


class PatchField(ttk.Frame):
    def __init__(self, master, detail_parent, selection=None, on_change=None,
                 confirm_experimental=None, today=None, view="detailed"):
        super().__init__(master)
        self.detail_parent = detail_parent   # the description pane lives in the other column
        self.view = view       # "simple" | "detailed": only changes what is drawn
        self.sel = selection or PatchSelection()
        self.on_change = on_change
        self.confirm = confirm_experimental or ask_experimental
        self.today = today
        self.focus_key = "rtc-year-base"
        self._vars = {}        # checkbutton variables, rebuilt with the list
        self._entries = {}     # (key, pid) -> Entry
        self._build()
        cb, self.on_change = self.on_change, None   # the parent may not be built yet
        self.refresh(structural=True)
        self.on_change = cb

    # -- construction ----------------------------------------------------
    def _build(self):
        # the list takes whatever height the window leaves (the tail below keeps its size)
        self._split = left = ttk.Frame(self)
        self.canvas = tk.Canvas(left, bg="white", height=90, highlightthickness=1,
                                highlightbackground="#a0a0a0")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg="white")
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self._win, width=e.width))
        # The wheel event goes to the widget under the pointer (a row, a label), not to
        # the canvas, so bind it app-wide and decide here whether the pointer is over the list.
        self.bind_all("<MouseWheel>", self._wheel, add="+")

        right = ttk.Frame(self.detail_parent)
        right.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        self.detail = tk.Text(right, wrap="word", height=4, width=30, relief="solid",
                              borderwidth=1, font=FONT, padx=10, pady=6, cursor="arrow")
        dsb = ttk.Scrollbar(right, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dsb.set)
        dsb.pack(side="right", fill="y")
        self.detail.pack(side="left", fill="both", expand=True)
        self.detail.tag_configure("title", font=("Segoe UI", 11, "bold"))
        self.detail.tag_configure("code", font=MONO, foreground="#666666")
        self.detail.tag_configure("h", font=FONT_B, spacing1=10)
        self.detail.tag_configure("li", lmargin1=14, lmargin2=26)
        self.detail.tag_configure("mono", font=MONO)
        self.detail.tag_configure("dim", foreground="#666666")
        self.detail.tag_configure("gap", spacing1=4)
        self.detail.tag_configure("credit", font=("Segoe UI", 8), foreground="#666666",
                                  spacing1=14)
        for kind in ("verified", "test", "experimental"):
            bg, fg = BADGE[kind]
            self.detail.tag_configure("tag_" + kind, font=("Segoe UI", 8), background=bg,
                                      foreground=fg)
        self.detail.tag_configure("tag_action", font=("Segoe UI", 8), background="#d9e8fb",
                                  foreground="#0a3a7a")
        for kind in ("fix", "preference", "compat", "test", "experimental"):  # category tags
            bg, fg = BADGE[kind]
            self.detail.tag_configure("cat_" + kind, font=("Segoe UI", 8), background=bg,
                                      foreground=fg)

        self.summary = ttk.Label(self, foreground="#333333")
        # plain tk widgets would take the system grey, not the clam theme's: copy the ttk one
        self.bg = ttk.Style(self).lookup("TFrame", "background") or "#dcdad5"
        self.msgs = tk.Frame(self, bg=self.bg)
        self.msgs.bind("<Configure>", self._wrap_msgs)
        self.foot = ttk.Label(self, foreground="#555555")
        # Detailed only: "Equivalent CLI:", the command on one line (read-only), a Copy button
        self.cli_var = tk.StringVar()
        self.cli_row = ttk.Frame(self)
        self.cli_label = ttk.Label(self.cli_row, foreground="#555555")
        self.cli_label.pack(side="left")
        self.cli_copy = ttk.Button(self.cli_row, command=self._copy_cli, width=8)
        self.cli_copy.pack(side="right")
        self.cli_entry = ttk.Entry(self.cli_row, textvariable=self.cli_var, font=MONO,
                                   state="readonly")
        self.cli_entry.pack(side="left", fill="x", expand=True, padx=6)
        self._layout_tail()

    def _layout_tail(self):
        """Below the list, packed from the bottom up so a short window squeezes the list
        and never these: Simple shows only the warnings and one hint line; Detailed
        shows the apply order, all messages and the CLI line."""
        for w in (self._split, self.summary, self.msgs, self.foot, self.cli_row):
            w.pack_forget()
        if self.view == "simple":
            self.foot.pack(side="bottom", anchor="w", padx=10, pady=(4, 8))
            self.msgs.pack(side="bottom", fill="x", padx=10)
        else:
            self.cli_row.pack(side="bottom", fill="x", padx=10, pady=(4, 8))
            self.msgs.pack(side="bottom", fill="x", padx=10)
            self.summary.pack(side="bottom", anchor="w", padx=10, pady=(0, 2))
        self._split.pack(side="top", fill="both", expand=True, padx=8, pady=(8, 4))

    def _wrap_msgs(self, e):
        """Message labels wrap at the width of the column (it is draggable now)."""
        for box in self.msgs.winfo_children():
            for w in box.winfo_children():
                if isinstance(w, tk.Label):
                    w.configure(wraplength=max(e.width - MSG_PAD, 100))

    def _copy_cli(self):
        self.clipboard_clear()
        self.clipboard_append(self.cli_var.get())
        self.cli_copy.configure(text=t("cli_copied"))
        self.after(1200, lambda: self.cli_copy.configure(text=t("cli_copy")))

    def set_view(self, view):
        """Switch between the Simple and Detailed drawing; selection and focus stay."""
        if view not in ("simple", "detailed"):
            raise ValueError(f"unknown view {view!r}")
        self.view = view
        if view == "simple":
            # Simple lists only the daily patches: leaving the test group ticked would
            # build patches the view cannot show, so going to Simple unticks them
            for p in patches.PATCHES.values():
                if is_test(p):
                    self.sel.set_selected(p.key, False)
            if is_test(patches.get_patch(self.focus_key)):
                self.focus_key = next(p.key for p in patches.PATCHES.values()
                                      if not is_test(p))
        self._layout_tail()
        self.refresh(structural=True)

    # -- list -----------------------------------------------------------------
    def _wheel(self, e):
        """Scroll the patch list when the pointer is anywhere over it (rows included)."""
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except KeyError:  # pointer over a Tk-internal popup window
            return
        while w is not None and w is not self.canvas:
            w = w.master
        if w is None or self.canvas.yview() == (0.0, 1.0):  # elsewhere, or nothing to scroll
            return
        self.canvas.yview_scroll(-1 * (e.delta // 120), "units")

    def _rebuild_list(self):
        # Rebuilding shrinks the content for a moment and Tk snaps the view back to the
        # top; remember the pixel offset and put it back afterwards.
        offset = self.canvas.yview()[0] * max(self.inner.winfo_height(), 1)
        for w in self.inner.winfo_children():
            w.destroy()
        self._vars.clear()
        self._entries.clear()
        self._draw_groups()
        self.inner.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(offset / max(self.inner.winfo_height(), 1))

    def _draw_groups(self):

        def group(title_key, key_filter):
            rows = [p for p in patches.PATCHES.values() if key_filter(p)]
            if not rows:
                return
            tk.Label(self.inner, text=t(title_key), bg="#efeeea", fg="#555555",
                     font=FONT_B, anchor="w", padx=8, pady=3).pack(fill="x")
            for p in rows:
                self._row(p)

        group("group_common", lambda p: not is_test(p))
        if self.view == "detailed":  # Simple is for the daily patches only
            group("group_test", is_test)

    def _row(self, p):
        focus = p.key == self.focus_key
        bg = FOCUS_BG if focus else "white"
        row = tk.Frame(self.inner, bg=bg)
        row.pack(fill="x")
        var = tk.BooleanVar(value=p.key in self.sel.selected)
        self._vars[p.key] = var
        cb = tk.Checkbutton(row, variable=var, bg=bg, activebackground=bg,
                            command=lambda k=p.key: self._toggle(k))
        cb.pack(side="left", padx=(4, 0))
        if p.status:  # packed before the name so a long name is cut, never the badge
            _badge(row, p.status, t("status_" + p.status)).pack(side="right", padx=6)
        if self.view == "simple":  # plain title only; the CLI key is for the Detailed view
            name = tk.Label(row, text=p.display_name(gui_text.LANG, "simple"), bg=bg,
                            font=FONT_B, anchor="w")
            name.pack(side="left", fill="x", expand=True, pady=4)
            widgets = (row, name)
        else:
            name = tk.Label(row, text=p.tr("name", gui_text.LANG), bg=bg, font=FONT_B,
                            anchor="w")
            name.pack(side="left", fill="x", expand=True, pady=4)
            widgets = (row, name)
        for w in widgets:
            w.bind("<Button-1>", lambda e, k=p.key: self._focus(k))
        if self.view == "detailed" and p.key in self.sel.selected:
            for q in p.params:
                self._subrow(p, q, bg="#fafaf8" if not focus else "#dfe9f8")
        tk.Frame(self.inner, bg="#ecebe8", height=1).pack(fill="x")

    def _subrow(self, p, q, bg):
        row = tk.Frame(self.inner, bg=bg)
        row.pack(fill="x")
        tk.Label(row, text="└", bg=bg, fg="#999999", font=MONO).pack(side="left", padx=(26, 2))
        on = (p.key, q.id) in self.sel.custom
        var = tk.BooleanVar(value=on)
        label = q.label_zh if gui_text.LANG == "zh" and q.label_zh else q.label
        tk.Checkbutton(row, text=f"{t('customize')} {label}", variable=var, bg=bg,
                       activebackground=bg, font=FONT,
                       command=lambda k=p.key, i=q.id, v=var: self._custom(k, i, v.get())
                       ).pack(side="left")
        ent = tk.Entry(row, width=8, font=MONO,
                       state="normal" if on else "disabled")
        ent.insert(0, self.sel.value_of(p.key, q.id))
        if not on:
            ent.configure(state="disabled", disabledbackground="#ecebe8")
        ent.pack(side="left", padx=4, pady=3)
        ent.bind("<KeyRelease>", lambda e, k=p.key, i=q.id, w=ent: self._typed(k, i, w))
        self._entries[(p.key, q.id)] = ent
        if not on:
            tk.Label(row, text=t("is_default"), bg=bg, fg="#777777",
                     font=("Segoe UI", 8)).pack(side="left")

    # -- clicks ----------------------------------------------------------------------
    def _focus(self, key):
        self.focus_key = key
        self.refresh(structural=True)

    def _toggle(self, key):
        on = self._vars[key].get()
        patch = patches.get_patch(key)
        if on and patch.experimental:
            if not self.confirm(patch.display_name(gui_text.LANG, self.view)):
                self._vars[key].set(False)
                return
        self.sel.set_selected(key, on)
        self.focus_key = key
        self.refresh(structural=True)

    def _custom(self, key, pid, on):
        self.sel.set_custom(key, pid, on)
        self.focus_key = key
        self.refresh(structural=True)
        if on:
            self._entries[(key, pid)].focus_set()

    def _typed(self, key, pid, entry):
        self.sel.set_value(pid, entry.get())
        self.refresh(structural=False)

    # -- drawing ----------------------------------------------------------------------
    def refresh(self, structural=True):
        ev = self.sel.evaluate(self.today)
        if structural:
            self._rebuild_list()
            self._draw_detail()
        for (key, pid), ent in self._entries.items():
            bad = (key, pid) in ev.bad_params and str(ent.cget("state")) == "normal"
            ent.configure(bg="#ffd9d9" if bad else "white")
        self.summary.configure(
            text=(f"{t('apply_order')} {' → '.join(ev.order)}" if ev.order
                  else t("none_selected")))
        for w in self.msgs.winfo_children():
            w.destroy()
        # Simple shows only what needs attention (warnings, errors); the notices repeat what
        # the description pane and the Stage dialog already say
        shown = ("error", "warn") if self.view == "simple" else ("error", "warn", "notice")
        wrap = max(self.msgs.winfo_width() - MSG_PAD, 100)
        for i in ev.issues:
            if i.level not in shown:
                continue
            stripe, bg, fg = LEVEL_STYLE[i.level]
            box = tk.Frame(self.msgs, bg=bg)
            box.pack(fill="x", pady=2)
            tk.Frame(box, bg=stripe, width=3).pack(side="left", fill="y")
            tk.Label(box, text=i.text(gui_text.LANG), fg=fg, bg=bg, font=FONT, wraplength=wrap,
                     justify="left", anchor="w", padx=8, pady=2
                     ).pack(side="left", fill="x", expand=True)
        if not self.msgs.winfo_children():
            # a Tk frame that lost all its children keeps its last height: pin it flat
            self.msgs.configure(height=1)
        self.foot.configure(text=t("simple_footer"))
        self.cli_label.configure(text=t("cli_label"))
        self.cli_copy.configure(text=t("cli_copy"))
        self.cli_var.set(ev.cli)
        self.last = ev
        if self.on_change:
            self.on_change(ev)

    def _year_in_effect(self, p):
        """The year base to quote in a one-liner: the typed value if customized and valid."""
        for q in p.params:
            if q.id == "year_base":
                text = self.sel.value_of(p.key, q.id).strip()
                return text if text.isdigit() else str(q.default)
        return None

    def _draw_simple(self):
        lang = gui_text.LANG
        p = patches.get_patch(self.focus_key)
        d = p.to_dict()
        name, line, good = p.simple_text(lang, year=self._year_in_effect(p))
        w = self.detail
        w.configure(state="normal")
        w.delete("1.0", "end")

        def put(text, *tags):
            w.insert("end", text, tags)

        def bullets(items):
            for x in items:
                put("•  " + x + "\n", "li")

        put(name + "\n", "title")
        if p.status:
            put(" " + t("status_" + p.status) + " ", "tag_" + p.status)
        if any(s.code == "resync-clock" for s in p.side_effects):
            put("  ")
            put(" " + t("tag_resync") + " ", "tag_action")
        put("\n")
        put(line + "\n", "gap")
        after = p.simple_after(lang)
        if after:
            put(t("simple_after") + "\n", "h")
            bullets(after)
        if good:
            put(t("simple_good") + "\n", "h")
            bullets(good)
        if p.params:
            put(t("simple_setting") + "\n", "h")
            for q in d["params"]:
                on = (p.key, q["id"]) in self.sel.custom
                put(q["label"][lang], "h")
                put(": ")
                put(self.sel.value_of(p.key, q["id"]), "mono")
                put(f"  ({t('simple_customized') if on else t('simple_default')}; "
                    f"{t('simple_setting_hint')})\n", "dim")
        if d["credits"]:
            put(f"{t('h_credits')}: " + "; ".join(x[lang] for x in d["credits"]) + "\n",
                "credit")
        w.configure(state="disabled")
        w.yview_moveto(0)

    def _draw_detail(self):
        if self.view == "simple":
            return self._draw_simple()
        lang = gui_text.LANG
        p = patches.get_patch(self.focus_key)
        d = p.to_dict()
        w = self.detail
        w.configure(state="normal")
        w.delete("1.0", "end")

        def put(text, *tags):
            w.insert("end", text, tags)

        def heading(key):
            put(t(key) + "\n", "h")

        def bullets(items):
            for x in items:
                put("•  " + x + "\n", "li")

        put(d["name"][lang] + "  ", "title")
        put(d["key"], "code")  # the Experimental tag below already says it
        put("\n")
        # category and status tags, as in the mock (Simple shows the status tag only)
        put(" " + t("cat_" + d["category"]) + " ", "cat_" + d["category"])
        if p.status:
            put("  ")
            put(" " + t("status_" + p.status) + " ", "tag_" + p.status)
        put("\n", "gap")
        put(d["description"][lang] + "\n")
        heading("h_limits")
        bullets([x[lang] for x in d["limits"]])
        if d["side_effects"]:
            heading("h_after")
            bullets([s["text"][lang] for s in d["side_effects"]])
        if d["params"]:
            heading("h_options")
            for q in d["params"]:
                put(q["label"][lang], "h")
                put(": " + q["hint"][lang] + "\n")
                put(f"{t('opt_default')}: ", "dim")
                put(str(q["default"]), "mono")
                put(f"   {t('opt_flag')}: ", "dim")
                put(q["flag"] + "\n", "mono")
            put(t("opt_how") + "\n", "dim")
        heading("h_verified")
        put(d["verified"][lang] + "\n")
        if d["notes"]:
            heading("h_notes")
            bullets([x[lang] for x in d["notes"]])
        heading("h_writes")
        put(d["writes"][lang] + "\n")
        if d["credits"]:
            heading("h_credits")
            bullets([x[lang] for x in d["credits"]])
        w.configure(state="disabled")
        w.yview_moveto(0)
