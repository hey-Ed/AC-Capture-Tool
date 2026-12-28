import sys
import json
import os
from datetime import datetime

from pynput import keyboard as pynput_keyboard

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton,
    QVBoxLayout, QComboBox, QFrame, QHBoxLayout,
    QSizePolicy, QInputDialog, QCheckBox, QFileDialog
)
from PyQt6.QtCore import Qt, QRect, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QColor, QPixmap, QImage, QIcon

import mss
from PIL import Image


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


APP_TITLE = "AC Capture Tool V4"
SETTINGS_FILE = "settings.json"
PROFILES_FILE = "profiles.json"

# Games whose map is a perfect square in-game but is not displayed with
# square pixels on screen: the capture is stretched back into a square.
SQUARE_MAP_GAMES = ("City Folk", "Wild World")
GAMES = ["City Folk", "Wild World", "Other"]


def read_game_settings(data):
    """Return (game, show_grid) from settings or a profile.
    Older versions stored "mode" (square/rectangle) and "grid" instead."""
    if "game" in data:
        game = data["game"] if data["game"] in GAMES else "Other"
        return game, data.get("show_grid", True)

    old_grid = data.get("grid", "None")
    if old_grid in SQUARE_MAP_GAMES:
        return old_grid, True
    return "Other", True


def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        return {}
    with open(SETTINGS_FILE, "r") as f:
        return json.load(f)


def save_settings(data):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f, indent=4)


def load_profiles():
    if not os.path.exists(PROFILES_FILE):
        return {}
    with open(PROFILES_FILE, "r") as f:
        return json.load(f)


def save_profiles(data):
    with open(PROFILES_FILE, "w") as f:
        json.dump(data, f, indent=4)


class KeyCaptureWindow(QWidget):
    key_selected = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Set Capture Key")
        self.setFixedSize(250, 100)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)

        layout = QVBoxLayout()
        label = QLabel("Press any key...")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        self.setLayout(layout)

        self.listener = pynput_keyboard.Listener(on_press=self.on_press)
        self.listener.start()

    def on_press(self, key):
        try:
            new_key = key.char
        except:
            new_key = key.name

        self.key_selected.emit(new_key)
        self.listener.stop()


