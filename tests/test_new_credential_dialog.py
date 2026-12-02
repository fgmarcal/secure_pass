import sqlite3
import tkinter as tk
from unittest.mock import Mock

import pytest

import database.crypto as crypto
import database.database as db
import locales as lang
from styles.rounded_notebook import RoundedNotebook
from styles.theme import apply_theme
from tabs import new_credential_dialog
from tabs.saved_tab import SavedTab
from tabs.settings_tab import SettingsTab


@pytest.fixture(scope="module")
def tk_root():
    try:
        root = tk.Tk()
    except tk.TclError as error:
        if "display" not in str(error):
            raise
        pytest.skip(f"Tk display unavailable: {error}")
    try:
        root.geometry("520x600+40+40")
        apply_theme(root)
        root.update()
        yield root
    finally:
        root.destroy()


@pytest.fixture
def window(tk_root, isolated_storage):
    crypto.init_crypto("test-master-password")
    try:
        yield tk_root
    finally:
        for widget in tk_root.winfo_children():
            widget.destroy()
        tk_root.update_idletasks()


def click_action(dialog, key):
    content, = dialog.winfo_children()
    actions = content.winfo_children()[-1]
    for button in actions.winfo_children():
        text_item = button.find_all()[-1]
        if button.itemcget(text_item, "text") == lang.t(key):
            button.event_generate("<ButtonPress-1>")
            button.event_generate("<ButtonRelease-1>")
            return
    pytest.fail(f"Action {key} is missing")


def assert_children_fit(parent):
    for child in parent.winfo_children():
        assert child.winfo_ismapped()
        assert child.winfo_x() >= 0
        assert child.winfo_y() >= 0
        assert child.winfo_x() + child.winfo_reqwidth() <= parent.winfo_width()
        assert child.winfo_y() + child.winfo_reqheight() <= parent.winfo_height()
        assert_children_fit(child)


@pytest.mark.parametrize(("language", "use_group"), [("en", True), ("pt_br", False), ("es", True)])
def test_new_credential_opens_from_header_and_updates_saved_list(window, language, use_group):
    lang.init(language)
    notebook = RoundedNotebook(window)
    notebook.pack(fill="both", expand=True)
    saved = SavedTab(notebook)
    settings = SettingsTab(notebook)
    opened = []

    def open_dialog():
        opened.append(new_credential_dialog.NewCredentialDialog(window, saved.update_table))

    button = notebook.add_action(lang.t("btn_new"), open_dialog)
    window.update()

    header_buttons = button.master.winfo_children()
    assert len(header_buttons) == 3
    assert header_buttons[-1] is button
    assert button.winfo_x() + button.winfo_width() == button.master.winfo_width()
    assert button.winfo_reqheight() == button.winfo_height()
    assert all(tab.winfo_x() + tab.winfo_width() < button.winfo_x() for tab in header_buttons[:2])
    assert saved.frame.winfo_ismapped()
    assert not settings.frame.winfo_ismapped()

    group_id = db.create_group("Work") if use_group else None
    if use_group:
        header_buttons[1].event_generate("<ButtonPress-1>")
        window.update()
        assert settings.frame.winfo_ismapped()

    button.focus_force()
    window.update()
    button.event_generate("<KeyPress-Return>")
    window.update()

    dialog, = opened
    assert window.grab_current() is dialog
    assert dialog.focus_get() is dialog.website_entry
    assert dialog.title() == lang.t("new_credential_title")
    assert_children_fit(dialog)
    assert dialog.password_entry["show"] == "*"
    assert dialog.group_picker.selected_group() is None
    if group_id is not None:
        dialog.group_picker.select_group(group_id)
        assert dialog.group_picker.selected_group() == group_id
    dialog.website_entry.insert(0, "example.com")
    dialog.email_entry.insert(0, "user@example.com")
    click_action(dialog, "btn_auto_generate")
    password = dialog.password_entry.get()
    assert password
    click_action(dialog, "btn_save")
    window.update()

    assert not dialog.winfo_exists()
    assert window.grab_current() is None
    rows = saved.tree.get_children(f"group:{group_id}")
    assert len(rows) == 1
    assert saved.tree.item(rows[0], "text") == "example.com"
    assert db.fetch_all()[0][1:] == ("example.com", "user@example.com", password)
    assert bool(settings.frame.winfo_ismapped()) is use_group

    button.event_generate("<ButtonPress-1>")
    button.event_generate("<ButtonRelease-1>")
    window.update()
    reopened = opened[-1]
    assert reopened is not dialog
    assert reopened.website_entry.get() == reopened.email_entry.get() == reopened.password_entry.get() == ""
    assert reopened.group_picker.selected_group() is None
    reopened.website_entry.event_generate("<KeyPress-Escape>")
    window.update()
    assert not reopened.winfo_exists()
    assert window.grab_current() is None


def test_new_credential_keeps_input_and_grab_on_save_errors(window, monkeypatch):
    lang.init("en")
    group_id = db.create_group("Work")
    on_saved = Mock()
    warning = Mock()
    error = Mock()
    save = Mock(side_effect=sqlite3.OperationalError)
    monkeypatch.setattr(new_credential_dialog.messagebox, "showwarning", warning)
    monkeypatch.setattr(new_credential_dialog.messagebox, "showerror", error)
    monkeypatch.setattr(new_credential_dialog, "save_in_group", save)
    dialog = new_credential_dialog.NewCredentialDialog(window, on_saved)
    window.update()
    dialog.website_entry.insert(0, "example.com")

    click_action(dialog, "btn_save")

    warning.assert_called_once_with(
        lang.t("warning_fill_all_title"), lang.t("warning_fill_all_msg"), parent=dialog,
    )
    save.assert_not_called()
    assert dialog.website_entry.get() == "example.com"
    assert window.grab_current() is dialog

    dialog.email_entry.insert(0, "user@example.com")
    dialog.password_entry.insert(0, "test-password")
    dialog.group_picker.select_group(group_id)
    click_action(dialog, "btn_save")

    save.assert_called_once_with(("example.com", "user@example.com", "test-password"), group_id)
    error.assert_called_once_with(
        lang.t("error_group_title"), lang.t("error_credential_save"), parent=dialog,
    )
    on_saved.assert_not_called()
    assert window.grab_current() is dialog
    assert dialog.website_entry.get() == "example.com"
    assert dialog.email_entry.get() == "user@example.com"
    assert dialog.password_entry.get() == "test-password"
    assert dialog.group_picker.selected_group() == group_id
