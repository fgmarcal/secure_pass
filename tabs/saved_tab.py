from collections.abc import Callable
import tkinter as tk
from tkinter import ttk, messagebox
import locales as lang
from database.database import Credential, delete_from_db, fetch_grouped, update_in_db
from styles.theme import BG, TEXT_MUTED, FONT
from styles.button_style import ButtonStyle
from tabs.group_dialogs import GroupManager, move_credential
from utils.utils import copy_to_clipboard, validate_entries


class SavedTab:
    def __init__(self, tab_control: ttk.Notebook) -> None:
        self.tab_control = tab_control
        self._credentials: dict[str, Credential] = {}
        self._group_ids: dict[str, int | None] = {}
        self.on_groups_changed: Callable[[], None] | None = None
        self.frame = ttk.Frame(tab_control)
        tab_control.add(self.frame, text=lang.t("tab_saved"))
        self._build(self.frame)
        self.update_table()
        lang.register_callback(self._retranslate)

    def _build(self, parent: ttk.Frame) -> None:
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill="both", expand=True, padx=0, pady=(0, 0))

        self.tree = ttk.Treeview(tree_frame, columns=("Email", "Password"), selectmode="browse")

        self.tree.heading("#0",       text=lang.t("col_website"))
        self.tree.heading("Email",    text=lang.t("col_email"))
        self.tree.heading("Password", text=lang.t("col_password"))

        self.tree.column("#0",       width=200, anchor="w")
        self.tree.column("Email",    width=175, anchor="w")
        self.tree.column("Password", width=105, anchor="center")
        self.tree.tag_configure("group", font=(FONT, 10, "bold"))

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._on_item_click)

        bottom = tk.Frame(parent, bg=BG)
        bottom.pack(fill="x", pady=10)

        actions = tk.Frame(bottom, bg=BG)
        actions.pack()

        self._actions = {}
        for key, command in (
            ("btn_edit_selected", self._edit_selected),
            ("btn_delete_selected", self._delete_selected),
            ("btn_move_to_group", self._move_selected),
            ("btn_manage_groups", self._open_group_manager),
        ):
            button = ButtonStyle(actions, text=lang.t(key), command=command, padx=10)
            button.pack(side="left", padx=4)
            self._actions[key] = button

    def _retranslate(self) -> None:
        self.tab_control.tab(self.frame, text=lang.t("tab_saved"))
        self.tree.heading("#0",       text=lang.t("col_website"))
        self.tree.heading("Email",    text=lang.t("col_email"))
        self.tree.heading("Password", text=lang.t("col_password"))
        for key, button in self._actions.items():
            button.config(text=lang.t(key))
        self.update_table()

    def update_table(self) -> None:
        """Updates the table with data from the database."""
        sections = fetch_grouped()
        old_groups = self.tree.get_children()
        open_state = {item_id: self.tree.item(item_id, "open") for item_id in old_groups}
        if old_groups:
            self.tree.delete(*old_groups)
        self._credentials.clear()
        self._group_ids.clear()

        for group_id, name, credentials in sections:
            group_item = f"group:{group_id}"
            self.tree.insert(
                "", "end", iid=group_item, tags=("group",),
                text=lang.t("group_ungrouped") if name is None else name,
                open=open_state.get(group_item, group_id is None),
            )
            self._group_ids[group_item] = group_id
            for credential in credentials:
                row_id, website, email, password = credential
                masked = "•••••••" if password is not None else lang.t("pwd_unavailable_marker")
                item_id = self.tree.insert(
                    group_item, "end", iid=f"credential:{row_id}", text=website, values=(email, masked),
                )
                self._credentials[item_id] = credential

    def _selected_credential_item(self) -> str | None:
        selected = self.tree.selection()
        if selected and selected[0] in self._credentials:
            return selected[0]
        messagebox.showwarning(lang.t("warning_select_item_title"), lang.t("warning_select_item_msg"))
        return None

    def _open_group_manager(self) -> None:
        GroupManager(self.frame, self._refresh_groups)

    def _refresh_groups(self) -> None:
        self.update_table()
        if self.on_groups_changed is not None:
            self.on_groups_changed()

    def _move_selected(self) -> None:
        item_id = self._selected_credential_item()
        if item_id is None:
            return
        row_id = self._credentials[item_id][0]
        current_group = self._group_ids[self.tree.parent(item_id)]
        if move_credential(self.frame, row_id, current_group):
            self.update_table()

    def _delete_selected(self) -> None:
        """Deletes the selected row."""
        item_id = self._selected_credential_item()
        if item_id is None:
            return
        row_id, website, _, _ = self._credentials[item_id]

        if not messagebox.askyesno(
            lang.t("confirm_delete_title"),
            lang.t("confirm_delete_msg", website=website),
        ):
            return

        try:
            delete_from_db(row_id)
            self.update_table()
        except Exception as e:
            print(f"An error occurred: {e}")
            messagebox.showerror(lang.t("error_delete_title"), lang.t("error_delete_msg"))
        else:
            messagebox.showinfo(lang.t("success_delete_title"), lang.t("success_delete_msg"))

    def _edit_selected(self) -> None:
        """Opens a dialog to edit the selected row."""
        item_id = self._selected_credential_item()
        if item_id is None:
            return
        row_id, website, email, password = self._credentials[item_id]
        if password is None:
            messagebox.showerror(lang.t("error_pwd_unreadable_title"), lang.t("error_pwd_unreadable_msg"))
            return

        self._open_edit_dialog(row_id, (website, email, password))

    def _open_edit_dialog(self, row_id: int, fields: tuple[str, str, str]) -> None:
        website, email, password = fields
        dialog = tk.Toplevel(self.frame)
        dialog.title(lang.t("edit_dialog_title"))
        dialog.configure(bg=BG)
        dialog.resizable(False, False)
        dialog.transient(self.frame.winfo_toplevel())
        dialog.grab_set()

        content = ttk.Frame(dialog)
        content.pack(padx=20, pady=18)

        label_cfg = dict(font=(FONT, 10), bg=BG, fg=TEXT_MUTED)
        entry_cfg = dict(width=30, font=(FONT, 10))

        tk.Label(content, text=lang.t("label_website"), **label_cfg).grid(row=0, column=0, sticky="e", padx=(0, 10), pady=8)
        website_entry = tk.Entry(content, **entry_cfg)
        website_entry.grid(row=0, column=1, sticky="w", pady=8, ipady=5)

        tk.Label(content, text=lang.t("label_email"), **label_cfg).grid(row=1, column=0, sticky="e", padx=(0, 10), pady=8)
        email_entry = tk.Entry(content, **entry_cfg)
        email_entry.grid(row=1, column=1, sticky="w", pady=8, ipady=5)

        tk.Label(content, text=lang.t("label_password"), **label_cfg).grid(row=2, column=0, sticky="e", padx=(0, 10), pady=8)
        password_entry = tk.Entry(content, show="*", **entry_cfg)
        password_entry.grid(row=2, column=1, sticky="w", pady=8, ipady=5)

        website_entry.insert(0, website)
        email_entry.insert(0, email)
        password_entry.insert(0, password)
        website_entry.focus()

        button_frame = ttk.Frame(content)
        button_frame.grid(row=3, column=0, columnspan=2, pady=(14, 0))

        def save_changes() -> None:
            updated_website = website_entry.get()
            updated_email = email_entry.get()
            updated_password = password_entry.get()

            if not validate_entries(updated_website, updated_email, updated_password):
                messagebox.showwarning(lang.t("warning_fill_all_title"), lang.t("warning_fill_all_msg"))
                return

            try:
                update_in_db(row_id, updated_website, updated_email, updated_password)
                self.update_table()
            except Exception as e:
                print(f"An error occurred: {e}")
                messagebox.showerror(lang.t("error_update_title"), lang.t("error_update_msg"))
                return

            dialog.destroy()
            messagebox.showinfo(lang.t("success_update_title"), lang.t("success_update_msg"))

        btn_cancel = ButtonStyle(button_frame, text=lang.t("btn_cancel"), command=dialog.destroy)
        btn_cancel.pack(side="left", padx=6)

        btn_save = ButtonStyle(button_frame, text=lang.t("btn_save_changes"), command=save_changes)
        btn_save.pack(side="left", padx=6)

        dialog.bind("<Return>", lambda _event: save_changes())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())

    def _on_item_click(self, event) -> str | None:
        item_id = self.tree.identify_row(event.y)
        if item_id in self._group_ids:
            element = self.tree.identify_element(event.x, event.y)
            # The first click on the arrow already toggles the section.
            if not element.endswith(("indicator", "disclosure")):
                self.tree.item(item_id, open=not self.tree.item(item_id, "open"))
            return "break"
        if item_id not in self._credentials:
            return None

        password = self._credentials[item_id][3]
        if password is None:
            messagebox.showerror(lang.t("error_pwd_unreadable_title"), lang.t("error_pwd_unreadable_msg"))
            return "break"

        try:
            copy_to_clipboard(self.tree, password)
            messagebox.showinfo(lang.t("success_copy_title"), lang.t("success_copy_msg"))
        except Exception:
            messagebox.showerror(lang.t("error_copy_title"), lang.t("error_copy_msg"))
        return "break"
