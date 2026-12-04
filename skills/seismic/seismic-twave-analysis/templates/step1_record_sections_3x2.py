#!/usr/bin/env python3
"""台站图与剖面图共用本步目录, 不建立 figures 子目录.

保留脚本名兼容调用, 默认只生成波形剖面图.png/pdf.
包络最终版必须从已认可 Fig3 上下拆分, 下述 abs/land 重排分支仅为历史代码,
不作为默认定版输出. 定版总览参数:
7.1 x 12 in, 600 dpi; 图框 left=.105/right=.985/bottom=.07/top=.94;
刻度 11 pt, 轴标题 13 pt 加粗, Z 标题 18 pt 加粗, 面板编号 11 pt;
x 主刻度 200 s, xlabel labelpad=8 pt; 不标震相到时, 不加到时图例.
归一化不改为峰值, 波形显示比例 10 km; 最终命名不追加版本后缀.
原有分支定义:
1. 对齐前: 1x3 Z/R/T 6 s 包络, 震中距排序, 相对发震时间.
2. 对齐后: 1x3 Z/R/T 同一包络, 陆距排序, t-ocean_km/1.48.
3. 全时段: 单面板 Z 的 2-8 Hz 波形, 各台显示 0 至本台 T-S+500 s.
   总横轴为 0 至入图台站最晚 T-S+500 s, 不含震前数据.

归一化: 每台每分量以同一绝对时间参考窗内包络峰值归一化,
对齐前后共用因子, 只用于形态展示, 不作为跨台衰减证据.
全时段 Z 波形保留整段三分量拼接的逐台 P98 因子, 不改变已有归一化.
到时来自所选 stations.csv; const 分支为 Zhou et al. 2021 式(1).
图幅 7.1 x 5.2 in, PNG 600 dpi + PDF, 字体嵌入, 小写面板字母,
不把图号和图注画进图内. AGU 图件要求来源:
https://www.agu.org/publications/authors/journals/text-graphics-requirements
具体尺寸及字号为本项目制图选值, 不宣称为 AGU 唯一强制值.
"""
import os
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

# * 参数区: 事件参数只从环境变量和输入表读取, 不内置案例.
BASE = os.environ.get('T_BASE', '').strip()
if not BASE:
    raise SystemExit('必须设置 T_BASE')
HERE = Path(__file__).resolve().parent
OUTDIR = Path(os.environ.get('T_OUTDIR', str(HERE)))
CSV = Path(os.environ.get('T_CSV', str(Path(BASE)/'process_flow/1_station_distribution/stations.csv')))
ENV = Path(os.environ.get('T_ENV', str(Path(BASE)/'process_flow/0_data_processing/envelope')))
TT_MODE = os.environ.get('TT_MODE', 'proj')

def pair(name, default):
    return tuple(float(x) for x in os.environ.get(name, default).split(','))
XLIM_ABS = pair('T_XLIM_ABS', '0,1800')
XLIM_LAND = pair('T_XLIM_LAND', '-1000,500')
NORM_WINDOW = pair('T_NORM_WINDOW', '0,1800')
AMP_ENV = float(os.environ.get('T_AMP_ENV_KM', '25'))
# 仅调整波形显示高度, 不改变缓存振幅或归一化因子; 减少密集台站叠压.
AMP_WAVE = float(os.environ.get('T_AMP_WAVE_KM', '10'))
# 可选显示限幅和距离轴覆盖, 均只作用于 Z 总览, 单位为图上的 km.
WAVE_CLIP = float(os.environ['T_WAVE_CLIP_KM']) if os.environ.get('T_WAVE_CLIP_KM') else None
WAVE_YLIM = pair('T_WAVE_YLIM_KM', '') if os.environ.get('T_WAVE_YLIM_KM') else None
WAVE_YTICK = float(os.environ['T_WAVE_YTICK_KM']) if os.environ.get('T_WAVE_YTICK_KM') else None
WAVE_SUFFIX = os.environ.get('T_WAVE_SUFFIX', '')
V_OCEAN = 1.48
DPI = 600
FIGSIZE = (7.1, 5.2)
# Z 波形剖面单独加高, 纵坐标保持真实震中距, 不改为等间距台站道.
FIGSIZE_WAVE = (7.1, 12.0)  # 纵向长图, 非 1:1; 不强压进期刊版心高度.
WAVE_XTICK_S = 200.0  # 绝对计时主刻度, 单位 s.
# 长幅 Z 图专用字号 (pt), 不影响两张三分量包络图.
WAVE_TICK_PT, WAVE_LABEL_PT = 11, 13
WAVE_TITLE_PT, WAVE_LEGEND_PT, WAVE_PANEL_PT = 18, 14, 11
COMPS = ('Z', 'R', 'T')
COLORS = ('#0072B2', '#D55E00')  # 色觉友好蓝/橙, 再用实线/虚线区别震相.
plt.rcParams.update({'font.family':'sans-serif',
    'font.sans-serif':['Helvetica','Arial','DejaVu Sans'],
    'font.size':9, 'axes.labelsize':11, 'axes.labelweight':'bold',
    'axes.titlesize':12, 'legend.fontsize':8.5, 'axes.linewidth':0.6,
    'xtick.direction':'in','ytick.direction':'in','xtick.top':True,'ytick.right':True,
    'xtick.minor.visible':False,'ytick.minor.visible':False,
    'pdf.fonttype':42,'ps.fonttype':42,'savefig.bbox':None})

