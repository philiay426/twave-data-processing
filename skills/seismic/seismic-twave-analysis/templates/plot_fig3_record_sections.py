#!/usr/bin/env python3
"""按已认可的马达加斯加 Fig3 生成链画两排 Z/R/T 包络, 不重排.

绘图主体沿马达加斯加案例的 plot_fig3_record_sections.py, 其母本为
Zhou 2021 复现实验的同名源码. 只参数化输入、显示窗与显示幅度.
各台各分量用 0-1800 s 绝对参考窗内的包络峰值归一, 上下两排共用.
上排从发震计时、用真实震中距; 下排从理论上岸计时、用真实陆地段距.
直接读取已有 2-8 Hz、6 s 平滑包络与站表理论到时. 不在此处重新处理.
"""
import csv
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

# * 参数区. 只从调用端读取事件输入和显示尺度, 不内置案例.
V_OCEAN = 1.48  # km/s; Zhou et al. (2021), eq. (1)
NORM_WINDOW = (0.0, 1800.0)
SEG_FRAC = 1.05
COMPS = 'ZRT'
COMP_TITLES = ('Vertical', 'Radial', 'Tangential')
DPI, PAD_IN = 300, 0.1
FIGSIZE = (10.2, 9.0)
MARGINS = dict(left=0.075, right=0.985, top=0.925, bottom=0.065, wspace=0.22, hspace=0.20)


