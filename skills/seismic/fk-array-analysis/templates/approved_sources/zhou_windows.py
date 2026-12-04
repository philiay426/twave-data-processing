import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# =============================================================================
# 波形时窗选择图 -- legacy_fk_reproduction (Zhou2021 复现, 她 2019-12-26 那两跑)
# -----------------------------------------------------------------------------
# 内容: G1(南部 array1) / G2(北部 array2) 各一张图, 只画[送进 fkmap 的那条波形链]
#       (2-8 Hz 带通 -> |Hilbert| 包络 -> getspline(0.1), 逐台按窗内最大值归一),
#       并把 1000 s 分析窗(同步坐标 1200-2200 s)用阴影带标出来.
#       不画台站图 / 台站表 / 其他分量.
#
# 数据: beams/fkwin_G1_south.txt, beams/fkwin_G2_north.txt
#       (由 export_window_waveforms.m 生成: Seizmo 的 synchronize -> interpolate
#        -> envelope -> getspline(0.1), 与 repro_V7/V8.m 的 fkmap 输入同一条链)
#       语境界面 [0, 3000] s(同步坐标); 窗内 [1200,2200] 段由本脚本与 repro_V7.m
#       导出的 fkmap 输入逐点核对(只差 fkmap 额外做的 tapering, 见文件末尾自检).
#
# 时间轴: 横轴 = 相对发震时刻(t - o).同步坐标与相对发震差一个常数 o_sync
#       (G1 = 299.951 s, G2 = 293.987 s, 写在导出文件头里).
#       => G1 窗 = 发震后 900.05-1900.05 s; G2 窗 = 906.01-1906.01 s
#          (两次运行各自在[自己子阵的 synchronize 坐标系]里取 1200-2200 s,
#           公共起点 = 该子阵最晚那台: G1=SA37 12:02:38.049 / G2=SA59 12:02:44.013)
#
# 运行: ~/miniforge3/envs/obspy/bin/python plot_fk_window_waveforms.py
# =============================================================================
import os
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ============================== ★ 参数区 ==============================
HERE = CFG['HERE']
BEAMS = os.path.join(HERE, 'beams')
if 'BEAMS' in CFG: BEAMS = CFG['BEAMS']

GROUPS = CFG['GROUPS']
W0, W1 = float(CFG.get('W0', 1200.0)), float(CFG.get('W1', 2200.0))
TIME_XLABEL = CFG.get('TIME_XLABEL', 'Time after origin (s)')
MARGIN_S = 250.0                 # ★窗两侧各留的语境宽度(s)。改 0 = 只画窗内(阴影自动不画)
MARGIN_S = CFG['MARGIN_S']
XTICK_STEP = 200                 # 横轴刻度间隔(s)
if 'XTICK_STEP' in CFG: XTICK_STEP = CFG['XTICK_STEP']
AMP = 0.80                       # 单道振幅显示比例(道间距 = 1)
if 'AMP' in CFG: AMP = CFG['AMP']
LW, COL = 0.75, '#1a1a1a'        # 波形线宽/颜色
SHADE, SHADE_A = '#4c9be8', float(CFG.get('SHADE_ALPHA', 0.16))
ARRIVAL_S = CFG.get('ARRIVAL_S')  # 每台 T-P, T-S 到时, 已换算到图的时基
FIG_W, FIG_H, DPI = 11.6, 5.4, 300

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
    'font.size': 9, 'axes.labelsize': 10, 'xtick.labelsize': 8.5, 'ytick.labelsize': 9,
    'axes.linewidth': 0.6, 'xtick.direction': 'in', 'ytick.direction': 'in',
    'xtick.top': True, 'ytick.right': True, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})


def read_series(path):
    """读导出/复核用的文本格式: 可选 '#' 头 + 每行 '台名 序列...'"""
    hdr, d = [], {}
    with open(path) as f:
        for line in f:
            line = line.rstrip('\n')
            if not line.strip():
                continue
            if line.lstrip().startswith('#'):
                hdr.append(line)
            else:
                q = line.split()
                d[q[0]] = np.array([float(x) for x in q[1:]])
    meta = {}
    if '=' in hdr[1]:                            # export_window_waveforms.m 的 fkwin_* / key=value 头
        for tok in hdr[1].split():
            if '=' in tok:
                k, v = tok.split('=', 1)
                meta[k] = v
        meta = dict(npts=int(meta['npts']), delta=float(meta['delta']), t0=float(meta['t0']),
                    kztime=meta['kztime'], o_sync=float(meta['o_sync']),
                    w0=float(meta['win'].split('/')[0]), w1=float(meta['win'].split('/')[1]))
    else:                                        # 位置式头 '# nsta npts delta t0'
        p = hdr[1].split()
        meta = dict(npts=int(p[2]), delta=float(p[3]), t0=float(p[4]), o_sync=np.nan)
    return hdr, meta, d


