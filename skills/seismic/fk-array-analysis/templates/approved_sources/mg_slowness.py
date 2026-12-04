import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# =============================================================================
# 步骤 06 —— 出图(唯一出图入口):慢度图
# -----------------------------------------------------------------------------
# 版式沿用项目慢度图规范(skill slowness-figure-paper-style / plotting-standards):
#   - 慢度圈每 10 s/deg 虚线(半宽 = 该格网格半径);360/30 deg 虚辐条(不标角度数字)
#     **画在数据慢度峰下面**(用户 2026-09-28 要求):低于色标下限的网格透明,
#     参考网格只在低值区露出;峰值区不留网格线.开关 GRID_BELOW / MASK_BELOW.
#   - 全框(四边 lw 0.6)+ 四边朝内刻度;图内文字全英文,不用 @ 等符号
#   - 面板内左下角只标实测峰(prom 移出图面,峰值红圈去掉,2026-10-12);右上角只留 分量+时窗;
#     标题口径 <组>_<分量>_win_<窗长>(见 TAG_DISPLAY);顶到网格边界时明确打 PEAK ON GRID EDGE - NOT USABLE
#
# 色标(用户 2026-09-28 指定;2026-09-29 改为和 zhou 论文一样的配置 -> her_cmap.txt 降饱和 0.8 +
#       CLim [-0.7,0];**刻度不强制论文的 0.2 间距**,用 matplotlib 自动刻度):
#   'paper'  论文口径固定色标 [-0.7, 0] dB(**默认**,三张图主名都按这个出)
#   'int'    下限 = "图内各面板 q10(色标内网格占比≈FRAC_SHOW 的分位数)的中位数"**向下取整到整数**,
#            上限 = 峰值 0 dB,**不做任何人工封顶**;慢度轴上下限同样不设限(用网格实际半径)
#   'auto'   同上但不取整(精确分位)
#   三档都跑一遍:主名给 paper,另存 *_clim_int / *_clim_auto 供对照.
#  (2026-10-12 曾加过 'actual'(下限=网格最低值,上限=实测峰)一档,用户当天撤销 -> 图已归档,
#    代码分支同步删除;要复现见 3_fk_results/_superseded/2026-10-12_clim_actual_dropped/)
#
# 理论基准线(用户 2026-10-08 定:一张图只留 **一个** 方向基准):
#   黑实线 = 陆段走时场梯度方位 baz_pred_land(**判读基准**,预测慢度点挂在这条线上)
#   绿十字 = 由 TauP 射线参数算出的预测慢度点(降饱和绿 #7fbf7f,ms 8,alpha 0.40)
#   真实大圆 BAZ 的灰虚线**不再画**(陆地计时图上不画大圆 BAZ);开关见 SHOW_REF_BAZ
#
# 波形/时窗图不在这里:见 3_fk_results/plot_windows_on_waveform.py
# MODE: final | all
#   (2026-10-10 S5 收敛为一档后: 'window' 六档对比图与 'land_combined' 峰位对照图一并退役,
#    原图与旧脚本副本归档在 3_fk_results/_superseded/2026-10-10_S5_converge_w500b/)
#   (2026-10-10 取消 C6/N5 后: 'groups' 三联图 与 'c6w500'/'c6w1000' 两张 C6 单组图一并退役,
#    版面定义,产物,改动前脚本副本在 _superseded/2026-10-10_cancel_C6_N5/)
# 用法: ~/miniforge3/envs/obspy/bin/python 3_fk_results/plot_fkmap.py final   (或不带参数 = all)
#      ~/miniforge3/envs/obspy/bin/python 3_fk_results/plot_fkmap.py station
#        ↑ ★ 2026-10-15 新增组合图(用户原话:「那个慢度图,左边配一个选择的台站分布图,
#          并且左边的色标尺度每隔0.2标注即可,取消表头,文字适当放大」):
#          左 = 选定台站分布图(S5 五台,其余台灰三角),右 = 慢度图(定稿口径)
#          参数全在下面 ★ 参数区的 COMPOSE_* / MAP_* / FS_BIG 里;产物 fig_fkmap_final_station.png
# =============================================================================
import os, sys, csv, math, shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ============================== ★ 参数区
# ★ 2026-10-14: 出哪一组 —— 默认 S5(定稿).设 FK_FIG_GROUP=S4 出"去 MAHA 4 台"对照图,
#   输出名带 _S4 后缀, 不覆盖 S5 的定稿图.(与 plot_baz_ray_topography.py 共用同一开关)
FIG_GROUP = CFG['FIG_GROUP']
HERE = CFG['HERE']
FKDIR = CFG['FKDIR']
DATA  = os.path.join(FKDIR, '1_processed_data')   # 处理过的数据 + 全部表格/日志
if 'DATA' in CFG: DATA = CFG['DATA']
GROUPS= os.path.join(FKDIR, '2_station_groups')   # 台站分布图 / 选组 / 波形处理对比
if 'GROUPS' in CFG: GROUPS = CFG['GROUPS']
RES   = os.path.join(FKDIR, '3_fk_results')       # F-K 图 + 引擎与出图脚本 + 波束数据
if 'RES' in CFG: RES = CFG['RES']
BEAMS = os.path.join(RES, 'beams')
if 'BEAMS' in CFG: BEAMS = CFG['BEAMS']
FIGS = CFG['FIGS']
# ★ 2026-10-14 用户要求:**试跑组(K6/K6b)的慢度图单独出一个独立子文件夹**,不混进 3_fk_results/
#   主图区.'trials' 模式的读(波束)/写(图)都在这个子文件夹里 —— 试跑退役时波束一并移入该文件夹,
#   仍可 `plot_fkmap.py trials` 复现(图就是波束的函数,不跟图放一处则图不可复现).
TRIAL_FIGS = os.path.join(RES, '2026-10-14_K6_K6b_trials')
if 'TRIAL_FIGS' in CFG: TRIAL_FIGS = CFG['TRIAL_FIGS']
PARAM = DATA
if 'PARAM' in CFG: PARAM = CFG['PARAM']
TMP = CFG['TMP']

