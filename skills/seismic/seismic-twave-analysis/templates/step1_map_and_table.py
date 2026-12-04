#!/usr/bin/env python3
"""第一步-台站表格与分布图, 沿当前模板版式机械适配统一噪声基准.

DISP(m) 整段 2-8 Hz 四阶零相位带通后切窗; T 信号 T-S +/-25 s,
Z/R 信号 T-P +/-25 s, 等长噪声 [P-60, P-10]. snr_u 为 T 信号 RMS
相对阵列 T 噪声 RMS 中位数的 20log10 比值; snr_uz/snr_ur 对应 Z/R.
保留自噪 snr(T)/snr_z/snr_r; 表格 snr_u 降序, 表格和地图高亮 snr_u>=8 dB.
保留原表到时与坐标, 只重算 SNR. BH/HH/EH/SH 内部映射不改 SAC 真实通道名.
地图沿模板投影,尺寸,字体,色板,标签避让和文件名, 仅改 SNR key/图例.

第一步台站表与分布图: 数据表格(xlsx/csv)和地图.

输出:
- stations.xlsx(格式化台站表)
- stations.csv(后续分析输入)
- station_map_all_names.png(标注全部台站名)
- station_map_top3.png(标注 SNR 前3台站名)

用法:
    python step1_map_and_table.py
"""
import argparse
import csv
import glob
import math
import os
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pygmt
from geographiclib.geodesic import Geodesic
from obspy import read
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

CODE_ROOT = os.environ.get("T_CODE_ROOT", "").strip()
for _p in [CODE_ROOT, os.path.join(CODE_ROOT, "t_phase_analysis") if CODE_ROOT else ""]:
    if _p and _p not in sys.path:
        sys.path.insert(0, _p)
from lib.arrivals import compute_theoretical_arrivals, dist_az

# ==================== 参数区(可修改) ====================
# ---- 路径:**全部由环境变量传入**(模板不含任何事件的路径)----
import os as _os
_DEMO = Path(__file__).resolve().parent                       # 本步目录本身
_T_BASE = _os.environ.get("T_BASE", "").strip()
if not _T_BASE:
    sys.exit("请用环境变量 T_BASE 指定事件根目录(其下应有 raw/ 或 SAC 文件,坐标从 SAC 头读)")
BASE = Path(_T_BASE).expanduser()
#  2026-11-02: 目录自动探测 -- 新规范 process_flow/0_data_processing/remove_response 优先,
#   旧事件回退 sacprocess/remove_response;否则逐台 glob 找不到 SAC 会得出 0 台站
RESP_DIR = None
for _cand in (BASE / "0_data_processing/remove_response",
              BASE / "process_flow/0_data_processing/remove_response",
              BASE / "sacprocess/remove_response"):
    if _cand.is_dir():
        RESP_DIR = _cand
        break
if RESP_DIR is None:
    RESP_DIR = BASE / "sacprocess/remove_response"
RESP_DIR = Path(_os.environ.get("RESP_DIR", str(RESP_DIR)))
OUT_DIR = Path(_os.environ.get("OUT_DIR") or _os.environ.get("T_OUTDIR") or _DEMO)               # stations.csv 写本步目录
STATION_CSV = Path(_os.environ.get("STATION_CSV") or _os.environ.get("T_CSV") or OUT_DIR / "stations.csv")
MAP_DIR = Path(_os.environ.get("T_MAPDIR", str(OUT_DIR)))                # 分布图也写本步目录

# 事件信息( 每个事件填一次;也可用 EVENT_* 环境变量覆盖)
EVENT_DATE = _os.environ.get("EVENT_DATE", "YYYY-MM-DD")
EVENT_MW = float(_os.environ.get("EVENT_MW", "0.0"))
_elat, _elon = _os.environ.get("EVENT_LAT"), _os.environ.get("EVENT_LON")
if not (_elat and _elon):
    raise SystemExit("必须给 EVENT_LAT / EVENT_LON:震中坐标决定震中距,到时与 SNR 窗,"
                     "用 (0,0) 兜底会算出 SNR=0 的废表(实测 39 台全部 SNR<6 dB)")
EVLA, EVLO = float(_elat), float(_elon)
EVDP = float(_os.environ.get("EVENT_DEP") or _os.environ.get("EVENT_DEPTH") or "10.0")

# 走时与SNR
V_OCEAN = 1.48   # SOFAR km/s
V_LOVE = 3.6     # Love km/s
SNR_THRESHOLD = 8.0   # 表格和地图高亮只依据统一噪声基准 snr_u.
SNR_HALF = 25.0
SNR_NOISE_LEN = 50.0
SNR_NOISE_GAP = 10.0
SNR_BAND = (2.0, 8.0)
NOISE_BASELINE = {}     # 各分量阵列噪声 RMS 中位数, DISP 单位 m.
TABLE_COLS = ['sta', 'az', 'dist', 'land_km', 'ocean_km',
              'tt_p', 'tt_s', 'tt_tp', 'tt_ts', 'snr', 'snr_z', 'snr_r', 'snr_t',
              'snr_u', 'snr_uz', 'snr_ur', 'lon', 'lat', 'baz']

