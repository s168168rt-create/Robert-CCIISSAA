#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_icons.py — 產生 CISA 備考系統 PWA 所需的全部圖示（icons/ 資料夾）

用法:
    python3 gen_icons.py              # 產生到 ./icons
    python3 gen_icons.py --out icons  # 指定輸出資料夾

需求: Pillow  ->  pip install pillow
產出:
    icons/icon-{72,96,128,144,152,192,256,384,512}.png   一般圖示
    icons/maskable-{192,512}.png                         Android 可遮罩圖示（含安全邊距）
    icons/apple-touch-icon.png (180x180)                 iOS 加入主畫面
    icons/favicon-{16,32}.png                            瀏覽器頁籤
    icons/shortcut-{drill,exam,map}.png (96x96)          manifest 捷徑圖示
"""
import argparse
import math
import os

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    raise SystemExit("需要 Pillow，請先執行：pip install pillow")

# ---- 配色（與 index.html 的 --acc / --acc2 一致）----
BG_TOP = (28, 58, 122)      # 深藍
BG_BOT = (90, 70, 190)      # 紫
ACCENT = (90, 162, 255)     # 亮藍
GOLD = (255, 209, 102)      # 金（核心章節色）
WHITE = (255, 255, 255)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def gradient(size, c1, c2):
    """對角漸層底圖"""
    img = Image.new("RGB", (size, size), c1)
    d = ImageDraw.Draw(img)
    for i in range(size * 2):
        t = i / max(1, size * 2 - 1)
        d.line([(i, 0), (0, i)], fill=lerp(c1, c2, t))
    return img


def rounded_mask(size, radius_ratio=0.22):
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    r = int(size * radius_ratio)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=255)
    return m


def find_font(size):
    """盡量找一個粗體無襯線字型；找不到就用預設點陣字型"""
    cands = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
    ]
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def text_center(d, box, txt, font, fill):
    x0, y0, x1, y1 = box
    try:
        l, t, r, b = d.textbbox((0, 0), txt, font=font)
        w, h = r - l, b - t
        d.text((x0 + (x1 - x0 - w) / 2 - l, y0 + (y1 - y0 - h) / 2 - t), txt, font=font, fill=fill)
    except Exception:
        d.text((x0, y0), txt, font=font, fill=fill)


def shield_points(cx, cy, w, h, steps=28):
    """盾牌輪廓點（上方方肩、下方收成圓尖）"""
    top = cy - h / 2
    bot = cy + h / 2
    sh = cy + h * 0.02          # 肩線
    pts = [(cx - w / 2, top), (cx + w / 2, top), (cx + w / 2, sh)]
    for i in range(1, steps + 1):   # 右側往下收
        t = i / steps
        pts.append((cx + (w / 2) * (1 - t * t), sh + (bot - sh) * t))
    for i in range(steps - 1, 0, -1):  # 左側往上
        t = i / steps
        pts.append((cx - (w / 2) * (1 - t * t), sh + (bot - sh) * t))
    pts.append((cx - w / 2, sh))
    return pts


def shield(img, cx, cy, w, h, fill=None, outline=None, width=0):
    """在 RGBA 圖層上以半透明方式畫盾牌"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    pts = shield_points(cx, cy, w, h)
    if fill:
        ld.polygon(pts, fill=fill)
    if outline and width:
        ld.line(pts + [pts[0]], fill=outline, width=width, joint="curve")
    return Image.alpha_composite(img, layer)


def check(d, cx, cy, s, fill):
    """打勾"""
    w = max(2, int(s * 0.17))
    d.line([(cx - s * 0.42, cy + s * 0.02), (cx - s * 0.08, cy + s * 0.36)], fill=fill, width=w)
    d.line([(cx - s * 0.08, cy + s * 0.36), (cx + s * 0.45, cy - s * 0.38)], fill=fill, width=w)


def base_icon(size, pad_ratio=0.0, with_text=True):
    """產生單一尺寸圖示。pad_ratio>0 用於 maskable（內縮安全區）"""
    ss = 4  # 超取樣倍率
    S = size * ss
    img = gradient(S, BG_TOP, BG_BOT).convert("RGBA")
    d = ImageDraw.Draw(img)

    inner = S * (1 - pad_ratio * 2)
    ox = oy = S * pad_ratio

    # 柔光
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([ox - inner * 0.2, oy - inner * 0.45, ox + inner * 0.9, oy + inner * 0.5],
               fill=(120, 180, 255, 70))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)

    cx = ox + inner / 2
    # 盾牌
    sw, sh = inner * 0.56, inner * 0.60
    scy = oy + inner * 0.40
    img = shield(img, cx, scy, sw, sh, fill=(255, 255, 255, 46))
    img = shield(img, cx, scy, sw, sh, outline=(255, 255, 255, 230),
                 width=max(1, int(inner * 0.024)))
    d = ImageDraw.Draw(img)
    # 打勾
    check(d, cx, scy - inner * 0.02, inner * 0.26, ACCENT if size >= 96 else WHITE)

    if with_text and size >= 72:
        f = find_font(int(inner * 0.185))
        text_center(d, (ox, oy + inner * 0.70, ox + inner, oy + inner * 0.93), "CISA", f, WHITE)
        if size >= 192:
            f2 = find_font(int(inner * 0.072))
            text_center(d, (ox, oy + inner * 0.90, ox + inner, oy + inner * 0.99), "REVIEW", f2, GOLD)

    img = img.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), rounded_mask(size, 0.22 if pad_ratio == 0 else 0.0))
    return out


def shortcut_icon(size, glyph, color):
    ss = 4
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.24), fill=(18, 30, 56, 255))
    f = find_font(int(S * 0.52))
    text_center(d, (0, 0, S, S), glyph, f, color)
    return img.resize((size, size), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="icons")
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)

    made = []
    for s in (72, 96, 128, 144, 152, 192, 256, 384, 512):
        p = os.path.join(out, f"icon-{s}.png")
        base_icon(s).save(p, optimize=True)
        made.append(p)

    for s in (192, 512):
        p = os.path.join(out, f"maskable-{s}.png")
        # maskable 需保留約 20% 安全邊距，且不裁圓角
        im = base_icon(s, pad_ratio=0.18)
        bg = Image.new("RGBA", (s, s), (16, 26, 46, 255))
        bg.alpha_composite(im)
        bg.save(p, optimize=True)
        made.append(p)

    p = os.path.join(out, "apple-touch-icon.png")
    im = base_icon(180)
    bg = Image.new("RGBA", (180, 180), (11, 18, 32, 255))
    bg.alpha_composite(im)
    bg.convert("RGB").save(p, optimize=True)
    made.append(p)

    for s in (16, 32):
        p = os.path.join(out, f"favicon-{s}.png")
        base_icon(s, with_text=False).save(p, optimize=True)
        made.append(p)

    for name, glyph, color in (("drill", "✎", (90, 162, 255)),
                               ("exam", "⏱", (255, 159, 69)),
                               ("map", "☰", (61, 220, 151))):
        p = os.path.join(out, f"shortcut-{name}.png")
        shortcut_icon(96, glyph, color).save(p, optimize=True)
        made.append(p)

    print(f"已產生 {len(made)} 個圖示於 {os.path.abspath(out)}")
    for m in made:
        print("  -", os.path.basename(m), os.path.getsize(m), "bytes")


if __name__ == "__main__":
    main()
