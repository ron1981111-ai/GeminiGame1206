#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_icons.py — 產生 Neon VR 3D 保齡球館 PWA 所需的所有圖示。

用法：
    pip install pillow
    python gen_icons.py              # 輸出到 ./icons
    python gen_icons.py my_icons     # 輸出到指定資料夾

輸出：
    icon-{72,96,128,144,152,192,384,512}.png   一般圖示 (purpose: any, 圓角)
    maskable-{192,512}.png                     可遮罩圖示 (purpose: maskable, 滿版+安全區)
    apple-touch-icon.png (180)                 iOS 主畫面圖示 (不透明)
    favicon-16.png / favicon-32.png / favicon.ico
"""
import os
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

BASE = 1024  # 以高解析度繪製後再縮小，邊緣更平滑
BG_TOP, BG_BOT = (15, 22, 52), (6, 8, 18)
CYAN, PINK, GOLD = (34, 211, 238), (244, 114, 182), (250, 204, 21)


def vgrad(size, top, bot):
    g = Image.linear_gradient("L").resize((size, size))
    return Image.composite(Image.new("RGB", (size, size), bot),
                           Image.new("RGB", (size, size), top), g)


def glow_blob(size, cx, cy, r, color, alpha):
    """柔和圓形光暈 (整張畫布大小的 RGBA)。"""
    g = ImageOps.invert(Image.radial_gradient("L").resize((2 * r, 2 * r)))
    g = g.point(lambda v: int((v / 255) ** 2 * alpha))
    layer = Image.new("RGBA", (size, size), color + (0,))
    layer.paste(Image.new("RGBA", (2 * r, 2 * r), color + (255,)), (cx - r, cy - r), g)
    return layer


def neon(base, layer, blur):
    """把 layer 做成霓虹發光後疊到 base 上。"""
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur / 3)))
    base.alpha_composite(layer)


def chaikin(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            out.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            out.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        out.append(pts[-1])
        pts = out
    return pts


def star4(d, cx, cy, r, fill):
    k = r * 0.28
    d.polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
               (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)], fill=fill)


def render(scale, rounded):
    """scale: 內容佔畫布比例；rounded: 是否裁成圓角方形。"""
    S = BASE
    img = vgrad(S, BG_TOP, BG_BOT).convert("RGBA")
    img.alpha_composite(glow_blob(S, int(S * .25), int(S * .28), int(S * .62), CYAN, 105))
    img.alpha_composite(glow_blob(S, int(S * .80), int(S * .78), int(S * .62), PINK, 95))

    k = S * scale / 100.0
    o = (S - 100 * k) / 2
    T = lambda x, y: (o + x * k, o + y * k)

    # --- 霓虹圓環 + 球道線 + 星芒 (發光層) ---
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring)
    box = [*T(7, 7), *T(93, 93)]
    w = max(2, int(2.2 * k))
    d.arc(box, 120, 300, fill=CYAN + (255,), width=w)
    d.arc(box, 300, 480, fill=PINK + (255,), width=w)
    d.line([T(16, 89), T(84, 89)], fill=CYAN + (255,), width=max(2, int(1.6 * k)))
    star4(d, *T(19, 22), 4.6 * k, GOLD + (255,))
    star4(d, *T(83, 20), 3.2 * k, GOLD + (255,))
    star4(d, *T(84, 52), 2.4 * k, CYAN + (255,))
    neon(img, ring, 10 * k / 5)

    # --- 球 / 球瓶背後的光暈 ---
    img.alpha_composite(glow_blob(S, *map(int, T(37, 62)), int(26 * k), CYAN, 150))
    img.alpha_composite(glow_blob(S, *map(int, T(70, 55)), int(30 * k), PINK, 140))

    # --- 球瓶 ---
    f, px, base_y = 83.3, 70.0, 84.0
    prof = [(0, 0), (0.085, 0), (0.115, 0.16), (0.110, 0.30), (0.055, 0.48),
            (0.048, 0.56), (0.068, 0.65), (0.052, 0.71), (0, 0.72)]
    right = chaikin(prof, 3)
    outline = [(px + r * f, base_y - h * f) for r, h in right] + \
              [(px - r * f, base_y - h * f) for r, h in reversed(right)]
    pin_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(pin_mask).polygon([T(x, y) for x, y in outline], fill=255)
    pin = Image.new("RGBA", (S, S), (248, 250, 252, 255))
    # 右側陰影讓瓶身更立體
    sh = Image.linear_gradient("L").rotate(90).resize((S, S))          # 左白→右黑
    sh = ImageOps.invert(sh).point(lambda v: int(v * 0.42))
    shade = Image.new("RGBA", (S, S), (71, 85, 105, 255))
    shade.putalpha(ImageChops.multiply(sh, pin_mask))
    pin.alpha_composite(shade)
    # 紅色環帶
    sd = ImageDraw.Draw(pin)
    for h0, h1 in ((0.505, 0.535), (0.560, 0.590)):
        sd.rectangle([*T(px - 14, base_y - h1 * f), *T(px + 14, base_y - h0 * f)], fill=(244, 63, 94, 255))
    pin.putalpha(pin_mask)
    img.alpha_composite(pin)

    # --- 保齡球 ---
    bx, by, br = 37.0, 62.0, 21.5
    ball = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ball)
    steps = 48
    for i in range(steps):
        t = i / (steps - 1)
        r = br * (1 - t * 0.92)
        cx, cy = bx - 6 * t, by - 7 * t                 # 高光往左上偏移
        c = tuple(int(a + (b - a) * t) for a, b in ((3, 70), (62, 189), (110, 248)))
        bd.ellipse([*T(cx - r, cy - r), *T(cx + r, cy + r)], fill=c + (255,))
    ball_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(ball_mask).ellipse([*T(bx - br, by - br), *T(bx + br, by + br)], fill=255)
    ball.putalpha(ball_mask)
    hd = ImageDraw.Draw(ball)
    for hx, hy in ((6, -10), (13, -5), (4.5, -3)):                # 三個指孔
        hd.ellipse([*T(bx + hx - 2.6, by + hy - 2.6), *T(bx + hx + 2.6, by + hy + 2.6)],
                   fill=(2, 14, 34, 255), outline=(56, 189, 248, 255), width=max(1, int(.5 * k)))
    spec = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(spec).ellipse([*T(bx - 14, by - 15), *T(bx - 7, by - 9)], fill=(255, 255, 255, 190))
    ball.alpha_composite(spec.filter(ImageFilter.GaussianBlur(1.4 * k)))
    img.alpha_composite(ball)

    if rounded:
        m = Image.new("L", (S, S), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
        img.putalpha(m)
    return img


def save(img, path, size):
    img.resize((size, size), Image.LANCZOS).save(path, optimize=True)
    print("  ✓", os.path.relpath(path), f"{size}x{size}")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
    os.makedirs(out, exist_ok=True)
    print("產生圖示 →", out)

    any_icon = render(scale=0.86, rounded=True)
    for s in (72, 96, 128, 144, 152, 192, 384, 512):
        save(any_icon, os.path.join(out, f"icon-{s}.png"), s)

    maskable = render(scale=0.62, rounded=False)     # 內容落在 80% 安全圓內
    for s in (192, 512):
        save(maskable, os.path.join(out, f"maskable-{s}.png"), s)

    apple = render(scale=0.74, rounded=False).convert("RGB")
    save(apple, os.path.join(out, "apple-touch-icon.png"), 180)

    save(any_icon, os.path.join(out, "favicon-32.png"), 32)
    save(any_icon, os.path.join(out, "favicon-16.png"), 16)
    any_icon.resize((64, 64), Image.LANCZOS).save(
        os.path.join(out, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("  ✓ icons/favicon.ico")


if __name__ == "__main__":
    main()