# ---- Zhou2021 论文色标(用户 2026-09-28 定:"色标改成和 zhou 论文一样的配置")----
# 来源 = 她 .fig 导出的 her_cmap.txt(白 -> 黄 -> 橙 -> 红 -> 品红 -> 紫 -> 蓝 -> 黑,
#        即 FK流程.md 里记的 "flipud(fire)" 那份);降饱和 0.8 的公式照抄
#        zhou 复现脚本 legacy_fk_reproduction/plot_own_fkmap.py 行 70-73.
def zhou_paper_cmap():
    from matplotlib.colors import ListedColormap
    base = np.loadtxt(os.path.join(HERE, 'her_cmap.txt'))
    lum = (base * np.array([0.299, 0.587, 0.114])).sum(axis=1, keepdims=True)
    return ListedColormap(np.clip(lum + 0.8 * (base - lum), 0, 1), name='zhou2021_paper')

CMAP       = zhou_paper_cmap()                 # 论文口径色标（her_cmap.txt 降饱和 0.8）
if 'CMAP' in CFG: CMAP = CFG['CMAP']
CLIM_FIXED = (-0.7, 0.0)                       # 【paper】论文口径固定色标（默认）
if 'CLIM_FIXED' in CFG: CLIM_FIXED = CFG['CLIM_FIXED']
FRAC_SHOW  = 0.10                              # int/auto 档：使约 10% 网格落在色标内
if 'FRAC_SHOW' in CFG: FRAC_SHOW = CFG['FRAC_SHOW']
# ★ 图面标题口径(用户 2026-10-12 定):<组>_<分量>_win_<窗长>
#   即: 去掉计时口径 land/abs,窗标签 w500b 写作 win_500,不再带 "+-smax" 慢度上下限.
#   ⚠ 只改**图面文字**: 文件名/表里的 tag(beam_S5_land_T_w500b.txt,fk_params.csv 等)保持原样,
#     否则会牵动 fk_params.csv -> 波束文件名 -> 文档一整条链.
TAG_DISPLAY = {'S5_land_T_w500b': 'S5_T_win_500',
               'S4_land_T_w500b': 'S4_T_win_500',   # S4 = 去 MAHA 的 4 台对照
               # ★ 2026-10-14 试跑组(标题口径同规则:<组>_<分量>_win_<窗长>)
               'K6_land_Z_main': 'K6_Z_win_186', 'K6_land_R_main': 'K6_R_win_186',
               'K6_land_T_main': 'K6_T_win_186',
               'K6b_land_Z_w500': 'K6b_Z_win_500', 'K6b_land_R_w500': 'K6b_R_win_500',
               'K6b_land_T_w500': 'K6b_T_win_500'}
if 'TAG_DISPLAY' in CFG: TAG_DISPLAY = CFG['TAG_DISPLAY']
GRID_BELOW = True                              # True = 慢度圈/辐条画在数据慢度峰**下面**（用户 2026-09-28 要求）
if 'GRID_BELOW' in CFG: GRID_BELOW = CFG['GRID_BELOW']
MASK_BELOW = True                              # True = 低于色标下限的网格透明，让下面的参考网格露出来
if 'MASK_BELOW' in CFG: MASK_BELOW = CFG['MASK_BELOW']
DPI        = 600
if 'DPI' in CFG: DPI = CFG['DPI']
SPOKES_DEG = 30
if 'SPOKES_DEG' in CFG: SPOKES_DEG = CFG['SPOKES_DEG']
RING_STEP  = 10
if 'RING_STEP' in CFG: RING_STEP = CFG['RING_STEP']
# ---- 理论基准线 / 预测慢度点(用户 2026-10-08 定)-----------------------------
# 一张图只留**一个**方向基准:陆段走时场梯度方位 baz_pred_land(黑实线),也就是
# TauP 射线参数算出的预测慢度点所挂的那条线.真实大圆 BAZ 的灰虚线不再画——项目自己的
# 规定就是陆地计时图上不画大圆 BAZ(见 1_processed_data/derive_geometry_params.py L125).
SHOW_REF_BAZ = False      # True = 仍画真实大圆 BAZ 灰虚线（已按用户要求关掉）
SHOW_REF_BAZ = CFG['SHOW_REF_BAZ']
CROSS_COLOR  = '#7fbf7f'  # 预测慢度绿十字颜色（降饱和；原 'lime' = 全饱和绿）
if 'CROSS_COLOR' in CFG: CROSS_COLOR = CFG['CROSS_COLOR']
CROSS_MS     = 8          # 十字尺寸 ms（原 13 -> 小一些）
if 'CROSS_MS' in CFG: CROSS_MS = CFG['CROSS_MS']
CROSS_MEW    = 1.2        # 十字线宽（原 2.0）
if 'CROSS_MEW' in CFG: CROSS_MEW = CFG['CROSS_MEW']
CROSS_ALPHA  = 0.40       # 不透明度（原 0.5 -> 更透明）
if 'CROSS_ALPHA' in CFG: CROSS_ALPHA = CFG['CROSS_ALPHA']

