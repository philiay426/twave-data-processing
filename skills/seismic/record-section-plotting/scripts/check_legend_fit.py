#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_legend_fit.py —— 画图例之前先量：图例框多大？目标面板放得下吗？

配套 skill: record-section-plotting §18d（密集多道面板里图例几乎必然压住一条道的波形）。

原理：用与目标面板**同尺寸、同 dpi** 的空白 figure 放上同样的 handles，
     fig.canvas.draw() 后 leg.get_window_extent(renderer) 就是图例框的真实像素尺寸。
     再按「一格 N 道堆叠」的几何关系估算上/下自由带，判断放得下放不下。

几何（道间距 step = AMP_FRAC × max|w|/P98；最高道基线 = (N-1)·step；ylim 顶 = N·step）：
    顶部自由带 = (1 − 1/AMP_FRAC) · step
    底部自由带 = 有正有负的波形 (Y_BOTTOM_FRAC − 1/AMP_FRAC) · step；纯非负包络 Y_BOTTOM_FRAC · step

用法：
  python check_legend_fit.py --panel-w 3.235 --fontsize 14 --n-traces 7
  python check_legend_fit.py --panel-w 3.2 --n-traces 7 \
      --items "Envelope:#d62728:-" "T-P:#1f77b4:--" "T-S:#9467bd:--" --compact

退出码：0 = 图例放得下（在顶部自由带内）；1 = 放不下（会压住顶道或比面板宽）。
"""
import argparse
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def main():
    p = argparse.ArgumentParser(description="量图例框尺寸并判断目标面板能否容纳")
    p.add_argument("--panel-w", type=float, default=3.235, help="面板宽 in")
    p.add_argument("--panel-h", type=float, default=None, help="面板高 in（默认 = 宽，1:1 方图）")
    p.add_argument("--dpi", type=int, default=300)
    p.add_argument("--fontsize", type=float, default=14, help="交付字号 pt（不要为了塞下图例改它）")
    p.add_argument("--items", nargs="+",
                   default=["包络:#d62728:-", "T-P:#1f77b4:--", "T-S:#9467bd:--"],
                   help="条目 名称:颜色:线型（- 实线 / -- 虚线）")
    p.add_argument("--ncol", type=int, default=0, help="图例列数（默认 = 条目数 ⇒ 横排一行）")
    p.add_argument("--n-traces", type=int, default=7, help="面板内堆叠道数（影响自由带估算）")
    p.add_argument("--amp-frac", type=float, default=1.15, help="道间距系数 step = AMP_FRAC × max|w|/P98")
    p.add_argument("--y-bottom-frac", type=float, default=0.95, help="y 下限 = −该值 × step")
    p.add_argument("--compact", action="store_true",
                   help="用紧凑排法（handlelength=1.6, handletextpad=0.5, columnspacing=1.0）")
    p.add_argument("--signed-waveform", action="store_true",
                   help="面板画的是有正有负的波形（默认按纯非负包络算底部自由带）")
    a = p.parse_args()

    w_in = a.panel_w
    h_in = a.panel_h if a.panel_h else a.panel_w
    handles = []
    for it in a.items:
        parts = it.split(":")
        name, color = parts[0], parts[1]
        ls = parts[2] if len(parts) > 2 else "-"
        handles.append(Line2D([], [], color=color, ls="-" if ls == "-" else (0, (4, 3)), label=name))

    style = dict(handlelength=1.6, handletextpad=0.5, columnspacing=1.0) if a.compact \
        else dict(handlelength=2.0, handletextpad=0.8, columnspacing=2.0)
    plt.rcParams.update({"font.family": "sans-serif",
                         "font.sans-serif": ["Microsoft YaHei", "Arial", "DejaVu Sans"],
                         "font.size": a.fontsize})
    fig = plt.figure(figsize=(w_in, h_in), dpi=a.dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    leg = ax.legend(handles=handles, fontsize=a.fontsize, ncol=a.ncol or len(handles), **style)
    fig.canvas.draw()
    bb = leg.get_window_extent(fig.canvas.get_renderer())
    W, H = fig.canvas.get_width_height()
    lw_in, lh_in = bb.width / a.dpi, bb.height / a.dpi
    frac_w, frac_h = bb.width / W, bb.height / H

    # 道间距与自由带（in）：一个面板内 ylim 跨 (n + y_bottom_frac) · step
    step_in = h_in / (a.n_traces + a.y_bottom_frac)
    top_free = (1.0 - 1.0 / a.amp_frac) * step_in   # 最高道峰值之上
    bot_free = (a.y_bottom_frac - (1.0 / a.amp_frac if a.signed_waveform else 0.0)) * step_in

    print(f"面板           : {w_in:.3f} × {h_in:.3f} in @ {a.dpi} dpi")
    print(f"图例框         : {lw_in:.2f} × {lh_in:.2f} in "
          f"= 面板宽 {frac_w*100:.0f}% × 高 {frac_h*100:.1f}%"
          f"{'  ← 比面板还宽，会横向铺满整格并越出左轴线' if frac_w > 1 else ''}")
    print(f"道间距 step    : {step_in:.3f} in（{a.n_traces} 道 + 底留白 {a.y_bottom_frac} step）")
    print(f"顶部自由带     : {top_free:.3f} in（= (1 − 1/{a.amp_frac}) × step，最高道峰值之上）")
    print(f"底部自由带     : {bot_free:.3f} in（{'有正有负波形' if a.signed_waveform else '纯非负包络'}）")

    fits_top = lh_in <= top_free
    fits_w = frac_w <= 1.0
    if fits_top and fits_w:
        print("结论           : ✓ 放得下——放进顶部自由带（图例高 ≤ 自由带），且不宽于面板")
        return 0
    print("结论           : ✗ 放不下："
          + ("图例高 > 顶部自由带，放任何角都会压住一条道；" if not fits_top else "")
          + ("图例宽 > 面板宽，横向铺满整格；" if not fits_w else ""))
    print("                 可选修法（按用户定版优先序）：① 删掉面板内图例，符号说明挪到图底 2–3 行文字；"
          "② 给这一行面板加专用空白带（图高 + 图例高，道间距不变）或做整幅横排图例；"
          "③ 塞进格内（会压缩道间距，仅在用户明确选择时用）。不要缩字号绕过。")
    print("                 ⇒ 属版面取舍：把上面的数字和方案一起摆给用户，推荐项放第一个，先问一次再改。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
