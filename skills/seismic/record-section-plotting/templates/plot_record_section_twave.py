#!/usr/bin/env python3
"""记录剖面图（record section）模板 — 陆地计时对齐 + 统一P98 + 不等间距纵轴
用法：改 EVENTS 参数（事件目录、title、T-P 到时来源 stations.csv）
依赖：raw/ SAC + raw/SACPZ/ 响应 + process_flow/1_station_distribution/stations.csv
"""
import os, glob, csv, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.signal import butter, filtfilt, hilbert
from scipy.ndimage import uniform_filter1d
from obspy import read

# 事件根: 必填环境变量 SRC (其下 raw/ + raw/SACPZ/ + process_flow/1_station_distribution/stations.csv)
# 多事件批量时用 SRC_LIST=<逗号分隔的事件根列表>; 本模板不含任何事件路径或标题
BASE = os.environ.get('SRC', '').strip()
_SRC_LIST = [s.strip() for s in os.environ.get('SRC_LIST', '').split(',') if s.strip()]
if not BASE and not _SRC_LIST:
    raise SystemExit('请用环境变量 SRC=<事件根> 或 SRC_LIST=<根1,根2,...>')
BP_FMIN, BP_FMAX, BP_CORNERS = 2.0, 8.0, 4
CLR = {'P': '#2ca02c', 'S': '#ff7f0e', 'T-P': '#1f77b4', 'T-S': '#d62728'}

# 每个事件的标题: 从 EVENT_TITLES='目录名=标题;目录名=标题' 读, 缺省用目录名
def _parse_titles(s):
    d = {}
    for item in (s or '').split(';'):
        if '=' in item:
            k, v = item.split('=', 1); d[k.strip()] = v.strip()
    return d
_TITLES = _parse_titles(os.environ.get('EVENT_TITLES', ''))
# key(显示名) -> (事件根绝对路径, 标题): 允许不同父目录下同名事件
EVENTS = {}
for _b in ([BASE] if BASE else []) + _SRC_LIST:
    _n = os.path.basename(os.path.normpath(_b))
    EVENTS[_n] = dict(root=os.path.abspath(_b), title=_TITLES.get(_n, _n))

def parse_sacpz(filepath):
    zeros, poles = [], []
    constant = None; a0 = None; sensitivity = None
    in_zeros = in_poles = False
    with open(filepath) as f:
        for line in f:
            line = line.strip()
            if line.startswith('*'):
                if 'A0' in line:
                    try: a0 = float(line.split('=')[1].split()[0])
                    except: pass
                elif 'SENSITIVITY' in line:
                    try: sensitivity = float(line.split('=')[1].split()[0])
                    except: pass
                continue
            if line.startswith('ZEROS'):
                in_zeros = True; in_poles = False; continue
            if line.startswith('POLES'):
                in_poles = True; in_zeros = False; continue
            if line.startswith('CONSTANT'):
                constant = float(line.split()[1]); in_zeros = in_poles = False; continue
            if in_zeros and line:
                parts = line.split()
                if len(parts) >= 2: zeros.append(complex(float(parts[0]), float(parts[1])))
            elif in_poles and line:
                parts = line.split()
                if len(parts) >= 2: poles.append(complex(float(parts[0]), float(parts[1])))
    if a0 and sensitivity:
        pass
    elif constant and sensitivity:
        a0 = constant / sensitivity
    else:
        a0 = constant if constant else 1.0
        sensitivity = 1.0
    return zeros, poles, a0, sensitivity

def remove_response(tr, paz_file, pre_filt=(0.001, 0.005, 45.0, 50.0), water_level=60.0):
    zeros, poles, a0, sensitivity = parse_sacpz(paz_file)
    paz = {'zeros': zeros, 'poles': poles, 'gain': a0, 'sensitivity': sensitivity}
    tr_out = tr.copy()
    tr_out.data = tr_out.data.astype(np.float64)
    tr_out.detrend('demean'); tr_out.detrend('linear')
    tr_out.taper(max_percentage=0.05, type='cosine')
    tr_out.simulate(paz_remove=paz, remove_sensitivity=True,
                    water_level=water_level, pre_filt=pre_filt)
    return tr_out

def bandpass(data, sr):
    b, a = butter(BP_CORNERS, [BP_FMIN, BP_FMAX], btype='band', fs=sr)
    return filtfilt(b, a, data)

def get_t0_offset(tr):
    try:
        t0 = tr.stats.sac.o
        if t0 and t0 > 0: return float(t0)
    except (AttributeError, TypeError): pass
    return 600.0