# 台站筛选( 按事件填:EXCLUDE_STA=A,B 环境变量传入,或直接写在这里)
DEFAULT_EXCLUDE = set(x for x in _os.environ.get("EXCLUDE_STA", "").split(",") if x.strip())
#   剔除理由写进事件目录的 station_qc_notes.md:灵敏度错,全程嘈杂,无 T 波,偏出阵列......
# 排除框: [lon_min, lon_max, lat_min, lat_max],落在框内的台站被剔除
EXCLUDE_BOXES = []
# 经度范围(只保留区域内台站):None = 不裁剪;例 LON_RANGE=43.0,51.0
_LON = _os.environ.get("LON_RANGE", "").strip()
LON_MIN, LON_MAX = (tuple(float(v) for v in _LON.split(",")) if _LON else (None, None))

# 地图参数
STATION_SIZE = 0.5
STATION_PEN = "0.3p,black"
LABEL_FONT = "8p,Helvetica-Bold,black"
STROKE_FONT = LABEL_FONT.replace("black", "white")   # 描边字体 = 正文字体(只换色),字号必须一致
# 台站标签位置:auto(默认,右下->左下->正下候选避让) | right | left | bottom
#  全站台名一起标时必须用 auto:固定 bottom 在横排密集处必然互相压住
LABEL_POS = "auto"
WHITE_STROKE = 0.03
# 只标注这些台站的名字([] = 全部标注)-- 默认全部标,不单独突出某一台
LABEL_ONLY = []
# 红三角按 snr_u >= SNR_THRESHOLD 高亮, 手工名单不参与判定.
HIGHLIGHT_STA = []  # 兼容原模板参数; 本脚本不按手工名单高亮.
HL_SIZE = 0.60          # 红三角尺寸 (c),略大于普通三角
HL_PEN = "0.4p,black"
# 图幅宽度:地图本体宽度(期刊双栏正文宽 19 cm;含右侧色标后总宽须 <=19 cm)
MAP_WIDTH = "15.5c"
#  配色开关(默认 = 现行定稿;`MAP_STA_CMAP` / `MAP_TERRAIN_CMAP` 可临时换,不动代码)
#   台站三角:viridis(默认)| batlow | magma | plasma | turbo | cool | 或任何 GMT cpt 名
#   地形底图:geo(默认)| gray | earth | relief | etopo1
STATION_CMAP = _os.environ.get("MAP_STA_CMAP", "viridis")
TERRAIN_CMAP = _os.environ.get("MAP_TERRAIN_CMAP", "geo")
# 地形色标位置:right = 两条色标都竖排在右侧(省竖向空间,期刊版)
#               bottom = 原横向置底(总图更高)
ELEV_CBAR = "right"
DPI = int(_os.environ.get("MAP_DPI", 600))   # 组合图(矢量线条 + 栅格地形):PNG 600 dpi(MAP_DPI 可降为预览用)
PDF_OUT = False         # 该图 82% 面积是栅格地形,PDF 会内嵌高分辨率底图(约 100 MB),
                        # 不适合投稿;600 dpi PNG 已满足期刊要求.需要 PDF 时改 True.
MARGIN = 6
GRID_RES = "@earth_relief_15s"

# 只有显式提供已核实的三个 GCMT 节面参数才画机制球, 否则只画震中星号.
CMT_VALUES = tuple(_os.environ.get(k, '').strip() for k in ('CMT_STRIKE','CMT_DIP','CMT_RAKE'))
CMT = tuple(float(x) for x in CMT_VALUES) if all(CMT_VALUES) else None
# ========================================================


def _is_excluded(lon, lat):
    for lo, hi, la, ha in EXCLUDE_BOXES:
        if lo <= lon <= hi and la <= lat <= ha:
            return True
    return False


def compute_rms_pair(data, delta, t_center, tt_p, t_off=0.0, half=None, band=None,
                     noise_gap=None):
    """返回完整信号窗和噪声窗的 RMS 对, DISP 单位 m.

    先对整段波形做 2-8 Hz bandpass, corners=4, zerophase=True, 再切窗.
    T 信号窗为 T-S +/-25 s, Z/R 为 T-P +/-25 s; 噪声窗为 [P-60, P-10].
    t_off 是第 0 样本相对发震的秒数. 两窗均按 [start, end) 切片.
    任一窗口不完整或不能按指定频带滤波时返回 (None, None), 不截短虚算.
    """
    half = SNR_HALF if half is None else float(half)
    band = SNR_BAND if band is None else band
    noise_gap = SNR_NOISE_GAP if noise_gap is None else float(noise_gap)
    # SAC 头是 float32, 先转 Python float, 避免精确窗界因类型提升误多取一个样本.
    delta, t_center, tt_p, t_off = map(float, (delta, t_center, tt_p, t_off))
    noise_len = SNR_NOISE_LEN if half == SNR_HALF else 2.0 * half
    data = np.asarray(data, dtype=np.float64)
    if data.ndim != 1 or data.size < 2 or not np.isfinite(data).all():
        return None, None
    if not all(np.isfinite(v) for v in (delta, t_center, tt_p, t_off, half, noise_gap)):
        return None, None
    if delta <= 0 or half <= 0:
        return None, None
    windows = ((t_center - half, t_center + half),
               (tt_p - noise_gap - noise_len, tt_p - noise_gap))
    data_end = t_off + data.size * delta
    tol = delta * 1e-7
    indices = []
    for start, end in windows:
        if start < t_off - tol or end > data_end + tol or end <= start:
            return None, None
        a = int(np.ceil((start - t_off) / delta - 1e-7))
        b = int(np.ceil((end - t_off) / delta - 1e-7))
        if a < 0 or b > data.size or b - a < 2:
            return None, None
        indices.append((a, b))
    if band:
        if 1.0 / (2.0 * delta) <= band[1]:
            return None, None
        from obspy.signal.filter import bandpass
        data = bandpass(data, band[0], band[1], 1.0 / delta,
                        corners=4, zerophase=True)
    (a, b), (c, d) = indices
    r_sig = float(np.sqrt(np.mean(data[a:b] ** 2)))
    r_noi = float(np.sqrt(np.mean(data[c:d] ** 2)))
    if not np.isfinite(r_sig) or not np.isfinite(r_noi):
        return None, None
    return r_sig, r_noi


