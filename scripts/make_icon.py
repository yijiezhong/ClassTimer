#!/usr/bin/env python3
"""生成 ClassTimer 的 App 图标（遵循《App 图标绘制规则》2026-12-18）。

风格：明亮鲜艳的渐变圆角方块 + 白色粗体字母 + 右侧命令行光标式竖线。

本 App 的个性：
  - 配色「晴空蓝」：亮青蓝 #57DCFF → 亮蓝 #0F70F0，呼应计时界面的蓝色进度条
  - 字母 C：SF Pro Rounded Heavy（圆润粗体，呼应计时器的大号圆体数字）
  - 竖线：宽度 = 字母的实际笔画粗细（渲染测量得到），高度 510，半透明白 α 0.50
  - 字母 bbox + 竖线 作为一个整体，水平垂直居中于画布 (512, 512)

产出（1024×1024，透明画布）：
  assets/AppIcon1024.png    带竖线主图
  assets/AppIconNoBar.png   无竖线底图（关于窗口闪烁用）
  assets/AppIcon.iconset/   各尺寸
  assets/AppIcon.icns       最终图标
"""

from __future__ import annotations

import os
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

SIZE = 1024
SS = 2  # 超采样，最后缩回 1024 以获得干净的抗锯齿边缘

# —— 圆角方块（规则：inset 100，圆角 230）——
INSET = 100
CARD = 824
RADIUS = 230

# —— 本 App 的配色：明亮鲜艳的晴空蓝渐变（sRGB）——
TOP_COLOR = (0.34, 0.86, 1.00)     # #57DBFF 顶部
BOTTOM_COLOR = (0.06, 0.44, 0.94)  # #0F70F0 底部

# —— 字母 ——
LETTER = "C"
FONT_PATH = "/System/Library/Fonts/SFNSRounded.ttf"  # SF Pro Rounded（可变字体）
FONT_VARIATION = "Heavy"
FONT_SIZE = 410  # 让 C 的白色 bbox 高度约 300px

# —— 竖线（命令行光标）——
BAR_HEIGHT = 510
BAR_GAP = 40          # 字母 bbox 右边到竖线左边的空隙（规则原值）
BAR_ALPHA = 0.50      # 半透明白
SHADOW_ALPHA = 0.50
SHADOW_BLUR = 24      # 阴影 blur（1024 画布）
SHADOW_DX = 10
SHADOW_DY = 16        # 视觉上向下（AppKit 里是 height: -16）

# 动画（关于面板用 SwiftUI 复刻；尺寸换算基于 1024 画布）：
# 这些值在运行脚本后由 metrics 打印并由 AboutPanel.swift 同步使用


