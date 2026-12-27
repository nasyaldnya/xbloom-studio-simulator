"""Import only the selected product photos locally. Does not install or modify the APK."""
import sys
import zipfile
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / "local"
folder.mkdir(exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as app:
    for color, suffix in (("black", ""), ("white", "_white")):
        for dpi in ("xxxhdpi", "xxhdpi", "xhdpi"):
            name = f"res/mipmap-{dpi}-v4/bind_img_j15_large_home{suffix}.png"
            if name not in app.namelist():
                continue
            if app.getinfo(name).file_size > 5000000:
                raise ValueError("Unexpected file size")
            raw = app.read(name)
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Expected PNG")
            (folder / (color + ".png")).write_bytes(raw)
            print(color, name)
            break
        else:
            raise SystemExit("This APK does not contain the named Studio photos.")
