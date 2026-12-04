import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# plot_window_chain_G1G2.py -- 「时窗内的处理链」对照图 (G1 左 / G2 右)
# -----------------------------------------------------------------------------
# 版式照 G1/01_data/04_processed_waveforms/waveform_compare/plot_RT_chain.py
# (fig_G1_RT_chain.png) 的风格与排版,只把"列"从 R/T 分量换成 G1/G2 两个子阵:
#
#   块 (1) 上排:BPF  —— 2-8 Hz 带通波形(灰) + 其包络(红)
#         左格 = G1 southern subarray,右格 = G2 northern subarray
#   块 (2) 下排:LPF  —— 0.25 Hz 低通包络(黑) = **送进 fkmap 的那条波形**
#         左格 = G1,右格 = G2
#
#   横轴 = **陆地计时**(land time):x = 相对发震 − 该台 ocean/1.48(0 = T 波上岸);
#          只画所选 1000 s 分析窗在该计时下的范围(逐台窗起点相差 ocean 差/1.48 ≈ 2%,见运行日志)
#          (窗定义在[各子阵自己的 synchronize 坐标系]里;公共起点 = 该子阵最晚那台, 随 STATION_SET 变,
#           legacy9: G1 = SA37 / G2 = SA59; dedup: G1 = SA29 / G2 = SA37 ---- 运行日志会打印实际值)
#   纵轴 = 台站(按陆地距离递增,自下而上),**刻度 = 陆地距离 km**,挂在 y 轴左侧(带轴标题);
#          台名**逐道写在该道波形的右上方**(该处只有尾波,实测幅度 4-21%,白底衬底)
#   理论到时 = 逐台短竖虚线(T-P 蓝 / T-S 紫),论文式(1)[绝对口径]= ocean/1.48 + land/6.0 (T-P)
#              / + land/3.6 (T-S);文字只在最上一道旁标 T-P / T-S 两处
#   图内文字全英文;**图底部不加任何说明文字**(用户 2026-10-08 指定删除)
#
# 数据源(同一条链,同一批数据 —— prep_bp28 = 她老盘 .transed 的 2-8 Hz 带通,即
# repro_V7/V8.m 送进 Seizmo 的东西):
#   2-8 Hz 波形      : prep_bp28/*XA.<STA>..BHZ*.SAC.transed   (20 sps, b=0, o=发震偏移)
#   包络(红)         : |Hilbert| + 6 s 矩形滑动平均   —— 与 process_image.py 的 npz 包络口径一致
#   0.25 Hz 包络(黑) : |Hilbert| -> 0.25 Hz 低通(Butterworth 4 阶 + filtfilt) —— 论文 0.25 Hz 口径
#
# 脚本自带核对:把下排的 0.25 Hz 包络除以"该道窗内 |波形| 最大值"(= repro_V7/V8 的 normalize
# 系数)后,应与 beams/fkwin_G*.txt 的窗内段(逐位 = fkmap 输入)一致 —— 打印相关系数与 std 比.
#
# 产物: fig_window_chain_G1G2{,_dedup}.png (300 dpi, 本目录) -- 名字随 STATION_SET (见参数区)
# 运行: ~/miniforge3/envs/obspy/bin/python plot_window_chain_G1G2.py
# =============================================================================
import os
import glob
import csv
import shutil
import numpy as np
from obspy import read
from scipy.signal import butter, filtfilt, hilbert
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

# ============================== ★ 参数区 ==============================
HERE = CFG['HERE']
PREP = os.path.join(HERE, 'prep_bp28')
if 'PREP' in CFG: PREP = CFG['PREP']
BEAMS = os.path.join(HERE, 'beams')
if 'BEAMS' in CFG: BEAMS = CFG['BEAMS']
CSV = CFG['CSV']

# ★ 台站组选择 (用户 2026-10-08 指定):
#   'dedup'   = 去重互斥版 (默认): G1 七台 / G2 八台, 两台阵零交集
#   'legacy9' = 论文/老盘 9 台版: G1 含共用 SA31/SA37, G2 含 SA59
STATION_SET = CFG['STATION_SET']

