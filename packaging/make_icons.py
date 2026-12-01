"""Render the app icon (same drawing as the in-app icon) to the PNG/ICO files Windows packaging needs.

  python packaging/make_icons.py OUTDIR
Writes OUTDIR/app.ico and MSIX logos OUTDIR/Assets/*.png.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

from latvian_dictationapp.ui.icons import mic_icon  # noqa: E402


def render(size: int, canvas: tuple[int, int] | None = None) -> QImage:
    w, h = canvas or (size, size)
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    pm = mic_icon(False, size).pixmap(QSize(size, size))
    p = QPainter(img)
    p.drawPixmap((w - size) // 2, (h - size) // 2, pm)
    p.end()
    return img


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "build/icons")
    (out / "Assets").mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    render(256).save(str(out / "app.ico"))
    render(44).save(str(out / "Assets" / "Square44x44Logo.png"))
    render(150).save(str(out / "Assets" / "Square150x150Logo.png"))
    render(50).save(str(out / "Assets" / "StoreLogo.png"))
    render(150, (310, 150)).save(str(out / "Assets" / "Wide310x150Logo.png"))
    print(f"icons written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
