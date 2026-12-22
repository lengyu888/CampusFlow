"""整理短片用到的手机截图：统一尺寸、清掉系统状态栏（由 promo.html 统一绘制），其余界面内容不改动。

用法：python3 prep_assets.py <iOS 截图目录> [专注延时截图目录]
鸿蒙端截图取自 docs/screenshots；iOS 截图目录需包含 capture1/capture2/countdown/review/
theme-blue/theme-green.png（1320×2868，模拟器原始截图）。
"""
import glob
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")
DOCS = os.path.join(HERE, "..", "..", "docs", "screenshots")


def clean(im, bar, flat=False):
    """用状态栏下方一行像素向上填充；flat=True 时用该行平均色（弹层页面，避免竖条纹）。"""
    row = im.crop((0, bar, im.width, bar + 1))
    if flat:
        row = Image.new("RGB", row.size, row.resize((1, 1), Image.BOX).getpixel((0, 0)))
    im.paste(row.resize((im.width, bar)), (0, 0))
    return im


def save(im, name, q=92):
    im.save(os.path.join(OUT, name), quality=q, subsampling=0, optimize=True)
    print(name, im.size, os.path.getsize(os.path.join(OUT, name)) // 1024, "KB")


def main(ios, lapse=None):
    os.makedirs(OUT, exist_ok=True)
    for n in ("today", "assistant", "plan", "campus"):
        save(clean(Image.open(os.path.join(DOCS, f"phone-{n}.jpg")).convert("RGB"), 140), f"hm-{n}.jpg")
    for n in ("capture1", "capture2", "countdown", "review", "theme-blue", "theme-green"):
        im = Image.open(os.path.join(ios, n + ".png")).convert("RGB").crop((0, 0, 1320, 2856))
        save(clean(im, 170, flat=n in ("capture1", "capture2")), f"ios-{n}.jpg")
    if lapse:
        fs = sorted(glob.glob(os.path.join(lapse, "*.png")))
        base = Image.open(fs[0]).convert("RGB").crop((0, 0, 1320, 2856))
        save(clean(base, 170), "ios-focus.jpg")
        # 计时圆环延时：等间隔抽 40 帧，拼成 8×5 雪碧图
        pick = [fs[round(i * (len(fs) - 1) / 39)] for i in range(40)]
        cell = 600
        sheet = Image.new("RGB", (cell * 8, cell * 5))
        for i, f in enumerate(pick):
            c = Image.open(f).convert("RGB").crop((230, 583, 1090, 1443)).resize((cell, cell), Image.LANCZOS)
            sheet.paste(c, (i % 8 * cell, i // 8 * cell))
        save(sheet, "ios-focus-lapse.jpg", 88)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
