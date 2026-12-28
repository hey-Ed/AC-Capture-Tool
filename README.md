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

##  Auto-save

Useful to feed another program that reads map screenshots from a folder.

1. Open **Settings** and tick **Auto-save captures**
2. Choose the folder where captures are saved (the button below the checkbox lets you change it later)
3. Every capture (hotkey or **Test** button) is now saved there as a PNG

The saved picture is your exact selection: it is not stretched and has no grid, even if the preview does.

### Using it with ACCF Tools

**ACCF Tools**, made by sealpup, can find the acre Jingle will be in from a City Folk map screenshot.

1. Choose the `screenshot_here` folder of ACCF Tools as the save folder
2. Turn on **Find Automatically** in ACCF Tools
3. Select the map as tightly as possible, then press your capture key

---

##  Preview

![App Preview](preview.png)

---

##  Build from source

```bash
pyinstaller --onefile --windowed --icon=icon.ico --name "AC Capture Tool V4" --add-data "wwgrid.png;." --add-data "cfgrid.png;." --add-data "icon.ico;." ac_capture_tool.py
```
