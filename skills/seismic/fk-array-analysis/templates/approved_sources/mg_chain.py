import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ENGINE_STAGES 配置存在时, 三行直接读原生阶段样本; 不执行历史近似低通分支.
# CSV 可显式提供平铺目录的台站表; 到时按表读取, 不改成恒速公式.
"""
步骤 01 配套图 —— 波形处理链（照 `env_chain_G1_southern.png` 的版式）

  · 行 = 处理阶段：2-8 Hz 带通 → |Hilbert| 包络 → 0.25 Hz 低通（= 送 F-K 的输入）
  · 列 = 分量 Z / R / T
  · 台站按 **陆地段距离 land_km 升序**堆叠（自下而上 = 由近到远，与 1_station_distribution 剖面图同序），
    时间轴 = 陆地计时（已逐台扣 ocean/1.48）。顺序与纵轴口径见 ★ 参数区 SORT_BY_LAND / Y_MODE
  · 每台标注式(1) 理论到时：T-P = land/6.0（蓝虚线）、T-S = land/3.6（紫虚线）
  · 曲线按各台自身最大值归一化（看波形形态，不比振幅；比振幅要看 3_fk_results 的时窗图）

口径说明
  · 输入 = `1_processed_data/input_{Z,R,T}/*.SAC`（去响应 → 2-8 Hz 带通 + NE->RT 旋转后的波形，
    绝对时间基 b/o）。
  · 第三行「0.25 Hz 低通包络」= 本项目的 F-K 输入口径；引擎侧用的是 Seizmo
    `getspline(0.1)`，两者在本事件已实测等价（skill fk-array-analysis 的
    麦达加斯加口径纠正记录：9 台/同步后窗结果逐位相同），所以这一行就是"送检波形"的等价展示。
  · 台站顺序 = 陆地距离序（SORT_BY_LAND=True），**与 `fk_params.csv` 的 stations 列（F-K 输入顺序）不同**；
    要回到 F-K 输入顺序：SORT_BY_LAND=False。
  · 纵轴：Y_MODE='index' = 等间距堆叠（第 k 台在 y=k）；'km' = 纵轴即陆地段距离（不等间距、真距离轴）。
    两模式都给足上下余量（±AMP + Y_PAD），保证曲线不被 ylim 切 —— 旧版 ylim=(-0.85, N-0.15) 把最上面
    一条道的上半截切掉了（MAHA 显示不全）。

运行：python 2_station_groups/plot_env_chain.py
"""
import os, sys, csv, glob
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from obspy import read
from scipy.signal import butter, filtfilt, hilbert

HERE = CFG['HERE']
FKDIR = CFG['FKDIR']
DATA  = os.path.join(FKDIR, '1_processed_data')   # 处理过的数据 + 全部表格/日志
if 'DATA' in CFG: DATA = CFG['DATA']
GROUPS = CFG['GROUPS']
RES   = os.path.join(FKDIR, '3_fk_results')       # F-K 图 + 引擎与出图脚本 + 波束数据
if 'RES' in CFG: RES = CFG['RES']
sys.path.insert(0, RES)
try:
    from _pubstyle import apply_pub_style
    apply_pub_style()
except Exception as e:                              # pragma: no cover
    print(f'⚠ 未加载 _pubstyle（{e}）')

# ============================== ★ 参数区
EV = CFG['EV']
SRC    = DATA                                        # input_{Z,R,T} 在 1_processed_data/
if 'SRC' in CFG: SRC = CFG['SRC']
PARAM  = DATA
if 'PARAM' in CFG: PARAM = CFG['PARAM']
COMPS  = ['Z', 'R', 'T']
COMPS = CFG['COMPS']
V_OCEAN = 1.48
V_OCEAN = CFG['V_OCEAN']
T_LAND  = (-50.0, 450.0)                             # 陆地计时横轴范围 (s)
T_LAND = CFG['T_LAND']
                                                     #   ★ 2026-10-08 用户:原来只到 220 s 太窄,
                                                     #     裁成 -50 → 450(跨度 500 s)
