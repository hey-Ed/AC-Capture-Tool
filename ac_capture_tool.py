import sys
import json
import os

from pynput import keyboard as pynput_keyboard

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton,
    QVBoxLayout, QComboBox, QFrame, QHBoxLayout,
    QSizePolicy, QInputDialog
)
from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QColor, QPixmap, QImage, QIcon

import mss
from PIL import Image


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


SETTINGS_FILE = "settings.json"
PROFILES_FILE = "profiles.json"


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
    def __init__(self, parent, mode):
        super().__init__()
        self.parent = parent
        self.mode = mode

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

        rect = QRect(self.start, self.end)

        if self.mode == "square":
            size = min(abs(rect.width()), abs(rect.height()))
            rect.setWidth(size)
            rect.setHeight(size)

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

        rect = QRect(self.start, self.end)

        if self.mode == "square":
            size = min(abs(rect.width()), abs(rect.height()))
            rect.setWidth(size)
            rect.setHeight(size)

        painter.drawRect(rect)


class GridOverlay(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grid_pixmap = None

    def set_grid_image(self, pixmap):
        self.grid_pixmap = pixmap
        self.update_grid()

    def update_grid(self):
        if self.grid_pixmap is None:
            self.clear()
            return

        scaled = self.grid_pixmap.scaled(
            self.width(),
            self.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        self.setPixmap(scaled)

    def resizeEvent(self, event):
        self.update_grid()
        super().resizeEvent(event)


class CaptureTool(QWidget):
    def __init__(self):
        super().__init__()

        self.settings = load_settings()
        self.profiles = load_profiles()

        self.capture_area = self.settings.get("capture_area")
        self.capture_mode = self.settings.get("mode", "square")
        self.grid_type = self.settings.get("grid", "None")
        self.capture_key = self.settings.get("key", "f8")

        self.raw_image = None

        self.grid_images = {
            "Wild World": QPixmap(resource_path("wwgrid.png")),
            "City Folk": QPixmap(resource_path("cfgrid.png"))
        }

        self.setWindowTitle("AC Capture Tool V3")
        self.setWindowIcon(QIcon(resource_path("icon.ico")))
        self.resize(350, 450)
        self.setMinimumSize(200, 150)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)

        self.init_ui()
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
        layout.addWidget(self.preview)

        self.setLayout(layout)

        self.grid_overlay = GridOverlay(self)

        self.settings_popup = QFrame(self)
        self.settings_popup.setStyleSheet("background-color: #333; border-radius: 8px;")
        self.settings_popup.setVisible(False)

        popup_layout = QVBoxLayout()

        self.mode_menu = QComboBox()
        self.mode_menu.addItems(["square", "rectangle"])
        self.mode_menu.setCurrentText(self.capture_mode)
        self.mode_menu.currentTextChanged.connect(self.set_mode)
        popup_layout.addWidget(self.mode_menu)

        self.grid_menu = QComboBox()
        self.grid_menu.addItems(["None", "Wild World", "City Folk"])
        self.grid_menu.setCurrentText(self.grid_type)
        self.grid_menu.currentTextChanged.connect(self.set_grid)
        popup_layout.addWidget(self.grid_menu)

        self.key_button = QPushButton(f"Key: {self.capture_key.upper()}")
        self.key_button.clicked.connect(self.open_key_window)
        popup_layout.addWidget(self.key_button)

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
            "mode": self.capture_mode,
            "grid": self.grid_type,
            "key": self.capture_key,
            "window_size": [self.width(), self.height()]
        }
        save_profiles(self.profiles)

    def load_profile(self, name):
        profile = self.profiles.get(name)
        if not profile:
            return

        self.capture_area = profile.get("capture_area")
        self.capture_mode = profile.get("mode", "square")
        self.grid_type = profile.get("grid", "None")
        self.capture_key = profile.get("key", "f8")

        size = profile.get("window_size", [350, 450])
        self.resize(size[0], size[1])

        self.mode_menu.setCurrentText(self.capture_mode)
        self.grid_menu.setCurrentText(self.grid_type)
        self.key_button.setText(f"Key: {self.capture_key.upper()}")

        if self.grid_type != "None":
            self.grid_overlay.set_grid_image(self.grid_images[self.grid_type])

    def resizeEvent(self, event):
        self.update_preview()
        self.update_grid_position()
        super().resizeEvent(event)

    def update_grid_position(self):
        self.grid_overlay.setGeometry(self.preview.geometry())

    def save_current_settings(self):
        save_settings({
            "capture_area": self.capture_area,
            "mode": self.capture_mode,
            "grid": self.grid_type,
            "key": self.capture_key
        })

    def toggle_settings(self):
        if self.settings_popup.isVisible():
            self.settings_popup.hide()
            return

        pos = self.settings_button.mapToGlobal(QPoint(0, self.settings_button.height()))
        self.settings_popup.move(self.mapFromGlobal(pos))
        self.settings_popup.resize(220, 180)
        self.settings_popup.show()
        self.settings_popup.raise_()

    def set_mode(self, val):
        self.capture_mode = val
        if val == "rectangle":
            self.grid_type = "None"
            self.grid_menu.setCurrentText("None")
            self.grid_overlay.set_grid_image(None)
        self.save_current_settings()

    def set_grid(self, val):
        if self.capture_mode != "square":
            self.grid_menu.setCurrentText("None")
            self.grid_overlay.set_grid_image(None)
            return

        self.grid_type = val
        if val == "None":
            self.grid_overlay.set_grid_image(None)
        else:
            self.grid_overlay.set_grid_image(self.grid_images[val])

        self.save_current_settings()

    def start_listener(self):
        def on_press(key):
            try:
                if key.char == self.capture_key:
                    self.capture_screen()
            except:
                if key.name == self.capture_key:
                    self.capture_screen()

        self.listener = pynput_keyboard.Listener(on_press=on_press)
        self.listener.start()

    def open_key_window(self):
        self.key_window = KeyCaptureWindow()
        self.key_window.key_selected.connect(self.set_new_key)
        self.key_window.show()

    def set_new_key(self, key):
        self.capture_key = key
        self.key_button.setText(f"Key: {key.upper()}")
        self.key_window.close()
        self.save_current_settings()

    def select_area(self):
        self.overlay = Overlay(self, self.capture_mode)
        self.overlay.show()

    def capture_screen(self):
        if not self.capture_area:
            return

        with mss.mss() as sct:
            img = sct.grab(self.capture_area)
            self.raw_image = Image.frombytes("RGB", img.size, img.rgb)

        self.update_preview()

    def update_preview(self):
        if self.raw_image is None:
            return

        img = self.raw_image.convert("RGBA")
        data = img.tobytes("raw", "RGBA")

        qimg = QImage(data, img.width, img.height, QImage.Format.Format_RGBA8888)
        pixmap = QPixmap.fromImage(qimg)

        scaled = pixmap.scaled(
            self.preview.width(),
            self.preview.height(),
            Qt.AspectRatioMode.KeepAspectRatio
        )

        self.preview.setPixmap(scaled)

        self.update_grid_position()

        if self.grid_type != "None":
            self.grid_overlay.set_grid_image(self.grid_images[self.grid_type])

        self.grid_overlay.raise_()
        self.settings_popup.raise_()


app = QApplication(sys.argv)
window = CaptureTool()
window.show()
sys.exit(app.exec())