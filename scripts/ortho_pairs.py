"""Create local reference sheets, showing ADOP on the left and NAIP on the right."""
import json
from pathlib import Path

from PIL import Image, ImageDraw
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds


def main():
    directory = Path("derived/references")
    refs = json.loads((directory / "index.json").read_text())
    with rasterio.open("derived/ortho.tif") as src:
        for offset in range(0, len(refs), 15):
            canvas = Image.new("RGB", (3*448, 5*246))
            draw = ImageDraw.Draw(canvas)
            for i, ref in enumerate(refs[offset:offset+15]):
                x, y = 448*(i % 3), 246*(i // 3)
                crop = from_bounds(*ref["bounds"], src.transform)
                data = src.read(window=crop, out_shape=(3,224,224), boundless=True,
                                resampling=Resampling.bilinear)
                canvas.paste(Image.fromarray(data.transpose(1,2,0)), (x, y+22))
                with Image.open(directory / (ref["id"]+".jpg")) as b:
                    canvas.paste(b.resize((224,224)), (x+224, y+22))
                draw.text((x+5,y+4), ref["id"]+" | ADOP", fill="white")
                draw.text((x+229,y+4), "NAIP", fill="white")
            canvas.save(directory.parent / f"ortho_pairs_{offset//15+1}.jpg", quality=90)


if __name__ == "__main__":
    main()
