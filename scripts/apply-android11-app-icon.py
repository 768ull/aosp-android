#!/usr/bin/env python3
"""Generate native Android launcher resources from the supplied Android 11 artwork."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "overlays/android11/android11-app-icon-master.png"
APP_MAIN = ROOT / "runtime/qubevm/qube-android-app/src/main"
RES = APP_MAIN / "res"

NAVY = (8, 48, 67)
VIEWPORT = 432
ART_CENTER = (216.0, 216.0)
ART_RADIUS = 200.0
DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def circle_mask(size, center, radius):
    width, height = size
    scale = 4
    high = Image.new("L", (width * scale, height * scale), 0)
    draw = ImageDraw.Draw(high)
    cx, cy = center
    draw.ellipse(
        (round((cx - radius) * scale), round((cy - radius) * scale),
         round((cx + radius) * scale), round((cy + radius) * scale)),
        fill=255,
    )
    return high.resize((width, height), Image.Resampling.LANCZOS)


def main():
    if not MASTER.is_file():
        raise SystemExit(f"Imagem adaptada não encontrada: {MASTER}")
    if not (APP_MAIN / "AndroidManifest.xml").is_file():
        raise SystemExit(f"Módulo Android não encontrado: {APP_MAIN}")

    master = Image.open(MASTER).convert("RGB")
    if master.size != (VIEWPORT, VIEWPORT):
        raise SystemExit(f"Esperado ícone {VIEWPORT}x{VIEWPORT}; encontrado {master.size}.")

    foreground = master.convert("RGBA")
    foreground.putalpha(circle_mask(master.size, ART_CENTER, ART_RADIUS))
    foreground_dir = RES / "drawable-nodpi"
    foreground_dir.mkdir(parents=True, exist_ok=True)
    foreground.save(foreground_dir / "android11_icon_foreground.png", optimize=True)

    values_dir = RES / "values"
    values_dir.mkdir(parents=True, exist_ok=True)
    (values_dir / "android11_icon_colors.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\\n'
        '<resources>\\n'
        '    <color name="android11_icon_background">#083043</color>\\n'
        '</resources>\\n',
        encoding="utf-8",
    )

    adaptive_dir = RES / "mipmap-anydpi-v26"
    adaptive_dir.mkdir(parents=True, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\\n'
        '    <background android:drawable="@color/android11_icon_background" />\\n'
        '    <foreground android:drawable="@drawable/android11_icon_foreground" />\\n'
        '</adaptive-icon>\\n'
    )
    (adaptive_dir / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
    (adaptive_dir / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")

    opaque = master.convert("RGB")
    for density, pixels in DENSITIES.items():
        directory = RES / f"mipmap-{density}"
        directory.mkdir(parents=True, exist_ok=True)
        icon = opaque.resize((pixels, pixels), Image.Resampling.LANCZOS)
        icon.save(directory / "ic_launcher.png", optimize=True)
        icon.save(directory / "ic_launcher_round.png", optimize=True)

    print("Ícone adaptativo Android 11 gerado a partir da arte original:")
    print(f"  origem: {MASTER.relative_to(ROOT)} ({VIEWPORT}x{VIEWPORT})")
    print("  camadas adaptativas: foreground circular + fundo #083043")
    print("  mipmaps: " + ", ".join(f"{name}={size}px" for name, size in DENSITIES.items()))


if __name__ == "__main__":
    main()