def snr_db(r_sig, r_noi):
    """振幅比转 dB. 无完整窗或有效分母时返回空串."""
    if r_sig is None or r_noi is None:
        return ''
    if not np.isfinite(r_sig) or not np.isfinite(r_noi) or r_sig <= 0 or r_noi <= 0:
        return ''
    return float(20.0 * np.log10(r_sig / r_noi))


def _snr_ge(v, thr=None):
    """阈值判断(v 可能是空串--缺水平分量的台站),只在是数值时比较."""
    thr = SNR_THRESHOLD if thr is None else thr
    return isinstance(v, (int, float)) and v >= thr


def _get_t_off(tr, fn=None):
    """数据起点相对发震时刻的偏移(秒).优先级:b-o -> ORIGIN_TIME -> 文件名里的时刻.

    2026-11-11 修:obspy 1.5 已删除 tr.filename,旧回退分支会抛 AttributeError,
    被逐台 try/except 吙掉->整表 0 台;且文件名里的 YYYY.DDD.HHMMSS 是数据起始时刻,
    不是发震时刻,直接用会把 t_off 误当 0(整体错几百秒).
    """
    sac = tr.stats.sac
    o_val = getattr(sac, 'o', None)
    if o_val is not None and np.isfinite(o_val) and o_val != -12345 and abs(o_val) < 1e6:
        return float(sac.b) - float(o_val)
    _origin = _os.environ.get("ORIGIN_TIME", "").strip()
    if _origin:
        from obspy import UTCDateTime
        return tr.stats.starttime - UTCDateTime(_origin)
    # 最后兵底:按文件名里的时刻当发震时刻(仅在两者相近时才可信)
    import re
    path = fn or getattr(tr, "filename", "") or ""
    m = re.search(r'\.(\d{4})\.(\d{3})\.(\d{6})', os.path.basename(path).upper())
    if m:
        from obspy import UTCDateTime
        y = int(m.group(1)); jd = int(m.group(2)); hm = m.group(3)
        origin = UTCDateTime(year=y, julday=jd, hour=int(hm[0:2]),
                             minute=int(hm[2:4]), second=int(hm[4:6]))
        return tr.stats.starttime - origin
    return 0.0


def _rotate_rt(n, e, baz):
    """N/E -> R/T 旋转(obspy 约定,R 背离震源;2026-09-02 统一)."""
    from obspy.signal.rotate import rotate_ne_rt
    r, t = rotate_ne_rt(np.asarray(n, dtype=float), np.asarray(e, dtype=float), float(baz))
    return r, t


def load_three(fn):
    """读取同位置码和同通道族三分量. 内部键 BHZ/N/E, 不修改 SAC 真实通道名."""
    tr_z = read(str(fn))[0]
    net, sta, loc = os.path.basename(fn).split('.')[:3]
    family = tr_z.stats.channel[:2]
    if family not in ('BH', 'HH', 'EH', 'SH'):
        raise ValueError(f'Unsupported channel family: {family}')
    traces = {'BHZ': tr_z}
    for comp in ('N', 'E'):
        matches = sorted(glob.glob(f'{RESP_DIR}/{net}.{sta}.{loc}.{family}{comp}*_resp*.sac'))
        if matches:
            traces[f'BH{comp}'] = read(matches[0])[0]
    return traces