# ========== ★ 2026-10-15 组合图(左: 选定台站分布图 | 右: 慢度图)==========
# 用户原话:「那个慢度图,左边配一个选择的台站分布图,并且左边的色标尺度每隔0.2标注即可,
#   取消表头,文字适当放大」.落法(不改定稿口径,只加一个 station 模式):
#   · 右面板 = 定稿面板本身(S5_land_T_w500b):取消右上角那块"表头"(分量+窗长)
#     + 文字放大(FS_BIG)+ beam(dB) 色标刻度改成每 0.2 dB(论文口径;[[CLim -0.7,0]]
#     -> -0.7 / -0.5 / -0.3 / -0.1).
#   · 左面板 = 台站分布图:@earth_relief_01m 陆地灰填充 + 0 m 海岸线 + -1000 m 水深虚线,
#     台站三角**大小一致**:选定组(MAP_GROUP)红,其余黑,**不标台名**;范围含震中.
#     ⚠ 不画"震中->质心大圆虚线":用户 2026-10-08 明确去掉过这个元素(见 plot_subarray_map.py
#       DRAW_LINE 注释).
#   · 色标:只保留右面板 beam (dB),间距 CB_BEAM_STEP = 0.2(＝用户说的"每隔 0.2",
#     也是项目里 0.2 间距的既有口径,见文件头"色标"注).★ 2026-10-15 第二轮:
#     用户「不需要标注信噪比的色标」-> 左图不再有 SNR 色标,也不再按 SNR 着色.
COMPOSE_NAME   = 'fig_fkmap_final_station.png'
if 'COMPOSE_NAME' in CFG: COMPOSE_NAME = CFG['COMPOSE_NAME']
COMPOSE_PANEL_CM = 6.00      # 右面板(正方形)边长 (cm)；左图高度与之相同
if 'COMPOSE_PANEL_CM' in CFG: COMPOSE_PANEL_CM = CFG['COMPOSE_PANEL_CM']
COMPOSE_TOP_CM   = 0.12      # 图顶留白（★ 右面板标题已删，只需留一条边；有标题时要用 0.45）
if 'COMPOSE_TOP_CM' in CFG: COMPOSE_TOP_CM = CFG['COMPOSE_TOP_CM']
COMPOSE_BOTTOM_CM= 1.00      # 图底留白（x 轴标注）
if 'COMPOSE_BOTTOM_CM' in CFG: COMPOSE_BOTTOM_CM = CFG['COMPOSE_BOTTOM_CM']
COMPOSE_LEFT_CM  = 1.10      # 最左留白（左图无色标，只需容下左图的纬度刻度标签 + 'Latitude'；0.90 仍差 3 px）
if 'COMPOSE_LEFT_CM' in CFG: COMPOSE_LEFT_CM = CFG['COMPOSE_LEFT_CM']
COMPOSE_RIGHT_CM = 0.10      # 最右留白
if 'COMPOSE_RIGHT_CM' in CFG: COMPOSE_RIGHT_CM = CFG['COMPOSE_RIGHT_CM']
COMPOSE_RCB_PAD_CM = 1.05    # 右色标本体之后要给刻度标签 + 轴标注 'beam (dB)' 留的宽度（0.85 仍差 6 px）
if 'COMPOSE_RCB_PAD_CM' in CFG: COMPOSE_RCB_PAD_CM = CFG['COMPOSE_RCB_PAD_CM']
COMPOSE_MID_CM   = 1.55      # 左图右缘 -> 右图左缘 的间距（左图色标 + 右图 y 标注）
if 'COMPOSE_MID_CM' in CFG: COMPOSE_MID_CM = CFG['COMPOSE_MID_CM']
COMPOSE_CBAR_W   = 0.20      # 色标本体宽 (cm)
if 'COMPOSE_CBAR_W' in CFG: COMPOSE_CBAR_W = CFG['COMPOSE_CBAR_W']
CB_BEAM_STEP   = 0.2         # ★ 右面板 beam(dB) 色标刻度间距；None = 沿用 matplotlib 自动
if 'CB_BEAM_STEP' in CFG: CB_BEAM_STEP = CFG['CB_BEAM_STEP']
CB_BEAM_ANCHOR = 0.0         # 0.2 间距从哪起算（0 = 从 0 dB 往下：-0.7/-0.5/-0.3/-0.1）
if 'CB_BEAM_ANCHOR' in CFG: CB_BEAM_ANCHOR = CFG['CB_BEAM_ANCHOR']
SHOW_HEAD      = False       # ★ 取消右上角"表头"(分量+窗长)；single 'final' 图仍为 True
if 'SHOW_HEAD' in CFG: SHOW_HEAD = CFG['SHOW_HEAD']
FS_BIG = dict(title=9.0, axlabel=8.5, tick=8.0, annot=7.5, head=7.0, cbar=8.5)   # 放大后的字号
if 'FS_BIG' in CFG: FS_BIG = CFG['FS_BIG']
FS_ORIG= dict(title=6.5, axlabel=6.5, tick=6.0, annot=5.5, head=5.0, cbar=6.5)   # 原值(= 'final' 现状)
if 'FS_ORIG' in CFG: FS_ORIG = CFG['FS_ORIG']
# ---- 左图(台站分布图)----
MAP_GROUP      = FIG_GROUP                     # 要突出显示的"选定台站"组（读 subarray_geometry.csv）
if 'MAP_GROUP' in CFG: MAP_GROUP = CFG['MAP_GROUP']
MAP_REGION     = [35.0, 63.0, -41.0, -8.0]    # 左图范围（★ 整岛 + 震中，四周留足余量）
if 'MAP_REGION' in CFG: MAP_REGION = CFG['MAP_REGION']
                                               #   用户 2026-10-15:「裁剪范围大一些,现在震源太靠边了」
                                               #   -> 震中 54.128E/-34.887S 距下边 6.1 度,右边 8.9 度(旧范围只 1.6 度);
                                               #   28 度 x 33 度 -> 宽高比 0.77,与上一版的 0.78 基本一致