LP_HZ   = 0.25                                       # 第三行低通截止 (Hz)
LP_HZ = CFG['LP_HZ']
STAGES  = [('2-8 Hz bandpass',                 'bp',  '#555555', 0.7),
           ('|Hilbert| envelope',              'env', '#1f77b4', 1.3),
           ('0.25 Hz low-pass (= F-K input)',  'elp', '#d62728', 1.5)]
if 'STAGES' in CFG: STAGES = CFG['STAGES']
SORT_BY_LAND = True      # ★ 台站纵向顺序: True = 按 land_km 升序（自下而上由近到远，与剖面图同序；同距离按台名）
SORT_BY_LAND = CFG['SORT_BY_LAND']
                         #   False = 保持 F-K 输入顺序(= 子阵名单顺序 = fk_params.csv 的 stations 列)
Y_MODE   = 'index'       # ★ 纵轴口径: 'index' = 等间距堆叠（第 k 台在 y=k，台名标在左列）
Y_MODE = CFG['Y_MODE']
                         #   'km'   = 纵轴 = 陆地段距离 land_km(不等间距,真距离轴,同剖面图下排;
                         #            S5 的 FOMA/MAHA 都是 54 km,该模式下两条基线重合,运行时会打印警告)
AMP_KM_FRAC = 0.40       # ★ Y_MODE='km' 时每台半振幅 = 该值 x 台站间距中位数 (km)
if 'AMP_KM_FRAC' in CFG: AMP_KM_FRAC = CFG['AMP_KM_FRAC']
Y_PAD    = 0.08          # ★ Y_MODE='index' 时上下各留的余量（单位 = 道间距）；不够会切掉最上/最下一条道
if 'Y_PAD' in CFG: Y_PAD = CFG['Y_PAD']
GROUPS = CFG['GROUPS']
                               #   None = subarray_geometry.csv 里的全部组)
FIGW, ROWH = 4.35, 2.05
DPI = 300
if 'DPI' in CFG: DPI = CFG['DPI']

_native_cache = {}

def native_stage(path, sta):
    # 读取引擎导出的现成样本, 不在绘图端重算包络或近似低通.
    if path not in _native_cache:
        with open(path) as f:
            f.readline()
            head = f.readline().lstrip('# ').split()
            npts, dt, t0 = int(head[1]), float(head[2]), float(head[3])
            f.readline()
            data = {}
            for line in f:
                a = line.split()
                if a and not a[0].startswith('#'):
                    data[a[0]] = np.asarray(a[1:], float)
        _native_cache[path] = (t0 + np.arange(npts)*dt, data)
    t, data = _native_cache[path]
    return t, data[sta]

def load(sta, comp, rows):
    if CFG.get('ENGINE_STAGES'):
        stage = CFG['ENGINE_STAGES'][comp]
        t, bp = native_stage(stage['bp'], sta)
        _, env = native_stage(stage['envelope'], sta)
        _, elp = native_stage(stage['input'], sta)
        toc = float(rows[sta]['ocean_km']) / V_OCEAN
        return dict(t=t, bp=bp, env=env, elp=elp,
                    tp=float(rows[sta]['tt_tp'])-toc,
                    ts=float(rows[sta]['tt_ts'])-toc, toc=toc)
    g = sorted(glob.glob(os.path.join(SRC, f'input_{comp}', f'*{sta}*.SAC')))
    if not g:
        return None        # ⚠ 该台该分量缺 —— NE 三分量不同步的台只出了 Z（见 prep_bp28 日志）
    tr = read(g[0])[0]
    sr = tr.stats.sampling_rate
    d = tr.data.astype(float)
    b = float(tr.stats.sac.b or 0.0); o = float(tr.stats.sac.get('o', 0.0) or 0.0)
    t = b + np.arange(tr.stats.npts) / sr - o                # 相对发震 (s)
    toc = float(rows[sta]['ocean_km']) / V_OCEAN
    t_l = t - toc                                            # 陆地计时
    bp = d
    env = np.abs(hilbert(bp))
    bb, aa = butter(4, LP_HZ / (0.5 * sr), btype='low')
    elp = filtfilt(bb, aa, env)
    land = float(rows[sta]['land_km'])
    m = (t_l >= T_LAND[0]) & (t_l <= T_LAND[1])
    return dict(t=t_l[m], bp=bp[m], env=env[m], elp=elp[m],
                tp=land / 6.0, ts=land / 3.6, toc=toc)