def compute_station_rows():
    """保留现有台站表的坐标和到时, 从 DISP SAC 重算两套 Z/R/T SNR."""
    metadata = {}
    if STATION_CSV.is_file():
        with STATION_CSV.open(encoding='utf-8') as f:
            for row in csv.DictReader(line for line in f if not line.startswith('#')):
                metadata[row['sta']] = row
    z_files = sorted(set(fn for family in ('BH', 'HH', 'EH', 'SH')
                         for fn in glob.glob(f'{RESP_DIR}/*{family}Z*_resp*.sac')))
    print(f'找到 {len(z_files)} 个 Z 分量 SAC 文件, 支持 BH/HH/EH/SH')
    rows, seen_sta = [], set()
    for fn in z_files:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                traces = load_three(fn)
            tr = traces['BHZ']
            sac = tr.stats.sac
            sta = os.path.basename(fn).split('.')[1]
            if sta in seen_sta or sta in DEFAULT_EXCLUDE:
                continue
            old_row = metadata.get(sta)
            stla = float(old_row['lat']) if old_row else float(getattr(sac, 'stla', 0))
            stlo = float(old_row['lon']) if old_row else float(getattr(sac, 'stlo', 0))
            if stla == 0 or stlo == 0 or _is_excluded(stlo, stla):
                continue
            if LON_MIN is not None and not (LON_MIN <= stlo <= LON_MAX):
                continue
            if old_row:
                dist_km, az, baz = (float(old_row[k]) for k in ('dist', 'az', 'baz'))
                tt_p, tt_s, tt_tp, tt_ts = (float(old_row[k]) for k in ('tt_p', 'tt_s', 'tt_tp', 'tt_ts'))
                land_km, ocean_km = (float(old_row[k]) for k in ('land_km', 'ocean_km'))
            else:
                dist_km, az, baz = dist_az(EVLO, EVLA, stlo, stla)
                arrs = compute_theoretical_arrivals(EVLO, EVLA, EVDP, stlo, stla)
                tt_p, tt_s, tt_tp, tt_ts = (arrs.get(k, 0) for k in ('P', 'S', 'T-P', 'T-S'))
                land_km, ocean_km = (arrs.get(k, 0) for k in ('land_km', 'ocean_km'))
            dt = tr.stats.delta
            t_off = _get_t_off(tr, fn)
            z_sig, z_noi = (compute_rms_pair(tr.data, dt, tt_tp, tt_p, t_off=t_off)
                              if tt_tp > 0 else (None, None))
            r_sig = r_noi = t_sig = t_noi = None
            if all(k in traces for k in ('BHN', 'BHE')) and tt_tp > 0 and tt_ts > 0:
                tr_n, tr_e = traces['BHN'], traces['BHE']
                if not np.isclose(tr_n.stats.delta, dt) or not np.isclose(tr_e.stats.delta, dt):
                    raise ValueError('Z/N/E sample intervals differ')
                # 沿用模板的绝对 starttime 样本差对齐, 不把各分量 SAC reference 差异误作网格错位.
                dn = int(round((tr_n.stats.starttime - tr.stats.starttime) / dt))
                de = int(round((tr_e.stats.starttime - tr.stats.starttime) / dt))
                imax = max(0, dn, de)
                cmin = min(tr.stats.npts - imax, tr_n.stats.npts - imax + dn,
                           tr_e.stats.npts - imax + de)
                if cmin > 0:
                    i1 = imax + cmin
                    n = tr_n.data[imax-dn:i1-dn].astype(np.float64)
                    e = tr_e.data[imax-de:i1-de].astype(np.float64)
                    r_comp, t_comp = _rotate_rt(n, e, baz)
                    seg_off = t_off + imax * dt
                    r_sig, r_noi = compute_rms_pair(r_comp, dt, tt_tp, tt_p, t_off=seg_off)
                    t_sig, t_noi = compute_rms_pair(t_comp, dt, tt_ts, tt_p, t_off=seg_off)
            row = {
                'sta': sta, 'az': round(az, 1), 'dist': round(dist_km, 0),
                'land_km': round(land_km, 0), 'ocean_km': round(ocean_km, 0),
                'tt_p': round(tt_p, 1), 'tt_s': round(tt_s, 1),
                'tt_tp': round(tt_tp, 1), 'tt_ts': round(tt_ts, 1),
                'lon': round(stlo, 4), 'lat': round(stla, 4), 'baz': round(baz, 1),
                '_sig_t': t_sig, '_noi_t': t_noi, '_sig_z': z_sig, '_noi_z': z_noi,
                '_sig_r': r_sig, '_noi_r': r_noi,
            }
            for comp, key in (('t', 'snr'), ('z', 'snr_z'), ('r', 'snr_r')):
                value = snr_db(row[f'_sig_{comp}'], row[f'_noi_{comp}'])
                row[key] = round(value, 1) if value != '' else ''
            row['snr_t'] = row['snr']
            rows.append(row)
            seen_sta.add(sta)
        except Exception as err:
            if _os.environ.get('DEBUG_ROWS', '') == '1':
                print(f'  [skip] {os.path.basename(fn)}: {type(err).__name__}: {err}')
    # CSV 是完整台站清单, 不因 SNR 不可用或波形读取失败而删掉原表台站.
    for sta, old_row in metadata.items():
        if sta in seen_sta:
            continue
        row = {'sta': sta}
        for key in ('az', 'dist', 'land_km', 'ocean_km', 'tt_p', 'tt_s', 'tt_tp',
                    'tt_ts', 'lon', 'lat', 'baz'):
            row[key] = float(old_row[key])
        for key in ('snr', 'snr_z', 'snr_r', 'snr_t'):
            row[key] = ''
        for comp in ('t', 'z', 'r'):
            row[f'_sig_{comp}'] = row[f'_noi_{comp}'] = None
        rows.append(row)
        print(f'  [keep] {sta}: 原表几何和到时保留, 不可用 SNR 留空')
    for comp in ('t', 'z', 'r'):
        values = [row[f'_noi_{comp}'] for row in rows
                  if row[f'_noi_{comp}'] is not None and np.isfinite(row[f'_noi_{comp}'])
                  and row[f'_noi_{comp}'] > 0]
        NOISE_BASELINE[comp] = float(np.median(values)) if values else None
    print('统一噪声基准, 各分量噪声窗 RMS 中位数: ' + ' | '.join(
        f'{comp.upper()} {NOISE_BASELINE[comp]:.12e} m' if NOISE_BASELINE[comp] is not None
        else f'{comp.upper()} empty' for comp in ('t', 'z', 'r')))
    for row in rows:
        for comp, key in (('t', 'snr_u'), ('z', 'snr_uz'), ('r', 'snr_ur')):
            value = snr_db(row[f'_sig_{comp}'], NOISE_BASELINE[comp])
            row[key] = round(value, 1) if value != '' else ''
            row.pop(f'_sig_{comp}')
            row.pop(f'_noi_{comp}')
    rows.sort(key=lambda row: row['snr_u'] if isinstance(row['snr_u'], (int, float)) else -np.inf,
              reverse=True)
    print(f'总台站: {len(rows)} | 统一 T SNR>={SNR_THRESHOLD:g} dB: '
          f'{sum(_snr_ge(row["snr_u"]) for row in rows)}站 | 自噪 T SNR>={SNR_THRESHOLD:g} dB: '
          f'{sum(_snr_ge(row["snr"]) for row in rows)}站')
    return rows


