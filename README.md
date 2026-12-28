# AC Capture Tool V4

A lightweight capture tool designed for Animal Crossing speedrunning.

---

##  Download

➡️ Download the latest version here:  
👉 [Releases](../../releases)

Download the `.exe` file to use the tool directly (no installation required).

---

##  Features

- Game selection (City Folk / Wild World / Other)
- Free capture area: select the map to the exact pixel
- City Folk & Wild World: preview automatically stretched back into a perfect square
- Overlay grids (City Folk / Wild World), can be turned off in the settings
- Other games: the preview keeps the selection's width/height ratio
- Hotkey capture
- Auto-save: every capture can be saved as a PNG in the folder of your choice (original pixels, no stretching, no grid)
- Profiles system
- Persistent settings

---

##  Preview

![App Preview](preview.png)

---

##  Build from source

```bash
pyinstaller --onefile --windowed --icon=icon.ico --name "AC Capture Tool V4" --add-data "wwgrid.png;." --add-data "cfgrid.png;." --add-data "icon.ico;." ac_capture_tool.py