def order_stations(SUB, rows):
    """★ 台站纵向顺序（见 ★ 参数区 SORT_BY_LAND）：land_km 升序，同距离按台名"""
    if not SORT_BY_LAND:
        return list(SUB)
    return sorted(SUB, key=lambda s: (float(rows[s]['land_km']), s))


def y_layout(SUB, rows):
    """★ 纵轴：返回 (每台基线 YS, 纵轴范围 YLIM, 半振幅 AMP)（见 ★ 参数区 Y_MODE）

    两种模式都按"半振幅 + 上下余量"留空间，保证归一化后的曲线不被 ylim 切。
    """
    n = len(SUB)
    if Y_MODE == 'km':
        ys = np.array([float(rows[s]['land_km']) for s in SUB], float)
        du = np.diff(np.unique(ys))
        sp = float(np.median(du)) if len(du) else 50.0          # 台站间距中位数 (km)
        amp = AMP_KM_FRAC * sp
        pad = 1.15 * amp
        for v in np.unique(ys):                                  # 同距离 → 基线重合，警告
            ss = [SUB[i] for i in range(n) if ys[i] == v]
            if len(ss) > 1:
                print(f"   ⚠ Y_MODE='km': land_km={v:.0f} km 上有 {len(ss)} 台（{' '.join(ss)}），基线重合")
        print(f'   [km 模式] 台站间距中位 {sp:.1f} km -> 半振幅 {amp:.1f} km')
        return ys, (float(ys.min() - pad), float(ys.max() + pad)), amp
    ys = np.arange(n, dtype=float)
    return ys, (-1.0 - Y_PAD, (n - 1) + 1.0 + Y_PAD), 1.0        # ±1 = 逐台峰值归一后的满幅