_GRP_SETS = {
    'dedup': [('G1', 'G1 southern subarray',
               ['SA16', 'SA17', 'SA18', 'SA22', 'SA23', 'SA25', 'SA29'], ''),
              ('G2', 'G2 northern subarray',
               ['SA31', 'SA32', 'SA37', 'SA38', 'SA39', 'SA40', 'SA45', 'SA46'], '')],
    'legacy9': [('G1', 'G1 southern subarray',
                 ['SA16', 'SA17', 'SA18', 'SA22', 'SA23', 'SA25', 'SA29', 'SA31', 'SA37'],
                 'fkwin_G1_south.txt'),
                ('G2', 'G2 northern subarray',
                 ['SA31', 'SA32', 'SA37', 'SA38', 'SA39', 'SA40', 'SA45', 'SA46', 'SA59'],
                 'fkwin_G2_north.txt')],
}
if '_GRP_SETS' in CFG: _GRP_SETS = CFG['_GRP_SETS']
GRP = CFG['GRP'] if 'GRP' in CFG else _GRP_SETS[STATION_SET]
ENGINE_STAGES = CFG.get('ENGINE_STAGES', {})

# 去重版没有对应 fkwin 参考文件 => 下排核对自动跳过 (见下方核对段)
OUT_NAME = ('fig_window_chain_G1G2' if STATION_SET == 'legacy9'
            else 'fig_window_chain_G1G2_dedup')
if 'OUT_NAME' in CFG: OUT_NAME = CFG['OUT_NAME']
SAVE_PNG, DPI = True, 300
W0, W1 = float(CFG.get('W0', 1200.0)), float(CFG.get('W1', 2200.0))
V_OCEAN = 1.48                   # 海洋段声速(km/s)：论文式(1)
V_OCEAN = CFG['V_OCEAN']
V_P, V_S = float(CFG.get('V_P', 6.0)), float(CFG.get('V_S', 3.6))
DRAW_TT = True                   # 画 T-P/T-S 理论到时(逐台短竖虚线)
if 'DRAW_TT' in CFG: DRAW_TT = CFG['DRAW_TT']
ENV_SMOOTH_S = 6.0               # BPF 面板红曲线：包络平滑窗长(s)，与 process_image.py 的 npz 口径一致
ENV_SMOOTH_S = CFG['ENV_SMOOTH_S']
LP_CUT = 0.25                    # LPF 面板黑曲线：0.25 Hz 低通(论文口径)
LP_CUT = CFG['LP_CUT']
AMP_FRAC = 1.15                  # 道间距 = AMP_FRAC × 该格 |y|/P98 最大值(照参考图)
if 'AMP_FRAC' in CFG: AMP_FRAC = CFG['AMP_FRAC']
Y_BOTTOM_FRAC = 0.95             # y 下限 = -该值 × 道间距(最下一道不被切)
if 'Y_BOTTOM_FRAC' in CFG: Y_BOTTOM_FRAC = CFG['Y_BOTTOM_FRAC']
FONT_SIZE = 13.0                 # 刻度/轴标题字号
if 'FONT_SIZE' in CFG: FONT_SIZE = CFG['FONT_SIZE']
TITLE_FS = 15.0                  # 面板标题(表头)字号 —— 2026-10-08 用户要求调大一号
if 'TITLE_FS' in CFG: TITLE_FS = CFG['TITLE_FS']
COLTITLE_FS = 16.0               # 列标题(子阵名)字号
if 'COLTITLE_FS' in CFG: COLTITLE_FS = CFG['COLTITLE_FS']
STA_FS = 12.5                    # 逐道台名字号(写在该道波形右上方)
if 'STA_FS' in CFG: STA_FS = CFG['STA_FS']
STA_XPAD, STA_YPAD = 8.0, 0.30   # 台名位置: 距右边 x 内缩(相对发震秒) / 高出基线(× 道间距)
TT_LAB_YPAD = 0.45               # T-P/T-S 文字高出最上一道基线的距离(× 道间距)
if 'TT_LAB_YPAD' in CFG: TT_LAB_YPAD = CFG['TT_LAB_YPAD']
TT_TS_LAB_YPAD = float(CFG.get('TT_TS_LAB_YPAD', TT_LAB_YPAD))
# 画幅(inch):左边距留给"陆地距离"刻度 + 轴标题
FIG_W = 12.0
if 'FIG_W' in CFG: FIG_W = CFG['FIG_W']
LEFT, RIGHT, COL_GAP = 1.30, 0.15, 0.90
TOPM, BOTTOM = 1.00, 1.05        # 顶部(列标题+面板标题) / 底部(x 刻度 + 轴标题)
SIDE = (FIG_W - LEFT - RIGHT - COL_GAP) / 2          # 每格边长(1:1 方格)
if 'SIDE' in CFG: SIDE = CFG['SIDE']
GAP12 = 0.45                     # 上排 -> 下排间距
if 'GAP12' in CFG: GAP12 = CFG['GAP12']
# 样式(照参考图)
C_WAVE, C_ENV, C_LP = '0.62', '#d62728', 'black'
LW_WAVE, LW_ENV, LW_LP = 0.35, 1.0, 1.1
C_TP, C_TS = '#1f77b4', '#ff0000'          # T-P 蓝 / T-S 红(2026-10-08 用户要求"红蓝"；纯红以免与红色包络混)
TT_LW, TT_DASH, TT_SEG = 1.1, (0, (2.5, 2)), 0.22   # 线宽 / 虚线样式 / 短竖线半长(× 道间距)
# =====================================================================