def main():
    for value in (AMP_WAVE, WAVE_CLIP, WAVE_YTICK):
        if value is not None and not (np.isfinite(value) and value > 0):
            raise ValueError('波形显示比例, 限幅与纵轴刻度间隔必须为有限正数')
    if WAVE_YLIM is not None and (len(WAVE_YLIM)!=2 or not all(np.isfinite(WAVE_YLIM)) or WAVE_YLIM[0]>=WAVE_YLIM[1]):
        raise ValueError('T_WAVE_YLIM_KM 需要递增的两个有限值')
    with CSV.open() as f:
        rows = list(csv.DictReader(l for l in f if not l.startswith('#')))
    data = []
    for r in rows:
        sta = r.get('sta', '').strip()
        fp = ENV/f'{sta}_envelope_2-8Hz.npz'
        if not fp.exists():
            print(f'跳过无缓存台站: {sta}')
            continue
        with np.load(fp) as a:
            d = dict(sta=sta, time=a['time'].astype(float),
                     waves={c:a['waveform_'+c.lower()].astype(float) for c in COMPS},
                     envs={c:a['envelope_'+c.lower()].astype(float) for c in COMPS},
                     dist=float(r.get('dist_km') or r['dist']), land=float(r['land_km']),
                     ocean=float(r['ocean_km']))
        d['shift'] = d['ocean']/V_OCEAN
        if TT_MODE == 'const':
            d['tp'],d['ts'] = d['shift']+d['land']/6.0,d['shift']+d['land']/3.6
        elif TT_MODE == 'proj':
            d['tp'],d['ts'] = float(r['tt_tp']),float(r['tt_ts'])
        else:
            raise ValueError('TT_MODE 必须为 proj 或 const')
        # 同一绝对时间参考窗求因子, 对齐后不能在换过的显示窗重新归一化.
        m = (d['time']>=NORM_WINDOW[0]) & (d['time']<=NORM_WINDOW[1])
        if not m.any():
            print(f'跳过参考窗内无样本台站: {sta}')
            continue
        d['norm'] = {c:float(np.max(d['envs'][c][m])) or 1.0 for c in COMPS}
        d['wnorm'] = float(np.percentile(np.concatenate([abs(d['waves'][c]) for c in COMPS]),98)) or 1.0
        data.append(d)
    if not data:
        raise SystemExit('无可绘制缓存, 请检查 T_CSV 与 T_ENV')
    print(f'实际入图台站: {len(data)}')
    # 与预处理同口径: 使用表中 T-S, 而非 const 分支重算到时来决定显示窗.
    preprocess_ts = {r["sta"].strip():float(r["tt_ts"]) for r in rows if r.get("sta")}
    for d in data:
        d["display_end"] = preprocess_ts[d["sta"]] + 500.0
    full = (0.0, max(d["display_end"] for d in data))
    print(f'全记录范围: {full}, 归一化参考窗: {NORM_WINDOW}')
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for mode, field, xlim, name in (
        ('abs','dist',XLIM_ABS,'包络剖面_对齐前'),
        ('land','land',XLIM_LAND,'包络剖面_对齐后'),
        ('full','dist',full,'波形剖面_全时段_Z')):
        # 可单独更新波形图, 不重画或覆盖两张包络图.
        # 定版默认只画 Z 总览; 包络定版使用原始 Fig3 上下拆分, 禁止默认重排.
        if mode != os.environ.get('T_ONLY', 'full'):
            continue
        comps = ("Z",) if mode == "full" else COMPS
        fig, axes = plt.subplots(1,len(comps),figsize=FIGSIZE_WAVE if mode == "full" else FIGSIZE,sharey=True,squeeze=False)
        axes = axes.ravel()
        # Z 长图收紧上下画布留白, 包络图原版式不动.
        if mode == "full":
            fig.subplots_adjust(left=.105,right=.985,bottom=.07,top=.94)
        else:
            fig.subplots_adjust(left=.105,right=.985,bottom=.16,top=.84,wspace=.12)
        ordered = sorted(data,key=lambda d:d[field])
        values = np.array([d[field] for d in ordered])
        positive = np.diff(np.unique(values))
        seg = .5*float(np.median(positive)) if len(positive) else 5.0
        ymin,ymax = np.inf,-np.inf
        clipped, displayed = 0, 0
        for j,(ax,c) in enumerate(zip(axes,comps)):
            for d in ordered:
                shift = d['shift'] if mode=='land' else 0.0
                x = d['time']-shift
                m = (x>=xlim[0]) & (x<=xlim[1])
                if mode == "full":
                    m &= x <= d["display_end"]  # 各台截止于自己的 T-S+500 s.
                if not m.any():
                    continue
                # 全时段是真实带通波形, 其余两张为缓存的 6 s 包络.
                y = (d['waves'][c][m]/d['wnorm']*AMP_WAVE if mode=='full'
                     else d['envs'][c][m]/d['norm'][c]*AMP_ENV)
                if mode == 'full' and WAVE_CLIP is not None:
                    clipped += np.count_nonzero(np.abs(y)>WAVE_CLIP)
                    displayed += y.size
                    # 仅截去曲线显示的超限部分; 不回写数据或重算 P98.
                    y = np.clip(y, -WAVE_CLIP, WAVE_CLIP)
                y = d[field]+y
                ymin,ymax = min(ymin,float(y.min()),d[field]-seg),max(ymax,float(y.max()),d[field]+seg)
                ax.plot(x[m],y,color='black',lw=.35,rasterized=False)
                # 全时段 Z 仅作波形总览, 不标震相; 包络两图仍保留到时.
                arrivals = () if mode == 'full' else ((d['tp'],COLORS[0],'-'),(d['ts'],COLORS[1],'--'))
                for tt,color,ls in arrivals:
                    if xlim[0]<=tt-shift<=xlim[1]:
                        ax.plot([tt-shift]*2,[d[field]-seg/2,d[field]+seg/2],color=color,ls=ls,lw=.6)
            ax.set_xlim(*xlim)
            ax.set_title(c, fontsize=WAVE_TITLE_PT if mode == "full" else 12,
                         fontweight="bold" if mode == "full" else "normal")
            ax.text(.025,.975,f'({chr(97+j)})',transform=ax.transAxes,va='top',fontsize=WAVE_PANEL_PT if mode == 'full' else 9,
                    bbox=dict(facecolor='white',edgecolor='none',pad=1))
            ax.tick_params(labelsize=WAVE_TICK_PT if mode == "full" else 9)
            if mode == "full":
                ax.xaxis.set_major_locator(MultipleLocator(WAVE_XTICK_S))
            else:
                ax.locator_params(axis="x",nbins=3)
        margin=max(2.0,.025*(ymax-ymin))
        ylim = (ymin-margin,ymax+margin)
        if mode == 'full' and WAVE_YLIM is not None:
            if WAVE_YLIM[0] >= ymin or WAVE_YLIM[1] <= ymax:
                raise ValueError('指定纵轴范围过窄, 无法完整显示限幅后的波形')
            ylim = WAVE_YLIM
        axes[0].set_ylim(*ylim)
        if mode == 'full' and WAVE_YTICK is not None:
            axes[0].yaxis.set_major_locator(MultipleLocator(WAVE_YTICK))
        if mode == 'full' and WAVE_CLIP is not None:
            print(f'波形显示: 比例 {AMP_WAVE:g} km, 限幅 +/-{WAVE_CLIP:g} km, 纵轴 {ylim} km; '
                  f'超限样点 {clipped}/{displayed} ({100*clipped/displayed:.2f}%)')
        axes[0].set_ylabel('Continental path distance (km)' if mode=='land' else 'Epicentral distance (km)')
        if mode == 'full':
            axes[0].yaxis.label.set_fontsize(WAVE_LABEL_PT)
        if mode == 'full':
            # 轴标题绑定本轴, labelpad 取代远离横轴的 figure 级 supxlabel.
            axes[0].set_xlabel('Time from origin (s)', fontsize=WAVE_LABEL_PT,
                               fontweight='bold', labelpad=8)
        else:
            fig.supxlabel('Time from shore arrival (s)' if mode=='land' else 'Time from origin (s)',
                          fontsize=11,y=.035)
        # 波形总览无到时标记, 不保留空图例或到时说明.
        if mode != 'full':
            fig.legend(handles=[Line2D([],[],color=COLORS[0],lw=.6,label='T-P'),
                                Line2D([],[],color=COLORS[1],lw=.6,ls='--',label='T-S')],
                       loc='upper center',bbox_to_anchor=(.55,.985),
                       ncol=2,frameon=False,fontsize=8.5)
        for ext in ('png','pdf'):
            # 定版默认不加后缀, 仅显式指定时另存显示变体.
            stem = f'波形剖面图{WAVE_SUFFIX}' if mode == 'full' else f'{name}_{TT_MODE}'
            fp=OUTDIR/f'{stem}.{ext}'
            fig.savefig(fp,dpi=DPI)
            print('保存:',fp)
        plt.close(fig)

if __name__=='__main__':
    main()