MAP_RELIEF_RES = '01m'                         # 陆地/等深线用的地形网格
if 'MAP_RELIEF_RES' in CFG: MAP_RELIEF_RES = CFG['MAP_RELIEF_RES']
MAP_DECIMATE   = 3                             # 地形网格抽稀（小面板足够，加速）
if 'MAP_DECIMATE' in CFG: MAP_DECIMATE = CFG['MAP_DECIMATE']
ISO_LEVEL_MAP  = -1000                         # -1000 m 水深虚线
if 'ISO_LEVEL_MAP' in CFG: ISO_LEVEL_MAP = CFG['ISO_LEVEL_MAP']
# ★ 2026-10-15 第二轮(用户原话):「不需要标注信噪比的色标,右图不要表头那个窗口,台站大小不用
#   特别放大,这个左图比例不错,但是没有把震源位置包含,不需要标注选择的台站名字,把选择的台站标红,
#   其余台站黑色,所有大小一致」
#   -> 左图无 SNR 色标(不再按 SNR 着色);选定台红三角,其余台黑三角,统一大小,不标台名.
MAP_MARK_SIZE  = 14.0                          # ★ 所有台站三角统一面积 (pt^2)（"所有大小一致"、"不用特别放大"）
if 'MAP_MARK_SIZE' in CFG: MAP_MARK_SIZE = CFG['MAP_MARK_SIZE']
MAP_SEL_COLOR  = 'red'                         # ★ 选定组三角颜色（"把选择的台站标红"）
if 'MAP_SEL_COLOR' in CFG: MAP_SEL_COLOR = CFG['MAP_SEL_COLOR']
MAP_OTH_COLOR  = 'black'                       # ★ 其余台站三角颜色
if 'MAP_OTH_COLOR' in CFG: MAP_OTH_COLOR = CFG['MAP_OTH_COLOR']
MAP_SHOW_NAMES = False                         # ★ 是否标台名（"不需要标注选择的台站名字" -> False）
if 'MAP_SHOW_NAMES' in CFG: MAP_SHOW_NAMES = CFG['MAP_SHOW_NAMES']
MAP_SHOW_EPI_TEXT = False                      # ★ 是否给震中红星加文字（"不需要标注地震信息" -> False，只留红星）
if 'MAP_SHOW_EPI_TEXT' in CFG: MAP_SHOW_EPI_TEXT = CFG['MAP_SHOW_EPI_TEXT']
SHOW_PANEL_TITLE = False                       # ★ 右面板是否画标题（"右图 S5_T_win_500 这个也删去" -> False）
if 'SHOW_PANEL_TITLE' in CFG: SHOW_PANEL_TITLE = CFG['SHOW_PANEL_TITLE']
STA_FONT       = 6.0                           # 左图震中文字号
if 'STA_FONT' in CFG: STA_FONT = CFG['STA_FONT']
STA_LABEL_DY   = 8                             # （MAP_SHOW_NAMES=True 时才用）台名相对三角的偏移 (点)
if 'STA_LABEL_DY' in CFG: STA_LABEL_DY = CFG['STA_LABEL_DY']
MAP_LEGEND     = True                          # 左图小图例（红/黑三角 + -1000 m 虚线）
if 'MAP_LEGEND' in CFG: MAP_LEGEND = CFG['MAP_LEGEND']
MAP_SEL_TEXT   = '{g} subarray'                # 图例里"选定台站"的文字（{g}=组名）
if 'MAP_SEL_TEXT' in CFG: MAP_SEL_TEXT = CFG['MAP_SEL_TEXT']
MAP_OTH_TEXT   = 'other stations'              # 图例里"其余台站"的文字
if 'MAP_OTH_TEXT' in CFG: MAP_OTH_TEXT = CFG['MAP_OTH_TEXT']
MAP_LEGEND_LOC = 'upper right'                 # 图例位置（★ 右上角为纯海域；左上角会压到岛的西北岸）
if 'MAP_LEGEND_LOC' in CFG: MAP_LEGEND_LOC = CFG['MAP_LEGEND_LOC']
MAP_ISO_TEXT   = '-1000 m depth'               # 图例里等深线的文字
if 'MAP_ISO_TEXT' in CFG: MAP_ISO_TEXT = CFG['MAP_ISO_TEXT']
MAP_EPI_TEXT   = 'Epicenter\n2013-08-17  Mw 6.2'   # MAP_SHOW_EPI_TEXT=True 时才画
if 'MAP_EPI_TEXT' in CFG: MAP_EPI_TEXT = CFG['MAP_EPI_TEXT']
EVLA, EVLO = float(CFG.get('EVLA', -34.887)), float(CFG.get('EVLO', 54.128)) 

def load_theory():
    """{group: {tbase: dict(baz, baz_ref, u)}} —— 判读基准随子阵不同（d_min/D/C 都不同）"""
    out = {}
    with open(os.path.join(PARAM, 'subarray_geometry.csv')) as f:
        for g in csv.DictReader(f):
            out[g['group']] = {
                'abs':  dict(baz=float(g['baz_gc_mean']), baz_ref=float(g['baz_pred_abs_ts']),
                             u=float(g['u_pred_abs_ts_eq1'])),
                'land': dict(baz=float(g['baz_pred_land']), baz_ref=float(g['baz_gc_mean']),
                             u=float(g['u_pred_land_ts']))}
    return out

THEO = load_theory()
if 'THEO' in CFG: THEO = CFG['THEO']

# ★ 2026-09-29 用户定:全流程只保留陆地计时口径,绝对计时(abs)整体去掉 ——
#   所以这里不再有 abs 面板,原来的 'main'(上排 abs / 下排 land 的对照表)也随之取消,
#   0 号主图由 'final'(S5 南部五台 T 分量 w500b 单面板)承担.
LAYOUTS = {
    # 0 号主图 = S5 定稿那一档 (T 分量, land 计时, w500b = [-100, 400] s)
    #   2026-10-10 用户定稿: S5 收敛为一档 w500b; 六档对比图已退役 (归档见文件头注释)
    #   单面板 1x1 -> 自带 adjust (与 c6w500/c6w1000 同一套); 否则色标/x 轴标注会出画布
    'final': dict(cells=[(FIG_GROUP, 'land', 'T', 'w500b')], nr=1, nc=1,
                  adjust=dict(left=0.15, right=0.78, top=0.90, bottom=0.18)),
    # 子阵对照(S5 取 500 s 窗; C6/N5 各自主窗, 均 SMAX=35 预测口径)
    # ★ 2026-10-10 用户定:**取消 C6 与 N5 两组** -> 本版面(S5+C6+N5 三联图)退役;
    #   同理 'c6w500' / 'c6w1000'(C6 单组图 FK_C6_fkmap*.png)也退役.
    #   三者的波束/输入/图/改动前脚本副本归档在
    #   _superseded/2026-10-10_cancel_C6_N5/(含 README_去向.md 与重建办法).
    #   盘上现在只剩 S5 一个子阵 -> 出图只保留 0 号主图 'final'.
    # ★ 2026-10-14 试跑组(用户要求出图 + 独立子文件夹):
    #   上排 K6 = ZOBE/ZAKA/TANS/ABPO/BITY/BARY(主窗 186 s);下排 K6b = MKVA/LAHA/BAEL/SOLA/BERG/ANTS(w500).
    #   读/写都指向 TRIAL_FIGS(试跑退役时波束一并移进去,图仍可复现).
    #   ⚠ 不进 'all' —— 只有显式 `plot_fkmap.py trials` 才出,避免主流水线每次都碰这个文件夹.
    'trials': dict(cells=[('K6', 'land', 'Z', 'main'), ('K6', 'land', 'R', 'main'), ('K6', 'land', 'T', 'main'),
                          ('K6b', 'land', 'Z', 'w500'), ('K6b', 'land', 'R', 'w500'), ('K6b', 'land', 'T', 'w500')],
                   nr=2, nc=3, beams=TRIAL_FIGS, figs=TRIAL_FIGS),
}
LAYOUTS = CFG['LAYOUTS']