plt.rcParams.update({'font.family': 'sans-serif',
                     'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
                     'font.size': FONT_SIZE, 'axes.labelsize': FONT_SIZE,
                     'axes.titlesize': TITLE_FS, 'xtick.labelsize': FONT_SIZE,
                     'axes.unicode_minus': False,
                     'axes.linewidth': 0.7, 'xtick.direction': 'in', 'ytick.direction': 'in',
                     'xtick.top': True, 'ytick.right': True,
                     'xtick.major.width': 0.7, 'ytick.major.width': 0.7})

# ---- 台站表(一律按列名取,禁固定索引) ----
rows = {r['sta']: r for r in csv.DictReader(l for l in open(CSV) if not l.startswith('#'))}
if 'rows' in CFG: rows = CFG['rows']

# ---- 各子阵的 synchronize 公共起点(最晚那台) + 全组发震时刻一致性核对 ----
SYNC0, ORIGIN_CHECK = {}, {}
for key, label, stas, _ in ([] if ENGINE_STAGES else GRP):
    tt = {s: read(sorted(glob.glob(os.path.join(PREP, CFG['SAC_PATTERN'].format(sta=s))))[0])[0] for s in stas}
    latest = max(tt[s].stats.starttime for s in stas)
    SYNC0[key] = latest
    latest_sta = [s for s in stas if tt[s].stats.starttime == latest][0]
    org = [tt[s].stats.starttime + float(tt[s].stats.sac.o) for s in stas]
    ORIGIN_CHECK[key] = (latest_sta, (max(org) - min(org)) * 1e6)         # 逐台发震时刻散布(us)
print('synchronize 公共起点: ' + ', '.join(
    f'{k} = {v[0]} {SYNC0[k]}' for k, v in ORIGIN_CHECK.items()))
print('逐台发震时刻散布(应为 ~0): ' + ', '.join(
    f'{k} = {v[1]:.1f} us' for k, v in ORIGIN_CHECK.items()))


_engine_cache = {}
def load_engine_stage(path):
    if path not in _engine_cache:
        hdr, traces = [], {}
        for line in open(path):
            if line.startswith('#'):
                hdr.append(line)
            elif line.strip():
                q = line.split()
                traces[q[0]] = np.array(q[1:], dtype=float)
        q = hdr[1].split()
        nsta, npts, dt, t0, t1 = int(q[1]), int(q[2]), float(q[3]), float(q[4]), float(q[5])
        assert len(traces) == nsta and all(len(v) == npts for v in traces.values())
        assert abs(t0-W0) < 1e-6 and abs(t1-W1) < 1e-6
        _engine_cache[path] = (t0 + dt*np.arange(npts), traces)
    return _engine_cache[path]


