"""Prototype window for the new Patches block (Stage 5.7).

Run:  python -m bmpcc_pipeline.gui_proto

Only the first four blocks are drawn and nothing is built, staged or flashed;
it exists to check that Tk can do what ``task_gui-html-mock/mock-v3`` shows.
The real window (``gui.py``) will embed :class:`gui_patchfield.PatchField`.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from . import gui_text
from .gui_patchfield import PatchField
from .gui_text import t


class Proto(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("900x860")
        try:
            ttk.Style(self).theme_use("clam")
        except tk.TclError:
            pass
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        self.title_lbl = ttk.Label(root, font=("Segoe UI", 18, "bold"))
        self.title_lbl.pack(anchor="w")
        self.sub_lbl = ttk.Label(root, foreground="#444444")
        self.sub_lbl.pack(anchor="w", pady=(0, 8))
        self.warn = tk.Label(root, bg="#fff4ce", fg="#6b4e00", justify="left", anchor="w",
                             padx=10, pady=6, font=("Segoe UI", 9), wraplength=840)
        self.warn.pack(fill="x", pady=(0, 10))

        # 1 stock, with the language links on the title line
        wrap = ttk.Frame(root)
        wrap.pack(fill="x", pady=4)
        self.lf1 = ttk.LabelFrame(wrap)
        self.lf1.pack(fill="x")
        row = ttk.Frame(self.lf1)
        row.pack(fill="x", padx=8, pady=8)
        self.stock_var = tk.StringVar(value=r"C:\bmpcc\CameraSetup-2.8.1\data-bd73.bin")
        ttk.Entry(row, textvariable=self.stock_var).pack(side="left", fill="x", expand=True)
        self.browse1 = ttk.Button(row, command=self._not_wired)
        self.browse1.pack(side="left", padx=(8, 0))
        self.stock_hint = ttk.Label(self.lf1, foreground="#666666", font=("Segoe UI", 8))
        self.stock_hint.pack(anchor="w", padx=10, pady=(0, 6))
        self.langbar = tk.Frame(wrap)
        self.langbar.place(relx=1.0, x=-14, y=-3, anchor="ne")

        # 2 patches
        self.lf2 = ttk.LabelFrame(root)
        self.lf2.pack(fill="both", expand=True, pady=4)
        self.field = PatchField(self.lf2, on_change=self._changed)
        self.field.pack(fill="both", expand=True)

        # 3 output
        self.lf3 = ttk.LabelFrame(root)
        self.lf3.pack(fill="x", pady=4)
        row = ttk.Frame(self.lf3)
        row.pack(fill="x", padx=8, pady=8)
        self.out_var = tk.StringVar(value=r"C:\bmpcc\data-bd73-patched.bin")
        ttk.Entry(row, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        self.save_btn = ttk.Button(row, command=self._not_wired)
        self.save_btn.pack(side="left", padx=(8, 0))

        # 4 build
        self.lf4 = ttk.LabelFrame(root)
        self.lf4.pack(fill="x", pady=4)
        row = ttk.Frame(self.lf4)
        row.pack(fill="x", padx=8, pady=8)
        self.build_btn = ttk.Button(row, command=self._not_wired)
        self.build_btn.pack(side="left")
        self.why = ttk.Label(row, foreground="#777777")
        self.why.pack(side="left", padx=10)
        self.rest = ttk.Label(root, foreground="#777777")
        self.rest.pack(anchor="w", pady=2)

        self.apply_lang()
        self.field.refresh(structural=False)

    def _not_wired(self):
        messagebox.showinfo("Prototype", "Not wired: this window only shows the Patches block.")

    def _changed(self, ev):
        self.build_btn.configure(state="normal" if ev.can_build else "disabled")
        self.why.configure(text="" if ev.can_build else t("fix_errors"))

    def set_lang(self, code):
        gui_text.set_lang(code)
        self.apply_lang()
        self.field.refresh(structural=True)

    def apply_lang(self):
        self.title(t("app_title"))
        self.title_lbl.configure(text=t("app_title"))
        self.sub_lbl.configure(text=t("subtitle"))
        self.warn.configure(text=t("disclaimer"))
        self.lf1.configure(text=t("sec_stock"))
        self.browse1.configure(text=t("browse"))
        self.stock_hint.configure(text=t("stock_hint"))
        self.lf2.configure(text=t("sec_patches"))
        self.lf3.configure(text=t("sec_output"))
        self.save_btn.configure(text=t("save_as"))
        self.lf4.configure(text=t("sec_build"))
        self.build_btn.configure(text=t("build"))
        self.rest.configure(text="5. Flash / Log: unchanged, not drawn in this prototype.")
        for w in self.langbar.winfo_children():
            w.destroy()
        bg = ttk.Style(self).lookup("TFrame", "background") or self.cget("bg")
        self.langbar.configure(bg=bg)
        for i, (code, name) in enumerate(gui_text.LANG_NAMES):
            if i:
                tk.Label(self.langbar, text="|", bg=bg, fg="#666666").pack(side="left", padx=4)
            if code == gui_text.LANG:
                tk.Label(self.langbar, text=name, bg=bg, font=("Segoe UI", 9, "bold")).pack(side="left")
            else:
                lk = tk.Label(self.langbar, text=name, bg=bg, fg="#0a56c2", cursor="hand2",
                              font=("Segoe UI", 9, "underline"))
                lk.pack(side="left")
                lk.bind("<Button-1>", lambda e, c=code: self.set_lang(c))


def main():
    Proto().mainloop()


if __name__ == "__main__":
    main()
