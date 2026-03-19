# AC Capture Tool V3

A lightweight capture tool designed for Animal Crossing speedrunning.

## Features

- Custom capture area (square / rectangle)
- Overlay grids (Wild World / City Folk)
- Hotkey capture
- Profiles system
- Persistent settings

## Usage

Run the app and:
- Select capture area
- Choose grid (optional)
- Press your hotkey to capture

## Build

```bash
pyinstaller --onefile --windowed --icon=icon.ico --name "AC Capture Tool V3" --add-data "wwgrid.png;." --add-data "cfgrid.png;." --add-data "icon.ico;." ac_capture_tool.py