def calc_chain(sta, grp_key):
    """按【该子阵的 synchronize 坐标系】切窗，算 2-8 Hz 波形 / 6 s 包络 / 0.25 Hz 低通包络。
       同步坐标系: t_sync = (本台 starttime - 子阵公共起点) + i/sr；窗 = 同步坐标 1200-2200 s。"""
    if ENGINE_STAGES:
        files = ENGINE_STAGES[grp_key]
        tl, bp = load_engine_stage(files['bp'])
        te, en = load_engine_stage(files['envelope'])
        tf, fk = load_engine_stage(files['input'])
        assert np.array_equal(tl, te) and np.array_equal(tl, tf)
        assert all(sta in d for d in (bp, en, fk))
        print(f'真实引擎样本 {grp_key} {sta}: {len(tl)} 点, 未用近似低通代替 getspline')
        return tl + float(rows[sta]['ocean_km'])/V_OCEAN, bp[sta], en[sta], fk[sta], 0.0, 1.0
    f = sorted(glob.glob(os.path.join(PREP, CFG['SAC_PATTERN'].format(sta=sta))))[0]
    tr = read(f)[0]
    sr = tr.stats.sampling_rate
    start, o = tr.stats.starttime, float(tr.stats.sac.o)
    sync0 = SYNC0[grp_key]
    o_sync = (start + o) - sync0                              # 发震时刻在同步坐标里的秒数
    tsync = (start - sync0) + np.arange(tr.stats.npts) / sr
    m = (tsync >= W0) & (tsync <= W1)
    t = tsync[m] - o_sync                                     # 相对发震(横轴)
    w = tr.data.astype(float)[m]
    ws = max(int(ENV_SMOOTH_S * sr), 1)
    env6 = np.convolve(np.abs(hilbert(w)), np.ones(ws) / ws, mode='same')   # 红：6 s 平滑包络
    b, a = butter(4, LP_CUT / (0.5 * sr), btype='low')
    lpf = filtfilt(b, a, np.abs(hilbert(w)))                   # 黑：0.25 Hz 低通包络(F-K 输入)
    return t, w, env6, lpf, o_sync, np.abs(w).max()


# ---- 读两部分数据 ----
D = {}
if 'D' in CFG: D = CFG['D']
for key, label, stas, fn in GRP:
    order = sorted(stas, key=lambda s: float(rows[s]['land_km']))          # 陆地距离递增(自下而上)
    d = {}
    for s in order:
        t, w, env6, lpf, o_sync, sc = calc_chain(s, key)
        land, ocean = float(rows[s]['land_km']), float(rows[s]['ocean_km'])
        tp = ocean / V_OCEAN + land / V_P                                  # 式(1) 绝对口径(诊断用)
        ts = ocean / V_OCEAN + land / V_S
        d[s] = dict(t=t, tl=t - ocean / V_OCEAN,                           # tl = 陆地计时(0 = 上岸)
                    w=w, env=env6, lpf=lpf, o_sync=o_sync, sc=sc,
                    land=land, ocean=ocean,
                    tp_l=land / V_P, ts_l=land / V_S,                      # 陆地计时口径到时 = land/v
                    tp=tp, ts=ts)
    D[key] = dict(label=label, order=order, d=d, fn=fn)
    print(f'{key} 自下而上: ' + ', '.join(f'{s}({d[s]["land"]:.0f}km)' for s in order))
    print(f'   配置窗 {W0:g} 到 {W1:g} s -> 首台相对发震 {d[order[0]]["t"][0]:.1f} … {d[order[0]]["t"][-1]:.1f} s'
          f'   (o_sync={d[order[0]]["o_sync"]:.3f} s)')
    print(f'   陆地计时窗: {min(d[s]["tl"][0] for s in order):.1f} … '
          f'{max(d[s]["tl"][-1] for s in order):.1f} s  (逐台窗起点互差 '
          f'{max(d[s]["tl"][0] for s in order) - min(d[s]["tl"][0] for s in order):.1f} s)')
    print(f'   式(1) 绝对口径: T-P {min(v["tp"] for v in d.values()):.1f}-'
          f'{max(v["tp"] for v in d.values()):.1f} s, T-S {min(v["ts"] for v in d.values()):.1f}-'
          f'{max(v["ts"] for v in d.values()):.1f} s')
    print(f'   陆地计时口径: T-P {min(v["tp_l"] for v in d.values()):.1f}-'
          f'{max(v["tp_l"] for v in d.values()):.1f} s, T-S {min(v["ts_l"] for v in d.values()):.1f}-'
          f'{max(v["ts_l"] for v in d.values()):.1f} s')