# ============================== 读文件
def read_beam(path):
    hdr, xs, ys, bs = [], [], [], []
    for line in open(path):
        if line.startswith('#'):
            hdr.append(line.rstrip()); continue
        a, b, c = line.split()
        xs.append(float(a)); ys.append(float(b)); bs.append(float(c))
    xs = np.array(xs); ys = np.array(ys); bs = np.array(bs)
    ux = np.unique(xs)
    uy = ys[::len(ux)]     # ⚠ 按文件顺序取 y（降序），用 np.unique 升序会把方位镜像成 180-az
    d = dict(x=ux, y=uy, B=bs.reshape(len(uy), len(ux)), hdr=hdr,
             tag=os.path.basename(path)[5:-4], tbase='abs', comp='Z', nfreq=-1)
    for h in hdr:
        s = h.lstrip('# ')
        if s.startswith('timing'): d['tbase'] = 'land' if 'landtime' in s else 'abs'
        if 'comp ' in s:           d['comp'] = s.split('comp ')[1].split()[0]
        if 'group ' in s:          d['group'] = s.split('group ')[1].split()[0]
        if 'nfreq' in s:           d['nfreq'] = int(s.split('nfreq')[1].split()[0])
        if 'window [' in s:
            p = s.split('window [')[1].split(']')[0].split()
            d['win'] = (float(p[0]), float(p[1]))
    d.setdefault('group', 'S5')
    return d

def q10(B):
    """int/auto 档的下限：使色标内网格占比 ≈ FRAC_SHOW 的分位数"""
    return float(np.quantile(B, 1.0 - FRAC_SHOW))

# ============================== 单个慢度面板
def draw_panel(ax, bm, clim, fs=None, show_head=True, show_title=True):
    # ★ 2026-10-15: fs = 字号字典 / show_head = 是否画右上角"表头";默认 = 原值原样,
    #   所以不带参数调用('final' 面板)出来的图与改动前逐字节一致.
    # ★ 2026-10-15: show_title=False 时不画面板标题(组合图里用户要删 'S5_T_win_500')
    fs = dict(FS_ORIG) if fs is None else fs
    x, y, B = bm['x'], bm['y'], bm['B']
    smax = max(abs(x).max(), abs(y).max())
    dx = x[1] - x[0]; dy = abs(y[1] - y[0])
    # 低于色标下限的网格 -> 透明(论文版式:低值区为白底),让下面的参考网格露出来
    Bp = np.ma.masked_less(B, clim[0]) if MASK_BELOW else B
    im = ax.imshow(Bp, origin='upper', cmap=CMAP, vmin=clim[0], vmax=clim[1],
                   extent=[x[0] - dx / 2, x[-1] + dx / 2, y[-1] - dy / 2, y[0] + dy / 2],
                   interpolation='nearest', aspect='equal', rasterized=True, zorder=2)
    # 参考网格:画在**数据慢度峰下面**(zorder 1 < 数据 2)——峰值区不留网格线,
    # 只在低值(透明)区露出;颜色由白改深灰,因为底色变白后白线不可见.
    ZG = 1 if GRID_BELOW else 3
    th = np.linspace(0, 2 * np.pi, 361)
    for r in np.arange(RING_STEP, smax + 1e-9, RING_STEP):
        ax.plot(r * np.sin(th), r * np.cos(th), ls=(0, (4, 3)), lw=0.5, color='0.55', alpha=0.9, zorder=ZG)
    for a in np.arange(0, 360, SPOKES_DEG):
        ar = math.radians(a)
        ax.plot([0, smax * math.sin(ar)], [0, smax * math.cos(ar)],
                ls=(0, (2, 4)), lw=0.4, color='0.65', alpha=0.9, zorder=ZG)
    T = THEO[bm['group']][bm['tbase']]
    ar = math.radians(T['baz'])
    # 唯一的方向基准线:陆段走时场梯度方位 baz_pred_land(预测慢度点就挂在这条线上)
    ax.plot([0, smax * math.sin(ar)], [0, smax * math.cos(ar)], color='k', lw=1.0, zorder=5)
    if SHOW_REF_BAZ:   # 真实大圆 BAZ 灰虚线：陆地计时图上不画（用户 2026-10-08 定）
        ar2 = math.radians(T['baz_ref'])
        ax.plot([0, smax * math.sin(ar2)], [0, smax * math.cos(ar2)], color='0.4', lw=0.8, ls='--', zorder=5)
    # 预测慢度绿十字(由 TauP 射线参数算出):降饱和 + 缩小 + 更透明
    if T['u'] <= smax * 1.02:
        ax.plot([T['u'] * math.sin(ar)], [T['u'] * math.cos(ar)],
                marker='+', ms=CROSS_MS, mew=CROSS_MEW, color=CROSS_COLOR, alpha=CROSS_ALPHA, zorder=6)
    iy, ix = np.unravel_index(np.argmax(B), B.shape)
    up = float(np.hypot(x[ix], y[iy])); bazp = float(np.degrees(np.arctan2(x[ix], y[iy])) % 360)
    prom = float(B.max() - np.median(B))
    edge = bool((abs(x[ix]) >= smax - 1.5 * dx) or (abs(y[iy]) >= smax - 1.5 * dy))
    intmax = bool(B[iy, ix] >= B[max(iy - 1, 0):iy + 2, max(ix - 1, 0):ix + 2].max())
    # 2026-10-12 用户: 峰值红圈去掉(峰值定位靠左下角注记 + 绿色预测十字)
    # 2026-10-12 用户: 图内注记只留实测峰, prom 移出图面(仍打印在控制台与总表)
    txt = f'peak {up:.1f} s/deg, BAZ {bazp:.1f} deg'
    if edge or not intmax: txt += '\nPEAK ON GRID EDGE - NOT USABLE'
    ax.text(0.03, 0.03, txt, transform=ax.transAxes, fontsize=fs['annot'], va='bottom', ha='left',
            zorder=8, bbox=dict(fc='w', ec='none', alpha=0.72, pad=1.2))
    # 2026-10-12 用户: 表头只留 分量 + 时窗(去掉计时口径 land/abs 与 nf)
    # ★ 2026-10-15 用户: 组合图里**取消表头** -> show_head=False
    if show_head:
        ax.text(0.97, 0.97,
                f"{bm['comp']}\n{bm['win'][0]:g}..{bm['win'][1]:g} s",
                transform=ax.transAxes, fontsize=fs['head'], va='top', ha='right', zorder=8,
                bbox=dict(fc='w', ec='none', alpha=0.65, pad=1.0))
    ax.set_xlim(-smax, smax); ax.set_ylim(-smax, smax)
    tick = RING_STEP if smax <= 40 else 20
    lim = math.floor(smax / tick) * tick
    ax.set_xticks(np.arange(-lim, lim + tick * 0.5, tick))
    ax.set_yticks(np.arange(-lim, lim + tick * 0.5, tick))
    ax.set_xlabel('E/W slowness (s/deg)', fontsize=fs['axlabel'])
    ax.set_ylabel('N/S slowness (s/deg)', fontsize=fs['axlabel'])
    ax.tick_params(labelsize=fs['tick'], direction='in', top=True, right=True, width=0.6, length=2.5)
    for s in ax.spines.values(): s.set_linewidth(0.6)
    # 标题必须短(面板 ~2.4 in 宽,长标题会压住 y 刻度标签/出框)
    if show_title:
        ax.set_title(TAG_DISPLAY.get(bm['tag'], bm['tag']), fontsize=fs['title'], pad=2.5)
    return im, dict(tag=bm['tag'], smax=smax, u=up, baz=bazp, prom=prom, edge=edge, intmax=intmax,
                    nfreq=bm['nfreq'], tbase=bm['tbase'], comp=bm['comp'],
                    clim=clim, frac=float((B >= clim[0]).mean()), q10=q10(B))