def write_station_table(rows):
    """生成微软雅黑格式化 stations.xlsx, 以及 STATION_CSV 指定的台站表."""
    out_dir = MAP_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    snr_ok = sum(1 for r in rows if _snr_ge(r['snr_u']))
    snr_ok_self = sum(1 for r in rows if _snr_ge(r['snr']))

    # ---- xlsx ----
    wb = Workbook()
    ws = wb.active
    ws.title = 'Sheet'
    ws.merge_cells('A1:R1')          # 18 列(2026-10-14 起增 3 列统一基准 SNR)
    info = ws.cell(row=1, column=1,
                   value=f"事件: {EVENT_DATE} Mw {EVENT_MW}  |  {EVLA}degN, {EVLO}degE  |  "
                         f"深度 {EVDP} km  |  总台站: {len(rows)}  |  "
                         f"统一SNR>={SNR_THRESHOLD:g}dB(T分量): {snr_ok}站  |  "
                         f"对照(自噪)SNR>={SNR_THRESHOLD:g}dB: {snr_ok_self}站")
    info.font = Font(name='微软雅黑', bold=True, size=16)
    info.alignment = Alignment(horizontal='center', vertical='center')

    # 表列口径(2026-10-13 改,2026-10-14 增列):主列"信噪比"= T 分量信噪比;
    #   2026-10-14 新增 3 列"统一信噪比"(T/Z/R) = 除以阵列噪声中位数的 SNR(用户选定方案②),
    #   原"信噪比/Z信噪比/R信噪比"保留为"各台自身噪声做分母"的对照列.
    hdrs_cn = ['台站', '方位角', '震中距', '陆地距', '海洋距',
               '信噪比(T分量)', 'Z信噪比', 'R信噪比',
               '统一信噪比(T分量)', '统一Z信噪比', '统一R信噪比',
               'P波', 'S波', 'T-P', 'T-S', '经度', '纬度', '反方位角']
    for ci, h in enumerate(hdrs_cn, 1):
        c = ws.cell(row=2, column=ci, value=h)
        c.font = Font(name='微软雅黑', bold=True, size=14, color='000000')
        c.alignment = Alignment(horizontal='center', vertical='center')

    hdrs_en = ['STA', 'AZ(deg)', 'DIST(km)', 'LAND(km)', 'OCEAN(km)',
               'snr(dB,T)', 'snr_z(dB)', 'snr_r(dB)',
               'snr_u(dB,T)', 'snr_uz(dB)', 'snr_ur(dB)',
               'P(s)', 'S(s)', 'T-P(s)', 'T-S(s)', 'LON', 'LAT', 'BAZ(deg)']
    for ci, h in enumerate(hdrs_en, 1):
        c = ws.cell(row=3, column=ci, value=h)
        c.font = Font(name='微软雅黑', bold=True, size=14, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='4472C4')
        c.alignment = Alignment(horizontal='center', vertical='center')

    for ri, r in enumerate(rows, 4):
        vals = [r['sta'], r['az'], r['dist'], r['land_km'], r['ocean_km'],
                r['snr'], r['snr_z'], r['snr_r'] if r['snr_r'] != '' else '',
                r['snr_u'], r['snr_uz'], r['snr_ur'],
                r['tt_p'], r['tt_s'], r['tt_tp'], r['tt_ts'],
                r['lon'], r['lat'], r['baz']]
        for ci, v in enumerate(vals, 1):
            cell = ws.cell(row=ri, column=ci, value=v)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.font = Font(name='微软雅黑', bold=True, size=14)
            # 绿色高亮"统一信噪比(T分量)"列(第 9 列,2026-10-14 起的判据列)
            if ci == 9 and _snr_ge(v):
                cell.fill = PatternFill('solid', fgColor='C6EFCE')

    widths = [12, 10, 12, 12, 12, 12, 12, 12, 14, 14, 14, 10, 10, 12, 12, 14, 14, 12]
    for i, w in enumerate(widths, 1):
        col_letter = chr(64 + i) if i <= 26 else 'A' + chr(64 + i - 26)
        ws.column_dimensions[col_letter].width = w

    thin = Side(style='thin', color='000000')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for row in ws.iter_rows(min_row=1, max_row=len(rows) + 3, max_col=18):
        for cell in row:
            cell.border = border

    xlsx_path = out_dir / "stations.xlsx"
    with tempfile.NamedTemporaryFile(dir=out_dir, suffix='.xlsx', delete=False) as f:
        xlsx_temp = Path(f.name)
    try:
        wb.save(xlsx_temp)
        os.replace(xlsx_temp, xlsx_path)
    finally:
        xlsx_temp.unlink(missing_ok=True)
    print(f"OK {xlsx_path}")

    # ---- csv, 供后续步骤读取; 分母和完整定义保留在头 3 行注释 ----
    csv_path = STATION_CSV
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    def _f(v):
        """数值 -> 1 位小数;空串保持空(缺水平分量的台站)."""
        return f"{v:.1f}" if isinstance(v, (int, float)) else ""

    lines = [f"# Event: {EVENT_DATE} Mw {EVENT_MW} | {EVLA}N, {EVLO}E | Depth {EVDP}km\n",
             "# SNR definition (dB): 20*log10(signal RMS / noise RMS); "
             "snr_u/snr_uz/snr_ur use array median noise RMS (T/Z/R); "
             "snr/snr_z/snr_r use each station's own noise RMS (T/Z/R); snr_t = snr. "
             "DISP in m; full-record 2-8 Hz bandpass, corners=4, zerophase=True; "
             "T signal T-S+/-25s, Z/R signal T-P+/-25s; noise [P-60s,P-10s]; "
             "incomplete windows are empty.\n",
             f"# Unified noise baseline (median noise-window RMS over stations): "
             f"T {NOISE_BASELINE['t']:.12e} m, Z {NOISE_BASELINE['z']:.12e} m, "
             f"R {NOISE_BASELINE['r']:.12e} m (2-8 Hz, deconvolved displacement)\n",
             ','.join(TABLE_COLS) + '\n']
    for r in rows:
        lines.append(f"{r['sta']},{r['az']:.1f},{r['dist']:.0f},{r['land_km']:.0f},{r['ocean_km']:.0f},"
                     f"{r['tt_p']:.1f},{r['tt_s']:.1f},{r['tt_tp']:.1f},{r['tt_ts']:.1f},"
                     f"{_f(r['snr'])},{_f(r['snr_z'])},{_f(r['snr_r'])},{_f(r['snr_t'])},"
                     f"{_f(r['snr_u'])},{_f(r['snr_uz'])},{_f(r['snr_ur'])},"
                     f"{r['lon']:.4f},{r['lat']:.4f},{r['baz']:.1f}\n")
    with tempfile.NamedTemporaryFile(mode='w', dir=csv_path.parent, suffix='.csv',
                                     encoding='utf-8', delete=False) as f:
        csv_temp = Path(f.name)
        f.write(''.join(lines))
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(csv_temp, csv_path)
    finally:
        csv_temp.unlink(missing_ok=True)
    print(f"OK {csv_path}")