# ---- 核对: 本脚本算的 0.25 Hz 包络/sc  vs  fkwin 窗内段(= fkmap 输入, 逐位已验) ----
#   两项差异要先说清:① repro_V7/V8 在窗内做了 removemean(减常数),本图不做 ⇒ 核对时两边都减均值;
#   ② 台站采样相对窗边界有 ~0.3 个采样点的相位差 ⇒ 用插值对齐到 fkwin 的精确时间栅格.
def read_series(path):
    hdr, d = [], {}
    with open(path) as f:
        for line in f:
            if line.lstrip().startswith('#'):
                hdr.append(line)
            elif line.strip():
                q = line.split()
                d[q[0]] = np.array([float(x) for x in q[1:]])
    meta = {}
    for tok in hdr[1].split():
        if '=' in tok:
            k, v = tok.split('=', 1)
            meta[k] = v
    return meta, d


print('下排读取真实 fkinput 样本, 上排读取 SEIZMO 真实中间样本' if ENGINE_STAGES else '[核对] 下排 LPF(减均值后, 插值对齐) vs beams/fkwin_*.txt 窗内段:')
for key, label, stas, fn in GRP:
    if not fn:
        continue
    p = os.path.join(BEAMS, fn)
    if not os.path.exists(p):
        continue
    meta, ref = read_series(p)
    dt = float(meta['delta'])
    w0w, w1w = [float(x) for x in meta['win'].split('/')]
    nw = int(round((w1w - w0w) / dt)) + 1
    tg = w0w + dt * np.arange(nw)                       # 窗内时间栅格(与 fkwin 完全一致)
    for s in D[key]['order']:
        d = D[key]['d'][s]
        if s not in ref or len(ref[s]) != int(meta['npts']):
            print(f'   {key} {s}: (fkwin 不匹配, 跳过)')
            continue
        b = ref[s][int(round(w0w / dt)):int(round(w0w / dt)) + nw]
        a = np.interp(tg, d['t'] + d['o_sync'], d['lpf'] / d['sc'])
        a0, b0 = a - a.mean(), b - b.mean()
        best = max(range(-3, 4), key=lambda k: np.corrcoef(a0, np.roll(b0, k))[0, 1])
        r = float(np.corrcoef(a0, np.roll(b0, best))[0, 1])
        print(f'   {key} {s}: corr={r:.4f}(最佳错位 {best:+d} 采样)  std 比={a0.std()/b0.std():.3f}')

# =============================== 出图 ===============================
FIG_H = 2 * SIDE + GAP12 + TOPM + BOTTOM
if 'FIG_H' in CFG: FIG_H = CFG['FIG_H']
y_r1 = BOTTOM                                    # 下排(LPF)底边
if 'y_r1' in CFG: y_r1 = CFG['y_r1']
y_r2 = y_r1 + SIDE + GAP12                       # 上排(BPF)底边
if 'y_r2' in CFG: y_r2 = CFG['y_r2']
x_col = {0: LEFT, 1: LEFT + SIDE + COL_GAP}
if 'x_col' in CFG: x_col = CFG['x_col']
print(f'版位: 每格 {SIDE:.2f} x {SIDE:.2f} in(1:1, 上 {len(GRP[0][2])} 道 / 下 {len(GRP[1][2])} 道); 图幅 {FIG_W:.2f} x {FIG_H:.2f} in'
      f' = {FIG_W*2.54:.1f} x {FIG_H*2.54:.1f} cm')

