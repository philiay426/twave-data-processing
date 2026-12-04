#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diff_figures.py —— 两版 PNG 的机械差分：不看图也能说清"改了什么 / 有没有副作用"

为什么需要它：本项目禁止自我视觉检查（只做脚本级自查），而"元素删没删掉、加在哪个面板里、
重构有没有副作用"靠读代码和"脚本跑通了"都证明不了（图例被删/箭头被删都发生过"跑通但没落地"）。

用法
    python diff_figures.py OLD.png NEW.png [--red] [--threshold 40] [--crop x0,y0,x1,y1] [--top 8]

输出
    1) 两图 md5（相同 = 逐字节一致 ⇒ 重构类改动零副作用，可直接下结论）
    2) 变化像素数与占比（阈值 = 通道差最大值的下限，默认 40，滤掉抗锯齿/压缩噪声）
    3) 按连通域列出主要变化簇：像素数 / bbox / 质心 / 落在左半还是右半幅（= 定位到哪个面板）
    4) --red：两图红色像素数与差量（验证"删掉一个实心红箭头"这类改动：Δ 应 ≈ −该元素像素数）
    5) --crop：只统计该区域（x0,y0,x1,y1 像素坐标，左上为原点）——查标题带/箭头附近时用

依赖：PIL、numpy（必需）；scipy（可选，用于连通域；缺失时退回按行/列统计）
"""
import argparse
import hashlib
import os
import sys

import numpy as np
from PIL import Image


def md5(path, chunk=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def red_mask(arr):
    """red3 (~205,0,0) 一类醒目红：R 高、G/B 低。换色号时改这里三处阈值。"""
    m1 = arr[:, :, 0] > 140
    m2 = arr[:, :, 1] < 110
    m3 = arr[:, :, 2] < 110
    return m1 & m2 & m3


def main(argv=None):
    ap = argparse.ArgumentParser(description="两版 PNG 的像素级差分（替代看图）")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--threshold", type=int, default=40,
                    help="判定'变了'的通道差下限（默认 40；调到 0 会把压缩噪声也算进来）")
    ap.add_argument("--red", action="store_true", help="另统计红色像素数（验证删除/新增红色元素）")
    ap.add_argument("--crop", default=None, help="只比该区域：x0,y0,x1,y1（像素，左上原点）")
    ap.add_argument("--top", type=int, default=8, help="最多列出几个变化簇（默认 8）")
    a = ap.parse_args(argv)

    for p in (a.old, a.new):
        if not os.path.isfile(p):
            print(f"找不到文件：{p}")
            return 2

    h_old, h_new = md5(a.old), md5(a.new)
    print(f"md5 old = {h_old}")
    print(f"md5 new = {h_new}")
    print("逐字节：" + ("完全相同 ✓（改动零副作用）" if h_old == h_new else "不同"))

    A = np.asarray(Image.open(a.old).convert("RGB"))
    B = np.asarray(Image.open(a.new).convert("RGB"))
    print(f"尺寸 old={A.shape[1]}x{A.shape[0]}  new={B.shape[1]}x{B.shape[0]}")
    if A.shape != B.shape:
        print("尺寸不同 ⇒ 只能看逐字节结论，跳过像素差分")
        return 0

    if a.crop:
        x0, y0, x1, y1 = (int(v) for v in a.crop.split(","))
        A, B = A[y0:y1, x0:x1], B[y0:y1, x0:x1]
        print(f"只比区域 x∈[{x0},{x1}) y∈[{y0},{y1}) ⇒ {A.shape[1]}x{A.shape[0]} px")

    diff = np.abs(A.astype(np.int16) - B.astype(np.int16)).max(axis=2)
    m = diff > a.threshold
    H, W = m.shape
    print(f"变化像素：{int(m.sum())} / {m.size} = {m.sum() / m.size * 100:.3f}%")
    print(f"  左半幅 {int(m[:, :W // 2].sum())}；右半幅 {int(m[:, W // 2:].sum())}"
          f"（改一个面板却两边都在变 ⇒ 大概率动到了共用样式）")

    if a.red:
        ro, rn = int(red_mask(A).sum()), int(red_mask(B).sum())
        print(f"红色像素 old={ro} new={rn} Δ={rn - ro}"
              f"（删一个实心红元素时 Δ 应 ≈ −该元素像素数；Δ=0 说明那个元素根本没被删）")
        print(f"  左半幅 old={int(red_mask(A[:, :W // 2]).sum())} new={int(red_mask(B[:, :W // 2]).sum())}"
              f"；右半幅 old={int(red_mask(A[:, W // 2:]).sum())} new={int(red_mask(B[:, W // 2:]).sum())}")

    if not m.any():
        print("像素级无差异（阈值内）——若预期有改动，先把 --threshold 调到 0 再看")
        return 0

    try:
        from scipy import ndimage
        lab, n = ndimage.label(m, structure=np.ones((3, 3)))
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        print(f"连通变化簇：{n} 个，最大的 {min(a.top, int(n))} 个：")
        for i in np.argsort(sizes)[::-1][:a.top]:
            ys, xs = np.nonzero(lab == i + 1)
            side = "左半幅" if xs.mean() < W / 2 else "右半幅"
            print(f"  {int(sizes[i]):7d} px  x∈[{xs.min()},{xs.max()}] y∈[{ys.min()},{ys.max()}]"
                  f"  质心=({xs.mean():.0f},{ys.mean():.0f})  {side}")
        print("（多个小簇通常是新增文字的笔画；一个大簇 ≈ 删掉/新增的一个实心元素）")
    except ImportError:
        print("（无 scipy，退回按行/列统计变化像素分布）")
        cols = [int(x) for x in np.array_split(m.sum(axis=0), 10)]
        rows = [int(x) for x in np.array_split(m.sum(axis=1), 10)]
        print(f"  按列 10 等分：{cols}")
        print(f"  按行 10 等分：{rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