# ============================== 组图
def fig_maps(outname, layout, clim_mode='paper'):
    cells, nr, nc = layout['cells'], layout['nr'], layout['nc']
    pool = []
    for cell in cells:
        grp, tbase, comp, win = cell
        p = os.path.join(layout.get('beams', BEAMS), f'beam_{grp}_{tbase}_{comp}_{win}.txt')
        pool.append(read_beam(p) if os.path.exists(p) else None)
    if clim_mode == 'paper':
        clim = CLIM_FIXED
    else:
        lo = float(np.median([q10(b['B']) for b in pool if b is not None]))
        clim = (float(np.floor(lo)) if clim_mode == 'int' else lo, 0.0)
    fig, axes = plt.subplots(nr, nc, figsize=(2.42 * nc + 0.85, 2.42 * nr + 0.55), squeeze=False)
    # 边距默认按"横向多格"标定(右留 10.5% 给色标+色标标注);单面板图幅窄,必须自带一套,
    # 否则色标标注,x 轴标注会出画布(layout['adjust'] 覆盖)
    fig.subplots_adjust(**layout.get('adjust', dict(
        left=0.075, right=0.895, top=0.895, bottom=0.085, wspace=0.32, hspace=0.34)))
    stats, im = [], None
    for k, cell in enumerate(cells):
        i, j = divmod(k, nc)
        ax = axes[i][j]
        bm = pool[k]
        if bm is None:
            ax.text(.5, .5, f'missing\n{cell}', ha='center', va='center', fontsize=5.5)
            ax.set_xticks([]); ax.set_yticks([]); continue
        im, st = draw_panel(ax, bm, clim)
        stats.append(st)
    # 2026-10-12 用户: 色标注释精简 -> 只留数值区间(档位由文件名区分)
    lab = {'paper': '[-0.7, 0]', 'int': f'[{clim[0]:g}, 0]',
           'auto': f'[{clim[0]:.2f}, 0]'}[clim_mode]
    cb = fig.colorbar(im, ax=axes.ravel().tolist(), fraction=0.020, pad=0.012)
    # 刻度交给 matplotlib 自动(用户 2026-09-29:不强制论文的 0.2 间距);但自动刻度可能带出
    # 色标下限之外的刻度(CLim [-2.52,0] 时给 -3.0,标签会挂在色标外)-> 只保留范围内的
    _lo, _hi = clim
    cb.set_ticks([t for t in cb.get_ticks() if _lo - 1e-9 <= t <= _hi + 1e-9])
    cb.set_label('beam (dB)', fontsize=6.5)   # 2026-10-12 用户: 色标注释只留量纲(去掉 CLim 与 "peak 0")
    cb.ax.tick_params(labelsize=6, width=0.6); cb.outline.set_linewidth(0.6)
    os.makedirs(TMP, exist_ok=True)
    figdir = layout.get('figs', FIGS)
    os.makedirs(figdir, exist_ok=True)
    outp = os.path.join(TMP, outname)
    fig.savefig(outp, dpi=DPI); shutil.move(outp, os.path.join(figdir, outname))
    plt.close(fig)
    print(f'\n[图] {os.path.join(figdir, outname)}   CLim {lab}')
    print(f'{"tag":26s}{"tbase":>6s}{"comp":>5s}{"nf":>4s}{"smax":>6s}{"|u|":>8s}{"BAZ":>8s}'
          f'{"prom":>7s}{"|u|/smax":>9s}{"q10":>7s}{"色标内占比":>11s}  可用')
    for s in stats:
        ok = 'no  <-- 顶网格' if (s['edge'] or not s['intmax']) else 'yes'
        print(f'{s["tag"]:26s}{s["tbase"]:>6s}{s["comp"]:>5s}{s["nfreq"]:>4d}{s["smax"]:6g}'
              f'{s["u"]:8.2f}{s["baz"]:8.2f}{s["prom"]:7.2f}{s["u"]/s["smax"]:9.2f}'
              f'{s["q10"]:7.2f}{s["frac"]:11.3f}  {ok}')
    return stats

# fig_land_combined() 已退役 (2026-10-10): 它的用途是把各窗的慢度峰标在同一张底图上,
# S5 收敛为一档 w500b 后只剩一个峰, 该图失去意义. 原图 + 改动前的本脚本副本见
#   3_fk_results/_superseded/2026-10-10_S5_converge_w500b/



# ============================== ★ 2026-10-15 组合图左面板:选定台站分布图
def _stations_rows():
    """读 1_station_distribution/stations.csv（头 3 行是 # 注释；一律按列名取）"""
    path = os.path.join(os.path.dirname(FKDIR), '1_station_distribution', 'stations.csv')
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    with open(path) as f:
        return list(csv.DictReader(l for l in f if not l.startswith('#')))


def _group_members(g):
    """选定台站名单：唯一口径来源 = 1_processed_data/subarray_geometry.csv 的 stations 列"""
    with open(os.path.join(PARAM, 'subarray_geometry.csv')) as f:
        for r in csv.DictReader(f):
            if r['group'] == g:
                return r['stations'].split()
    raise KeyError(f'subarray_geometry.csv 里没有组 {g}')