def make_font(size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(FONT_PATH, size)
    font.set_variation_by_name(FONT_VARIATION)
    return font


def render_glyph_mask(size: int, variation_size: int) -> tuple[Image.Image, tuple[int, int, int, int], float]:
    """把字母渲染成 L 通道的墨迹蒙版（字号 variation_size），
    返回 (mask, (ink_x0, ink_y0, ink_w, ink_h), 笔画粗细)。"""
    font = make_font(variation_size)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.text((0, 0), LETTER, font=font, fill=255)
    arr = np.array(mask)
    ys, xs = np.where(arr > 127)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    w, h = x1 - x0 + 1, y1 - y0 + 1
    cy = (y0 + y1) // 2
    # 字母 C 的中线处左侧是一条竖直笔画：它的横向宽度 = 笔画粗细
    th = []
    for yy in range(y0 + int(h * 0.30), y0 + int(h * 0.70)):
        row = arr[yy] > 127
        x = 0
        while x < size and not row[x]:
            x += 1
        if x >= size:
            continue
        x2 = x
        while x2 < size and row[x2]:
            x2 += 1
        th.append(x2 - x)
    stroke = float(np.median(th))
    return mask, (x0, y0, w, h), stroke


def build_layers():
    """在 2x 画布上画好：底色渐变层 + 圆角蒙版 + 内描边。"""
    n = SIZE * SS
    xs = (np.arange(n, dtype=np.float32) + 0.5) / SS
    ys = (np.arange(n, dtype=np.float32) + 0.5) / SS
    X, Y = np.meshgrid(xs, ys)

    # 1) 基底：垂直渐变（顶亮底暗）
    t = np.clip((Y - INSET) / CARD, 0.0, 1.0)[..., None]
    top = np.array(TOP_COLOR, dtype=np.float32)
    bottom = np.array(BOTTOM_COLOR, dtype=np.float32)
    C = top * (1 - t) + bottom * t

    # 2) 横向暗化：左透明 → 右黑 5%
    u = np.clip((X - INSET) / CARD, 0.0, 1.0)[..., None]
    C = C * (1 - 0.05 * u)

    # 3) 左上高光：径向中心 (280, 744)（AppKit 坐标）/ 画布左上角起 (280, 280)，半径 340
    hx, hy = 280.0, 1024.0 - 744.0
    dist = np.sqrt((X - hx) ** 2 + (Y - hy) ** 2)
    ha = np.clip(0.26 * (1 - dist / 340.0), 0.0, 1.0)[..., None]
    C = C * (1 - ha) + ha

    # 4) 底部内阴影：从顶（透明）到底（黑 18%），全高线性
    s = np.clip((Y - INSET) / CARD, 0.0, 1.0)[..., None]
    C = C * (1 - 0.18 * s)

    # 圆角方块蒙版
    mask_img = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask_img).rounded_rectangle(
        [INSET * SS, INSET * SS, (SIZE - INSET) * SS - 1, (SIZE - INSET) * SS - 1],
        radius=RADIUS * SS,
        fill=255,
    )
    mask = np.array(mask_img, dtype=np.float32) / 255.0

    # 5) 内描边：3px 白 α0.30，inset 1.5，圆角 228.5
    stroke_img = Image.new("L", (n, n), 0)
    inset_scaled = int(round((INSET + 1.5) * SS))
    max_scaled = int(round((SIZE - INSET - 1.5) * SS))
    ImageDraw.Draw(stroke_img).rounded_rectangle(
        [inset_scaled, inset_scaled, max_scaled, max_scaled],
        radius=int(round(228.5 * SS)),
        outline=255,
        width=int(round(3 * SS)),
    )
    stroke = np.array(stroke_img, dtype=np.float32) / 255.0
    sa = (stroke * 0.30)[..., None]
    C = C * (1 - sa) + sa  # 白色混合

    return C.astype(np.float32), mask.astype(np.float32)


def apply_alpha_blend(C: np.ndarray, alpha: np.ndarray, color: np.ndarray):
    """在颜色空间（无 alpha）上把带透明度的一层叠上去。"""
    a = np.clip(alpha, 0, 1)[..., None]
    C[:] = C * (1 - a) + color.reshape(1, 1, 3) * a


