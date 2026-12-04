import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# =============================================================================
# 配图 v3:选择的台站(带大陆轮廓)+ 送检 f-k 的波形
# -----------------------------------------------------------------------------
# 上左:大陆轮廓(老盘 ETOPO 网格的 0 米等值线 = 海岸线,陆地浅灰填充,无地形渲染)
#       34 台灰三角;南部子阵 9 台红三角 + 文字标注;事件黄星
# 上右:把选中的台站列成表(台名 + 经度 + 纬度)
# 下  :送检 fkmap 的输入波形(2-8 Hz 包络 -> getspline -> removemean -> taper,
#       逐台归一,窗 1200-2200 s 同步坐标)—— 读 repro_V7.m 导出的 beams/fkinput_V7_south.txt
# 输出:fig_window_and_stations.png(600 dpi)
# =============================================================================
import glob, os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from obspy import read
import xarray as xr

DISK = CFG['DISK']
GRD = CFG['GRD']
HERE = CFG['HERE']
FIG_W_CM, FIG_H_CM, DPI = 18.3, 17.3, 600
EVENT = CFG['EVENT']
S = CFG['S']

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
    'font.size': 9, 'axes.labelsize': 10, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'axes.linewidth': 0.6, 'xtick.direction': 'in', 'ytick.direction': 'in',
    'xtick.top': True, 'ytick.right': True, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})

# ---- 台站坐标 ----
sta = {}
if 'sta' in CFG: sta = CFG['sta']
for f in sorted(glob.glob(os.path.join(DISK, CFG['STATION_SAC_GLOB']))):
    h = read(f)[0].stats.sac
    sta[h['kstnm']] = (h['stlo'], h['stla'])
names = sorted(sta)
if 'names' in CFG: names = CFG['names']

# ---- 大陆轮廓(ETOPO 0 m 等值线)----
ds = xr.open_dataset(GRD)
if 'ds' in CFG: ds = CFG['ds']
v = list(ds.data_vars)[0]
if 'v' in CFG: v = CFG['v']
Z = ds[v].sel(lon=slice(*CFG['TOPO_REGION'][:2]), lat=slice(*CFG['TOPO_REGION'][2:]))
if 'Z' in CFG: Z = CFG['Z']
lon, lat, topo = Z.lon.values, Z.lat.values, Z.values
landmask = (topo >= 0).astype(float)
if 'landmask' in CFG: landmask = CFG['landmask']

# ---- 送检 fkmap 的输入波形 ----
inp = CFG['inp']
hdr = [l for l in open(inp) if l.startswith('#')]
if 'hdr' in CFG: hdr = CFG['hdr']
p1 = hdr[1].split()
if 'p1' in CFG: p1 = CFG['p1']
nsta, npts, delta, t0win = int(p1[1]), int(p1[2]), float(p1[3]), float(p1[4])
tr = {}
if 'tr' in CFG: tr = CFG['tr']
for l in open(inp):
    if l.startswith('#'):
        continue
    q = l.split()
    tr[q[0]] = np.array([float(x) for x in q[1:]])
tt = t0win + delta * np.arange(npts)
if 'tt' in CFG: tt = CFG['tt']

# =============================== 出图 ===============================
fig = plt.figure(figsize=(FIG_W_CM / 2.54, FIG_H_CM / 2.54))
if 'fig' in CFG: fig = CFG['fig']
gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], width_ratios=[1.75, 1.0],
                      hspace=0.30, wspace=0.16,
                      left=0.062, right=0.975, top=0.955, bottom=0.085)
if 'gs' in CFG: gs = CFG['gs']

# ---- 上左:台站 + 大陆轮廓 ----
ax = fig.add_subplot(gs[0, 0])
if 'ax' in CFG: ax = CFG['ax']
ax.contourf(lon, lat, landmask, levels=[0.5, 1.5], colors=['0.89'], zorder=0)
ax.contour(lon, lat, topo, levels=[0], colors='k', linewidths=0.5, zorder=1)
ax.plot([sta[s][0] for s in names], [sta[s][1] for s in names], '^', ms=3.4,
        mfc='0.55', mec='k', mew=0.2, ls='none', zorder=3)
ax.plot([sta[s][0] for s in S], [sta[s][1] for s in S], '^', ms=7.0,
        mfc='#ff3b30', mec='k', mew=0.3, ls='none', zorder=4)
ax.plot(*EVENT, '*', ms=12, mfc='#ffd400', mec='k', mew=0.5, ls='none', zorder=4)
ax.text(*CFG['MAP_LABEL_XY'], CFG['MAP_LABEL'], color='#b30000', fontsize=9, ha='left', va='top')
ax.set_xlim(*CFG['MAP_REGION'][:2]); ax.set_ylim(*CFG['MAP_REGION'][2:])
ax.set_xticks(CFG['MAP_XTICKS']); ax.set_yticks(CFG['MAP_YTICKS'])
ax.set_xlabel('Longitude (deg)'); ax.set_ylabel('Latitude (deg)')
ax.set_title(CFG['MAP_TITLE'], fontsize=10)

# ---- 上右:选中台站列表 ----
axl = fig.add_subplot(gs[0, 1]); axl.axis('off')
if 'axl' in CFG: axl = CFG['axl']
lines = ['  station   lon(deg)  lat(deg)', '  -------------------------']
if 'lines' in CFG: lines = CFG['lines']
for s in S:
    lines.append(f'  {s:<8s}{sta[s][0]:8.3f}{sta[s][1]:9.3f}')
lines.append('  -------------------------')
lines.append(f'  n = {len(S)}')
axl.text(0.0, 1.0, '\n'.join(lines), transform=axl.transAxes, family='monospace',
         fontsize=8.5, va='top', ha='left', linespacing=1.45)

# ---- 下:送检 fkmap 的输入波形 ----
ax2 = fig.add_subplot(gs[1, :])
if 'ax2' in CFG: ax2 = CFG['ax2']
for i, s in enumerate(S):
    y = tr[s] / np.abs(tr[s]).max()
    ax2.plot(tt, y + i, color='0.15', lw=0.5)
    ax2.fill_between(tt, i, y + i, color='0.6', alpha=0.35, lw=0)
    ax2.text(tt[0] + 8, i + 0.8, s, fontsize=7.5, va='center', ha='left', color='0.1')
ax2.set_yticks([])
ax2.set_ylim(-0.6, len(S))
ax2.set_xlim(tt[0], tt[-1])
ax2.set_xlabel(CFG['WAVE_XLABEL'])
ax2.set_ylabel(CFG.get('WAVE_YLABEL', '2-8 Hz envelope (norm. per trace, offset)'))
ax2.set_title('F-K input waveform (what was sent into fkmap)', fontsize=10)

out = os.path.join(CFG['output_dir'], 'fig_window_and_stations.png')
if 'out' in CFG: out = CFG['out']
fig.savefig(out, dpi=DPI, bbox_inches='tight', pad_inches=0.15)
print('图:', out)