def required(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise SystemExit('必须设置环境变量: ' + name)
    return value


def pair(name, default):
    return tuple(map(float, os.environ.get(name, default).split(',')))


def load_data(csv_path, env_dir):
    with csv_path.open(encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.DictReader(line for line in f if not line.startswith('#')) if r.get('sta')]
    data = {}
    for row in rows:
        sta = row['sta']
        with np.load(env_dir/f'{sta}_envelope_2-8Hz.npz') as z:
            x = z['time'].astype(float)
            envs = {c:z['envelope_'+c.lower()].astype(float) for c in COMPS}
        ref = (x >= NORM_WINDOW[0]) & (x <= NORM_WINDOW[1])
        norm = {c:np.max(w[ref]) or 1.0 for c,w in envs.items()}
        data[sta] = dict(time=x, envs=envs, norm=norm, dist=float(row['dist_km']), land=float(row['land_km']),
                         tocean=float(row['ocean_km'])/V_OCEAN, tt_tp=float(row['tt_tp']), tt_ts=float(row['tt_ts']))
    return data


def spacing(data, keys, field):
    v = np.array([data[k][field] for k in keys])
    return float(np.median(np.diff(np.sort(v))))


def draw_row(ax, comp, data, keys, field, xlim, align_land, sp, show_ylabel, amp):
    for sta in keys:
        d = data[sta]
        shift = d['tocean'] if align_land else 0.0
        x = d['time'] - shift
        w = d['envs'][comp]
        m = (x >= xlim[0]) & (x <= xlim[1])
        if not np.any(m):
            continue
        y0 = d[field]
        ax.plot(x[m], y0 + w[m]/d['norm'][comp]*amp, color='black', lw=0.35, alpha=0.60,
                rasterized=True, zorder=3)
        # 理论标记与包络使用同一横轴: 红 T-P, 蓝 T-S.
        seg_len = SEG_FRAC*sp
        for xx,c in ((d['tt_tp']-shift,'red'), (d['tt_ts']-shift,'blue')):
            if xlim[0] <= xx <= xlim[1]:
                ax.plot([xx,xx], [y0-seg_len/2,y0+seg_len/2], color=c, lw=0.8, alpha=0.45, zorder=6)
    ax.set_xlim(*xlim)
    pad = max(0.6*sp, 1.05*amp)
    ax.set_ylim(min(data[k][field] for k in keys)-pad, max(data[k][field] for k in keys)+pad)
    ax.tick_params(direction='in', labelsize=7.5)
    for side in ('top','right'):
        ax.spines[side].set_visible(False)
    if show_ylabel:
        ax.set_ylabel('Continental path distance (km)' if align_land else 'Epicentral distance (km)',
                      fontsize=9, fontweight='bold')


def main():
    csv_path = Path(required('T_CSV'))
    env_dir = Path(required('T_ENV'))
    out = Path(required('FIG3_OUT'))
    amp_dist, amp_land = map(float, required('FIG3_AMP_KM').split(','))
    xlim_top = pair('FIG3_XLIM_ABS', '0,1600')
    xlim_bot = pair('FIG3_XLIM_LAND', '-1000,500')
    plt.rcParams.update({'font.family':'sans-serif', 'font.sans-serif':['Arial','Helvetica','DejaVu Sans'],
                         'font.size':8, 'axes.labelsize':9, 'axes.titlesize':10,
                         'pdf.fonttype':42, 'ps.fonttype':42})
    data = load_data(csv_path, env_dir)
    by_dist = sorted(data, key=lambda s:data[s]['dist'])
    by_land = sorted(data, key=lambda s:data[s]['land'])
    sp_dist = spacing(data, by_dist, 'dist')
    sp_land = spacing(data, by_land, 'land')
    print(f'台站数: {len(data)}; 中位间距: 震中距 {sp_dist:.2f} km, 陆地距 {sp_land:.2f} km')
    fig, axs = plt.subplots(2, 3, figsize=FIGSIZE)
    fig.subplots_adjust(**MARGINS)
    for col, comp in enumerate(COMPS):
        for ir, field, order, xlim, sp, amp in ((0,'dist',by_dist,xlim_top,sp_dist,amp_dist),
                                               (1,'land',by_land,xlim_bot,sp_land,amp_land)):
            ax = axs[ir,col]
            draw_row(ax, comp, data, order, field, xlim, bool(ir), sp, col==0, amp)
            ax.set_title(f'({chr(97+3*ir+col)})', loc='left', fontsize=9)
            if ir == 0:
                ax.text(0.5, 1.115, COMP_TITLES[col], transform=ax.transAxes, ha='center', va='bottom',
                        fontsize=10, fontweight='bold')
            ax.text(0.40, 1.005, 'T-P$_{local}$', transform=ax.transAxes, color='red',
                    fontsize=8.5, ha='left', va='bottom')
            ax.text(0.72, 1.005, 'T-S$_{local}$', transform=ax.transAxes, color='blue',
                    fontsize=8.5, ha='left', va='bottom')
            ax.set_xlabel('Time (s)', fontsize=8.5)

    # 按保存 DPI 计算两排的文字外接框, 从排间空白带中点裁切, 不沿用其他图的像素行.
    fig.set_dpi(DPI)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    upper_bottom = min(ax.get_tightbbox(renderer).y0 for ax in axs[0])
    lower_top = max(ax.get_tightbbox(renderer).y1 for ax in axs[1])
    cut_display = (upper_bottom + lower_top)/2.0
    bbox = fig.get_tightbbox(renderer).padded(PAD_IN)
    cut_y = int(round(bbox.y1*DPI - cut_display))
    fig.savefig(out, dpi=DPI, bbox_inches='tight', pad_inches=PAD_IN)
    with Image.open(out) as im:
        size = list(im.size)
    metadata = dict(source=str(out), dpi=DPI, cut_y=cut_y, mother_size_px=size,
                    upper_bottom=upper_bottom, lower_top=lower_top, station_count=len(data),
                    parameters=dict(xlim_abs=xlim_top, xlim_land=xlim_bot, amp_km=[amp_dist,amp_land],
                                    norm_window_abs=NORM_WINDOW), station_order_before=by_dist, station_order_after=by_land)
    out.with_name('Fig3_split_metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    plt.close(fig)
    print(f'Fig3: {size}, 裁切行 {cut_y}; 显示窗 {xlim_top} / {xlim_bot}; 幅度 {amp_dist:g} / {amp_land:g} km')


if __name__ == '__main__':
    main()