def plot_station_map(rows, label_mode="all", out_name="station_map_all_names.png", label_only=None):
    """台站分布图(期刊级):地形底图 + SNR 着色 + 震源机制球 + 标注."""
    stations = [dict(sta=r["sta"], lon=r["lon"], lat=r["lat"],
                     snr_u=(float(r["snr_u"]) if r["snr_u"] != "" else np.nan), land_km=r["land_km"]) for r in rows]
    print(f"台站: {len(stations)}")

    snrs = [s["snr_u"] for s in stations]
    lons_all = [s["lon"] for s in stations] + [EVLO]
    lats_all = [s["lat"] for s in stations] + [EVLA]
    R = [min(lons_all) - MARGIN, max(lons_all) + MARGIN,
         min(lats_all) - MARGIN, max(lats_all) + MARGIN]

    pygmt.config(MAP_GRID_PEN_PRIMARY="0.3p,gray40,--", PS_MEDIA="A0")
    fig = pygmt.Figure()

    elev_cpt = os.path.join(tempfile.gettempdir(), "elev_relief.cpt")
    pygmt.makecpt(cmap=TERRAIN_CMAP, series=[-8000, 5000, 100], continuous=True, output=elev_cpt)
    fig.grdimage(grid=GRID_RES, region=R, projection=f"M{MAP_WIDTH}",
                 cmap=elev_cpt, shading="+a315+nt0.8+m0")
    fig.coast(shorelines="0.3p,gray30", borders=["1/0.3p,gray50", "2/0.2p,gray70"],
              resolution="h", water="lightblue@60", land="white@80")
    fig.basemap(frame=["xa10f5", "ya10f5", "WSne"])
    fig.grdcontour(grid=GRID_RES, region=R, levels=[-1000], pen="0.8p,black,--")

    snr_valid = [s for s in snrs if np.isfinite(s)]
    snr_min, snr_max = (min(snr_valid), max(snr_valid)) if snr_valid else (0, 10)
    if math.floor(snr_min) == math.ceil(snr_max):
        snr_max = snr_min + 1
    pygmt.makecpt(cmap=STATION_CMAP, series=[math.floor(snr_min), math.ceil(snr_max), 1])

    tf = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    for s in stations:
        tf.write(f"{s['lon']} {s['lat']} {s['snr_u']}\n")
    tf.close()
    fig.plot(data=tf.name, style=f"t{STATION_SIZE}c", cmap=True, pen=STATION_PEN)
    os.unlink(tf.name)

    # 红三角只高亮 snr_u >= SNR_THRESHOLD 的台站, 不用自噪 snr.
    hl = [s for s in stations if _snr_ge(s["snr_u"])]
    if hl:
        th = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
        for s in hl:
            th.write(f"{s['lon']} {s['lat']}\n")
        th.close()
        fig.plot(data=th.name, style=f"t{HL_SIZE}c", fill="red", pen=HL_PEN)
        os.unlink(th.name)

    # 台站名标注:位置可选(右下/左下/正下),auto 时按候选避让避免重叠(无引线,贴台站)
    label_stations = sorted(stations, key=lambda x: x["snr_u"] if np.isfinite(x["snr_u"]) else -np.inf, reverse=True)
    if label_only:
        # 只标注指定台站(LABEL_ONLY = [] 时走全标分支,不进入这里)
        want = set(label_only)
        label_stations = [s for s in label_stations if s["sta"] in want]
    elif label_mode != "all":
        label_stations = label_stations[:3]

    # 候选锚点偏移:一律以 cm 定义再换算成度(图幅宽度变化时自动适配)
    # 8p 粗体台名(4 字符)约 0.62 cm 宽,0.28 cm 高;符号半宽/半高 = 符号尺寸/2 cm
    _cm_w = float(MAP_WIDTH.rstrip("c"))
    _dpc_x = (R[1] - R[0]) / _cm_w                                  # 每 cm 对应经度(度)
    _dpc_y = _dpc_x / math.cos(math.radians(0.5 * (R[2] + R[3])))   # 纬度方向(Mercator 近似)
    TXT_W_CM, TXT_H_CM = 0.62, 0.28

    def _dgx(cm):
        """cm -> 经度增量(度)"""
        return cm * _dpc_x

    def _dgy(cm):
        """cm -> 纬度增量(度)"""
        return cm * _dpc_y

    LABEL_W, LABEL_H = 1.15 * _dgx(TXT_W_CM), 1.2 * _dgy(TXT_H_CM)  # 避让 box(略大于文字)
    _HALF = HL_SIZE / 2                                             # 三角半高/半宽 (cm)
    _RIGHT = (_dgx(_HALF + 0.06), -_dgy(_HALF))                     # 右侧(与三角同底)
    _LEFT = (-_dgx(_HALF + 0.06) - 2 * _dgx(TXT_W_CM), -_dgy(_HALF))
    _BOTTOM = (-_dgx(TXT_W_CM / 2), -_dgy(_HALF + 0.08 + TXT_H_CM))  # 正下方居中,贴三角底边
    _TOP = (-_dgx(TXT_W_CM / 2), _dgy(_HALF + 0.08))

    def _fan(r_cm):
        """以三角中心为圆心,半径 r_cm 的一圈 8 方向候选(返回标签框左下角偏移)"""
        out = []
        for ang in (0, 45, 90, 135, 180, 225, 270, 315):
            a = math.radians(ang)
            out.append((_dgx(r_cm * math.cos(a)) - LABEL_W / 2,
                        _dgy(r_cm * math.sin(a)) - LABEL_H / 2))
        return out

    CAND_MAP = {"right": [_RIGHT], "left": [_LEFT], "bottom": [_BOTTOM],
                # auto:先贴符号四向,再向外扩两圈(0.95 cm / 1.55 cm)逐个试
                # 全阵列 37 个台名一起标时必需,否则密集区会有 ~10 个标签互相压住
                "auto": [_RIGHT, _LEFT, _BOTTOM, _TOP] + _fan(0.95) + _fan(1.55)}
    cands = CAND_MAP.get(LABEL_POS, CAND_MAP["auto"])

    def _lbox(lon, lat, dx, dy):
        return (lon + dx, lon + dx + LABEL_W, lat + dy, lat + dy + LABEL_H)

    def _overlap(a, b, gap=0.10):
        return not (a[1] + gap <= b[0] or b[1] + gap <= a[0]
                    or a[3] + gap <= b[2] or b[3] + gap <= a[2])

    placed = []
    for s in label_stations:
        chosen = cands[0]
        for dx, dy in cands:
            bx = _lbox(s["lon"], s["lat"], dx, dy)
            if not any(_overlap(bx, pb) for pb in placed):
                chosen = (dx, dy)
                placed.append(bx)
                break
        lx = s["lon"] + chosen[0]
        ly = s["lat"] + chosen[1]
        # 白色细描边(4 方向白字偏移 WHITE_STROKE cm)+ 黑字
        #  描边字号必须与正文字号严格一致(LABEL_FONT 换色而来);用 6p 描边 + 8p 正文时,
        #   白字比黑字小一圈,白边缩在字里面 -> 远看是"空心字 / 边缘脏白",不是描边
        for ddx, ddy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            fig.text(x=lx, y=ly, text=s["sta"], font=STROKE_FONT,
                     justify="BL", offset=f"{ddx * WHITE_STROKE}c/{ddy * WHITE_STROKE}c")
        fig.text(x=lx, y=ly, text=s["sta"], font=LABEL_FONT, justify="BL")

    geod = Geodesic.WGS84

    # 最近/最远陆地台站两条方位角线
    by_land = sorted(stations, key=lambda x: x["land_km"])
    for s in (by_land[0], by_land[-1]):
        g = geod.Inverse(EVLA, EVLO, s["lat"], s["lon"])
        az = (g["azi1"] + 360) % 360
        g2 = geod.Direct(EVLA, EVLO, az, g["s12"] + 3.0 * 111000)
        fig.plot(x=[EVLO, g2["lon2"]], y=[EVLA, g2["lat2"]], pen="0.5p,gray30,--")

    if CMT is None:
        fig.plot(x=[EVLO], y=[EVLA], style='a0.48c', fill='red', pen='0.55p,black')
        print('未提供经核实的 GCMT 机制, 地图只标震中星号')
    else:
        fig.meca(spec={'strike': CMT[0], 'dip': CMT[1], 'rake': CMT[2],
                       'magnitude': EVENT_MW},
                 longitude=EVLO, latitude=EVLA, depth=EVDP,
                 scale='0.60c', compression_fill='black', extension_fill='white',
                 outline='0.55p,black', convention='aki')

    # 事件信息(白描边):12p 全串约 4.2 cm 宽,向右会顶出图框(右边界距震中仅 ~3 cm)
    #   -> 锚在沙滩球左上方空海区,BR 对齐让文字向左延伸
    lx, ly, jt = EVLO + _dgx(0.30), EVLA + _dgy(1.30), "BR"
    etxt = f"{EVENT_DATE}  Mw {EVENT_MW}"
    for ddx, ddy in [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]:
        fig.text(x=lx, y=ly, text=etxt, font="12p,Helvetica-Bold,white",
                 justify=jt, offset=f"{ddx * WHITE_STROKE}c/{ddy * WHITE_STROKE}c")
    fig.text(x=lx, y=ly, text=etxt, font="12p,Helvetica-Bold,black", justify=jt)

    # 色标:两条都竖排右侧时总图更矮(期刊限高 23.7 cm)
    if ELEV_CBAR == "bottom":
        fig.colorbar(frame="xa10f1+lSNR (dB, common noise baseline)", position="JMR+w7c/0.3c+o1c/0c+v")
        fig.colorbar(cmap=elev_cpt, frame="xa2000f500+lElevation (m)",
                     position="JBC+w10c/0.3c+h+o0c/1.6c")
    else:
        fig.colorbar(frame="xa10f1+lSNR (dB, common noise baseline)", position="JMR+w6c/0.3c+o0.9c/-2.4c+v")
        fig.colorbar(cmap=elev_cpt, frame="xa2000f500+lElevation (m)",
                     position="JMR+w6c/0.3c+o0.9c/4.2c+v")

    # 图例符号必须与图上实际符号一致:震中在图上由沙滩球表示,故删去原"红星 Epicenter"条
    legend_spec = ("G 0.1c\n"
                   f"S 0.3c t {STATION_SIZE}c gray30 {STATION_PEN} 0.8c Station\n"
                   "G 0.15c\n")
    # 图例高亮判据为统一噪声基准 T SNR, 与表格一致.
    if hl:
        legend_spec += (f"S 0.3c t {HL_SIZE}c red {HL_PEN} 0.8c "
                        f"SNR_u >= {SNR_THRESHOLD:g} dB\n"
                        "G 0.15c\n")
    legend_spec += "S 0.3c - 0.6c - 0.8p,black,-- 0.8c -1000 m depth\n"
    lf = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    lf.write(legend_spec)
    lf.close()
    fig.legend(spec=lf.name, position="jBR+w4.3c+o0.55c/0.55c", box="+gwhite+p0.5p,black")
    os.unlink(lf.name)

    fig.text(x=EVLO + 1, y=EVLA + 1, text="-1000 m", font="8p,Helvetica,black", angle=-30)

    out_file = MAP_DIR / out_name
    out_file.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_file, dpi=DPI)
    print(f"OK {out_file}  (PNG {DPI} dpi)")
    if PDF_OUT:
        pdf_file = out_file.with_suffix(".pdf")
        fig.savefig(pdf_file)
        print(f"OK {pdf_file}  (vector PDF)")