def draw_one(G):
    """画一个组：G = subarray_geometry.csv 的一行（含 group / stations / 几何）"""
    with open(CFG.get('CSV') or f'{EV}/process_flow/1_station_distribution/stations.csv') as f:
        rows = {r['sta']: r for r in csv.DictReader(l for l in f if not l.startswith('#'))}
    SUB = order_stations(G['stations'].split(), rows)                 # ★ 陆地距离序（默认）
    YS, YLIM, AMP = y_layout(SUB, rows)                               # ★ 纵轴基线/范围/半振幅
    SEG = 0.42 * AMP if Y_MODE == 'km' else 0.42                      # 到时短竖虚线半长
    print(f"子阵 {G['group']} {len(SUB)} 台（{'陆地距离序' if SORT_BY_LAND else 'F-K 输入顺序'}）: "
          + ' '.join(f'{s}({float(rows[s]["land_km"]):.0f})' for s in SUB))
    print(f"   纵轴 Y_MODE={Y_MODE}: ylim={YLIM[0]:.1f}~{YLIM[1]:.1f}, 半振幅 AMP={AMP:.2f}"
          + ('' if Y_MODE == 'index' else ' km'))

    fig, axs = plt.subplots(len(STAGES), len(COMPS), figsize=(FIGW * len(COMPS),
                           1.15 + ROWH * len(STAGES)), sharex=True, squeeze=False)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.865, bottom=0.105, hspace=0.30, wspace=0.075)
    # ⚠ 先设范围+刻度再画数据:否则自动定位器建出的多余刻度 Text 会留在画布外,
    #   被 check_fig_text_overlap.py 误报「出框」(skill 记过的坑)
    for _ax in axs.ravel():
        _ax.set_xlim(*T_LAND)
        _ax.set_ylim(*YLIM)          # ★ 纵轴范围也先定死（含满幅余量 -> 不切曲线）
    axs[-1][0].set_xticks(np.arange(0, T_LAND[1], 50))
    for jc, comp in enumerate(COMPS):
        D = [load(s, comp, rows) for s in SUB]
        for r, (title, key, color, lw) in enumerate(STAGES):
            ax = axs[r][jc]
            for k, d in enumerate(D):
                if d is None:               # 缺分量：整行留白 + 标注（N5 的 SBV 只有 Z）
                    if r == 0:
                        ax.text(T_LAND[1], YS[k], ' n/a (no NE components, Z only) ', fontsize=6,
                                va='center', ha='right', color='0.45', zorder=6)
                    continue
                arr = d[key]
                y = YS[k] + arr / (np.abs(arr).max() + 1e-30) * AMP      # 基线 YS[k] ± AMP
                ax.plot(d['t'], y, color=color, lw=lw, alpha=0.95, zorder=3)
                ax.plot([d['tp']] * 2, [YS[k] - SEG, YS[k] + SEG], color='#1f77b4', ls='--', lw=0.9, zorder=5)
                ax.plot([d['ts']] * 2, [YS[k] - SEG, YS[k] + SEG], color='#9467bd', ls='--', lw=0.9, zorder=5)
            if r == 0:
                ax.set_title(f'{comp} component', fontsize=9.5, pad=4)
            if jc == 0:
                ax.set_yticks(YS)
                ax.set_yticklabels(SUB, fontsize=8.5)
                ax.set_ylabel(title + ('' if Y_MODE == 'index' else '\n[y = land km]'),
                              fontsize=9.0)                 # 行标题写在最左列的 y 轴上
            else:
                ax.set_yticks(YS); ax.set_yticklabels([])
            ax.grid(alpha=0.20, lw=0.5)
            ax.tick_params(labelsize=8.5)
            if r == 0 and jc == 0:
                ax.legend(handles=[Line2D([0], [0], color='#1f77b4', ls='--', lw=1, label='T-P theory'),
                                   Line2D([0], [0], color='#9467bd', ls='--', lw=1, label='T-S theory')],
                          fontsize=8.5, loc='upper right', framealpha=0.9)
            if r == len(STAGES) - 1:
                ax.set_xlim(*T_LAND)
                ax.set_xlabel('land time (s)   0 = theoretical landfall   [t - ocean_km/1.48]',
                              fontsize=9.0)
    fig.suptitle(f'{G["group"]} ({len(SUB)} sta, '
                 f'{"sorted by land distance" if SORT_BY_LAND else "F-K input order"})'
                 f' — envelope chain, land-traveltime aligned', fontsize=11.5, y=0.965)
    fig.text(0.5, 0.022,
             CFG.get('FOOTER') or (f'rows = processing stages;  traces normalised per station;  '
             f'short dashed ticks = Eq.(1) arrivals in land time (T-P = land/6.0 blue, T-S = land/3.6 purple);  '
             f'third row (0.25 Hz LP envelope) is the F-K input (engine uses getspline({0.1}))'),
             ha='center', fontsize=7.5)
    o = os.path.join(CFG['output_dir'], f'fig_env_chain_{G["group"]}.png')
    fig.savefig(o, dpi=DPI); plt.close(fig)
    print('[图]', o, f'({len(STAGES)} 行 x {len(COMPS)} 列, {len(SUB)} 台)')


def main():
    """按组出图：组名单 = subarray_geometry.csv（可用顶部 GROUPS 只跑子集）"""
    with open(os.path.join(PARAM, 'subarray_geometry.csv')) as f:
        ROWS = [r for r in csv.DictReader(f) if (not GROUPS or r['group'] in GROUPS)]
    if not ROWS:
        print('⚠ GROUPS 过滤后没有组，检查组名: %s' % GROUPS)
        return
    print('按组出图: %s' % [r['group'] for r in ROWS])
    for G in ROWS:
        draw_one(G)


if __name__ == '__main__':
    main()