def make_icon(include_bar: bool = True) -> Image.Image:
    n = SIZE * SS
    C, mask = build_layers()

    # 字母墨迹蒙版（先按 1x 量尺寸/笔画，按 2x 精确放置）
    _, (x0_1x, y0_1x, w_1x, h_1x), stroke_1x = render_glyph_mask(SIZE, FONT_SIZE)
    glyph_mask_2x, (gx0, gy0, gw, gh), stroke_2x = render_glyph_mask(n, FONT_SIZE * SS)

    # 布局（以目标 1024 像素为单位）：
    #   字母 bbox 宽 w、高 h；竖线宽 = 字母笔画粗细、高 510
    #   字母 bbox + gap + 竖线 整体中心放在 (512, 512)
    w = w_1x
    h = h_1x
    bar_w = int(round(stroke_2x / SS))  # 竖线宽度 == 字母笔画粗细
    total_w = w + BAR_GAP + bar_w
    left = (SIZE - total_w) / 2
    letter_top = (SIZE - h) / 2
    bar_left = left + w + BAR_GAP
    bar_top = (SIZE - BAR_HEIGHT) / 2

    # 把 2x 字形蒙版放到正确位置（按 2x 的 bbox 对齐目标左上）
    glyph_layer = Image.new("L", (n, n), 0)
    dx = int(round(left * SS)) - gx0
    dy = int(round(letter_top * SS)) - gy0
    glyph_layer.paste(glyph_mask_2x, (dx, dy))
    glyph = np.array(glyph_layer, dtype=np.float32) / 255.0

    # 6) 字母阴影：blur 24、offset (10, -16)（AppKit，y-up → 像素里向下 +16）
    shadow_layer = glyph_layer.filter(ImageFilter.GaussianBlur(radius=SHADOW_BLUR * SS))
    shadow_layer = ImageChops.offset(shadow_layer, SHADOW_DX * SS, SHADOW_DY * SS)
    shadow = np.array(shadow_layer, dtype=np.float32) / 255.0
    apply_alpha_blend(C, shadow * SHADOW_ALPHA, np.array([0.0, 0.0, 0.0]))

    # 7) 白色字母
    apply_alpha_blend(C, glyph, np.array([1.0, 1.0, 1.0]))

    # 8) 竖线（命令行光标）：宽 = 字母笔画粗细，高 510，圆角胶囊，白 α0.50
    if include_bar:
        bar_layer = Image.new("L", (n, n), 0)
        bx0 = int(round(bar_left * SS))
        by0 = int(round(bar_top * SS))
        bx1 = bx0 + bar_w * SS
        by1 = by0 + BAR_HEIGHT * SS
        rad = (bar_w * SS) / 2.0
        ImageDraw.Draw(bar_layer).rounded_rectangle(
            [bx0, by0, bx1 - 1, by1 - 1], radius=rad, fill=255
        )
        bar_alpha = (np.array(bar_layer, dtype=np.float32) / 255.0) * BAR_ALPHA
        apply_alpha_blend(C, bar_alpha, np.array([1.0, 1.0, 1.0]))

    rgba = np.dstack([
        np.clip(C * 255.0 + 0.5, 0, 255).astype(np.uint8),
        np.clip(mask * 255.0 + 0.5, 0, 255).astype(np.uint8),
    ])
    img = Image.fromarray(rgba, "RGBA")
    img = img.resize((SIZE, SIZE), Image.LANCZOS)

    if include_bar:
        print(
            f"metrics: letter={w}x{h} stroke={stroke_1x:.0f} bar_w={bar_w} "
            f"bar_x={bar_left:.1f}..{bar_left + bar_w:.1f} bar_y={bar_top:.1f}..{bar_top + BAR_HEIGHT:.1f} "
            f"letter_left={left:.1f} letter_top={letter_top:.1f} "
            f"combo_center=({(left + left + total_w) / 2:.1f}, {SIZE / 2:.1f})"
        )
    return img


def make_iconset(master: Image.Image) -> str:
    iconset = os.path.join(ASSETS, "AppIcon.iconset")
    os.makedirs(iconset, exist_ok=True)
    for pair, px in [
        ("16x16", 16), ("16x16@2x", 32),
        ("32x32", 32), ("32x32@2x", 64),
        ("128x128", 128), ("128x128@2x", 256),
        ("256x256", 256), ("256x256@2x", 512),
        ("512x512", 512), ("512x512@2x", 1024),
    ]:
        master.resize((px, px), Image.LANCZOS).save(os.path.join(iconset, f"icon_{pair}.png"))
    return iconset


def main() -> None:
    os.makedirs(ASSETS, exist_ok=True)

    master = make_icon(include_bar=True)
    nobar = make_icon(include_bar=False)

    master_path = os.path.join(ASSETS, "AppIcon1024.png")
    nobar_path = os.path.join(ASSETS, "AppIconNoBar.png")
    master.save(master_path)
    nobar.save(nobar_path)
    print(f"主图：{master_path}")
    print(f"底图：{nobar_path}")

    iconset = make_iconset(master)
    icns_path = os.path.join(ASSETS, "AppIcon.icns")
    subprocess.run(["iconutil", "-c", "icns", "-o", icns_path, iconset], check=True)
    print(f"图标：{icns_path}  ({os.path.getsize(icns_path)} 字节)")


if __name__ == "__main__":
    main()
