import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# =============================================================================
# 出图: T 波 f-k 慢度图(本复现)-- 期刊绘图风格版
# -----------------------------------------------------------------------------
# 数据来源: 同目录 beams/beam_V7_9stn_env_s300.txt(南部子阵)
#          同目录 beams/beam_V8_array2_env_s300.txt(北部子阵)
#          -- 由 repro_V7.m / repro_V8.m 跑 SEIZMO fkmap 得到,
#             这两条口径已与她 2019-12-26 的 .fig 产物逐点对上(rms 0.005-0.009 dB)
#
# 版面(每条都对应一次明确要求, 改版时别丢):
#   - 竖排两格, 上=南部子阵, 下=北部子阵; 图宽 8.2 cm(单栏内); 600 dpi(组合图规范)
#   - 手工 add_axes 定位: 每个面板方框 = 48 x 48 mm, 两格之间只留"标签块"需要的 17 mm,
#     不再出现 matplotlib 自动布局的空白(方框等于图幅, 无 letterbox 余量)
#   - 全框(四边 lw 0.6)+ 四边朝内刻度; 文字不贴边(bbox_inches='tight', pad 0.15 in)
#   - 色标 = 她 .fig 里的 colormap(flipud(fire), 已导出 her_cmap.txt)降饱和 0.8;
#     CLim [-0.7, 0] dB; 刻度每 0.2; 色标宽 2.9 mm, 离绘图区 6.3 mm
#   - 叠加: 虚线等慢度圆 10/20/30 s/deg + 360 deg/30 deg 虚线辐条(白+深灰双层)
#   - 黑色实线 = 理论 BAZ(南部 138.16 deg, 北部 144.14 deg, 无白描边)
#   - 绿色半透明十字 = [理论慢度位置](T-S_local 24.7, T-P_local 13.7 s/deg; 10.0 是实测值别混)
#   - 实测峰只以文字给出: 表头 = 标题(10 pt) + 一行实测值(7 pt)
#     'measured x.xx s/deg, BAZ y.y deg'
#     ⚠ 表头两块必须错开高度: 标题 set_title(pad=13 pt≈4.6 mm), 实测值行 transAxes y=1.006.
#       2026-09-28 修复: 原来两者都用默认 pad/1.012, 标题与实测值行叠在一起;
#       且原串 'measured slowness ... (BAZ ...)' 8.5 pt 宽 65.7 mm 远超 48 mm 面板, 压住 y 轴标签.
#     ⚠ 改字号/改串后必须看脚本末尾的自检输出(实测值行宽 < 面板宽 48 mm)
#   - 面板编号 (a)(b) 加粗置于面板内左上角(PANEL_LABELS=False 可关)
# =============================================================================
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

HERE = CFG['HERE']
R = os.path.join(HERE, 'beams')
if 'R' in CFG: R = CFG['R']
OUT = CFG['OUT']
PANEL_LABELS = True
if 'PANEL_LABELS' in CFG: PANEL_LABELS = CFG['PANEL_LABELS']
DPI = 600
if 'DPI' in CFG: DPI = CFG['DPI']
TITLE_PAD_PT = 13.0   # 标题底边距面板上框(pt): 4.6 mm, 给下方实测值行留出高度
if 'TITLE_PAD_PT' in CFG: TITLE_PAD_PT = CFG['TITLE_PAD_PT']
MEAS_FS = 7.0         # 实测值行字号(pt): 该串 7 pt 时约 42 mm, 装在 48 mm 面板内
if 'MEAS_FS' in CFG: MEAS_FS = CFG['MEAS_FS']

