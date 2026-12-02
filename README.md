# Secure Pass: Password Manager

![Secure Pass Logo](assets/brand_logo.png)

A desktop password manager built with Python and Tkinter. Passwords are encrypted at rest using a master password — nothing is stored in plain text.

## Features

- AES encryption via [cryptography](https://cryptography.io) (Fernet + PBKDF2-HMAC-SHA256)
- Master password required on every launch
- Auto-generate strong passwords
- Organize credentials in collapsible groups
- Copy passwords to clipboard with a double-click
- Multi-language UI: **English**, **Português (Brasil)**, **Español**
- Language preference persisted in the local database

## Requirements for Running from Source

- Python 3.11.7 or newer
- `tkinter` (usually bundled with Python; see note below)
- `curl` and `tar` for the Linux one-command installer

> **Linux note:** if `tkinter` is missing, install it with your package manager:
> ```bash
> # Debian / Ubuntu
> sudo apt install python3-tk
>
> # Fedora
> sudo dnf install python3-tkinter
>
> # Arch
> sudo pacman -S tk
> ```

## Download, Installation, and Updates

### Windows

Download the latest [SecurePass-windows-portable.zip for Windows x64](https://github.com/fgmarcal/secure_pass/releases/latest/download/SecurePass-windows-portable.zip). The portable package includes Python and its dependencies.

#### First installation

Extract the entire ZIP to a folder you can write to, then open `SecurePass/SecurePass.exe`. Secure Pass stores the new vault in `SecurePass/database/`.

#### Update an existing Windows installation

1. Close the previous Secure Pass and extract the latest ZIP into a new folder.
2. Before opening the new executable, copy the entire `database/` folder from the previous `SecurePass/` folder into the new `SecurePass/` folder. The new folder should contain both `SecurePass.exe` and `database/`, with `data.db` and `salt.key` together inside `database/`.
3. Open the new `SecurePass.exe` and unlock it with your existing master password.

Secure Pass checks for `database/data.db` in the folder that contains the executable. It upgrades an existing vault in place before asking for the master password. When upgrading from a version without groups, existing credentials appear under **Ungrouped**. If the database is missing from that location, Secure Pass starts with a new vault.

### Linux

Download and run the installer with one command:

```bash
curl -fsSL https://raw.githubusercontent.com/fgmarcal/secure_pass/main/install_dependencies.sh | bash
```

The installer will:

- download/update Secure Pass in `${XDG_DATA_HOME:-$HOME/.local/share}/secure-pass`;
- create the Python virtual environment and install dependencies;
- add the `secure-pass` alias (pointing to the installed `run.sh`) to your shell profile (`.bashrc`, `.zshrc`, or `.profile`);
- start the app automatically at the end of the installation.

After installation, open a new terminal or reload your shell profile:

```bash
source ~/.bashrc   # Bash
source ~/.zshrc    # Zsh
```

Then start the app from anywhere with:

```bash
secure-pass
```

To install into a custom directory, set `SECURE_PASS_INSTALL_DIR` before running the installer:

```bash
curl -fsSL https://raw.githubusercontent.com/fgmarcal/secure_pass/main/install_dependencies.sh | env SECURE_PASS_INSTALL_DIR="$HOME/apps/secure-pass" bash
```

#### Update an existing Linux installation

Close Secure Pass and rerun the installer command using the same installation directory. If you installed to a custom directory, pass the same `SECURE_PASS_INSTALL_DIR` again. The installer preserves the vault files, and Secure Pass upgrades the schema on the first launch after the update. When upgrading from a version without groups, existing credentials appear under **Ungrouped**.

### Manual / Development

```bash
git clone https://github.com/fgmarcal/secure_pass.git
cd secure_pass
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python app.py
```

For a manual source run on Windows, use PowerShell:

```powershell
git clone https://github.com/fgmarcal/secure_pass.git
cd secure_pass
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe app.py
```

## Building a Windows Portable Executable Locally

GitHub Actions builds the Windows x64 ZIP after pushes to `main` and publishes successful builds from the tip of `main` to [GitHub Releases](https://github.com/fgmarcal/secure_pass/releases).

To build the ZIP locally on Linux, use Docker with Wine:

```bash
chmod +x build_windows.sh
./build_windows.sh
```

The build creates:

```text
dist/windows/SecurePass/
dist/windows/SecurePass-windows-portable.zip
```

Unzip `SecurePass-windows-portable.zip` on Windows and run `SecurePass.exe`. The portable app creates its own vault files in `SecurePass/database/` on first launch. Existing local `database/data.db` and `database/salt.key` are not included in the Windows package.

## First Time Using the App

When you open the app for the first time, you will be asked to create a master password and confirm it.

1. Enter a strong master password and keep it safe.
2. Confirm it in the second field and click `OK`.
3. Click **+ new** on the right side of the tab bar. Fill in your credential in the dialog and click **Save**.
4. Open **Saved Passwords** to view entries and copy passwords. Use **Manage groups** to create, rename, or delete groups. Use **Move to group** to organize an existing credential, or select a group when adding a new one. Deleting a group moves its credentials to **Ungrouped**.

Important:
- Your master password is not stored, so it cannot be recovered by the app.
- A salt file is created at `database/salt.key` on first launch. Back up this file together with your database.
- On future launches, you must enter the same master password to unlock existing passwords.

## Project Structure

```
password-manager/
├── app.py                        # Entry point
├── requirements.txt
├── install_dependencies.sh       # Linux installer
├── run.sh                        # Linux launcher
├── assets/
│   └── logo.png
├── database/
│   ├── database.py               # SQLite helpers + settings persistence
│   └── crypto.py                 # Fernet encryption / decryption
├── locales/
│   ├── __init__.py               # Language manager (lang.t / lang.set_language)
│   ├── en.py                     # English strings
│   ├── pt_br.py                  # Brazilian Portuguese strings
│   └── es.py                     # Spanish strings
├── tabs/
│   ├── new_credential_dialog.py  # Add new entry
│   ├── saved_tab.py              # View / delete saved entries
│   ├── settings_tab.py           # Language selector
│   └── master_password_dialog.py # Master password prompt
├── styles/
│   └── button_style.py           # Shared button style
└── utils/
    └── utils.py                  # Password generator, clipboard helper
```

## Security Notes

- The master password is never stored. It is used to derive an encryption key via PBKDF2-HMAC-SHA256 (480 000 iterations).
- A random 16-byte salt is generated on first launch and stored in `database/salt.key`. **Back this file up** — losing it means losing access to all saved passwords.
- All passwords in `database/data.db` are Fernet-encrypted and unreadable without the correct master password.
