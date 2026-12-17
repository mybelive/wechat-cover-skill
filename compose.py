#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公众号头图合成 —— 一条命令出全套尺寸。

用法：
    # 只裁纯图（不要字）
    python3 compose.py --src 原图/x.jpg --slug 我的文章 --outdir ./案例/x

    # 裁图 + 叠标题（| 分隔多行）
    python3 compose.py --src 原图/x.jpg --slug 我的文章 --outdir ./案例/x \
        --title "上半句，|下半句" --accent E8C88A --size 100

产出（都在 --outdir 下）：
    {slug}_纯图_1800x766.png   2 倍图，正文头图 / 转发卡片用
    {slug}_纯图_900x383.png    公众号封面上传用（主推）
    {slug}_带字_1800x766.png
    {slug}_带字_900x383.png
    {slug}_小图_344x146.png    ★ 手机信息流真实尺寸，必看
"""
import argparse
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit(
        "缺 Pillow。先装：pip install pillow\n"
        "再用装了的那个 python 跑：python3 compose.py ..."
    )

# ---------- 字体 ----------
# 按平台顺序找系统自带中文字体，取第一个存在的；都没有时提示手动指定
FONTS = {
    "hei": [
        ("/System/Library/Fonts/STHeiti Medium.ttc", 1),            # macOS：黑体，深色照片上最清晰
        ("C:/Windows/Fonts/msyhbd.ttc", 0),                          # Windows：微软雅黑 Bold
        ("C:/Windows/Fonts/simhei.ttf", 0),                          # Windows：黑体（老系统也有）
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),  # Linux：Noto Sans CJK
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),         # Linux：文泉驿正黑
    ],
    "song": [
        ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),       # macOS：宋体
        ("C:/Windows/Fonts/simsun.ttc", 0),                          # Windows：宋体
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 0), # Linux：Noto Serif CJK
    ],
}


def resolve_font(kind):
    """返回 (路径, 索引)。找不到时退出并提示改 FONTS 里加一行。"""
    for path, idx in FONTS[kind]:
        if os.path.exists(path):
            return path, idx
    raise SystemExit(
        "没找到可用的中文字体（%s）。\n"
        "打开 compose.py，在 FONTS['%s'] 里加一行你的字体路径即可，例如：\n"
        "    (\"D:/字体/your-font.ttf\", 0)" % (kind, kind)
    )

W, H = 1800, 766            # 2.35:1 @2x
AR = W / H                  # 2.3499
WATERMARK_SAFE = 0.885      # 原图这个比例以下不要留（ImageGen 右下角水印区）


def _interp(stops, t):
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= t <= p1:
            k = 0 if p1 == p0 else (t - p0) / (p1 - p0)
            return tuple(int(c0[j] + (c1[j] - c0[j]) * k) for j in range(4))
    return stops[-1][1]


def v_gradient(w, h, stops):
    strip = Image.new("RGBA", (1, h))
    px = strip.load()
    for y in range(h):
        px[0, y] = _interp(stops, y / (h - 1))
    return strip.resize((w, h), Image.BILINEAR)


def h_gradient(w, h, stops):
    strip = Image.new("RGBA", (w, 1))
    px = strip.load()
    for x in range(w):
        px[x, 0] = _interp(stops, x / (w - 1))
    return strip.resize((w, h), Image.BILINEAR)


def draw_tracked(draw, xy, text, font, fill, tracking=0, shadow=None):
    x, y = xy
    for ch in text:
        if shadow:
            draw.text((x + shadow[0], y + shadow[1]), ch, font=font, fill=shadow[2])
        draw.text((x, y), ch, font=font, fill=fill)
        x += font.getlength(ch) + tracking
    return x


def crop_235(im, cy_ratio):
    """按 2.35:1 裁切，保证不留下原图右下角的水印区"""
    w, h = im.size
    crop_h = int(round(w / AR))
    if crop_h > h:
        raise SystemExit(f"原图 {w}x{h} 太窄，装不下 2.35:1，请换更宽的图")
    cy = int(h * cy_ratio)
    top = cy - crop_h // 2
    top = max(0, min(top, h - crop_h))
    # 水印安全：底边不能越过 h*0.885
    max_bottom = int(h * WATERMARK_SAFE)
    if top + crop_h > max_bottom:
        top = max_bottom - crop_h
        print("  ! 为避开右下角水印，裁切窗口已上移")
    top = max(0, top)
    return im.crop((0, top, w, top + crop_h))


def add_title(im, title_lines, accent, font_key, size):
    im = im.convert("RGBA")
    m1 = v_gradient(W, H, [(0.0, (5, 9, 13, 0)), (0.42, (5, 9, 13, 40)),
                           (0.72, (5, 9, 13, 170)), (1.0, (5, 9, 13, 238))])
    m2 = h_gradient(W, H, [(0.0, (5, 9, 13, 150)), (0.40, (5, 9, 13, 40)),
                           (0.62, (5, 9, 13, 0))])
    im = Image.alpha_composite(im, m1)
    im = Image.alpha_composite(im, m2)

    path, idx = resolve_font(font_key)
    f = ImageFont.truetype(path, size, index=idx)
    d = ImageDraw.Draw(im)

    left = 98
    line_h = int(size * 1.26)
    total_h = len(title_lines) * line_h
    y0 = (H - 74) - total_h + int(size * 0.18)

    for i, line in enumerate(title_lines):
        draw_tracked(d, (left, y0 + i * line_h), line, f, (255, 255, 255, 255),
                     tracking=1.5, shadow=(0, 4, (0, 0, 0, 130)))

    bar_y = y0 + total_h + 26
    d.rectangle([left, bar_y, left + 62, bar_y + 4], fill=accent + (215,))
    return im.convert("RGB")


def hex2rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="原始生成图")
    ap.add_argument("--slug", required=True, help="文件名前缀")
    ap.add_argument("--outdir", default=".", help="输出目录")
    ap.add_argument("--title", default="", help="标题，| 分隔多行；留空则只出纯图")
    ap.add_argument("--accent", default="E8C88A", help="强调色条 hex，如 E8C88A / 7FD4E8")
    ap.add_argument("--font", default="hei", choices=list(FONTS))
    ap.add_argument("--size", type=int, default=100, help="标题字号（1800 宽下）")
    ap.add_argument("--cy", type=float, default=0.45, help="裁切中心相对高度，0.3~0.5")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    src = Image.open(a.src).convert("RGB")
    print(f"原图 {src.size[0]}x{src.size[1]}")

    base = crop_235(src, a.cy).resize((W, H), Image.LANCZOS)
    outs = []

    p = os.path.join(a.outdir, f"{a.slug}_纯图_{W}x{H}.png")
    base.save(p, quality=95); outs.append(p)
    p = os.path.join(a.outdir, f"{a.slug}_纯图_900x383.png")
    base.resize((900, 383), Image.LANCZOS).save(p, quality=92, optimize=True); outs.append(p)

    if a.title.strip():
        lines = [x.strip() for x in a.title.split("|") if x.strip()]
        titled = add_title(base, lines, hex2rgb(a.accent), a.font, a.size)
        p = os.path.join(a.outdir, f"{a.slug}_带字_{W}x{H}.png")
        titled.save(p, quality=95); outs.append(p)
        p = os.path.join(a.outdir, f"{a.slug}_带字_900x383.png")
        titled.resize((900, 383), Image.LANCZOS).save(p, quality=93, optimize=True); outs.append(p)

    small = os.path.join(a.outdir, f"{a.slug}_小图_344x146.png")
    base.resize((344, 146), Image.LANCZOS).save(small); outs.append(small)

    print("\n产出：")
    for f in outs:
        kb = os.path.getsize(f) // 1024
        flag = "  ← 手机真实尺寸，必看" if "344x146" in f else ""
        print(f"  {os.path.basename(f):44} {kb:>5}KB{flag}")


if __name__ == "__main__":
    sys.exit(main())
