from __future__ import annotations

from pathlib import Path
import sqlite3
from unittest.mock import Mock

import app as app_module
import database.database as db


def test_main_builds_expected_layout(monkeypatch) -> None:
    class FakeWindow:
        def __init__(self) -> None:
            self.title_value = None
            self.geometry_value = None
            self.withdraw_called = 0
            self.deiconify_called = 0
            self.mainloop_called = 0
            self.destroy_called = 0

        def title(self, value: str) -> None:
            self.title_value = value

        def geometry(self, value: str) -> None:
            self.geometry_value = value

        def withdraw(self) -> None:
            self.withdraw_called += 1

        def deiconify(self) -> None:
            self.deiconify_called += 1

        def destroy(self) -> None:
            self.destroy_called += 1

        def mainloop(self) -> None:
            self.mainloop_called += 1

    class FakeCanvas:
        last_instance = None

        def __init__(self, parent, **kwargs) -> None:
            self.parent = parent
            self.kwargs = kwargs
            self.create_image_calls = []
            self.pack_calls = []
            FakeCanvas.last_instance = self

        def create_image(self, x: int, y: int, image) -> None:
            self.create_image_calls.append((x, y, image))

        def pack(self, **kwargs) -> None:
            self.pack_calls.append(kwargs)

    class FakePhotoImage:
        last_instance = None

        def __init__(self, file: str) -> None:
            self.file = file
            self.subsample_calls = []
            FakePhotoImage.last_instance = self

        def subsample(self, x: int, y: int):
            self.subsample_calls.append((x, y))
            return ("subsampled-image", x, y)

    class FakeRoundedNotebook:
        last_instance = None

        def __init__(self, parent) -> None:
            self.parent = parent
            self.pack_calls = []
            self.action_button = Mock()
            self.action_text = None
            self.action_command = None
            FakeRoundedNotebook.last_instance = self

        def add_action(self, text, command):
            self.action_text = text
            self.action_command = command
            return self.action_button

        def pack(self, **kwargs) -> None:
            self.pack_calls.append(kwargs)

    class FakeSavedTab:
        last_instance = None

        def __init__(self, tab_control) -> None:
            self.tab_control = tab_control
            self.update_table = Mock()
            FakeSavedTab.last_instance = self

    class FakeSettingsTab:
        last_arg = None

        def __init__(self, tab_control) -> None:
            FakeSettingsTab.last_arg = tab_control

    fake_window = FakeWindow()
    new_credential_dialog = Mock()
    translations = {
        "app_title": "Password Manager",
        "btn_new": "+ new",
        "app_warning_master_required_title": "Warning",
        "app_warning_master_required_msg": "Master password required.",
    }

    monkeypatch.setattr(app_module.tk, "Tk", lambda: fake_window)
    monkeypatch.setattr(app_module, "Canvas", FakeCanvas)
    monkeypatch.setattr(app_module, "PhotoImage", FakePhotoImage)
    monkeypatch.setattr(app_module, "RoundedNotebook", FakeRoundedNotebook)
    monkeypatch.setattr(app_module, "SavedTab", FakeSavedTab)
    monkeypatch.setattr(app_module, "NewCredentialDialog", new_credential_dialog)
    monkeypatch.setattr(app_module, "SettingsTab", FakeSettingsTab)
    monkeypatch.setattr(app_module, "init_db", lambda: None)
    monkeypatch.setattr(app_module.lang, "init", lambda: None)
    monkeypatch.setattr(app_module.lang, "t", lambda key: translations[key])
    monkeypatch.setattr(app_module.lang, "_save_lang", lambda _language: None)
    monkeypatch.setattr(app_module, "apply_theme", lambda _window: None)
    monkeypatch.setattr(app_module, "prompt_master_password", lambda _window: True)
    monkeypatch.setattr(app_module.messagebox, "showwarning", lambda *args, **kwargs: None)

    app_module.main()

    assert fake_window.title_value == "Password Manager"
    assert fake_window.geometry_value == "520x600"
    assert fake_window.withdraw_called == 1
    assert fake_window.deiconify_called == 1
    assert fake_window.mainloop_called == 1
    assert fake_window.destroy_called == 0

    canvas = FakeCanvas.last_instance
    assert canvas is not None
    assert canvas.parent is fake_window
    assert canvas.kwargs["width"] == 80
    assert canvas.kwargs["height"] == 80
    assert canvas.kwargs["bg"] == app_module.BG
    assert canvas.kwargs["highlightthickness"] == 0
    assert canvas.pack_calls == [{"pady": (12, 0)}]
    assert len(canvas.create_image_calls) == 1
    assert canvas.create_image_calls[0][0:2] == (40, 40)
    assert canvas.create_image_calls[0][2] == ("subsampled-image", 2, 2)

    photo = FakePhotoImage.last_instance
    assert photo is not None
    assert photo.subsample_calls == [(2, 2)]
    assert Path(photo.file).name == "logo.png"
    assert Path(photo.file).parent.name == "assets"

    notebook = FakeRoundedNotebook.last_instance
    assert notebook is not None
    assert notebook.parent is fake_window
    assert notebook.pack_calls == [{"expand": 1, "fill": "both", "padx": 0, "pady": (8, 0)}]

    saved_tab = FakeSavedTab.last_instance
    assert saved_tab is not None
    assert saved_tab.tab_control is notebook
    assert FakeSettingsTab.last_arg is notebook
    assert notebook.action_text == "+ new"
    new_credential_dialog.assert_not_called()

    notebook.action_command()
    new_credential_dialog.assert_called_once_with(fake_window, saved_tab.update_table)

    translations["btn_new"] = "+ nuevo"
    app_module.lang.set_language("es")
    notebook.action_button.configure.assert_called_once_with(text="+ nuevo")


def test_main_shows_vault_error_before_requesting_master_password(monkeypatch, isolated_storage) -> None:
    db.set_setting("language", "pt_br")
    window = Mock()
    show_error = Mock()
    prompt = Mock()
    monkeypatch.setattr(app_module.tk, "Tk", lambda: window)
    monkeypatch.setattr(app_module.messagebox, "showerror", show_error)
    monkeypatch.setattr(app_module, "prompt_master_password", prompt)

    def fail_migration() -> None:
        raise sqlite3.OperationalError("simulated migration failure")

    monkeypatch.setattr(app_module, "init_db", fail_migration)

    app_module.main()

    assert app_module.lang.current_lang() == "pt_br"
    show_error.assert_called_once_with(
        app_module.lang.t("app_error_vault_title"),
        app_module.lang.t("app_error_vault_msg"),
        parent=window,
    )
    window.withdraw.assert_called_once()
    window.destroy.assert_called_once()
    prompt.assert_not_called()
