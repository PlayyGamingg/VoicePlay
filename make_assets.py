"""Tạo logo Voice Play: hình micro màu trắng trên nền xanh dương (PNG + ICO)."""
from PIL import Image, ImageDraw
import os

BLUE = (22, 119, 255, 255)
WHITE = (255, 255, 255, 255)


def draw_logo(size=1024):
    S = size
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=BLUE)
    cx = S / 2
    # thân micro
    bw, bh = S * 0.22, S * 0.36
    top = S * 0.16
    d.rounded_rectangle([cx - bw / 2, top, cx + bw / 2, top + bh], radius=bw / 2, fill=WHITE)
    # càng ôm micro
    lw = int(S * 0.045)
    r = S * 0.215
    cy = top + bh * 0.62
    d.arc([cx - r, cy - r, cx + r, cy + r], start=0, end=180, fill=WHITE, width=lw)
    # cổ + đế
    d.rectangle([cx - lw / 2, cy + r - 2, cx + lw / 2, S * 0.80], fill=WHITE)
    d.rounded_rectangle([cx - S * 0.13, S * 0.78, cx + S * 0.13, S * 0.78 + lw], radius=lw / 2, fill=WHITE)
    return img


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "assets")
    os.makedirs(out, exist_ok=True)
    big = draw_logo(1024)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(out, "logo.png"))
    big.save(os.path.join(out, "voiceplay.ico"),
             sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
    # ảnh nhỏ cho bảng Inno Setup (BMP)
    wiz = Image.new("RGB", (55, 58), (255, 255, 255))
    wiz.paste(big.resize((48, 48), Image.LANCZOS), (3, 5), big.resize((48, 48), Image.LANCZOS))
    wiz.save(os.path.join(out, "wizard_small.bmp"))
    print("OK")
