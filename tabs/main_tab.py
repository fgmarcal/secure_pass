from __future__ import annotations
import sqlite3
import tkinter as tk
from tkinter import ttk, END, messagebox
import locales as lang
from styles.theme import BG, TEXT_MUTED, FONT
from styles.button_style import ButtonStyle
from tabs.group_dialogs import GroupPicker
from utils.utils import password_generator, validate_entries
from database.database import save_in_group
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tabs.saved_tab import SavedTab


class MainTab:
    def __init__(self, tab_control: ttk.Notebook, saved_tab: SavedTab) -> None:
        self.tab_control = tab_control
        self.saved_tab = saved_tab
        self.frame = ttk.Frame(tab_control)
        tab_control.add(self.frame, text=lang.t("tab_main"))
        self._build(self.frame)
        self.saved_tab.on_groups_changed = self.group_picker.reload
        lang.register_callback(self._retranslate)

    def _build(self, parent: ttk.Frame) -> None:
        inner = ttk.Frame(parent)
        inner.place(relx=0.5, rely=0, anchor="n", y=20)

        label_cfg = dict(font=(FONT, 10), bg=BG, fg=TEXT_MUTED)

        self.lbl_website = tk.Label(inner, text=lang.t("label_website"), **label_cfg)
        self.lbl_website.grid(row=0, column=0, sticky="e", padx=(0, 10), pady=8)

        self.lbl_email = tk.Label(inner, text=lang.t("label_email"), **label_cfg)
        self.lbl_email.grid(row=1, column=0, sticky="e", padx=(0, 10), pady=8)

        self.lbl_password = tk.Label(inner, text=lang.t("label_password"), **label_cfg)
        self.lbl_password.grid(row=2, column=0, sticky="e", padx=(0, 10), pady=8)

        entry_cfg = dict(width=28, font=(FONT, 10))

        self.website_entry = tk.Entry(inner, **entry_cfg)
        self.website_entry.grid(row=0, column=1, columnspan=2, sticky="w", pady=8, ipady=5)
        self.website_entry.focus()

        self.email_entry = tk.Entry(inner, **entry_cfg)
        self.email_entry.grid(row=1, column=1, columnspan=2, sticky="w", pady=8, ipady=5)

        self.password_entry = tk.Entry(inner, show="*", **entry_cfg)
        self.password_entry.grid(row=2, column=1, columnspan=2, sticky="w", pady=8, ipady=5)

        self.lbl_group = tk.Label(inner, text=lang.t("label_group"), **label_cfg)
        self.lbl_group.grid(row=3, column=0, sticky="e", padx=(0, 10), pady=8)
        self.group_picker = GroupPicker(inner)
        self.group_picker.grid(row=3, column=1, columnspan=2, sticky="w", pady=8)

        btn_frame = ttk.Frame(inner)
        btn_frame.grid(row=4, column=0, columnspan=3, pady=(18, 0))

        self.btn_clear = ButtonStyle(btn_frame, text=lang.t("btn_clear"), command=self._clear_fields)
        self.btn_clear.pack(side="left", padx=6)

        self.btn_save = ButtonStyle(btn_frame, text=lang.t("btn_save"), command=self._add_entry)
        self.btn_save.pack(side="left", padx=6)

        self.btn_generate = ButtonStyle(btn_frame, text=lang.t("btn_auto_generate"), command=self._generate_password)
        self.btn_generate.pack(side="left", padx=6)

    def _retranslate(self) -> None:
        self.tab_control.tab(self.frame, text=lang.t("tab_main"))
        self.lbl_website.config(text=lang.t("label_website"))
        self.lbl_email.config(text=lang.t("label_email"))
        self.lbl_password.config(text=lang.t("label_password"))
        self.lbl_group.config(text=lang.t("label_group"))
        self.group_picker.reload()
        self.btn_clear.config(text=lang.t("btn_clear"))
        self.btn_save.config(text=lang.t("btn_save"))
        self.btn_generate.config(text=lang.t("btn_auto_generate"))

    def _add_entry(self) -> None:
        website = self.website_entry.get()
        email = self.email_entry.get()
        password = self.password_entry.get()

        if not validate_entries(website, email, password):
            messagebox.showwarning(lang.t("warning_fill_all_title"), lang.t("warning_fill_all_msg"))
            return

        try:
            save_in_group((website, email, password), self.group_picker.selected_group())
        except sqlite3.Error:
            messagebox.showerror(lang.t("error_group_title"), lang.t("error_credential_save"))
            self.group_picker.reload()
            return
        self.saved_tab.update_table()
        self._clear_fields()

    def _generate_password(self) -> None:
        self.password_entry.delete(0, END)
        self.password_entry.insert(0, password_generator())

    def _clear_fields(self) -> None:
        self.website_entry.delete(0, tk.END)
        self.email_entry.delete(0, tk.END)
        self.password_entry.delete(0, tk.END)
        self.group_picker.select_group(None)