# ---- 复核 1: 本目录新导出的 G1 fkmap 输入 vs repro_V7.m 原始导出的那份(应逐点相同) ----
validation_input = CFG.get('VALIDATION_INPUT', os.path.join(BEAMS, 'fkinput_G1_south.txt'))
if os.path.exists(validation_input):
    _, mN, dN = read_series(validation_input)
else:
    mN, dN = {}, {}
    print('复核1: 未提供额外历史参考, 跳过, 不影响真实窗内样本复核')
ref7 = os.path.join(BEAMS, 'fkinput_V7_south.txt')
if 'ref7' in CFG: ref7 = CFG['ref7']
if dN and os.path.exists(ref7):
    _, mV, dV = read_series(ref7)
    print('[复核1] 新导出的 G1 fkmap 输入 vs repro_V7.m 的 beams/fkinput_V7_south.txt'
          f' ({mV["npts"]} 点, 同一链同一参数):')
    for s in dN:
        dd = np.abs(dN[s] - dV[s])
        print(f'   {s}: max|diff|={dd.max():.3g} rms={np.sqrt((dd**2).mean()):.3g}')

# ---- 复核 2: 每张图的窗内段 vs 该组 fkmap 输入(两者只应差窗两端的 taper) ----
print('复核2: 各图窗内实际样本与该组 fkmap 输入逐点核对, 全窗与去除两端的误差:')
for label, fn, outname in GROUPS:
    key = os.path.basename(fn).replace('fkwin_', 'fkinput_')
    ref = os.path.join(BEAMS, key)
    if not os.path.exists(ref):
        continue
    _, mG, dG = read_series(os.path.join(BEAMS, fn))
    _, mR, dR = read_series(ref)
    i0 = int(round((mR['t0'] - mG['t0']) / mG['delta']))
    assert abs(mR['t0'] - mG['w0']) < 1e-6 and abs(mG['w1'] - mG['w0'] - (mR['npts']-1)*mR['delta']) < 1e-5
    m = slice(1000, mR['npts'] - 1000)
    for s in dG:
        a = dG[s][i0:i0 + mR['npts']]
        dd = np.abs(a - dR[s])
        if CFG.get('EXACT_WINDOW', False):
            assert dd.max() <= float(CFG.get('EXPORT_ATOL', 1.01e-6)), (s, dd.max())
        print(f'   {key[:14]:<14s} {s}: max|diff| {dd.max():.3g} -> {dd[m].max():.3g}   '
              f'rms {np.sqrt((dd**2).mean()):.3g} -> {np.sqrt((dd[m]**2).mean()):.3g}')