# ---- 版面尺寸(单位 mm, 手工布局用) ----
MAP_MM   = 48.0      # 每个面板的方框边长
if 'MAP_MM' in CFG: MAP_MM = CFG['MAP_MM']
LEFT_MM  = 19.0      # 左边距(y 轴标签 + 刻度数字)
if 'LEFT_MM' in CFG: LEFT_MM = CFG['LEFT_MM']
CBGAP_MM = 6.3       # 绘图区 -> 色标 的水平间距
if 'CBGAP_MM' in CFG: CBGAP_MM = CFG['CBGAP_MM']
CBW_MM   = 2.9       # 色标宽度
if 'CBW_MM' in CFG: CBW_MM = CFG['CBW_MM']
RIGHT_MM = 6.0       # 右边距
if 'RIGHT_MM' in CFG: RIGHT_MM = CFG['RIGHT_MM']
BOT_MM   = 13.0      # 下边距(下格 x 轴标签 + 刻度)
if 'BOT_MM' in CFG: BOT_MM = CFG['BOT_MM']
GAP_MM   = 17.0      # 两格之间(上格 x 轴标签 + 下格标题/实测值行)
if 'GAP_MM' in CFG: GAP_MM = CFG['GAP_MM']
TOP_MM   = 9.0       # 上边距(上格标题/实测值行)
if 'TOP_MM' in CFG: TOP_MM = CFG['TOP_MM']
FIG_W_MM = LEFT_MM + MAP_MM + CBGAP_MM + CBW_MM + RIGHT_MM
if 'FIG_W_MM' in CFG: FIG_W_MM = CFG['FIG_W_MM']
FIG_H_MM = BOT_MM + MAP_MM + GAP_MM + MAP_MM + TOP_MM
if 'FIG_H_MM' in CFG: FIG_H_MM = CFG['FIG_H_MM']

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
    'font.size': 9,
    'axes.labelsize': 10, 'axes.titlesize': 10,
    'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8,
    'axes.linewidth': 0.6,
    'xtick.direction': 'in', 'ytick.direction': 'in',
    'xtick.top': True, 'ytick.right': True,          # 全框 + 四边朝内刻度
    'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'xtick.major.size': 3.0, 'ytick.major.size': 3.0,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})

base = np.loadtxt(os.path.join(HERE, 'her_cmap.txt'))
if 'base' in CFG: base = CFG['base']
SAT = 0.8
if 'SAT' in CFG: SAT = CFG['SAT']
lum = (base * np.array([0.299, 0.587, 0.114])).sum(axis=1, keepdims=True)
if 'lum' in CFG: lum = CFG['lum']
cmap = ListedColormap(np.clip(lum + SAT * (base - lum), 0, 1))
if 'cmap' in CFG: cmap = CFG['cmap']
CLIM = (-0.7, 0.0)
if 'CLIM' in CFG: CLIM = CFG['CLIM']
TICKS = [0, -0.2, -0.4, -0.6]
if 'TICKS' in CFG: TICKS = CFG['TICKS']


def load_beam(p):
    rows = []
    for line in open(p):
        if line.startswith('#'):
            continue
        a, b, c = line.split()
        rows.append((float(a), float(b), float(c)))
    d = np.array(rows)
    xs = np.unique(d[:, 0]); nxs = xs.size
    nys = d.shape[0] // nxs
    ys_raw = d[::nxs, 1]
    B = d[:, 2].reshape(nys, nxs)
    if ys_raw[0] > ys_raw[-1]:
        ys = ys_raw[::-1]; B = B[::-1, :]
    else:
        ys = ys_raw
    return xs, ys, B


def peak(xs, ys, B):
    i, j = np.unravel_index(np.argmax(B), B.shape)
    return xs[j], ys[i], np.hypot(xs[j], ys[i]), np.degrees(np.arctan2(xs[j], ys[i])) % 360


PANELS = CFG['PANELS']
LIGHT_GRID = CFG.get('LIGHT_GRID', False)
THEORY_BY_PANEL = CFG.get('THEORY_BY_PANEL')  # 每个面板各自的 (BAZ, 慢度) 对
PANEL_NOTES = CFG.get('PANEL_NOTES')

