#!/usr/bin/env python3
"""Generate Android launcher resources from the supplied Android 11 artwork."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "overlays/android11/android11-app-icon-master.png"
APP_MAIN = ROOT / "runtime/qubevm/qube-android-app/src/main"
RES = APP_MAIN / "res"
VIEWPORT = 256
ART_CENTER = (128.0, 128.0)
ART_RADIUS = 118.0
DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}

def circle_mask(size, center, radius):
    width, height = size
    scale = 4
    high = Image.new("L", (width * scale, height * scale), 0)
    draw = ImageDraw.Draw(high)
    cx, cy = center
    draw.ellipse((
        round((cx - radius) * scale), round((cy - radius) * scale),
        round((cx + radius) * scale), round((cy + radius) * scale)
    ), fill=255)
    return high.resize((width, height), Image.Resampling.LANCZOS)

def write_xml(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

def main():
    if not MASTER.is_file():
        raise SystemExit(f"Original Android 11 art missing: {MASTER}")
    if not (APP_MAIN / "AndroidManifest.xml").is_file():
        raise SystemExit(f"Android application module missing: {APP_MAIN}")
    master = Image.open(MASTER).convert("RGB")
    if master.size != (VIEWPORT, VIEWPORT):
        raise SystemExit(f"Expected {VIEWPORT}x{VIEWPORT} master; got {master.size}.")

    foreground = master.convert("RGBA")
    foreground.putalpha(circle_mask(master.size, ART_CENTER, ART_RADIUS))
    foreground_dir = RES / "drawable-nodpi"
    foreground_dir.mkdir(parents=True, exist_ok=True)
    foreground.save(foreground_dir / "android11_icon_foreground.png", optimize=True)

    write_xml(RES / "values/android11_icon_colors.xml", [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<resources>",
        '    <color name="android11_icon_background">#083043</color>',
        "</resources>",
    ])
    adaptive_xml = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">',
        '    <background android:drawable="@color/android11_icon_background" />',
        '    <foreground android:drawable="@drawable/android11_icon_foreground" />',
        "</adaptive-icon>",
    ]
    write_xml(RES / "mipmap-anydpi-v26/ic_launcher.xml", adaptive_xml)
    write_xml(RES / "mipmap-anydpi-v26/ic_launcher_round.xml", adaptive_xml)

    for density, pixels in DENSITIES.items():
        directory = RES / f"mipmap-{density}"
        directory.mkdir(parents=True, exist_ok=True)
        icon = master.resize((pixels, pixels), Image.Resampling.LANCZOS)
        icon.save(directory / "ic_launcher.png", optimize=True)
        icon.save(directory / "ic_launcher_round.png", optimize=True)
    print("Adaptive Android launcher icon generated from the supplied original artwork.")

if __name__ == "__main__":
    main()
