import sqlite3
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk, messagebox
import locales as lang
from styles.theme import BG, TEXT_MUTED, FONT
from styles.button_style import ButtonStyle
from tabs.group_dialogs import GroupPicker
from utils.utils import password_generator, validate_entries
from database.database import save_in_group


class NewCredentialDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, on_saved: Callable[[], None]) -> None:
        super().__init__(parent)
        self._on_saved = on_saved
        self.withdraw()
        self.title(lang.t("new_credential_title"))
        self.configure(bg=BG)
        self.transient(parent)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())

        self._build()
        self._center_on(parent)
        self.deiconify()
        self.grab_set()
        self.website_entry.focus_set()

    def _center_on(self, parent: tk.Tk) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _build(self) -> None:
        inner = ttk.Frame(self)
        inner.pack(padx=24, pady=20)

        label_cfg = dict(font=(FONT, 10), bg=BG, fg=TEXT_MUTED)

        lbl_website = tk.Label(inner, text=lang.t("label_website"), **label_cfg)
        lbl_website.grid(row=0, column=0, sticky="e", padx=(0, 10), pady=8)

        lbl_email = tk.Label(inner, text=lang.t("label_email"), **label_cfg)
        lbl_email.grid(row=1, column=0, sticky="e", padx=(0, 10), pady=8)

        lbl_password = tk.Label(inner, text=lang.t("label_password"), **label_cfg)
        lbl_password.grid(row=2, column=0, sticky="e", padx=(0, 10), pady=8)

        entry_cfg = dict(width=28, font=(FONT, 10))

        self.website_entry = tk.Entry(inner, **entry_cfg)
        self.website_entry.grid(row=0, column=1, sticky="w", pady=8, ipady=5)

        self.email_entry = tk.Entry(inner, **entry_cfg)
        self.email_entry.grid(row=1, column=1, sticky="w", pady=8, ipady=5)

        self.password_entry = tk.Entry(inner, show="*", **entry_cfg)
        self.password_entry.grid(row=2, column=1, sticky="w", pady=8, ipady=5)

        lbl_group = tk.Label(inner, text=lang.t("label_group"), **label_cfg)
        lbl_group.grid(row=3, column=0, sticky="e", padx=(0, 10), pady=8)
        self.group_picker = GroupPicker(inner)
        self.group_picker.grid(row=3, column=1, sticky="w", pady=8)

        btn_frame = ttk.Frame(inner)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=(18, 0))

        for key, command in (
            ("btn_clear", self._clear_fields),
            ("btn_save", self._add_entry),
            ("btn_auto_generate", self._generate_password),
        ):
            ButtonStyle(btn_frame, text=lang.t(key), command=command).pack(side="left", padx=6)

    def _add_entry(self) -> None:
        website = self.website_entry.get()
        email = self.email_entry.get()
        password = self.password_entry.get()

        if not validate_entries(website, email, password):
            messagebox.showwarning(
                lang.t("warning_fill_all_title"), lang.t("warning_fill_all_msg"), parent=self,
            )
            return

        try:
            save_in_group((website, email, password), self.group_picker.selected_group())
        except sqlite3.Error:
            messagebox.showerror(
                lang.t("error_group_title"), lang.t("error_credential_save"), parent=self,
            )
            return
        self.destroy()
        self._on_saved()

    def _generate_password(self) -> None:
        self.password_entry.delete(0, tk.END)
        self.password_entry.insert(0, password_generator())

    def _clear_fields(self) -> None:
        self.website_entry.delete(0, tk.END)
        self.email_entry.delete(0, tk.END)
        self.password_entry.delete(0, tk.END)
        self.group_picker.select_group(None)
