import os
import shutil
import subprocess
import sys
from pathlib import Path


def _create_start_menu_shortcut(app_exe: Path) -> None:
    start_menu = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    start_menu.mkdir(parents=True, exist_ok=True)
    shortcut_path = start_menu / "MedConnect.lnk"
    script = (
        "$shell = New-Object -ComObject WScript.Shell; "
        "$shortcut = $shell.CreateShortcut($env:MEDCONNECT_SHORTCUT); "
        "$shortcut.TargetPath = $env:MEDCONNECT_EXE; "
        "$shortcut.WorkingDirectory = Split-Path $env:MEDCONNECT_EXE; "
        "$shortcut.Save()"
    )
    env = os.environ.copy()
    env["MEDCONNECT_SHORTCUT"] = str(shortcut_path)
    env["MEDCONNECT_EXE"] = str(app_exe)
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        check=True,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def install() -> Path:
    payload = Path(sys._MEIPASS) / "payload"
    install_dir = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "MedConnect"
    if not payload.is_dir():
        raise RuntimeError("The installer payload is missing.")

    install_dir.mkdir(parents=True, exist_ok=True)
    for source in payload.iterdir():
        target = install_dir / source.name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copy2(source, target)

    app_exe = install_dir / "MedConnect.exe"
    if not app_exe.is_file():
        raise RuntimeError("MedConnect.exe was not installed.")
    _create_start_menu_shortcut(app_exe)
    return app_exe


def main() -> None:
    try:
        app_exe = install()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"MedConnect installation failed: {error}")
        input("Press Enter to close.")
        raise SystemExit(1) from error

    print(f"MedConnect installed at: {app_exe.parent}")
    subprocess.Popen([str(app_exe)], cwd=app_exe.parent)


if __name__ == "__main__":
    main()