def draw_station_panel(ax, fs, region, sel):
    """左面板 = 选定台站分布图（2026-10-15）
       陆地灰填充 + 0 m 海岸线 + -1000 m 水深虚线 + 未选中台小灰三角
       + 选定台按 STA_COLOR_KEY 着色的大三角(带台名) + 震中红星(在范围内才画)
       返回 (scatter, vmin, vmax, 台名 Text 列表)"""
    import pygmt
    rows = _stations_rows()
    g = pygmt.datasets.load_earth_relief(resolution=MAP_RELIEF_RES, region=region)
    dec = max(1, int(MAP_DECIMATE))
    LO, LA, Z = g.lon.values[::dec], g.lat.values[::dec], g.values[::dec, ::dec]
    ax.contourf(LO, LA, Z, levels=[0, 1e4], colors=['#ededed'], zorder=1)
    ax.contour(LO, LA, Z, levels=[0], colors='0.30', linewidths=0.45, zorder=2)
    ax.contour(LO, LA, Z, levels=[ISO_LEVEL_MAP], colors='0.45', linewidths=0.40,
               linestyles='dashed', zorder=2)   # contour 的 linestyles 不接 dash 元组
    oth = [r for r in rows if r['sta'] not in sel]
    ax.scatter([float(r['lon']) for r in oth], [float(r['lat']) for r in oth], marker='^',
               s=MAP_MARK_SIZE, c=MAP_OTH_COLOR, linewidths=0, zorder=3)
    selr = [r for r in rows if r['sta'] in sel]
    ax.scatter([float(r['lon']) for r in selr], [float(r['lat']) for r in selr], marker='^',
               s=MAP_MARK_SIZE, c=MAP_SEL_COLOR, linewidths=0, zorder=4)
    # 台名:用户 2026-10-15「不需要标注选择的台站名字」-> 默认不画(开关留着)
    txts = []
    if MAP_SHOW_NAMES:
        for k, r in enumerate(sorted(selr, key=lambda x: float(x['lon']))):
            down = (k % 2 == 0)
            txts.append(ax.annotate(
                r['sta'], (float(r['lon']), float(r['lat'])), textcoords='offset points',
                xytext=(0, -STA_LABEL_DY if down else STA_LABEL_DY),
                ha='center', va=('top' if down else 'bottom'),
                fontsize=STA_FONT, color='black', zorder=7))
    if region[0] < EVLO < region[1] and region[2] < EVLA < region[3]:
        ax.plot([EVLO], [EVLA], marker='*', ms=11, mfc='red', mec='black', mew=0.4,
                ls='none', zorder=6)
        if MAP_SHOW_EPI_TEXT:
            ax.annotate(MAP_EPI_TEXT, (EVLO, EVLA), textcoords='offset points', xytext=(-4, -5),
                        ha='right', va='top', fontsize=STA_FONT, color='black', zorder=7)
    if MAP_LEGEND:
        from matplotlib.lines import Line2D
        h = [Line2D([], [], marker='^', ls='none', ms=4.5, mfc=MAP_OTH_COLOR, mec='none',
                    label=MAP_OTH_TEXT),
             Line2D([], [], marker='^', ls='none', ms=4.5, mfc=MAP_SEL_COLOR, mec='none',
                    label=MAP_SEL_TEXT.format(g=MAP_GROUP)),
             Line2D([], [], ls=(0, (5, 3)), color='0.45', lw=0.9, label=MAP_ISO_TEXT)]
        lg = ax.legend(handles=h, loc=MAP_LEGEND_LOC, fontsize=STA_FONT - 0.5, frameon=True,
                       framealpha=1.0, borderpad=0.30, handlelength=1.7,
                       handletextpad=0.5, labelspacing=0.28)
        lg.get_frame().set_linewidth(0.35); lg.get_frame().set_edgecolor('black')
        lg.set_zorder(9)
    ax.set_xlim(region[0], region[1]); ax.set_ylim(region[2], region[3])
    ax.set_aspect(1.0 / math.cos(math.radians(0.5 * (region[2] + region[3]))))
    ax.set_xticks(np.arange(math.ceil(region[0] / 5.0) * 5, region[1] + 1e-9, 5))
    ax.set_yticks(np.arange(math.ceil(region[2] / 5.0) * 5, region[3] + 1e-9, 5))
    ax.set_xlabel('Longitude', fontsize=fs['axlabel'])
    ax.set_ylabel('Latitude', fontsize=fs['axlabel'])
    ax.tick_params(labelsize=fs['tick'], direction='in', top=True, right=True,
                   width=0.6, length=2.5)
    for sp in ax.spines.values():
        sp.set_linewidth(0.6)
    return txts