# =============================== 出图 ===============================
AXLIM = None                                     # 两组共用同一横轴范围(便于两张图并排对照)
if 'AXLIM' in CFG: AXLIM = CFG['AXLIM']
for label, fn, outname in GROUPS:
    hdr, meta, d = read_series(os.path.join(BEAMS, fn))
    stas = list(d.keys())
    n = len(stas)
    dt, t0, o_sync = meta['delta'], meta['t0'], meta['o_sync']
    t_rel = t0 + dt * np.arange(meta['npts']) - o_sync      # 相对发震时刻(s)

    # 窗的绝对时刻(用于图内文字): kztime = 该子阵 synchronize 公共起点
    hh, mm, ss = meta['kztime'].split(':')
    sec0 = int(hh) * 3600 + int(mm) * 60 + float(ss)
    def utc(x):
        v = sec0 + x
        return f'{int(v // 3600):02d}:{int(v % 3600 // 60):02d}:{v % 60:06.3f}'
    w0r, w1r = meta['w0'] - o_sync, meta['w1'] - o_sync     # 窗在相对发震轴上的位置
    xlo = round((w0r - MARGIN_S) / 10) * 10                 # 横轴 = 窗 ± MARGIN_S(取整到 10 s)
    xhi = round((w1r + MARGIN_S) / 10) * 10
    if AXLIM is None:
        AXLIM = (xlo, xhi)                                  # 用第一组(G1)的范围, 两组共用
    else:
        xlo, xhi = AXLIM
    ymax_run = max(np.abs(d[s][(t_rel >= xlo) & (t_rel <= xhi)]).max() / np.abs(d[s]).max()
                   for s in stas)                           # 语境段最大幅/窗内最大幅(自检用: >1 会压到邻道)

    fig = plt.figure(figsize=(FIG_W, FIG_H))
    ax = fig.add_axes([0.075, 0.155, 0.905, 0.735])

    if MARGIN_S > 0:                                        # 只画窗内时(边距 0)不画阴影/边界线
        ax.axvspan(w0r, w1r, color=SHADE, alpha=SHADE_A, lw=0, zorder=0)
        for w in (w0r, w1r):
            ax.axvline(w, color=SHADE, lw=0.9, ls='--', zorder=1)
    for i, s in enumerate(stas):
        y = d[s] / np.abs(d[s]).max()                       # 逐台最大值归一(= fkmap 的 normalize)
        ax.plot(t_rel, i + AMP * y, color=COL, lw=LW, zorder=3)
        if ARRIVAL_S is not None:
            tp, ts = ARRIVAL_S[s]
            ax.vlines(tp, i - 0.37, i + 0.37, colors='#1f77b4', linestyles='--', lw=1.0, zorder=4)
            ax.vlines(ts, i - 0.37, i + 0.37, colors='#7a4095', linestyles='--', lw=1.0, zorder=4)

    ax.set_xlim(xlo, xhi)
    ax.set_ylim(-0.9, (n - 1) + 0.95)
    ax.set_yticks(range(n))
    ax.set_yticklabels(stas, fontsize=8.5)
    ax.tick_params(axis='y', length=0, pad=3)
    ax.set_xticks(np.arange(np.ceil(xlo / XTICK_STEP) * XTICK_STEP, xhi + 1e-6, XTICK_STEP))
    ax.set_xlabel(TIME_XLABEL)
    ax.set_ylabel(CFG.get('Y_LABEL', '2-8 Hz envelope (norm. per trace, offset)'))
    ax.grid(alpha=0.18, axis='x', zorder=0)

    # 窗标注放在轴内底部(避免压顶道/标题)
    if MARGIN_S > 0:
        win_txt = ax.text((w0r + w1r) / 2, -0.62, f'F-K window  {W1 - W0:.0f} s', color='#1f5c99',
                          ha='center', va='center', fontsize=8.5)
        ax.annotate('', xy=(w0r, -0.35), xytext=(w1r, -0.35),
                    arrowprops=dict(arrowstyle='<->', color='#1f5c99', lw=0.9))
    else:
        win_txt = ax.text(0.5, -0.62, f'F-K window  {W1 - W0:.0f} s (this panel)', color='#1f5c99',
                          transform=ax.transAxes, ha='center', va='center', fontsize=8.5)

    fig.text(0.075, 0.955, f'F-K input waveform and analysis window — {label} (n={n})',
             fontsize=11, ha='left', va='top')
    fig.text(0.075, 0.902,
             CFG.get('SUBTITLE',
                     f'window: synchronize frame {W0:.0f}-{W1:.0f} s  =  origin + {w0r:.0f} to + {w1r:.0f} s'
                     f'  =  {utc(meta["w0"])}-{utc(meta["w1"])} UTC  ({W1 - W0:.0f} s)'),
             fontsize=8.5, ha='left', va='top', color='0.25')
    fig.text(0.075, 0.032,
             CFG.get('FOOTER',
                     'waveform = 2-8 Hz bandpass -> |Hilbert| envelope -> getspline(0.1)   (same chain as the fkmap input in repro_V7/V8.m)\n'
                     'synchronize origin = latest station in the subarray: G1 = SA37 12:02:38.049 UTC, G2 = SA59 12:02:44.013 UTC;   event origin = 1997-04-28 12:07:38 UTC'),
             fontsize=7.5, ha='left', va='bottom', color='0.3', linespacing=1.5)

    # ---- 出图自检: 文字是否出框/相交(脚本层, 不靠目视) ----
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W_, H_ = fig.canvas.get_width_height()
    boxes = [('title', fig.texts[0]), ('subtitle', fig.texts[1]), ('footer', fig.texts[2]),
             ('xlabel', ax.xaxis.label), ('ylabel', ax.yaxis.label), ('wintext', win_txt)]
    bad = 0
    for nm, o in boxes:
        b = o.get_window_extent(r)
        if b.x0 < 0 or b.x1 > W_ or b.y0 < 0 or b.y1 > H_:
            print(f'   [出框] {nm}: x[{b.x0:.0f},{b.x1:.0f}] y[{b.y0:.0f},{b.y1:.0f}] 画布 {W_}x{H_}')
            bad += 1
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1].get_window_extent(r), boxes[j][1].get_window_extent(r)
            if not (a.x1 <= b.x0 or b.x1 <= a.x0 or a.y1 <= b.y0 or b.y1 <= a.y0):
                print(f'   [相交] {boxes[i][0]} <-> {boxes[j][0]}')
                bad += 1
    print(f'{outname}: 出框/相交 = {bad}  |  x 轴 {xlo:.0f}-{xhi:.0f} s (窗 +- {MARGIN_S:.0f} s)  '
          f'|  语境段最大幅/窗内最大幅 = {ymax_run:.2f} (需 < {1/AMP:.2f} 才不与邻道相压)')

    tmp = os.path.join(os.environ['TMPDIR'], outname)
    fig.savefig(tmp, dpi=DPI)
    plt.close(fig)
    shutil.move(tmp, os.path.join(CFG['output_dir'], outname))   # /mnt/e 直写有 Errno22 风险, 先写 /tmp
    print('图:', os.path.join(CFG['output_dir'], outname))