fig = plt.figure(figsize=(FIG_W, FIG_H))
if 'fig' in CFG: fig = CFG['fig']
axes = {}
if 'axes' in CFG: axes = CFG['axes']
for i, (key, label, stas, fn) in enumerate(GRP):
    order, d = D[key]['order'], D[key]['d']
    x0 = x_col[i]
    t0x = min(d[s]['tl'][0] for s in order)                  # 陆地计时: 取各台窗的并集
    t1x = max(d[s]['tl'][-1] for s in order)

    # 列标题(子阵名):整列共用,只出现一次
    fig.text((x0 + SIDE / 2) / FIG_W, (y_r2 + SIDE + 0.62) / FIG_H, label,
             fontsize=COLTITLE_FS, ha='center', va='center')

    def _row(y_base, step, p98x, layers, ttl):
        """画一排(9 道)：layers = [(数据字段, 颜色, 线宽), ...]；+ 逐台台名(每道右上方) + y 轴陆地距离"""
        ax = fig.add_axes([x0 / FIG_W, y_base / FIG_H, SIDE / FIG_W, SIDE / FIG_H])
        for j, s in enumerate(order):
            ax.axhline(j * step, color='0.85', lw=0.5, zorder=1)
            for zi, (fld, colr, lwid) in enumerate(layers):           # 逐层画(波形在下、包络在上)
                ax.plot(d[s]['tl'], d[s][fld] / p98x + j * step, color=colr, lw=lwid, zorder=2 + zi)
            # 台名: 每道的右上方(该处只有尾波,实测 4-21% 幅度),白底保证可读
            ax.text(t1x - STA_XPAD, j * step + STA_YPAD * step, s, fontsize=STA_FS,
                    ha='right', va='center', zorder=6,
                    bbox=dict(fc='white', ec='none', alpha=0.75, pad=1.6))
            if DRAW_TT:                                                # 陆地计时口径: T-P = land/6.0
                ax.plot([d[s]['tp_l']] * 2, [j * step - TT_SEG * step, j * step + TT_SEG * step],
                        color=C_TP, lw=TT_LW, ls=TT_DASH, zorder=4)
                ax.plot([d[s]['ts_l']] * 2, [j * step - TT_SEG * step, j * step + TT_SEG * step],
                        color=C_TS, lw=TT_LW, ls=TT_DASH, zorder=4)
        ax.set_xlim(t0x, t1x)
        ax.set_ylim(-Y_BOTTOM_FRAC * step, len(order) * step)
        ax.set_yticks([j * step for j in range(len(order))])
        ax.set_yticklabels([f'{d[s]["land"]:.0f} km' for s in order])
        ax.set_title(ttl, fontsize=TITLE_FS, pad=8)
        if i == 0:
            ax.set_ylabel('Land distance')
        return ax

    # ---- 上排: BPF 波形(灰) + 6 s 平滑包络(红) ----
    p98 = float(np.percentile(np.concatenate([np.abs(d[s]['w']) for s in order]), 98)) or 1.0
    step = AMP_FRAC * max(float(np.abs(d[s]['w']).max()) / p98 for s in order)
    print(f'   上排 {key} BPF : P98={p98:.4g} 道间距={step:.3f}')
    ax = _row(y_r2, step, p98, [('w', C_WAVE, LW_WAVE), ('env', C_ENV, LW_ENV)],
              CFG.get('BPF_TITLE', '2-8 Hz bandpass waveform (Z) + envelope'))
    ax.xaxis.set_major_locator(MultipleLocator(200))  # 与下排一致, 不扩大实际分析窗
    ax.tick_params(labelbottom=False)                      # 上排不挂 x 刻度数字(两排共轴)
    if DRAW_TT:                                            # T-P/T-S 文字: 贴在标记上方、离边框留白
        ax.text(d[order[-1]]['tp_l'] + 10, (len(order) - 1) * step + TT_LAB_YPAD * step, 'T-P',
                color=C_TP, fontsize=FONT_SIZE - 1.5, ha='left', va='center', zorder=6,
                bbox=dict(fc='white', ec='none', alpha=0.75, pad=1.2))
        ax.text(d[order[-1]]['ts_l'] + 10, (len(order) - 1) * step + TT_TS_LAB_YPAD * step, 'T-S',
                color=C_TS, fontsize=FONT_SIZE - 1.5, ha='left', va='center', zorder=6,
                bbox=dict(fc='white', ec='none', alpha=0.75, pad=1.2))
    axes[('BPF', key)] = ax

    # ---- 下排: 0.25 Hz 低通包络(黑) = F-K 输入 ----
    p98b = float(np.percentile(np.concatenate([np.abs(d[s]['lpf']) for s in order]), 98)) or 1.0
    stepb = AMP_FRAC * max(float(np.abs(d[s]['lpf']).max()) / p98b for s in order)
    print(f'   下排 {key} {"真实输入" if ENGINE_STAGES else "LPF"}: P98={p98b:.4g} 道间距={stepb:.3f}')
    ax = _row(y_r1, stepb, p98b, [('lpf', C_LP, LW_LP)], CFG.get('INPUT_TITLE', '0.25 Hz low-pass envelope = F-K input'))
    ax.xaxis.set_major_locator(MultipleLocator(200))
    ax.set_xlabel('Land time (s)   (0 = coastline)')
    axes[('LPF', key)] = ax