def fig_composite(outname, layout, clim_mode='paper', fs=None, show_head=None):
    """★ 2026-10-15 组合图：左 = 选定台站分布图 | 右 = 慢度图（两块等高）
       版面用 cm 精确摆（不用 subplots）：左色标在最外、右色标在最右。"""
    fs = dict(FS_BIG) if fs is None else fs
    if show_head is None:
        show_head = SHOW_HEAD
    grp, tbase, comp, win = layout['cells'][0]
    p = os.path.join(layout.get('beams', BEAMS), f'beam_{grp}_{tbase}_{comp}_{win}.txt')
    bm = read_beam(p)
    if clim_mode == 'paper':
        clim = CLIM_FIXED
    else:
        lo = q10(bm['B'])
        clim = (float(np.floor(lo)) if clim_mode == 'int' else lo, 0.0)
    sel = _group_members(MAP_GROUP)
    R = MAP_REGION
    S = COMPOSE_PANEL_CM
    Wmap = S * (R[1] - R[0]) * math.cos(math.radians(0.5 * (R[2] + R[3]))) / (R[3] - R[2])
    H = S + COMPOSE_TOP_CM + COMPOSE_BOTTOM_CM
    W = (COMPOSE_LEFT_CM + Wmap + COMPOSE_MID_CM + S + 0.12 + COMPOSE_CBAR_W
         + COMPOSE_RCB_PAD_CM + COMPOSE_RIGHT_CM)   # ★ 左图无 SNR 色标，不再占宽
    fig = plt.figure(figsize=(W / 2.54, H / 2.54))
    yb = COMPOSE_BOTTOM_CM

    def rc(x0, w, h, y0):
        return [x0 / W, y0 / H, w / W, h / H]

    x = COMPOSE_LEFT_CM
    ax_map = fig.add_axes(rc(x, Wmap, S, yb))
    x += Wmap + COMPOSE_MID_CM
    ax_fk = fig.add_axes(rc(x, S, S, yb))
    ax_cbr = fig.add_axes(rc(x + S + 0.12, COMPOSE_CBAR_W, S * 0.75, yb + S * 0.125))

    txts = draw_station_panel(ax_map, fs, R, sel)
    im, st = draw_panel(ax_fk, bm, clim, fs=fs, show_head=show_head,
                        show_title=SHOW_PANEL_TITLE)

    # ---- 右图色标(beam dB;★ 刻度每 0.2);左图 2026-10-15 第二轮已取消 SNR 色标 ----
    cbr = fig.colorbar(im, cax=ax_cbr)
    lo_, hi_ = clim
    if CB_BEAM_STEP:
        k0 = math.ceil((lo_ - CB_BEAM_ANCHOR) / CB_BEAM_STEP - 1e-9)
        k1 = math.floor((hi_ - CB_BEAM_ANCHOR) / CB_BEAM_STEP + 1e-9)
        tk = [CB_BEAM_ANCHOR + k * CB_BEAM_STEP for k in range(k0, k1 + 1)]
    else:
        tk = list(cbr.get_ticks())
    cbr.set_ticks([t for t in tk if lo_ - 1e-9 <= t <= hi_ + 1e-9])
    cbr.set_label('beam (dB)', fontsize=fs['cbar'], labelpad=1.2)
    cbr.ax.tick_params(labelsize=fs['tick'], width=0.6); cbr.outline.set_linewidth(0.6)

    # ---- 台名互压自检:压了就翻到三角上方 ----
    fig.canvas.draw()
    rnd = fig.canvas.get_renderer()
    nfix = 0
    for i in range(len(txts)):
        for j in range(i + 1, len(txts)):
            bi = txts[i].get_window_extent(renderer=rnd)
            bj = txts[j].get_window_extent(renderer=rnd)
            if bj.overlaps(bi):
                txts[j].set_position((0, STA_LABEL_DY)); txts[j].set_va('bottom')
                fig.canvas.draw(); nfix += 1
    fig.canvas.draw()
    box = []
    for t in txts:
        box.append(tuple(round(v, 1) for v in t.get_window_extent(renderer=rnd).bounds))
    print(f'[组合图] 左图台名: {len(txts)} 个 (MAP_SHOW_NAMES={MAP_SHOW_NAMES}), 互压自动翻转 {nfix} 次')
    print(f'[组合图] 画幅 {W:.2f} x {H:.2f} cm ({W/2.54*DPI:.0f} x {H/2.54*DPI:.0f} px @ {DPI} dpi)'
          f' | 左图 {Wmap:.2f} cm + 间隔 {COMPOSE_MID_CM} + 右面板 {S} cm')
    print(f"[组合图] 右色标刻度(每 {CB_BEAM_STEP} dB): {[round(t,3) for t in cbr.get_ticks()]}")
    print(f"[组合图] 左图台站: 选定红 {len(_group_members(MAP_GROUP))} 个, 其余黑 "
          f"{len(_stations_rows()) - len(_group_members(MAP_GROUP))} 个, 统一大小 {MAP_MARK_SIZE} pt^2")

    os.makedirs(TMP, exist_ok=True)
    figdir = layout.get('figs', FIGS); os.makedirs(figdir, exist_ok=True)
    outp = os.path.join(TMP, outname)
    fig.savefig(outp, dpi=DPI); shutil.move(outp, os.path.join(figdir, outname))
    plt.close(fig)
    print(f'\n[图] {os.path.join(figdir, outname)}')
    return st


def load_theory_extra(path):
    """把额外的子阵几何表并进 THEO —— 试跑组退役后 subarray_geometry.csv 里不再有它们，
    用试跑文件夹里的快照 (subarray_geometry.trial.csv) 仍能复现试跑图。返回并入的行数。"""
    if not os.path.exists(path):
        return 0
    n = 0
    with open(path) as f:
        for g in csv.DictReader(f):
            THEO[g['group']] = {
                'abs':  dict(baz=float(g['baz_gc_mean']), baz_ref=float(g['baz_pred_abs_ts']),
                             u=float(g['u_pred_abs_ts_eq1'])),
                'land': dict(baz=float(g['baz_pred_land']), baz_ref=float(g['baz_gc_mean']),
                             u=float(g['u_pred_land_ts']))}
            n += 1
    print(f'[试跑] 并入子阵几何快照 {path}（{n} 行）')
    return n


if __name__ == '__main__':
    # ★ 2026-10-10 取消 C6/N5 后: 盘上只剩 S5 一个子阵 -> 版面只剩 0 号主图 'final'
    # ★ 2026-10-14 增加 'trials'(试跑组 K6/K6b,独立子文件夹;不进 'all',必须显式指定)
    VALID = ('final', 'trials', 'station', 'all')
    MODE = CFG.get('MODE') or os.environ.get('PLOT_MODE') or (sys.argv[1] if len(sys.argv) > 1 else 'all')
    if MODE not in VALID:
        # 容忍外部工具(runpy 自查脚本 check_fig_text_overlap.py 会把脚本路径当 argv[1] 带进来)
        MODE = 'all'
    keys = ['trials'] if MODE == 'trials' else [k for k in ('final',) if MODE in (k, 'all')]
    if MODE == 'trials':
        load_theory_extra(os.path.join(TRIAL_FIGS, 'subarray_geometry.trial.csv'))
    _suf = '' if FIG_GROUP == 'S5' else f'_{FIG_GROUP}'      # S4 对照图带后缀
    if MODE == 'station':
        # ★ 2026-10-15 组合图(左: 选定台站分布图 | 右: 慢度图);只出论文口径那一档
        fig_composite(COMPOSE_NAME.replace('.png', f'{_suf}.png'), LAYOUTS['final'], 'paper')
        print('DONE_PLOT')
        sys.exit(0)
    NAME = {'final': f'fig_fkmap_final{_suf}.png',
            'trials': 'fig_fkmap_trials_K6_K6b.png'}
    # 色标三档:主名 = 论文口径(暂定);另存 int / auto 对照
    plans = [(NAME[k], k, 'paper') for k in keys]
    plans += [(NAME[k].replace('.png', '_clim_int.png'), k, 'int') for k in keys]
    plans += [(NAME[k].replace('.png', '_clim_auto.png'), k, 'auto') for k in keys]
    plans = [p for p in plans if p[2] in CFG.get('CLIM_MODES', ('paper','int','auto'))]
    for outname, key, cm in plans:
        fig_maps(outname, LAYOUTS[key], cm)
    # (2026-10-10 退役:'groups' 三联图 与 'c6w500'/'c6w1000' 两张 C6 单组图;
    #   版面定义与产物见 _superseded/2026-10-10_cancel_C6_N5/)
    print('DONE_PLOT')
