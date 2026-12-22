"""One-time conversion of dragon.png into a multi-size .ico."""

from pathlib import Path

from PIL import Image

SIZES = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
DEFAULT_SRC = Path(r"C:\Users\Tushar\Downloads\dragon.png")


def convert(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(src).convert("RGBA")
    resized = [image.resize(size, Image.Resampling.LANCZOS) for size in SIZES]
    resized[0].save(dest, format="ICO", sizes=SIZES, append_images=resized[1:])
    return dest


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    src = DEFAULT_SRC
    if not src.is_file():
        alt = root / "assets" / "dragon.png"
        if alt.is_file():
            src = alt
        else:
            raise SystemExit(f"Source PNG not found: {DEFAULT_SRC}")
    dest = root / "assets" / "dragon.ico"
    convert(src, dest)
    print(f"Wrote {dest}")


if __name__ == "__main__":
    main()