for ev_name, cfg in EVENTS.items():
    ev_dir = cfg['root']
    raw_dir = os.path.join(ev_dir, 'raw')
    paz_dir = os.path.join(raw_dir, 'SACPZ')
    csv_path = os.path.join(ev_dir, 'process_flow', '1_station_distribution', 'stations.csv')

    # 读 stations.csv：过滤区域 + SNR>3，按 land_km 升序
    stations = []
    with open(csv_path) as f:
        for row in csv.DictReader([l for l in f if not l.startswith('#')]):
            lat, lon = float(row['lat']), float(row['lon'])
            if -26 < lat < -12 and 43 < lon < 51 and float(row['snr']) > 3.0:
                stations.append(row)
    stations.sort(key=lambda r: float(r['land_km']))

    # 读波形 BHZ
    traces = {}
    for row in stations:
        sta = row['sta']
        files = [f for f in os.listdir(raw_dir) if f.endswith('.SAC')
                 and f'.{sta}.' in f and 'BHZ' in f]
        if not files: continue
        paz_candidates = [f for f in os.listdir(paz_dir) if sta in f and 'BHZ' in f]
        if not paz_candidates: continue
        try:
            tr = read(os.path.join(raw_dir, files[0]))[0]
            tr_resp = remove_response(tr, os.path.join(paz_dir, paz_candidates[0]))
            tr_resp.data = bandpass(tr_resp.data, tr_resp.stats.sampling_rate)
            traces[sta] = tr_resp
        except Exception as e:
            print(f'  ⚠️ {sta}: {e}')

    # 横轴 = 相对陆地计时开始（T-P − ocean_km/1.48），窗口 [-300, +700]
    t_win_min, t_win_max = -300, 700

    # ── 统一归一化 + 异常剔除（顺序关键：先 P98 剔除，再定 n）──
    p98_per_sta = {}
    for sta, tr in traces.items():
        sr = tr.stats.sampling_rate
        data = tr.data
        t_abs = np.arange(len(data)) / sr - get_t0_offset(tr)
        row_sta = next((r for r in stations if r['sta'] == sta), None)
        if row_sta is None: continue
        tp_sta = float(row_sta['tt_tp'])
        ocean_s = float(row_sta['ocean_km']) / 1.48
        t0_land = tp_sta - ocean_s
        t_rel = t_abs - t0_land
        m = (t_rel >= t_win_min) & (t_rel <= t_win_max)
        if m.sum() < 10: continue
        env = uniform_filter1d(np.abs(hilbert(data[m])), size=max(int(5*sr), 3))
        p98_per_sta[sta] = np.percentile(env, 98)

    if p98_per_sta:
        med = np.median(list(p98_per_sta.values()))
        bad = [s for s, p in p98_per_sta.items() if p > med * 1000 or p <= 0]
        for s in bad:
            print(f'  ⚠️ 剔除异常台站 {s} (P98={p98_per_sta[s]:.3e})')
            traces.pop(s, None)
            p98_per_sta.pop(s, None)

    global_p98 = max(p98_per_sta.values()) if p98_per_sta else 1.0

    n = len(traces)
    if n == 0: continue
    fig, ax = plt.subplots(1, 1, figsize=(18, 0.9*n + 3))

    # 纵轴按实际陆地距离（不等间距）；振幅标尺 = 相邻台站最小间距
    lands = sorted(float(r['land_km']) for r in stations if r['sta'] in traces)
    land_min, land_max = lands[0], lands[-1]
    y_base, y_scale = 2.0, 0.18
    gaps = [b - a for a, b in zip(lands, lands[1:])]
    min_gap = min(gaps) if gaps else 1.0
    amp = 0.42 * min_gap * y_scale

    for row in stations:
        sta = row['sta']
        if sta not in traces: continue
        tr = traces[sta]
        sr = tr.stats.sampling_rate
        data = tr.data
        t_abs = np.arange(len(data)) / sr - get_t0_offset(tr)
        tp_sta = float(row['tt_tp'])
        ocean_s = float(row['ocean_km']) / 1.48
        t0_land = tp_sta - ocean_s
        t_rel = t_abs - t0_land
        m = (t_rel >= t_win_min) & (t_rel <= t_win_max)
        tw = t_rel[m]; dw = data[m]
        env = uniform_filter1d(np.abs(hilbert(data)), size=max(int(5*sr), 3))
        ew = env[m]
        dn = dw / global_p98 * amp * 0.7
        en = ew / global_p98 * amp * 0.7

        land_km = float(row['land_km'])
        yc = y_base + (land_km - land_min) * y_scale
        ax.plot(tw, dn + yc, 'k-', lw=0.4, alpha=0.8)
        ax.fill_between(tw, yc, en + yc, color='red', alpha=0.18, lw=0)
        ax.plot(tw, en + yc, 'r-', lw=0.8, alpha=0.7)

        for ph, key in [('P', 'tt_p'), ('S', 'tt_s'), ('T-P', 'tt_tp'), ('T-S', 'tt_ts')]:
            tt = float(row[key]) - t0_land
            if t_win_min <= tt <= t_win_max:
                ax.plot(tt, yc, marker='o', ms=6, color=CLR[ph],
                        mec='white', mew=0.5, zorder=5)
                ax.vlines(tt, yc - amp*3, yc + amp*3, color=CLR[ph],
                          ls='--', lw=0.6, alpha=0.5, zorder=4)
        ax.text(t_win_min - 15, yc, f'{sta} ({land_km:.0f}km)',
                ha='right', va='center', fontsize=10, fontweight='bold')

    ax.set_xlim(t_win_min, t_win_max)
    ax.set_ylim(y_base - 0.5, y_base + (land_max - land_min) * y_scale + 0.5)
    ax.set_xlabel('Time relative to land traveltime start (s)  [T-P − ocean/1.48]', fontsize=14)
    ax.set_ylabel(f'Land distance (km)  [{land_min:.0f}–{land_max:.0f}]', fontsize=13)
    ax.set_yticks([])
    ax.grid(alpha=0.15, linestyle=':')

    leg = [Line2D([0],[0], color='k', lw=0.5, label='Waveform (2-8 Hz)'),
           Line2D([0],[0], color='red', lw=0.8, alpha=0.7, label='Envelope')]
    for ph, c in CLR.items():
        leg.append(Line2D([0],[0], marker='o', color='w', mec=c, ms=6, mew=1.5, label=ph))
    ax.legend(handles=leg, loc='upper right', fontsize=10, framealpha=0.9, ncol=2)

    fig.suptitle(cfg['title'], fontsize=15, fontweight='bold', y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.97])
    out = os.path.join(ev_dir, 'MG_record_section_twave.png')
    fig.savefig(out, dpi=200, bbox_inches='tight'); plt.close(fig)
    print(f'📷 {out}')
