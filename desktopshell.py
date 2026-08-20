import os
import sys
import json
import subprocess
import shutil
from PySide6.QtCore import Qt, QTimer, QTime
from PySide6.QtGui import QFont, QColor, QPixmap, QPainter, QBrush
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QColorDialog, QFileDialog, QFrame, QMenu,
    QMessageBox, QMdiArea, QMdiSubWindow, QTextEdit
)

CONFIG_DIR = os.path.expanduser("~/.jpmeta_apps")
CONFIG_FILE = os.path.join(CONFIG_DIR, "desktop_config.json")

# Win98 Palette
BG_TEAL = "#008080"
WIN_GRAY = "#c0c0c0"
WIN_DARK_GRAY = "#808080"
WIN_LIGHT_GRAY = "#ffffff"
WIN_BLACK = "#000000"
WIN_NAVY = "#000080"

DEFAULT_ASCII = [
    "      ______        __  __                ____  _____ ",
    "     / / __ \\__  __/ /_/ /_  ____  ____  / __ \\/ ___/ ",
    " __ / / /_/ / / / / __/ __ \\/ __ \\/ __ \\/ / / /\\__ \\  ",
    "/ /_/ / ____/ /_/ / /_/ / / / /_/ / / / / /_/ /___/ /  ",
    "\\____/_/    \\__, /\\__/_/ /_/\\____/_/ /_/\\____//____/   ",
    "           /____/                                      "
]


def get_wallpaper_config():
    color_hex, image_path, mode, text_val = BG_TEAL, "", "ascii", "JPythonOS"
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                cfg = json.load(f)
                color_hex = cfg.get("color", BG_TEAL)
                image_path = cfg.get("image", "")
                mode = cfg.get("mode", "ascii")
                text_val = cfg.get("text", "JPythonOS")
        except Exception:
            pass
    return color_hex, image_path, mode, text_val


def update_wallpaper(color=None, image_path=None):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    data = {"color": BG_TEAL, "image": "", "mode": "ascii", "text": "JPythonOS"}

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
        except Exception:
            pass

    if color is not None:
        data["color"] = color
        data["image"] = ""
    elif image_path is not None:
        data["image"] = image_path

    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

    app = QApplication.instance()
    for widget in app.topLevelWidgets():
        if isinstance(widget, JPythonOSDesktop):
            widget.reload_wallpaper()


class SettingsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QWidget {{ background-color: {WIN_GRAY}; color: {WIN_BLACK}; font-family: 'Tahoma'; font-size: 11px; }}
            QPushButton {{
                background-color: {WIN_GRAY};
                border-top: 2px solid {WIN_LIGHT_GRAY}; border-left: 2px solid {WIN_LIGHT_GRAY};
                border-right: 2px solid {WIN_BLACK}; border-bottom: 2px solid {WIN_BLACK};
                padding: 4px 10px; min-width: 75px;
            }}
            QPushButton:pressed {{
                border-top: 2px solid {WIN_BLACK}; border-left: 2px solid {WIN_BLACK};
                border-right: 2px solid {WIN_LIGHT_GRAY}; border-bottom: 2px solid {WIN_LIGHT_GRAY};
            }}
        """)

        layout = QVBoxLayout(self)
        group = QFrame(self)
        group.setStyleSheet(f"QFrame {{ border: 2px solid {WIN_DARK_GRAY}; margin-top: 4px; }}")
        group_layout = QVBoxLayout(group)

        group_layout.addWidget(QLabel("Desktop Background", group))
        btn_layout = QHBoxLayout()

        btn_default = QPushButton("Win98 Teal", group)
        btn_default.clicked.connect(lambda: update_wallpaper(color=BG_TEAL))
        btn_layout.addWidget(btn_default)

        btn_color = QPushButton("Pick Color...", group)
        btn_color.clicked.connect(self.pick_color)
        btn_layout.addWidget(btn_color)

        btn_image = QPushButton("Browse Image...", group)
        btn_image.clicked.connect(self.pick_image)
        btn_layout.addWidget(btn_image)

        group_layout.addLayout(btn_layout)
        layout.addWidget(group)

        close_layout = QHBoxLayout()
        close_layout.addStretch()
        btn_close = QPushButton("OK", self)
        btn_close.clicked.connect(self.close_parent)
        close_layout.addWidget(btn_close)
        layout.addLayout(close_layout)

    def close_parent(self):
        curr = self.parent()
        while curr:
            if isinstance(curr, QMdiSubWindow):
                curr.close()
                break
            curr = curr.parent()

    def pick_color(self):
        color = QColorDialog.getColor(QColor(BG_TEAL), self, "Select Background Color")
        if color.isValid():
            update_wallpaper(color=color.name())

    def pick_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Wallpaper", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path:
            update_wallpaper(image_path=path)


class JPythonOSDesktop(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JPythonOS Shell")
        self.showFullScreen()

        container = QWidget(self)
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.desktop_area = QMdiArea(self)
        self.desktop_area.subWindowActivated.connect(self.update_taskbar_apps)
        self.main_layout.addWidget(self.desktop_area)

        self.taskbar = self.create_taskbar()
        self.main_layout.addWidget(self.taskbar)

        self.setCentralWidget(container)
        self.reload_wallpaper()

    def reload_wallpaper(self):
        color_hex, image_path, mode, bg_text = get_wallpaper_config()
        screen_size = QApplication.primaryScreen().size()
        width, height = screen_size.width(), screen_size.height()

        canvas = QPixmap(width, height)
        painter = QPainter(canvas)

        if image_path and os.path.exists(image_path):
            img = QPixmap(image_path)
            if not img.isNull():
                scaled = img.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                painter.drawPixmap(0, 0, scaled)
            else:
                painter.fillRect(0, 0, width, height, QColor(color_hex))
        else:
            painter.fillRect(0, 0, width, height, QColor(color_hex))
            font = QFont("Monospace", 12, QFont.Bold)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            line_height = metrics.lineSpacing()
            start_y = (height - (line_height * len(DEFAULT_ASCII))) // 2 + metrics.ascent()

            for i, line in enumerate(DEFAULT_ASCII):
                text_rect = metrics.boundingRect(line)
                cx = (width - text_rect.width()) // 2
                cy = start_y + (i * line_height)
                painter.setPen(QColor(0, 0, 0, 130))
                painter.drawText(cx + 2, cy + 2, line)
                painter.setPen(QColor(255, 255, 255, 220))
                painter.drawText(cx, cy, line)

        painter.end()
        self.desktop_area.setBackground(QBrush(canvas))

    def create_subwindow(self, widget, title="Application", width=550, height=350):
        subwin = self.desktop_area.addSubWindow(widget)
        subwin.setWindowTitle(title)
        subwin.resize(width, height)
        subwin.show()
        self.update_taskbar_apps()
        return subwin

    def create_taskbar(self):
        taskbar = QFrame()
        taskbar.setFixedHeight(30)
        taskbar.setStyleSheet(f"""
            QFrame {{ background-color: {WIN_GRAY}; border-top: 2px solid {WIN_LIGHT_GRAY}; }}
            QPushButton {{
                background-color: {WIN_GRAY};
                border-top: 2px solid {WIN_LIGHT_GRAY}; border-left: 2px solid {WIN_LIGHT_GRAY};
                border-right: 2px solid {WIN_BLACK}; border-bottom: 2px solid {WIN_BLACK};
                font-family: 'Tahoma'; font-size: 11px; font-weight: bold; padding: 3px 8px;
            }}
            QLabel {{
                border-top: 2px solid {WIN_DARK_GRAY}; border-left: 2px solid {WIN_DARK_GRAY};
                border-right: 2px solid {WIN_LIGHT_GRAY}; border-bottom: 2px solid {WIN_LIGHT_GRAY};
                font-family: 'Tahoma'; font-size: 11px; padding: 2px 8px;
            }}
        """)

        layout = QHBoxLayout(taskbar)
        layout.setContentsMargins(2, 2, 2, 2)

        self.btn_start = QPushButton("🪟 JPythonOS")
        self.btn_start.setMenu(self.build_start_menu())
        layout.addWidget(self.btn_start)

        self.app_tasks_container = QWidget()
        self.app_tasks_layout = QHBoxLayout(self.app_tasks_container)
        self.app_tasks_layout.setContentsMargins(4, 0, 4, 0)
        self.app_tasks_layout.setSpacing(2)
        layout.addWidget(self.app_tasks_container)

        layout.addStretch()

        self.clock = QLabel()
        layout.addWidget(self.clock)

        timer = QTimer(self)
        timer.timeout.connect(self.update_clock)
        timer.start(1000)
        self.update_clock()

        return taskbar

    def update_taskbar_apps(self, _=None):
        while self.app_tasks_layout.count():
            item = self.app_tasks_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        active_win = self.desktop_area.activeSubWindow()

        for win in self.desktop_area.subWindowList():
            title = win.windowTitle() or "Application"
            btn = QPushButton(title)

            is_active = (win == active_win) and not win.isMinimized()
            if is_active:
                btn.setStyleSheet(f"background-color: #d4d0c8; border-top: 2px solid {WIN_BLACK}; border-left: 2px solid {WIN_BLACK}; border-right: 2px solid {WIN_LIGHT_GRAY}; border-bottom: 2px solid {WIN_LIGHT_GRAY}; font-family: 'Tahoma'; font-size: 11px; padding: 3px 6px; text-align: left;")
            else:
                btn.setStyleSheet(f"background-color: {WIN_GRAY}; border-top: 2px solid {WIN_LIGHT_GRAY}; border-left: 2px solid {WIN_LIGHT_GRAY}; border-right: 2px solid {WIN_BLACK}; border-bottom: 2px solid {WIN_BLACK}; font-family: 'Tahoma'; font-size: 11px; padding: 3px 6px; text-align: left;")

            btn.clicked.connect(lambda checked=False, target_win=win: self.handle_taskbar_click(target_win))
            self.app_tasks_layout.addWidget(btn)

    def handle_taskbar_click(self, subwin):
        if subwin.isMinimized() or not subwin.isVisible():
            subwin.showNormal()
            self.desktop_area.setActiveSubWindow(subwin)
        elif self.desktop_area.activeSubWindow() == subwin:
            subwin.showMinimized()
        else:
            subwin.showNormal()
            self.desktop_area.setActiveSubWindow(subwin)
        
        # If external PID attached, ensure focus call to system layer
        pid = getattr(subwin, "external_pid", None)
        if pid and shutil.which("xdotool"):
            subprocess.Popen(f"xdotool search --pid {pid} windowactivate", shell=True)

        self.update_taskbar_apps()

    def build_start_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{ background-color: {WIN_GRAY}; border: 2px solid {WIN_BLACK}; padding: 2px; }}
            QMenu::item {{ padding: 6px 24px 6px 12px; font-family: 'Tahoma'; font-size: 11px; color: {WIN_BLACK}; }}
            QMenu::item:selected {{ background-color: {WIN_NAVY}; color: #ffffff; }}
        """)

        act_terminal = menu.addAction("🖥️  Terminal")
        act_terminal.triggered.connect(self.launch_terminal)

        programs_menu = QMenu("📁  Programs", menu)
        python_menu = QMenu("🐍  Python Apps", programs_menu)
        java_menu = QMenu("☕  Java Apps", programs_menu)

        self.populate_programs_from_jpmeta(python_menu, java_menu)

        programs_menu.addMenu(python_menu)
        programs_menu.addMenu(java_menu)
        menu.addMenu(programs_menu)

        act_settings = menu.addAction("⚙️  Control Panel")
        act_settings.triggered.connect(self.open_settings)

        menu.addSeparator()

        act_shutdown = menu.addAction("💻  Shut Down...")
        act_shutdown.triggered.connect(self.shutdown_prompt)

        return menu

    def populate_programs_from_jpmeta(self, python_menu, java_menu):
        python_count = 0
        java_count = 0

        if os.path.exists(CONFIG_DIR):
            for file in sorted(os.listdir(CONFIG_DIR)):
                if file.endswith(".jpmeta"):
                    meta_path = os.path.join(CONFIG_DIR, file)
                    entries = self.parse_jpmeta(meta_path)

                    for entry in entries:
                        name = entry.get("name", "Unnamed App")
                        cmd = entry.get("exec", "")
                        app_type = str(entry.get("type", "")).lower()

                        if not cmd:
                            continue

                        is_java = "java" in app_type or cmd.endswith(".jar") or "java" in cmd

                        if is_java:
                            act = java_menu.addAction(f"📄  {name}")
                            act.triggered.connect(self.make_launch_handler(name, cmd))
                            java_count += 1
                        else:
                            act = python_menu.addAction(f"📄  {name}")
                            act.triggered.connect(self.make_launch_handler(name, cmd))
                            python_count += 1

        if python_count == 0:
            python_menu.addAction("(No Python .jpmeta apps found)").setEnabled(False)
        if java_count == 0:
            java_menu.addAction("(No Java .jpmeta apps found)").setEnabled(False)

    def parse_jpmeta(self, file_path):
        entries = []
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            try:
                parsed = json.loads(content)
                return parsed if isinstance(parsed, list) else [parsed]
            except json.JSONDecodeError:
                pass

            entry = {}
            for line in content.splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "[")) and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip().lower()
                    val = val.strip().strip('"').strip("'")
                    if key in ["name", "app_name", "title"]:
                        entry["name"] = val
                    elif key in ["exec", "command", "cmd", "run"]:
                        entry["exec"] = val
                    elif key in ["type", "runtime"]:
                        entry["type"] = val

            if entry.get("exec"):
                if not entry.get("name"):
                    entry["name"] = os.path.basename(file_path).replace(".jpmeta", "")
                entries.append(entry)
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
        return entries

    def make_launch_handler(self, name, cmd):
        return lambda checked=False: self.run_app_direct(name, cmd)

    def run_app_direct(self, name, command):
        """Spawns external process and syncs window layering using xdotool/WM flags."""
        try:
            proc = subprocess.Popen(command, shell=True)

            wrapper = QWidget()
            wrapper_layout = QVBoxLayout(wrapper)
            status_label = QLabel(f"<b>{name}</b><br><br>External process active.<br>(PID: {proc.pid})")
            status_label.setAlignment(Qt.AlignCenter)
            status_label.setStyleSheet(f"color: {WIN_BLACK}; font-family: 'Tahoma'; font-size: 11px;")
            wrapper_layout.addWidget(status_label)

            subwin = self.create_subwindow(wrapper, name, 420, 220)
            subwin.external_pid = proc.pid

            # Force external OS window to stay pinned above full-screen JPythonOS shell
            def raise_external_window():
                if shutil.which("xdotool"):
                    subprocess.Popen(f"xdotool search --pid {proc.pid} windowraise windowactivate", shell=True)
                elif shutil.which("wmctrl"):
                    subprocess.Popen(f"wmctrl -i -a $(wmctrl -lp | awk -v pid={proc.pid} '$3==pid {{print $1}}')", shell=True)

            QTimer.singleShot(600, raise_external_window)

            poll_timer = QTimer(subwin)

            def check_process():
                if proc.poll() is not None:
                    poll_timer.stop()
                    subwin.close()
                    self.update_taskbar_apps()

            poll_timer.timeout.connect(check_process)
            poll_timer.start(1000)

            subwin.destroyed.connect(lambda: proc.kill() if proc.poll() is None else None)
            self.update_taskbar_apps()

        except Exception as e:
            QMessageBox.critical(self, "Launch Error", f"Failed to run command:\n{command}\n\nError: {e}")

    def launch_terminal(self):
        console = QTextEdit()
        console.setStyleSheet("background-color: #000000; color: #ffffff; font-family: monospace;")
        console.setText("JPythonOS Shell Terminal [v1.0]\nReady.\n\n$ ")
        self.create_subwindow(console, "Terminal", 550, 350)

    def update_clock(self):
        self.clock.setText(QTime.currentTime().toString("hh:mm AP"))

    def open_settings(self):
        for subwin in self.desktop_area.subWindowList():
            if subwin.windowTitle() == "Display Properties":
                subwin.showNormal()
                self.desktop_area.setActiveSubWindow(subwin)
                return

        widget = SettingsWidget()
        self.create_subwindow(widget, "Display Properties", 380, 180)

    def shutdown_prompt(self):
        reply = QMessageBox.question(
            self, "Shut Down Windows",
            "Are you sure you want to shut down JPythonOS?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            QApplication.quit()


if __name__ == "__main__":
    os.makedirs(CONFIG_DIR, exist_ok=True)
    app = QApplication(sys.argv)
    window = JPythonOSDesktop()
    window.show()
    sys.exit(app.exec())