fig = plt.figure(figsize=(FIG_W_MM / 25.4, FIG_H_MM / 25.4), dpi=DPI)   # dpi=DPI: 自检用的文字框尺寸与存盘一致
if 'fig' in CFG: fig = CFG['fig']
x0 = LEFT_MM / FIG_W_MM;               w_map = MAP_MM / FIG_W_MM
if 'w_map' in CFG: w_map = CFG['w_map']
if 'x0' in CFG: x0 = CFG['x0']
cx0 = (LEFT_MM + MAP_MM + CBGAP_MM) / FIG_W_MM; w_cb = CBW_MM / FIG_W_MM
if 'cx0' in CFG: cx0 = CFG['cx0']
if 'w_cb' in CFG: w_cb = CFG['w_cb']
y_A = (BOT_MM + MAP_MM + GAP_MM) / FIG_H_MM
if 'y_A' in CFG: y_A = CFG['y_A']
y_B = BOT_MM / FIG_H_MM
if 'y_B' in CFG: y_B = CFG['y_B']
h_map = MAP_MM / FIG_H_MM
if 'h_map' in CFG: h_map = CFG['h_map']
POS = [(x0, y_A, w_map, h_map), (x0, y_B, w_map, h_map)]
if 'POS' in CFG: POS = CFG['POS']
CPOS = [(cx0, y_A, w_cb, h_map), (cx0, y_B, w_cb, h_map)]
if 'CPOS' in CFG: CPOS = CFG['CPOS']

t = np.linspace(0, 2 * np.pi, 721)
if 't' in CFG: t = CFG['t']
axes, cbs = [], []
meas_texts = []
if 'meas_texts' in CFG: meas_texts = CFG['meas_texts']
for (lab, sub, p, baz), pos, cpos in zip(PANELS, POS, CPOS):
    ax = fig.add_axes(pos); cax = fig.add_axes(cpos)
    axes.append(ax)
    xs, ys, B = load_beam(p)
    radius = float(CFG.get('GRID_RADIUS', max(abs(xs).max(), abs(ys).max())))
    assert np.isclose(radius, max(abs(xs).max(), abs(ys).max()))
    pm = ax.pcolormesh(xs, ys, B, cmap=cmap, vmin=CLIM[0], vmax=CLIM[1],
                       shading='auto', rasterized=True)
    cb = fig.colorbar(pm, cax=cax, ticks=TICKS)
    cb.ax.tick_params(labelsize=8, width=0.6, length=3)
    cb.outline.set_linewidth(0.6)
    cb.set_label(CFG.get('CB_LABEL', 'dB'), fontsize=9)
    cbs.append(cb)
    # 等慢度虚线圆 + 30 deg 辐条
    for r in np.arange(10, radius + 1e-9, 10):
        if not LIGHT_GRID:
            ax.plot(r * np.sin(t), r * np.cos(t), ls='--', color='w', lw=1.2, alpha=0.85, zorder=3)
        ax.plot(r * np.sin(t), r * np.cos(t), ls='--', color='0.30', lw=0.4 if LIGHT_GRID else 0.6,
                alpha=0.40 if LIGHT_GRID else 0.95, zorder=4)
    for aa in range(0, 360, 30):
        x1, y1 = (radius + 0.2) * np.sin(np.radians(aa)), (radius + 0.2) * np.cos(np.radians(aa))
        if not LIGHT_GRID:
            ax.plot([0, x1], [0, y1], ls=(0, (4, 4)), color='w', lw=1.2, alpha=0.85, zorder=3)
        ax.plot([0, x1], [0, y1], ls=(0, (4, 4)), color='0.30', lw=0.4 if LIGHT_GRID else 0.6,
                alpha=0.35 if LIGHT_GRID else 0.95, zorder=4)
    bx, by = (radius + 0.2) * np.sin(np.radians(baz)), (radius + 0.2) * np.cos(np.radians(baz))
    ax.plot([0, bx], [0, by], color='k', lw=0.8, zorder=6, solid_capstyle='round')
    refs = [(baz, u) for u in CFG['U_THEORY']] if THEORY_BY_PANEL is None else THEORY_BY_PANEL[len(axes)-1]
    for b_theory, u in refs:
        cx, cy = u * np.sin(np.radians(b_theory)), u * np.cos(np.radians(b_theory))
        ax.plot(cx, cy, marker='+', ms=8 if LIGHT_GRID else 10, mew=1.2,
                color='#31a354' if LIGHT_GRID else 'lime', alpha=0.80 if LIGHT_GRID else 0.55, zorder=7)
    ax.set_title(sub, fontsize=10, pad=TITLE_PAD_PT)
    px, py, u, az = peak(xs, ys, B)
    if CFG.get('SHOW_GRID_MAX', False):
        ax.plot(px, py, marker='o', ms=5.2, mfc='none', mec='0.20', mew=2.0, zorder=8, clip_on=False)
        ax.plot(px, py, marker='o', ms=5.2, mfc='none', mec='white', mew=0.9, zorder=9, clip_on=False)
    # 实测值行: 贴面板上框外约 0.3 mm, 与标题(底边距框 4.6 mm)上下错开;
    #   串长必须 < 面板宽度(否则压住 y 轴标签/色标) -> 见文末自检
    meas = f'measured {u:.2f} s/deg, BAZ {az:.1f} deg' if PANEL_NOTES is None else PANEL_NOTES[len(axes)-1]
    t_meas = ax.text(0.5, 1.006, meas,
                     transform=ax.transAxes, fontsize=MEAS_FS, va='bottom', ha='center', zorder=9)
    meas_texts.append(t_meas)
    ax.set_xlabel('East/West slowness (s/deg)', fontsize=10)
    ax.set_ylabel('North/South slowness (s/deg)', fontsize=10)
    ax.set_xlim(-radius - 0.1, radius + 0.1); ax.set_ylim(-radius - 0.1, radius + 0.1)
    ax.set_aspect('equal')
    tick_step = float(CFG.get('SLOW_TICK_STEP', 10))
    outer_tick = np.floor(radius / tick_step) * tick_step
    ticks = np.arange(-outer_tick, outer_tick + 1e-9, tick_step)
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    print(f'实际慢度网格半宽 {radius:g} s/deg, 未裁窄输入网格')
    ax.tick_params(labelsize=8, width=0.6, length=3)
    if PANEL_LABELS:
        ax.text(0.035, 0.955, lab, transform=ax.transAxes, fontsize=10, fontweight='bold',
                va='top', ha='left', zorder=9,
                bbox=dict(fc='white', ec='none', alpha=0.65, boxstyle='square,pad=0.12'))

