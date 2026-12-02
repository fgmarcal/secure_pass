import sqlite3
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk, messagebox, simpledialog

import locales as lang
from database.database import (
    DuplicateGroupNameError,
    EmptyGroupNameError,
    create_group,
    delete_group,
    list_groups,
    move_to_group,
    rename_group,
)
from styles.button_style import ButtonStyle
from styles.theme import ACCENT, BG, FONT, SURFACE, TEXT


class GroupPicker(ttk.Combobox):
    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, state="readonly", width=26)
        self._group_ids: list[int | None] = [None]
        self.reload()

    def selected_group(self) -> int | None:
        index = self.current()
        return self._group_ids[index] if index >= 0 else None

    def select_group(self, group_id: int | None) -> None:
        self.current(self._group_ids.index(group_id) if group_id in self._group_ids else 0)

    def reload(self) -> None:
        selected = self.selected_group()
        groups = list_groups()
        self._group_ids = [None, *(group_id for group_id, _ in groups)]
        ungrouped = lang.t("group_ungrouped")
        names = [name for _, name in groups]
        while ungrouped in names:
            ungrouped = f"— {ungrouped} —"
        self.configure(values=[ungrouped, *names])
        self.select_group(selected)


class GroupManager(tk.Toplevel):
    def __init__(self, parent: tk.Widget, on_change: Callable[[], None]) -> None:
        super().__init__(parent)
        self._on_change = on_change
        self.title(lang.t("btn_manage_groups"))
        self.transient(parent.winfo_toplevel())
        self.configure(bg=BG)
        self.resizable(False, False)

        group_frame = ttk.Frame(self)
        group_frame.pack(fill="both", expand=True, padx=16, pady=(16, 0))
        self._list = tk.Listbox(
            group_frame, height=8, width=34, exportselection=False,
            bg=SURFACE, fg=TEXT, selectbackground=ACCENT, font=(FONT, 10),
        )
        scrollbar = ttk.Scrollbar(group_frame, orient="vertical", command=self._list.yview)
        self._list.configure(yscrollcommand=scrollbar.set)
        self._list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        actions = ttk.Frame(self)
        actions.pack(padx=16, pady=16)
        for label, command in (
            ("btn_create_group", self._create),
            ("btn_rename_group", self._rename),
            ("btn_delete_selected", self._delete),
        ):
            ButtonStyle(actions, text=lang.t(label), command=command).pack(side="left", padx=4)

        self._refresh()
        self.bind("<Escape>", lambda _event: self.destroy())
        self.wait_visibility()
        self.grab_set()
        self._list.focus_set()

    def _refresh(self, selected_id: int | None = None) -> None:
        self._groups = list_groups()
        self._list.delete(0, tk.END)
        for index, (group_id, name) in enumerate(self._groups):
            self._list.insert(tk.END, name)
            if group_id == selected_id:
                self._list.selection_set(index)
                self._list.see(index)

    def _selected_group(self) -> tuple[int, str] | None:
        selected = self._list.curselection()
        if selected:
            return self._groups[selected[0]]
        messagebox.showwarning(
            lang.t("warning_select_item_title"), lang.t("warning_select_group_msg"), parent=self,
        )
        return None

    def _create(self) -> None:
        name = simpledialog.askstring(
            lang.t("btn_create_group"), lang.t("group_name_prompt"), parent=self,
        )
        if name is not None:
            self._save_name(name)

    def _rename(self) -> None:
        selected = self._selected_group()
        if selected is None:
            return
        group_id, old_name = selected
        name = simpledialog.askstring(
            lang.t("btn_rename_group"), lang.t("group_name_prompt"), initialvalue=old_name, parent=self,
        )
        if name is not None:
            self._save_name(name, group_id)

    def _save_name(self, name: str, group_id: int | None = None) -> None:
        try:
            if group_id is None:
                group_id = create_group(name)
            else:
                rename_group(group_id, name)
        except EmptyGroupNameError:
            self._show_error("error_group_empty")
        except DuplicateGroupNameError:
            self._show_error("error_group_duplicate")
        except sqlite3.Error:
            self._show_error("error_group_save")
        else:
            self._refresh(group_id)
            self._on_change()

    def _delete(self) -> None:
        selected = self._selected_group()
        if selected is None:
            return
        group_id, name = selected
        if not messagebox.askyesno(
            lang.t("confirm_delete_title"), lang.t("confirm_group_delete", name=name), parent=self,
        ):
            return
        try:
            delete_group(group_id)
        except sqlite3.Error:
            self._show_error("error_group_delete")
        else:
            self._refresh()
            self._on_change()

    def _show_error(self, message: str) -> None:
        messagebox.showerror(lang.t("error_group_title"), lang.t(message), parent=self)


def move_credential(parent: tk.Widget, row_id: int, current_group: int | None) -> bool:
    dialog = tk.Toplevel(parent)
    dialog.title(lang.t("btn_move_to_group"))
    dialog.transient(parent.winfo_toplevel())
    dialog.configure(bg=BG)
    dialog.resizable(False, False)
    moved = False

    content = ttk.Frame(dialog)
    content.pack(padx=20, pady=18)
    ttk.Label(content, text=lang.t("group_destination")).pack(anchor="w")
    picker = GroupPicker(content)
    picker.select_group(current_group)
    picker.pack(fill="x", pady=(6, 16))

    def confirm() -> None:
        nonlocal moved
        try:
            move_to_group(row_id, picker.selected_group())
        except sqlite3.Error:
            messagebox.showerror(lang.t("error_group_title"), lang.t("error_group_move"), parent=dialog)
            picker.reload()
        else:
            moved = True
            dialog.destroy()

    actions = ttk.Frame(content)
    actions.pack()
    ButtonStyle(actions, text=lang.t("btn_cancel"), command=dialog.destroy).pack(side="left", padx=4)
    ButtonStyle(actions, text=lang.t("btn_move"), command=confirm).pack(side="left", padx=4)
    dialog.bind("<Return>", lambda _event: confirm())
    dialog.bind("<Escape>", lambda _event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    picker.focus_set()
    parent.wait_window(dialog)
    return moved