# ---------------- 自查(脚本级: 文字相交/出框,数据是否被 ylim 切) ----------------
fig.canvas.draw()
r = fig.canvas.get_renderer()
if 'r' in CFG: r = CFG['r']
boxes = []
if 'boxes' in CFG: boxes = CFG['boxes']
for a in fig.axes:
    xv = [lbl for tick, lbl in zip(a.xaxis.get_major_ticks(), a.get_xticklabels())
          if lbl.get_visible() and lbl.get_text().strip()
          and a.get_xlim()[0] - 1e-9 <= tick.get_loc() <= a.get_xlim()[1] + 1e-9]
    for t in [a.title, a.xaxis.label] + xv + list(a.texts):
        if t.get_text().strip():
            boxes.append((t.get_text()[:18].replace('\n', '|'), t.get_window_extent(r)))
for t in fig.texts:
    boxes.append((t.get_text()[:18], t.get_window_extent(r)))
hit = [(boxes[i][0], boxes[j][0]) for i in range(len(boxes)) for j in range(i + 1, len(boxes))
       if boxes[i][1].overlaps(boxes[j][1])]
if 'hit' in CFG: hit = CFG['hit']
fw, fh = fig.canvas.get_width_height()
outside = [txt for txt, bb in boxes if bb.x0 < 0 or bb.y0 < 0 or bb.x1 > fw or bb.y1 > fh]
if 'outside' in CFG: outside = CFG['outside']
print(f'自查1(文字): {len(boxes)} 个; 相交 {len(hit)} 对 {hit[:4] if hit else "OK"}; 越界 {len(outside)} {outside[:3]}')
cut = []
if 'cut' in CFG: cut = CFG['cut']
for k, a in axes.items():
    lo, hi = a.get_ylim()
    for ln in a.get_lines():
        y = np.asarray(ln.get_ydata(), dtype=float)
        if y.size and (np.nanmin(y) < lo - 1e-12 or np.nanmax(y) > hi + 1e-12):
            cut.append((k, round(float(np.nanmin(y)), 3)))
print(f'自查2(数据越界): 被 ylim 切掉的道 = {len(cut)} {cut[:3] if cut else "OK"}')
print(f'自查3(面板数): {len(axes)} 格(应为 4)')
frame_bad = []
if 'frame_bad' in CFG: frame_bad = CFG['frame_bad']
for k, a in axes.items():                       # 图内文字(台名 / T-P / T-S)是否压到该面板的边框
    ab = a.get_window_extent(r)
    for t in a.texts:
        bb = t.get_window_extent(r)
        if (bb.x0 < ab.x0 - 0.5 or bb.x1 > ab.x1 + 0.5
                or bb.y0 < ab.y0 - 0.5 or bb.y1 > ab.y1 + 0.5):
            frame_bad.append((k, t.get_text()[:12]))
print(f'自查4(压面板边框): {len(frame_bad)} 个 {frame_bad[:5] if frame_bad else "OK"}')

if SAVE_PNG:
    tmp = os.path.join(os.environ['TMPDIR'], OUT_NAME + '.png')
    fig.savefig(tmp, dpi=DPI)
    plt.close(fig)
    # /mnt/e 直写有 Errno22 风险(Windows 图片查看器占用) -> 先把旧图改名,再拷新图
    dst = os.path.join(CFG['output_dir'], OUT_NAME + '.png')
    if os.path.exists(dst):
        bak = dst + '.prev'
        try:
            if os.path.exists(bak):
                os.remove(bak)
            os.replace(dst, bak)
            print('旧图已改名(可能被 Windows 占用):', os.path.basename(bak))
        except OSError as e:
            print('旧图改名失败(仍尝试写入):', e)
    shutil.copyfile(tmp, dst)
    try:                                    # 拷成功就把 .prev 清掉(若被占用则留给用户手动删)
        os.remove(dst + '.prev')
    except OSError:
        pass
print('图:', os.path.join(CFG['output_dir'], OUT_NAME + '.png'))
