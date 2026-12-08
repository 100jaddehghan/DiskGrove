import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import winreg

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

ROOT = Path(__file__).parent
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "DiskGrove"
START = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/DiskGrove.lnk"
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DiskGrove"
MENUS = {
    r"Software\Classes\Directory\shell\FolderAtlas": "%1",
    r"Software\Classes\Directory\Background\shell\FolderAtlas": "%V",
}
CREATE_NO_WINDOW = 0x08000000


def registry(path, values):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def remove_owned_menu(path, expected_command):
    hive = winreg.HKEY_CURRENT_USER
    command_path = path + r"\command"
    try:
        with winreg.OpenKey(hive, command_path) as key:
            command, _ = winreg.QueryValueEx(key, "")
        if command != expected_command:
            return
        winreg.DeleteKey(hive, command_path)
        with winreg.OpenKey(hive, path) as key:
            remaining_subkeys, _, _ = winreg.QueryInfoKey(key)
        if not remaining_subkeys:
            winreg.DeleteKey(hive, path)
    except FileNotFoundError:
        pass


def install(context_menu):
    TARGET.mkdir(parents=True, exist_ok=True)
    exe = TARGET / "DiskGrove.exe"
    temporary = exe.with_suffix(".new")
    try:
        shutil.copyfile(ROOT / "DiskGrove.exe", temporary)
        temporary.replace(exe)
    finally:
        temporary.unlink(missing_ok=True)
    shutil.copyfile(ROOT / "uninstall.ps1", TARGET / "uninstall.ps1")
    env = os.environ.copy()
    env.update(DG_SHORTCUT=str(START), DG_TARGET=str(exe))
    START.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:DG_SHORTCUT);"
        "$s.TargetPath=$env:DG_TARGET;$s.IconLocation=$env:DG_TARGET+',0';$s.Save()"],
        env=env, check=True, creationflags=CREATE_NO_WINDOW)
    for key, arg in MENUS.items():
        command = f'"{exe}" "{arg}\\."'
        if context_menu:
            registry(key, {"": "Open in DiskGrove", "Icon": str(exe)+",0"})
            registry(key+r"\command", {"": command})
        else:
            remove_owned_menu(key, command)
    registry(UNINSTALL, {
        "DisplayName":"DiskGrove", "DisplayVersion":"1.0.0",
        "DisplayIcon":str(exe), "InstallLocation":str(TARGET),
        "UninstallString":f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{TARGET / "uninstall.ps1"}"',
    })
    ctypes.windll.shell32.SHChangeNotify(0x08000000,0,None,None)


class Setup(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DiskGrove Setup")
        self.setWindowIcon(QIcon(str(ROOT / "diskgrove.png")))
        self.setMinimumWidth(485)
        self.setStyleSheet("""
        QDialog {background:#101a2b;color:#edf4ff}
        QLabel,QCheckBox {color:#d0ddf0;font:14px 'Segoe UI'}
        QLabel#title {font:700 34px 'Segoe UI';color:#f1f6ff}
        QLabel#path {background:#1b2941;color:#a9eeda;padding:12px;border-radius:8px}
        QPushButton {background:#a9eeda;color:#123a34;border:0;border-radius:9px;padding:12px;font:700 15px 'Segoe UI'}
        QPushButton:hover {background:#cef9ed}
        QPushButton:focus {border:2px solid #fff}
        """)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(29,25,29,25)
        layout.setSpacing(12)
        icon=QLabel()
        icon.setPixmap(QPixmap(str(ROOT / "diskgrove.png")).scaled(66,66,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(icon)
        title=QLabel("Install DiskGrove")
        title.setObjectName("title")
        layout.addWidget(title)
        self.status=QLabel("Explore what takes up space on your disk.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        path=QLabel(str(TARGET))
        path.setWordWrap(True)
        path.setObjectName("path")
        layout.addWidget(path)
        self.menu=QCheckBox("Add Open in DiskGrove to Explorer")
        self.menu.setChecked(True)
        layout.addWidget(self.menu)
        self.action=QPushButton("Install for this account")
        self.action.clicked.connect(self.apply)
        layout.addWidget(self.action)

    def apply(self):
        self.action.setEnabled(False)
        try:
            install(self.menu.isChecked())
        except (OSError, subprocess.SubprocessError) as error:
            QMessageBox.warning(self,"Installation incomplete",str(error))
            self.action.setEnabled(True)
            return
        self.menu.setEnabled(False)
        self.status.setText("DiskGrove is ready. Find it in the Start menu or open it now.")
        self.action.setText("Open DiskGrove")
        self.action.clicked.disconnect(self.apply)
        self.action.clicked.connect(self.launch)
        self.action.setEnabled(True)

    def launch(self):
        subprocess.Popen([str(TARGET / "DiskGrove.exe")])
        self.accept()


if __name__ == "__main__":
    app=QApplication(sys.argv)
    sys.exit(Setup().exec())
