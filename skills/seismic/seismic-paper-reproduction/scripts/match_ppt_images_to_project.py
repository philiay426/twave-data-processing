#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把一份 PPT 里内嵌的图逐张对回项目文件，用于"用汇报 PPT 定保留集"。

用法：
  python match_ppt_images_to_project.py <deck.pptx> <搜索根目录> [<根2> ...]
  （在项目的 obspy 环境跑：python-pptx + Pillow 已装；无 Pillow 时只能做 md5/尺寸精确匹配）

输出：每张 PPT 图的"页码 / 顶层或组内 / 像素尺寸 / 命中文件 / 匹配分"，再给去重后的保留清单。
匹配分：0.000 = 逐字节相同（md5 命中）；<0.02 = 同尺寸且归一化 64x64 灰度平均绝对差（重压过的同一张图）。

⚠️ 两个必知的坑：
  1. 必须**递归进 GroupShape**——图片常被分组，只遍历顶层 shape 会漏（实测 10 张里漏 4 张）；
     `unzip -l <deck>.pptx | grep media` 的媒体数可作交叉核对。
  2. 匹配只在**像素尺寸相同**的候选里做（先按尺寸建索引，快且免误配）；尺寸也不同说明图被裁过/重排过，
     自己打开看一眼，不要凭猜。
"""
import glob
import hashlib
import io
import os
import sys

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

try:
    import numpy as np
    from PIL import Image
except Exception:  # 无 Pillow 时退化为 md5 + 尺寸精确匹配
    Image = None
    np = None

EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")


def md5(b):
    return hashlib.md5(b).hexdigest()


def sig(path):
    """归一化 64x64 灰度指纹：用于"同一张图但被重压过"的匹配。"""
    im = Image.open(path).convert("L").resize((64, 64))
    a = np.asarray(im, dtype=float)
    return (a - a.mean()) / (a.std() + 1e-9)


def walk(shapes):
    """递归产出 (是否在组内, shape)。"""
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            for sub in walk(sh.shapes):
                yield True, sub
        else:
            yield False, sh


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    deck, roots = sys.argv[1], sys.argv[2:]

    by_md5, by_size = {}, {}
    for root in roots:
        for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
            if not f.lower().endswith(EXT):
                continue
            try:
                with open(f, "rb") as fh:
                    blob = fh.read()
            except OSError:
                continue
            by_md5.setdefault(md5(blob), f)
            if Image is not None:
                try:
                    by_size.setdefault(Image.open(f).size, []).append(f)
                except Exception:
                    pass

    prs = Presentation(deck)
    kept, unmatched = [], []
    for pno, slide in enumerate(prs.slides, 1):
        for in_group, sh in walk(slide.shapes):
            if sh.shape_type != MSO_SHAPE_TYPE.PICTURE:
                continue
            blob = sh.image.blob
            tag = "group" if in_group else "top"
            try:
                sz = Image.open(io.BytesIO(blob)).size if Image is not None else ("?", "?")
            except Exception:
                sz = ("?", "?")
            hit, score = None, None
            if md5(blob) in by_md5:
                hit, score = by_md5[md5(blob)], 0.0
            elif Image is not None and by_size.get(sz):
                cands = by_size[sz]
                a = np.asarray(Image.open(io.BytesIO(blob)).convert("L").resize((64, 64)), dtype=float)
                a = (a - a.mean()) / (a.std() + 1e-9)
                best = min(((float(np.abs(sig(c) - a).mean()), c) for c in cands))
                if best[0] < 0.02:
                    hit, score = best[1], best[0]
            if hit:
                print(f"p{pno:<3} {tag:<6} {str(sz):<14} -> {hit}  (score {score:.3f})")
                if hit not in kept:
                    kept.append(hit)
            else:
                print(f"p{pno:<3} {tag:<6} {str(sz):<14} -> ✗ 未匹配（尺寸/内容都不同，打开看一眼）")
                unmatched.append((pno, sz))

    print("\n=== 保留清单（去重）")
    for f in sorted(kept):
        print("  " + f)
    if unmatched:
        print("\n=== 未匹配的 PPT 图（需人工判）")
        for pno, sz in unmatched:
            print(f"  p{pno} {sz}")
    print("\n下一步：对每张保留图 grep 出它的生成脚本，把生成脚本 + 它读的中间产物一起留下；"
          "其余移入 _superseded/<日期>_精简/ 并写 README_去向.md（移动不删除），数据目录不动。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
