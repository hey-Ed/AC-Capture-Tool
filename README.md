# AC Capture Tool V3

A lightweight capture tool designed for Animal Crossing speedrunning.

---

##  Download

➡️ Download the latest version here:  
👉 [Releases](../../releases)

Download the `.exe` file to use the tool directly (no installation required).

---

##  Features

- Custom capture area (square / rectangle)
- Overlay grids (Wild World / City Folk)
- Hotkey capture
- Profiles system
- Persistent settings

---

##  Preview

![App Preview](preview.png)

---

##  Build from source

```bash
pyinstaller --onefile --windowed --icon=icon.ico --name "AC Capture Tool V3" --add-data "wwgrid.png;." --add-data "cfgrid.png;." --add-data "icon.ico;." ac_capture_tool.py