# ---- 几何与文字自检 ----
fig.canvas.draw()
rend = fig.canvas.get_renderer()
if 'rend' in CFG: rend = CFG['rend']
for i, ax in enumerate(axes):
    p = ax.get_position()
    print(f'面板{i+1}: 方框 {p.width*FIG_W_MM:.1f} x {p.height*FIG_H_MM:.1f} mm; '
          f'两格垂直间距 {GAP_MM:.1f} mm (全是标签块, 无多余空白)')
    # 表头两行: 宽度必须 < 面板宽; 垂直方向必须不重叠
    bt = ax.title.get_window_extent(rend)
    bm = meas_texts[i].get_window_extent(rend)
    for name, bb in (('标题', bt), ('实测值行', bm)):
        w = bb.width / DPI * 25.4
        print(f'    {name} 宽 {w:5.1f} mm / 面板 {MAP_MM:.1f} mm'
              + ('   <-- 超出面板宽, 会压 y 轴标签/色标!' if w > MAP_MM else ''))
    gap = (bt.y0 - bm.y1) / DPI * 25.4
    print(f'    标题底边 - 实测值行顶边 = {gap:.2f} mm'
          + ('   <-- 重叠!' if gap < 0 else ''))

fig.savefig(f'{OUT}/fig_own_fkmap_repro.png', dpi=DPI, bbox_inches='tight', pad_inches=0.15)
print('图:', f'{OUT}/fig_own_fkmap_repro.png')