def main():
    parser = argparse.ArgumentParser(description="第一步-台站表格与分布图")
    parser.add_argument("--map-only", action="store_true", help="只画分布图(读已有 stations.csv)")
    parser.add_argument("--table-only", action="store_true", help="只更新 stations.csv/xlsx(不画分布图)")
    args = parser.parse_args()

    if args.map_only:
        rows = []
        with STATION_CSV.open(encoding="utf-8") as f:
            for r in csv.DictReader(line for line in f if not line.startswith("#")):
                rows.append({k: (float(v) if v not in ('', None) and k not in ('sta',) else v)
                             for k, v in r.items()})
    else:
        rows = compute_station_rows()
        write_station_table(rows)

    if args.table_only:
        print("表格已更新(未画分布图)")
        return

    # 默认全站标注, 红三角只由统一噪声基准 snr_u 阈值决定.
    plot_station_map(rows, "all", "station_map_all_names.png", label_only=LABEL_ONLY)
    # 需要"只标 SNR 前 3 台"那版时:MAP_TOPN=1 python step1_map_and_table.py
    if _os.environ.get("MAP_TOPN", "0") == "1":
        plot_station_map(rows, "top3", "station_map_top3.png", label_only=None)
    print("第一步完成:表格 + 分布图(全站标注)")


if __name__ == "__main__":
    main()