class Overlay(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent

        self.start = QPoint()
        self.end = QPoint()

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.showFullScreen()
        self.setWindowOpacity(0.3)
        self.setStyleSheet("background-color: black;")
        self.setCursor(Qt.CursorShape.CrossCursor)

    def mousePressEvent(self, event):
        self.start = event.position().toPoint()
        self.end = self.start
        self.update()

    def mouseMoveEvent(self, event):
        self.end = event.position().toPoint()
        self.update()

    def mouseReleaseEvent(self, event):
        self.end = event.position().toPoint()

        rect = QRect(self.start, self.end).normalized()

        if rect.width() < 2 or rect.height() < 2:
            self.close()
            return

        screen = QApplication.screenAt(self.mapToGlobal(rect.center()))
        ratio = screen.devicePixelRatio()

        global_top_left = self.mapToGlobal(rect.topLeft())

        self.parent.capture_area = {
            "left": int(global_top_left.x() * ratio),
            "top": int(global_top_left.y() * ratio),
            "width": int(rect.width() * ratio),
            "height": int(rect.height() * ratio)
        }

        self.parent.save_current_settings()
        self.close()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(QPen(QColor(255, 0, 0), 2))

        painter.drawRect(QRect(self.start, self.end).normalized())


class CaptureTool(QWidget):
    # The keyboard listener runs in its own thread: go through a signal so
    # that the capture is always done in the interface thread.
    capture_requested = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.settings = load_settings()
        self.profiles = load_profiles()

        self.capture_area = self.settings.get("capture_area")
        self.game, self.show_grid = read_game_settings(self.settings)
        self.capture_key = self.settings.get("key", "f8")
        self.save_folder = self.settings.get("save_folder", "")
        self.auto_save = bool(self.settings.get("auto_save", False) and self.save_folder)

        self.raw_image = None
        self.key_held = False

        self.grid_images = {
            "Wild World": QPixmap(resource_path("wwgrid.png")),
            "City Folk": QPixmap(resource_path("cfgrid.png"))
        }

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(QIcon(resource_path("icon.ico")))
        self.resize(350, 450)
        self.setMinimumSize(200, 150)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)

        self.title_timer = QTimer(self)
        self.title_timer.setSingleShot(True)
        self.title_timer.timeout.connect(lambda: self.setWindowTitle(APP_TITLE))

        self.init_ui()
        self.capture_requested.connect(self.capture_screen)
        self.start_listener()

    def init_ui(self):
        layout = QVBoxLayout()

        self.settings_button = QPushButton("Settings")
        self.settings_button.clicked.connect(self.toggle_settings)
        layout.addWidget(self.settings_button)

        action_layout = QHBoxLayout()

        btn_area = QPushButton("Select Area")
        btn_area.clicked.connect(self.select_area)
        action_layout.addWidget(btn_area)

        btn_test = QPushButton("Test")
        btn_test.clicked.connect(self.capture_screen)
        btn_test.setMaximumWidth(60)
        action_layout.addWidget(btn_test)

        layout.addLayout(action_layout)

        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview.setStyleSheet("background-color: #222;")
        self.preview.setMinimumSize(1, 1)
        layout.addWidget(self.preview)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #f88;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        self.setLayout(layout)

        self.settings_popup = QFrame(self)
        self.settings_popup.setStyleSheet("background-color: #333; border-radius: 8px;")
        self.settings_popup.setVisible(False)

        popup_layout = QVBoxLayout()

        game_row = QHBoxLayout()
        game_label = QLabel("Game:")
        game_label.setStyleSheet("color: white;")
        game_row.addWidget(game_label)

        self.game_menu = QComboBox()
        self.game_menu.addItems(GAMES)
        self.game_menu.setCurrentText(self.game)
        self.game_menu.currentTextChanged.connect(self.set_game)
        self.game_menu.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        game_row.addWidget(self.game_menu)
        popup_layout.addLayout(game_row)

        self.grid_checkbox = QCheckBox("Show grid")
        self.grid_checkbox.setStyleSheet("QCheckBox { color: white; } QCheckBox:disabled { color: #777; }")
        self.grid_checkbox.setChecked(self.show_grid)
        self.grid_checkbox.toggled.connect(self.set_show_grid)
        popup_layout.addWidget(self.grid_checkbox)
        self.update_grid_checkbox()

        self.key_button = QPushButton(f"Key: {self.capture_key.upper()}")
        self.key_button.clicked.connect(self.open_key_window)
        popup_layout.addWidget(self.key_button)

        self.auto_save_checkbox = QCheckBox("Auto-save captures")
        self.auto_save_checkbox.setStyleSheet("color: white;")
        self.auto_save_checkbox.setChecked(self.auto_save)
        self.auto_save_checkbox.toggled.connect(self.set_auto_save)
        popup_layout.addWidget(self.auto_save_checkbox)

        self.folder_button = QPushButton()
        self.folder_button.clicked.connect(self.choose_save_folder)
        popup_layout.addWidget(self.folder_button)
        self.update_folder_button()

        self.profile_menu = QComboBox()
        self.profile_menu.addItems(["Profile", "Save Profile", "Load Profile"])
        self.profile_menu.currentTextChanged.connect(self.handle_profile)
        popup_layout.addWidget(self.profile_menu)

        self.settings_popup.setLayout(popup_layout)

    def handle_profile(self, val):
        if val == "Save Profile":
            name, ok = QInputDialog.getText(self, "Save Profile", "Profile name:")
            if ok and name:
                self.save_profile(name)

        elif val == "Load Profile":
            if not self.profiles:
                return
            name, ok = QInputDialog.getItem(
                self, "Load Profile", "Choose profile:",
                list(self.profiles.keys()), 0, False
            )
            if ok:
                self.load_profile(name)

        self.profile_menu.setCurrentText("Profile")

    def save_profile(self, name):
        self.profiles[name] = {
            "capture_area": self.capture_area,
            "game": self.game,
            "show_grid": self.show_grid,
            "key": self.capture_key,
            "window_size": [self.width(), self.height()]
        }
        save_profiles(self.profiles)

    def load_profile(self, name):
        profile = self.profiles.get(name)
        if not profile:
            return

        self.capture_area = profile.get("capture_area")
        self.game, self.show_grid = read_game_settings(profile)
        self.capture_key = profile.get("key", "f8")

        size = profile.get("window_size", [350, 450])
        self.resize(size[0], size[1])

        self.game_menu.blockSignals(True)
        self.game_menu.setCurrentText(self.game)
        self.game_menu.blockSignals(False)
        self.grid_checkbox.blockSignals(True)
        self.grid_checkbox.setChecked(self.show_grid)
        self.grid_checkbox.blockSignals(False)
        self.update_grid_checkbox()
        self.key_button.setText(f"Key: {self.capture_key.upper()}")

        self.save_current_settings()
        self.update_preview()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_preview()

    def save_current_settings(self):
        save_settings({
            "capture_area": self.capture_area,
            "game": self.game,
            "show_grid": self.show_grid,
            "key": self.capture_key,
            "auto_save": self.auto_save,
            "save_folder": self.save_folder
        })

    def toggle_settings(self):
        if self.settings_popup.isVisible():
            self.settings_popup.hide()
            return

        pos = self.settings_button.mapToGlobal(QPoint(0, self.settings_button.height()))
        self.settings_popup.move(self.mapFromGlobal(pos))
        self.settings_popup.adjustSize()
        self.settings_popup.resize(220, self.settings_popup.sizeHint().height())
        self.settings_popup.show()
        self.settings_popup.raise_()

    def set_game(self, val):
        self.game = val
        self.update_grid_checkbox()
        self.save_current_settings()
        self.update_preview()

    def set_show_grid(self, checked):
        self.show_grid = checked
        self.save_current_settings()
        self.update_preview()

    def update_grid_checkbox(self):
        # Only City Folk and Wild World have a grid
        self.grid_checkbox.setEnabled(self.game in SQUARE_MAP_GAMES)

    def set_auto_save(self, checked):
        if checked and not self.save_folder and not self.choose_save_folder():
            # No folder chosen: there is nowhere to save
            self.auto_save_checkbox.setChecked(False)
            return
        self.auto_save = checked
        self.error_label.hide()
        self.save_current_settings()

    def choose_save_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choose where captures are saved", self.save_folder
        )
        if not folder:
            return False
        self.save_folder = os.path.normpath(folder)
        self.error_label.hide()
        self.update_folder_button()
        self.save_current_settings()
        return True

    def update_folder_button(self):
        if not self.save_folder:
            self.folder_button.setText("Choose folder...")
            self.folder_button.setToolTip("")
            return
        name = os.path.basename(self.save_folder) or self.save_folder
        text = self.folder_button.fontMetrics().elidedText(
            f"Folder: {name}", Qt.TextElideMode.ElideRight, 180
        )
        self.folder_button.setText(text.replace("&", "&&"))
        self.folder_button.setToolTip(self.save_folder)

    def start_listener(self):
        def is_capture_key(key):
            return self.capture_key in (
                getattr(key, "char", None), getattr(key, "name", None)
            )

        def on_press(key):
            # Holding the key down repeats it: only capture once per press
            if is_capture_key(key) and not self.key_held:
                self.key_held = True
                self.capture_requested.emit()

        def on_release(key):
            if is_capture_key(key):
                self.key_held = False

        self.listener = pynput_keyboard.Listener(
            on_press=on_press, on_release=on_release
        )
        self.listener.start()

    def open_key_window(self):
        self.key_window = KeyCaptureWindow()
        self.key_window.key_selected.connect(self.set_new_key)
        self.key_window.show()

    def set_new_key(self, key):
        self.capture_key = key
        self.key_held = False
        self.key_button.setText(f"Key: {key.upper()}")
        self.key_window.close()
        self.save_current_settings()

    def select_area(self):
        self.overlay = Overlay(self)
        self.overlay.show()

    def capture_screen(self):
        if not self.capture_area:
            return

        with mss.mss() as sct:
            img = sct.grab(self.capture_area)
            self.raw_image = Image.frombytes("RGB", img.size, img.rgb)

        self.update_preview()

        if self.auto_save:
            self.save_capture()

    def save_capture(self):
        """Save the capture exactly as it is on screen: not stretched, no grid."""
        name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = os.path.join(self.save_folder, name + ".png")
        n = 2
        while os.path.exists(path):
            path = os.path.join(self.save_folder, f"{name}_{n}.png")
            n += 1

        # Write under a temporary name first, so that a program watching the
        # folder never opens a half-written picture.
        temp = path + ".tmp"
        try:
            self.raw_image.save(temp, "PNG")
            os.replace(temp, path)
        except OSError as e:
            self.error_label.setText(f"Capture not saved: {e.strerror or e}\n{self.save_folder}")
            self.error_label.show()
            return

        self.error_label.hide()
        self.setWindowTitle(f"Saved: {os.path.basename(path)}")
        self.title_timer.start(3000)

    def update_preview(self):
        if self.raw_image is None:
            return

        img = self.raw_image.convert("RGBA")
        data = img.tobytes("raw", "RGBA")

        qimg = QImage(data, img.width, img.height, QImage.Format.Format_RGBA8888)
        pixmap = QPixmap.fromImage(qimg)

        if self.game in SQUARE_MAP_GAMES:
            # The map is a perfect square in-game but the game does not use
            # square pixels: stretch the capture back into a square.
            side = min(self.preview.width(), self.preview.height())
            scaled = pixmap.scaled(
                side, side,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

            if self.show_grid:
                grid = self.grid_images[self.game].scaled(
                    side, side,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                painter = QPainter(scaled)
                painter.drawPixmap(0, 0, grid)
                painter.end()
        else:
            # Other games: keep the selection's own width/height ratio
            scaled = pixmap.scaled(
                self.preview.width(),
                self.preview.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

        self.preview.setPixmap(scaled)
        self.settings_popup.raise_()


app = QApplication(sys.argv)
window = CaptureTool()
window.show()
sys.exit(app.exec())