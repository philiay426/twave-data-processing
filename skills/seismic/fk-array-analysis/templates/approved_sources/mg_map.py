import json, os
CFG = json.load(open(os.environ["FK_JOB_JSON"]))
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
步骤 00 配套图 —— S5 子阵分布图（PyGMT 双面板，照 `fig_G1_fk_schematic.png` 的版式）

产物（与本脚本同目录）
    fig_subarray_map.png   左：区域图（灰白大陆 + 全 25 台灰三角 + S5 红三角 + 震源机制沙滩球
                                 + 红色大圆虚线 + ★ -1000 m 水深等深线 + ★ 大圆中点处标 BAZ）
                           右：S5 局部放大（台站名标在三角正下方 + 同一条大圆靠近质心的一段）

几何口径（务必知道）
  · 左下角图例 = **-1000 m 水深虚线**（白底小框，位置/文字见 ★ 参数区 ISO_LEGEND*）
  · 红色虚线 = **震中 → S5 质心 的真实大圆**（geographiclib InverseLine，直接用经纬度算），
    **不是**等方位角直线：沿线方位角会变（震中端 337.x° → 台阵端 327.x° 附近），
    「来向 BAZ」= 该点方位角 + 180 ⇒ 台阵端 = 质心处来向（脚本打印，与 25 台/5 台真实大圆
    BAZ 的均值对照）。与 stations.csv 的 baz 列无关（纯几何；该列已知偏西 ~11°）。
  · 震源机制：USGS comcat `us_b000j5ki_mwc`（beachball-source = us_gcmt，Mw 6.2，
    2013-08-17T16:32:35Z，质心 -34.91/54.14，深度 12 km）NP1 = 93/87/-5。
    ⚠ 本项目一直用的震中是 stations.csv 头部写的 -34.887/54.128（Mw 6.2, depth 10.9 km），
      沙滩球就画在该位置；两个位置差 3 km，图上不可辨。
  · 等深线来自 GMT 远程数据集 @earth_relief_*（本地 ~/.gmt/server 已缓存本区瓦片，可离线跑）。

★★★ 改图只改下面「参数区」，画图代码不用动 ★★★
运行：python 2_station_groups/plot_subarray_map.py
"""
import os
import csv
import io
import math
import sys
import numpy as np
from geographiclib.geodesic import Geodesic

HERE = CFG['HERE']
FKDIR = CFG['FKDIR']
DATA  = os.path.join(FKDIR, '1_processed_data')   # 处理过的数据 + 全部表格/日志
if 'DATA' in CFG: DATA = CFG['DATA']
GROUPS= os.path.join(FKDIR, '2_station_groups')   # 台站分布图 / 选组 / 波形处理对比
if 'GROUPS' in CFG: GROUPS = CFG['GROUPS']
RES   = os.path.join(FKDIR, '3_fk_results')       # F-K 图 + 引擎与出图脚本 + 波束数据
if 'RES' in CFG: RES = CFG['RES']
EV = CFG['EV']
sys.path.insert(0, RES)                           # _pubstyle.py 在 3_fk_results/ 下
try:
    from _pubstyle import apply_pub_style
    apply_pub_style()
except Exception as e:                            # pragma: no cover
    print(f'⚠ 未加载 _pubstyle（{e}），使用 pygmt 默认样式')

import pygmt                                    # noqa: E402
from obspy.geodetics import gps2dist_azimuth    # noqa: E402

# ============================== ★ 参数区 ==============================
# ---- 输出 ----
OUT_NAME = CFG['OUT_NAME']
OUT_DPI  = 600
if 'OUT_DPI' in CFG: OUT_DPI = CFG['OUT_DPI']
SAVE_PNG, SAVE_PDF = True, False

# ---- 台站与事件 ----
CSV = f'{EV}/process_flow/1_station_distribution/stations.csv'   # 读 lon/lat（一律按列名）
if 'CSV' in CFG: CSV = CFG['CSV']
PARAM = os.path.join(DATA, 'subarray_geometry.csv')  # 子阵名单（唯一口径来源）
if 'PARAM' in CFG: PARAM = CFG['PARAM']
EVLA, EVLO = float(CFG.get('EVLA', -34.887)), float(CFG.get('EVLO', 54.128))
EV_DEPTH_KM = 10.9
if 'EV_DEPTH_KM' in CFG: EV_DEPTH_KM = CFG['EV_DEPTH_KM']
EV_TEXT = 'Epicenter\n2013-08-17  Mw 6.2'
if 'EV_TEXT' in CFG: EV_TEXT = CFG['EV_TEXT']

# ---- 震源机制解沙滩球(USGS comcat us_b000j5ki_mwc / us_gcmt)----
MECA_NP = CFG['MECA_NP']
MECA_MW = CFG['MECA_MW']
MECA_SCALE = '0.6c'
if 'MECA_SCALE' in CFG: MECA_SCALE = CFG['MECA_SCALE']
MECA_CONVENTION = 'aki'
if 'MECA_CONVENTION' in CFG: MECA_CONVENTION = CFG['MECA_CONVENTION']
MECA_PEN = '0.4p,black'
if 'MECA_PEN' in CFG: MECA_PEN = CFG['MECA_PEN']
# ⚠ pygmt 要求 spec 是 numpy 数组:传 Python list 会「静默不画」

# ---- 图幅 / 投影(cm)----
PROJ_L, REG_L = 'M9.8c', [38.0, 62.0, -43.0, -10.0]      # 左图 LON_MIN/LON_MAX/LAT_MIN/LAT_MAX
PROJ_R, REG_R = 'M9.4c', [43.85, 48.65, -25.95, -22.10]   # 原默认放大范围
REG_L = CFG.get('REG_L', REG_L)
REG_R = CFG.get('REG_R', REG_R)
# ⚠ 纬度下界要留出台站名的位置(CPSM 在 −25.536,标签在三角正下方 −0.075°),
#   否则标签会被底框切掉(2026-09-28 视觉核查实测:−25.60 时 CPSM 被切断)
XSHIFT_R   = '11.2c'                             # 右图相对左图的横向平移（要动版面改这个）
if 'XSHIFT_R' in CFG: XSHIFT_R = CFG['XSHIFT_R']
COAST_RES  = 'h'
if 'COAST_RES' in CFG: COAST_RES = CFG['COAST_RES']
LAND_FILL, WATER_FILL = 'gray92', 'white'
SHORE_PEN  = '0.35p,gray25'
if 'SHORE_PEN' in CFG: SHORE_PEN = CFG['SHORE_PEN']
BORDER_PEN = '1/0.25p,gray60'
if 'BORDER_PEN' in CFG: BORDER_PEN = CFG['BORDER_PEN']
FRAME_L = ['xa5f2.5+lLongitude', 'ya5f2.5+lLatitude', 'WSne']
if 'FRAME_L' in CFG: FRAME_L = CFG['FRAME_L']
FRAME_R = ['xa1f0.5+lLongitude', 'ya1f0.5+lLatitude', 'WSne']
if 'FRAME_R' in CFG: FRAME_R = CFG['FRAME_R']

# ---- 符号与配色(多子阵:每个子阵一个颜色;被剔除的 5 台用空心三角另标)----
SUB_COLORS = {'S5': 'red3', 'C7': 'blue3', 'C6': 'blue3', 'W5': 'orange3', 'N5': 'darkgreen'}
if 'SUB_COLORS' in CFG: SUB_COLORS = CFG['SUB_COLORS']
COLOR_NAME = {'S5': 'red', 'C7': 'blue', 'C6': 'blue', 'W5': 'orange', 'N5': 'darkgreen'}   # 文字框里用的可读名
if 'COLOR_NAME' in CFG: COLOR_NAME = CFG['COLOR_NAME']
#   ★ 中部现在只出 C7(蓝);C6/W5 的配色保留着,万一以后单独出图不会串色
C_OTH, C_LINE = 'gray55', 'red3'
C_EXCL = 'gray70'
if 'C_EXCL' in CFG: C_EXCL = CFG['C_EXCL']
T_SUB, T_OTH, T_EXCL = 0.34, 0.22, 0.20
if 'T_EXCL' in CFG: T_EXCL = CFG['T_EXCL']
T_SUB_R = 0.52
if 'T_SUB_R' in CFG: T_SUB_R = CFG['T_SUB_R']
PEN_SUB, PEN_OTH = '0.3p,black', '0.2p,gray30'
PEN_EXCL = '0.25p,gray50'
if 'PEN_EXCL' in CFG: PEN_EXCL = CFG['PEN_EXCL']

# ---- 理论传播线(左图整条 + 右图台阵附近一段)----
DRAW_LINE = False       # ★ 用户 2026-10-08：去掉"震中→质心 的大圆虚线"（论文图里没有这个元素，是我们自己加的）
if 'DRAW_LINE' in CFG: DRAW_LINE = CFG['DRAW_LINE']
LINE_PEN  = f'1.2p,{C_LINE},-'
if 'LINE_PEN' in CFG: LINE_PEN = CFG['LINE_PEN']
LINE_NPTS = 300
if 'LINE_NPTS' in CFG: LINE_NPTS = CFG['LINE_NPTS']

# ---- -1000 m 水深等深线(虚线)----
DRAW_ISOBATH = True
DRAW_ISOBATH = CFG['DRAW_ISOBATH']
ISO_LEVEL    = [-1000]
if 'ISO_LEVEL' in CFG: ISO_LEVEL = CFG['ISO_LEVEL']
ISO_PEN      = '0.7p,black,--'
if 'ISO_PEN' in CFG: ISO_PEN = CFG['ISO_PEN']
# ★ 等深线标注(用户 2026-09-29 要求:-1000 m 那条虚线要标出来)
ISO_ANNOT      = False         # 沿线数字标注（默认关：用户 2026-09-29 定"不用这么麻烦，加图例就行"）；
if 'ISO_ANNOT' in CFG: ISO_ANNOT = CFG['ISO_ANNOT']
                               #   True = 沿线标纯数字 -1000(疏密见下面 ISO_ANNOT_MODE)
ISO_ANNOT_MODE = 'd4c'         # ★ GMT -S 标注放置写法（实测三种）：
if 'ISO_ANNOT_MODE' in CFG: ISO_ANNOT_MODE = CFG['ISO_ANNOT_MODE']
                               #   'd4c' = 沿线每 4 cm 一个 → 左图 11 个 / 右图 2 个(默认,疏密合适)
                               #   'n2+f6p,Helvetica-Bold,black' = 每条(段)线 2 个且**可指定字体**,
                               #        但左图会到 234 个标注(太密)
                               #   'n' = 不标注
# ⚠ 实测(pygmt 0.19 / GMT)三条:
#   ① 标注文字只能是纯数字(本图 "-1000");`+u m` 加单位,把 -A 写成间隔式均不生效;
#      要写"水深 1000 m"这类整句话只能自己 fig.text 放文字.
#   ② 'd' 距离模式**不能**接 `+f` 字体修饰(GMT 报 'not a valid number' 并回退到默认字号);
#      `pygmt.config(FONT_ANNOT_PRIMARY=...)` 对等深线标注**无效**(实测 4p/6p/16p 墨迹完全相同)
#      ⇒ 只有 'n' 模式能用 `+f` 控字号.默认取稀疏的 'd4c',字号用 GMT 默认.
#   ③ 开了 -A 后被标注的那条线默认会变实线 ⇒ 下面 pen 里同时给 a(标注线)/c(普通线) 两种虚线笔.
ISO_GRID_L   = '@earth_relief_01m'
ISO_GRID_L = CFG['ISO_GRID_L']
ISO_GRID_R   = '@earth_relief_15s'
ISO_GRID_R = CFG['ISO_GRID_R']

# ---- 右图:大圆靠近质心的一段 ----
DRAW_SEG_R  = True
if 'DRAW_SEG_R' in CFG: DRAW_SEG_R = CFG['DRAW_SEG_R']
ARR_TAIL_KM = 420e3                              # 线段起点 = 质心往回退这么远（沿线）
if 'ARR_TAIL_KM' in CFG: ARR_TAIL_KM = CFG['ARR_TAIL_KM']
ARR_EXT_KM  = 120e3                              # 外推上限（超过质心一点）
if 'ARR_EXT_KM' in CFG: ARR_EXT_KM = CFG['ARR_EXT_KM']
ARR_NPTS    = 200
if 'ARR_NPTS' in CFG: ARR_NPTS = CFG['ARR_NPTS']

# ---- 文字 ----
FONT_STA = '7.5p,Helvetica-Bold,black'
if 'FONT_STA' in CFG: FONT_STA = CFG['FONT_STA']
STA_LABEL_DLAT = -0.075                          # 台站名相对三角的纬度偏移（负 = 放到正下方）
if 'STA_LABEL_DLAT' in CFG: STA_LABEL_DLAT = CFG['STA_LABEL_DLAT']
BOX_PEN, BOX_FILL = '0.3p,gray45', 'white@20'
# 图例框用**不透明**白底:半透明时底下的等深线会透出来,看着像"图例与线重叠"(2026-10-08 用户报)
LEGEND_BOX_FILL = 'white'
if 'LEGEND_BOX_FILL' in CFG: LEGEND_BOX_FILL = CFG['LEGEND_BOX_FILL']
# ---- 震中(地震信息)文字:**放震源左下方,不要框,改用白色描边**(用户 2026-09-29)----
TXT1 = EV_TEXT
if 'TXT1' in CFG: TXT1 = CFG['TXT1']
EPI_DXY  = (-1.2, -1.1)          # 相对震源 (EVLO, EVLA) 的偏移（度；负 = 左 / 下）
if 'EPI_DXY' in CFG: EPI_DXY = CFG['EPI_DXY']
                                 #   2026-09-29 逐像素实测(文字包围盒 vs 沙滩球包围盒):
                                 #   (-1.2,-1.1) ⇒ 水平/垂直间隙各 ~0.15 cm;改到 (-0.8,-0.8) 就贴上沙滩球
EPI_JUST = 'RT'                  # 文字块**右上角**对准锚点 ⇒ 整块落在震源左下方
if 'EPI_JUST' in CFG: EPI_JUST = CFG['EPI_JUST']
EPI_BOX  = False                 # 不要方框（用户明确）
if 'EPI_BOX' in CFG: EPI_BOX = CFG['EPI_BOX']
EPI_FONT = '9.5p,Helvetica-Bold'          # 震中文字 字号/字体（颜色由下面两遍分别给）
if 'EPI_FONT' in CFG: EPI_FONT = CFG['EPI_FONT']
                                          # ⚠ 本行在 FONT_TXT2 之前定义,故写字面量,不引用别处的常量
# ⚠ GMT 没有"更粗的字重",加粗只能靠**给字再加一圈同色描边**(字体后接 =<pen>,GMT pstext 官方写法).
#   实测(9.5p Helvetica-Bold,白底全图暗墨迹):纯粗体 64901 → 单遍"白描边 0.6p" **60140(−7.3%,白描边把笔画啃瘦了)**
#   → 加黑描边 0.3p 67411(+3.9%)/ 0.5p 68413(+5.4%).⇒ 采用"两遍画":先白衬底再压加粗黑字:
#   实测(**真图尺度** 600dpi/9.8c 投影,9.5p 字,同一锚点与 justify):
#     纯粗体无描边 25656 → 旧版"单遍白描边0.6p" **9694(−62%!白描边把字啃掉大半,这就是看着不够粗的原因)**
#     → 两遍 白衬底1.0+黑描边 0.15p = 29925(+17%) / **0.25p = 32571(+27%)** / 0.5p = 38013(+48%,偏糊)
EPI_HALO = '1.0p,white'          # ① 白色衬底：先画"白色 + 白描边"的字（给黑字留白圈；必须比②粗）
if 'EPI_HALO' in CFG: EPI_HALO = CFG['EPI_HALO']
EPI_BOLD = '0.25p,black'         # ② 黑字再加黑描边 = 视觉加粗（取 +27% 那档；改 0.15p 更含蓄 / 0.5p 更狠但会糊）
if 'EPI_BOLD' in CFG: EPI_BOLD = CFG['EPI_BOLD']
TXT1_XY = (EVLO + EPI_DXY[0], EVLA + EPI_DXY[1])   # 派生量（保持旧名兼容）
if 'TXT1_XY' in CFG: TXT1_XY = CFG['TXT1_XY']
SUB_GROUP = 'S5'                                  # 右图放大哪个子阵（也是 BAZ 标注/大圆的基准子阵）
if 'SUB_GROUP' in CFG: SUB_GROUP = CFG['SUB_GROUP']
DRAW_RIGHT = False                                # ★ 用户 2026-10-08：不要右图（S5 局部放大）—— 只出左图
if 'DRAW_RIGHT' in CFG: DRAW_RIGHT = CFG['DRAW_RIGHT']
SEL_GROUPS = ['S5']                               # ★ 单组版：只把 S5 算"被选中"（产物名加后缀 _S5）
SEL_GROUPS = CFG['SEL_GROUPS']
ALL_SEL = ['S5', 'C6', 'N5']                      # ★ 多组版（FK_SEL_GROUPS=ALL）算"被选中"的组
ALL_SEL = CFG['ALL_SEL']
                                                  #   中部只留 C6 这一个组(6 台,已去 TANS;用户 2026-10-08)
# 环境变量覆盖(run_fk.py 的 00 步跑三次:默认 = 单组 S5;FK_SEL_GROUPS=ALL = 多组版;
#   FK_SEL_GROUPS=C7 = 以 C 组为主体的一张图,产物名自动带 _C7)
_envsel = os.environ.get('FK_SEL_GROUPS', '').strip().upper()
_envsel = CFG['_envsel']
MULTI_VER = (_envsel == 'ALL')
if 'MULTI_VER' in CFG: MULTI_VER = CFG['MULTI_VER']
if MULTI_VER:
    SEL_GROUPS = list(ALL_SEL)
elif _envsel:                       # 逗号分隔组名：只选这些组
    SEL_GROUPS = [g.strip() for g in _envsel.split(',') if g.strip()]
TXT2_XY = (REG_L[0] + 1.6, REG_L[2] + 3.2)
if 'TXT2_XY' in CFG: TXT2_XY = CFG['TXT2_XY']
DRAW_GROUP_BOX = None                             # ★ 左图左下角的"组 + 剔除台"文字框：
if 'DRAW_GROUP_BOX' in CFG: DRAW_GROUP_BOX = CFG['DRAW_GROUP_BOX']
                                                  #   None = 自动(**单组版不画**:只有一种颜色,组名由上下文即知;
                                                  #          多组版照画:那是 4 种颜色的唯一图例)
                                                  #   True / False = 强制画 / 强制不画
FONT_TXT2 = '8.5p,Helvetica,black'        # 分组图例（多组版）字体；震中文字用上面的 EPI_FONT
if 'FONT_TXT2' in CFG: FONT_TXT2 = CFG['FONT_TXT2']
# ⚠ 2026-10-08 踩坑(用户连报三次"图例重叠"后定位):
#   ① **pygmt 的 fig.text 不认 '\n'** —— 多行会被拼成一整行(5 行约 16 cm 宽,把画布从 10.9 撑到 16.8 cm);
#   ② **GMT legend 的 S 条目字段易被解析错**(三角与文字压在一起;文字里的 'm' 被当长度单位并报警);
#   ③ -1000 m 等深线横贯地图底部(离下边框仅 0.13 cm)⇒ 贴底的图例必然与它相碰.
#   ⇒ 结论:**两类图例合并成一个手画框**(用户 2026-10-08 定),框/三角/虚线样例/每行文字各画一次.
LEGEND_W_CM    = 3.5      # 框宽（cm）
if 'LEGEND_W_CM' in CFG: LEGEND_W_CM = CFG['LEGEND_W_CM']
LEGEND_LINE_CM = 0.42     # 行高（cm）
if 'LEGEND_LINE_CM' in CFG: LEGEND_LINE_CM = CFG['LEGEND_LINE_CM']
LEGEND_PAD_CM  = 0.22     # 上下内边距（cm）
if 'LEGEND_PAD_CM' in CFG: LEGEND_PAD_CM = CFG['LEGEND_PAD_CM']
LEGEND_OFF_CM  = (0.35, 0.62)   # 距右 / 距下（cm）—— 抬到 -1000 m 等深线之上
if 'LEGEND_OFF_CM' in CFG: LEGEND_OFF_CM = CFG['LEGEND_OFF_CM']
LEGEND_SYM_X_CM   = 0.45  # 三角中心距框左（cm）
if 'LEGEND_SYM_X_CM' in CFG: LEGEND_SYM_X_CM = CFG['LEGEND_SYM_X_CM']
LEGEND_TXT_X_CM   = 0.95  # 组名/剔除行文字起点距框左（cm）
if 'LEGEND_TXT_X_CM' in CFG: LEGEND_TXT_X_CM = CFG['LEGEND_TXT_X_CM']
LEGEND_DASH_X_CM  = (0.20, 0.90)   # 虚线样例起止距框左（cm）
if 'LEGEND_DASH_X_CM' in CFG: LEGEND_DASH_X_CM = CFG['LEGEND_DASH_X_CM']
LEGEND_DTXT_X_CM  = 1.05  # 水深行文字起点距框左（cm）
if 'LEGEND_DTXT_X_CM' in CFG: LEGEND_DTXT_X_CM = CFG['LEGEND_DTXT_X_CM']

# ---- -1000 m 等深线的**图例**(用户 2026-09-29:黑色虚线是什么,用图例说明,不要沿线数字)----
ISO_LEGEND      = True                        # 画图例（白底小框 + 虚线样例 + 文字）
if 'ISO_LEGEND' in CFG: ISO_LEGEND = CFG['ISO_LEGEND']
ISO_LEGEND_TEXT = '-1000 m depth'             # 图例文字（图内一律英文）
if 'ISO_LEGEND_TEXT' in CFG: ISO_LEGEND_TEXT = CFG['ISO_LEGEND_TEXT']
ISO_LEGEND_SPEC = f'S 0.3c - 0.7c - 0.7p,black,-- 0.4c {ISO_LEGEND_TEXT}'   # GMT legend spec（'-' = 线样例）
if 'ISO_LEGEND_SPEC' in CFG: ISO_LEGEND_SPEC = CFG['ISO_LEGEND_SPEC']
ISO_LEGEND_POS  = 'jBR+o0.35c/0.35c'          # 旧的 GMT legend 定位（2026-10-08 起左图不再用它，见下）
if 'ISO_LEGEND_POS' in CFG: ISO_LEGEND_POS = CFG['ISO_LEGEND_POS']
# ★ 2026-10-08 用户报"深度图例里样例线与文字重叠" → 实测根因:GTM legend spec 字段被解析错
#   (GMT 报警:把文字里的 'm' 当长度单位 / "not a valid number"),样例线与文字间隔被吃成 0.03 cm.
#   改为**手画**深度图例:白底框 + 虚线样例 + fig.text 单行文字 ⇒ 间距自己定,见下方绘制段.
GROUP_LEGEND_STYLE = 'legend'                     # （分组图例，保持 GMT legend 画法：符号条目解析正常）
if 'GROUP_LEGEND_STYLE' in CFG: GROUP_LEGEND_STYLE = CFG['GROUP_LEGEND_STYLE']
ISO_LEGEND_W_CM  = 3.0                            # 深度图例框宽（cm）
if 'ISO_LEGEND_W_CM' in CFG: ISO_LEGEND_W_CM = CFG['ISO_LEGEND_W_CM']
ISO_LEGEND_H_CM  = 0.62                           # 框高（cm）
if 'ISO_LEGEND_H_CM' in CFG: ISO_LEGEND_H_CM = CFG['ISO_LEGEND_H_CM']
ISO_LEGEND_OFF_CM = (0.39, 0.39)          # 距右 0.33 / 距下 ≈0.51 cm
if 'ISO_LEGEND_OFF_CM' in CFG: ISO_LEGEND_OFF_CM = CFG['ISO_LEGEND_OFF_CM']
                                              #   ★ 2026-10-08 实测:-1000 m 等深线横贯地图底部(距下边框仅 0.13 cm),
                                              #   贴底的图例必然与它相碰 ⇒ 图例要抬到等深线之上                  # 距图幅右边/下边距离(cm,正 = 落在框内)
                                              #   该角是马达加斯加以南开阔洋面:2026-09-29 逐像素实测
                                              #   (与"加图例前"版本对照),该区域墨迹 = 0 px ⇒ 不压任何图面要素
                                              #   ⚠ 若改回左下角(jBL):震中文字已挪走,那角现在空了,
                                              #     但仍要重跑一次"两版取差"的像素检验再定偏移
ISO_LEGEND_FONT = '8.5p,Helvetica,black'      # 图例文字字号（只有 pygmt.config(FONT_ANNOT_PRIMARY) 管得住）
if 'ISO_LEGEND_FONT' in CFG: ISO_LEGEND_FONT = CFG['ISO_LEGEND_FONT']
ISO_LEGEND_R    = False                       # 右图（S5 放大）是否也画同一图例
if 'ISO_LEGEND_R' in CFG: ISO_LEGEND_R = CFG['ISO_LEGEND_R']

# ---- 方位角标注(放在左图大圆中点)----
SHOW_BAZ_LABEL = True
if 'SHOW_BAZ_LABEL' in CFG: SHOW_BAZ_LABEL = CFG['SHOW_BAZ_LABEL']
BAZ_MODE = 'centroid'      # 'centroid' = 大圆在台阵端（质心）的来向 | 'mean' = 5 台真实大圆 BAZ 均值
if 'BAZ_MODE' in CFG: BAZ_MODE = CFG['BAZ_MODE']
BAZ_AT   = 'mid'           # 'mid' = 标在大圆中点 | 'sub' = 标在台阵端
if 'BAZ_AT' in CFG: BAZ_AT = CFG['BAZ_AT']
BAZ_FMT  = 'BAZ {:.1f}°'
if 'BAZ_FMT' in CFG: BAZ_FMT = CFG['BAZ_FMT']
BAZ_FONT = '8p,Helvetica-Bold,black'
if 'BAZ_FONT' in CFG: BAZ_FONT = CFG['BAZ_FONT']
BAZ_BOX  = True
if 'BAZ_BOX' in CFG: BAZ_BOX = CFG['BAZ_BOX']
BAZ_BOX_PEN = '0.3p,gray45'
if 'BAZ_BOX_PEN' in CFG: BAZ_BOX_PEN = CFG['BAZ_BOX_PEN']
# =====================================================================

with open(CSV) as f:
    rows = {r['sta']: r for r in csv.DictReader(l for l in f if not l.startswith('#'))}
# 子阵定义 = 1_processed_data/subarray_geometry.csv(每行一个子阵);剔除台 = station_arrivals.csv 的 excluded=Y
with open(PARAM) as f:
    GRP = {g['group']: g['stations'].split() for g in csv.DictReader(f)}
if SEL_GROUPS:                                    # ★ 只保留被选中的组；其余组的台站按"未选中"灰色画
    _keep = [g for g in GRP if g in SEL_GROUPS]
    if not _keep:
        raise SystemExit(f'SEL_GROUPS={SEL_GROUPS} 在 subarray_geometry.csv 里没有对应组')
    GRP = {g: GRP[g] for g in _keep}
    SUB_GROUP = SEL_GROUPS[0]
    print(f'只选中 {SEL_GROUPS}（未选中的组按普通台站灰色画）；右图放大 {SUB_GROUP}')
with open(os.path.join(DATA, 'station_arrivals.csv')) as f:
    EXCL = [r['sta'] for r in csv.DictReader(f) if str(r['excluded']).strip().upper() == 'Y']
SUB = GRP[SUB_GROUP]                       # 右图放大的那个子阵（默认 S5）
if 'SUB' in CFG: SUB = CFG['SUB']
all_sta = list(rows)
if 'all_sta' in CFG: all_sta = CFG['all_sta']
miss = [s for g in GRP.values() for s in g if s not in rows]
if 'miss' in CFG: miss = CFG['miss']
if miss:
    raise SystemExit(f'stations.csv 里没有子阵台站: {sorted(set(miss))}')
print(f'台站表 {CSV}: {len(all_sta)} 台；子阵 {len(GRP)} 个（放大图用 {SUB_GROUP}）；'
      f'剔除 {len(EXCL)} 台 {EXCL}')

glon = np.array([float(rows[s]['lon']) for s in SUB])
if 'glon' in CFG: glon = CFG['glon']
glat = np.array([float(rows[s]['lat']) for s in SUB])
if 'glat' in CFG: glat = CFG['glat']
clon, clat = glon.mean(), glat.mean()
baz_each = [gps2dist_azimuth(float(rows[s]['lat']), float(rows[s]['lon']), EVLA, EVLO)[1] for s in SUB]
if 'baz_each' in CFG: baz_each = CFG['baz_each']
baz_mean = float(np.mean(baz_each))
if 'baz_mean' in CFG: baz_mean = CFG['baz_mean']

inv = Geodesic.WGS84.InverseLine(EVLA, EVLO, clat, clon)
if 'inv' in CFG: inv = CFG['inv']
p_end = inv.Position(inv.s13)
if 'p_end' in CFG: p_end = CFG['p_end']
baz_centroid = (p_end['azi2'] + 180) % 360
if 'baz_centroid' in CFG: baz_centroid = CFG['baz_centroid']
print(f'{SUB_GROUP} 质心 ({clat:.4f}, {clon:.4f})；震中→质心 {inv.s13/1000:.0f} km')
print(f'  大圆来向（台阵端）= {baz_centroid:.2f}° ；{len(baz_each)} 台真实大圆 BAZ 均值 = {baz_mean:.2f}°'
      f'（逐台 {min(baz_each):.1f}–{max(baz_each):.1f}°）')

fig = pygmt.Figure()
if 'fig' in CFG: fig = CFG['fig']

# ================= 左:区域 + 全台网 + S5 + 理论传播线 =================
fig.coast(region=REG_L, projection=PROJ_L, resolution=COAST_RES,
          land=LAND_FILL, water=WATER_FILL, shorelines=SHORE_PEN,
          borders=[BORDER_PEN], frame=FRAME_L)
if DRAW_ISOBATH:
    # ⚠ 开了 -A 之后 GMT 默认把"被标注的那条线"换成实线:必须同时给 a(标注线) 与 c(普通线) 两种笔,
    #   两条都写成虚线,才能保持--虚线外观(实测).
    fig.grdcontour(grid=ISO_GRID_L, region=REG_L, projection=PROJ_L,
                   levels=ISO_LEVEL,
                   pen=['a' + ISO_PEN, 'c' + ISO_PEN],
                   annotation=(ISO_LEVEL if ISO_ANNOT else 'n'),
                   label_placement=ISO_ANNOT_MODE)
in_sub = {s for g in GRP.values() for s in g}
if 'in_sub' in CFG: in_sub = CFG['in_sub']
oth = [s for s in all_sta if s not in in_sub and s not in EXCL]
if 'oth' in CFG: oth = CFG['oth']
if oth:
    fig.plot(x=[float(rows[s]['lon']) for s in oth], y=[float(rows[s]['lat']) for s in oth],
             style=f't{T_OTH}c', fill=C_OTH, pen=PEN_OTH)
if EXCL:
    fig.plot(x=[float(rows[s]['lon']) for s in EXCL], y=[float(rows[s]['lat']) for s in EXCL],
             style=f't{T_EXCL}c', fill='white', pen=PEN_EXCL)
for gname, stas in GRP.items():
    fig.plot(x=[float(rows[s]['lon']) for s in stas], y=[float(rows[s]['lat']) for s in stas],
             style=f't{T_SUB}c', fill=SUB_COLORS.get(gname, 'red3'), pen=PEN_SUB)
DRAW_EPICENTER = CFG.get('DRAW_EPICENTER', True)
if DRAW_EPICENTER:
    fig.meca(spec=np.array([[EVLO, EVLA, EV_DEPTH_KM, MECA_NP[0], MECA_NP[1], MECA_NP[2], MECA_MW]]),
             scale=MECA_SCALE, convention=MECA_CONVENTION, pen=MECA_PEN)

# 岛内选台图可只标实际入阵台和排除台. 标签位置显式给定, 不移动三角符号.
for s, (dx, dy) in CFG.get('STA_LABEL_OFFSET_DEG', {}).items():
    xx = float(rows[s]['lon']) + dx
    yy = float(rows[s]['lat']) + dy
    fig.text(x=xx, y=yy, text=s, font='8p,Helvetica-Bold,white=0.8p,white', justify='CM')
    fig.text(x=xx, y=yy, text=s, font='8p,Helvetica-Bold,black', justify='CM')

if DRAW_LINE:      # 震中 -> 各子阵质心 的真实大圆（各自颜色；参考子阵用主色粗线）
    for gname, stas in GRP.items():
        c2 = (float(np.mean([float(rows[s]['lat']) for s in stas])),
              float(np.mean([float(rows[s]['lon']) for s in stas])))
        iv = Geodesic.WGS84.InverseLine(EVLA, EVLO, c2[0], c2[1])
        pts = [iv.Position(d) for d in np.linspace(0, iv.s13, LINE_NPTS)]
        pen = LINE_PEN if gname == SUB_GROUP else f'0.9p,{SUB_COLORS.get(gname, "red3")},-'
        fig.plot(x=[p['lon2'] for p in pts], y=[p['lat2'] for p in pts], pen=pen)

TXT2 = '\n'.join([f'{g} ({len(st)} sta, {COLOR_NAME.get(g, "red")})' for g, st in GRP.items()]
                 + [f'excluded ({len(EXCL)} sta, open gray):',
                    ' '.join(EXCL)])
if 'TXT2' in CFG: TXT2 = CFG['TXT2']

_epi_box = dict(fill=BOX_FILL, pen=BOX_PEN) if EPI_BOX else {}
if '_epi_box' in CFG: _epi_box = CFG['_epi_box']
if DRAW_EPICENTER:
    if EPI_HALO:                       # 白衬底
        fig.text(x=TXT1_XY[0], y=TXT1_XY[1], text=TXT1, font=f'{EPI_FONT},white={EPI_HALO}',
                 justify=EPI_JUST, no_clip=True, **_epi_box)
    fig.text(x=TXT1_XY[0], y=TXT1_XY[1], text=TXT1, font=f'{EPI_FONT},black={EPI_BOLD}',
             justify=EPI_JUST, no_clip=True, **_epi_box)
    print(f'震中文字：{EPI_JUST} @ ({TXT1_XY[0]:.3f}, {TXT1_XY[1]:.3f})'
          f'（震源左下方 {EPI_DXY[0]:+.1f}/{EPI_DXY[1]:+.1f} deg）；框={EPI_BOX}；'
          f'加粗={EPI_BOLD}；白衬底={EPI_HALO}；字体={EPI_FONT}')
# ★ 2026-10-08:单组版也把该组写进图例(否则图上的彩色三角没有说明;用户"聚焦C组"时就要这行)
_draw_box = bool(GRP) if DRAW_GROUP_BOX is None else bool(DRAW_GROUP_BOX)
if '_draw_box' in CFG: _draw_box = CFG['_draw_box']
#   多组版必须画(那是各色台的唯一图例);单组版不画(只有一种颜色,组名由上下文可知)
print(f'[文字框] {"画" if _draw_box else "不画"}（DRAW_GROUP_BOX={DRAW_GROUP_BOX}, 单组版={bool(SEL_GROUPS)}）：'
      + TXT2.replace('\n', ' | '))


if SHOW_BAZ_LABEL:                      # ★ 必须画在左图段内（在 shift_origin 之前）
    pm = inv.Position(inv.s13 / 2)
    xy = (pm['lon2'], pm['lat2']) if BAZ_AT == 'mid' else (clon - 0.5, clat + 0.4)
    val = baz_centroid if BAZ_MODE == 'centroid' else baz_mean
    box = dict(fill=BOX_FILL, pen=BAZ_BOX_PEN) if BAZ_BOX else {}
    fig.text(x=xy[0], y=xy[1], text=BAZ_FMT.format(val), font=BAZ_FONT, justify='CM',
             no_clip=True, **box)
    print(f'左图方位角标注：{BAZ_FMT.format(val)} @ ({xy[0]:.2f}, {xy[1]:.2f})，口径 BAZ_MODE={BAZ_MODE}'
          f'；大圆全长 {inv.s13/1000:.0f} km，中点局部来向 {(pm["azi2"]+180)%360:.2f}°')

if (ISO_LEGEND and DRAW_ISOBATH) or _draw_box:
    # ★ 必须画在左图段内(shift_origin 之前),最后画 ＝ 压在最上层.
    #   一个框里装:各组彩色三角 + 剔除台空心三角 + (-1000 m 虚线样例).
    _dlon_cm = (REG_L[1] - REG_L[0]) / 9.8                      # 经度/厘米（投影 M9.8c）
    _dlat_cm = 2.4312 * math.cos(math.radians(REG_L[2]))        # 纬度/厘米（Mercator 局地尺度）
    if 'LEGEND_DEG_LAT_CM' in CFG:
        _dlat_cm = CFG['LEGEND_DEG_LAT_CM']                        # 局部图按实际比例给值
    _rows = []
    if _draw_box:
        _groups = CFG.get('GROUP_LABELS', {})
        _rows += [f'{g}{(" " + _groups[g]) if g in _groups else ""} ({len(st)} sta)' for g, st in GRP.items()]
        if CFG.get('BACKGROUND_LEGEND', False) and oth:
            _rows += [f'Not selected ({len(oth)} sta)']
        _rows += [f'excluded ({len(EXCL)} sta)']
    if ISO_LEGEND and DRAW_ISOBATH:
        _rows += [ISO_LEGEND_TEXT]
    _h_cm = 2 * LEGEND_PAD_CM + LEGEND_LINE_CM * len(_rows)
    _xr = REG_L[1] - LEGEND_OFF_CM[0] * _dlon_cm
    _xl = _xr - LEGEND_W_CM * _dlon_cm
    _yb = REG_L[2] + LEGEND_OFF_CM[1] * _dlat_cm
    _yt = _yb + _h_cm * _dlat_cm
    # ⚠ 框的四边必须**密集取点**:GMT 对经纬度线段默认按大圆插值,投影后直线会"中间鼓/沉"
    #   (实测 3.5 cm 宽的框上下边中段下沉 0.34 mm,用户 2026-10-08 指出"框不是直的").
    #   每条边 30 段 → 大圆效应降到亚像素.
    _bx, _by = [], []
    for _i in range(31):
        _bx.append(_xl + (_xr - _xl) * _i / 30.0); _by.append(_yb)
    for _i in range(21):
        _bx.append(_xr); _by.append(_yb + (_yt - _yb) * _i / 20.0)
    for _i in range(31):
        _bx.append(_xr - (_xr - _xl) * _i / 30.0); _by.append(_yt)
    for _i in range(21):
        _bx.append(_xl); _by.append(_yt - (_yt - _yb) * _i / 20.0)
    fig.plot(x=_bx, y=_by, fill=LEGEND_BOX_FILL, pen=BOX_PEN)   # 白底细框（不透明；密集点=直边）
    for _k, _lab in enumerate(_rows):
        _y = _yt - (LEGEND_PAD_CM + (0.5 + _k) * LEGEND_LINE_CM) * _dlat_cm
        _deep = (ISO_LEGEND and DRAW_ISOBATH and _k == len(_rows) - 1
                 and _lab == ISO_LEGEND_TEXT)
        if _deep:                                               # 水深行：先画虚线样例
            _dx0 = _xl + LEGEND_DASH_X_CM[0] * _dlon_cm
            _dx1 = _xl + LEGEND_DASH_X_CM[1] * _dlon_cm
            _dd = _dy = None
            _dd = [_dx0 + (_dx1 - _dx0) * _i / 12.0 for _i in range(13)]
            _dy = [_y] * 13
            fig.plot(x=_dd, y=_dy, pen=ISO_PEN)
            fig.text(x=_xl + LEGEND_DTXT_X_CM * _dlon_cm, y=_y, text=_lab,
                     font=ISO_LEGEND_FONT, justify='LM', no_clip=True)
        else:                                                   # 组行 / 剔除行：先画三角
            _k_ex = _draw_box and _lab.startswith('excluded')
            _k_bg = _draw_box and _lab.startswith('Not selected')
            fig.plot(x=[_xl + LEGEND_SYM_X_CM * _dlon_cm], y=[_y],
                     style=f't{T_EXCL if _k_ex else T_OTH if _k_bg else T_SUB}c',
                     fill='white' if _k_ex else C_OTH if _k_bg else SUB_COLORS.get(_lab.split()[0], 'red3'),
                     pen=PEN_EXCL if _k_ex else PEN_OTH if _k_bg else PEN_SUB)
            fig.text(x=_xl + LEGEND_TXT_X_CM * _dlon_cm, y=_y, text=_lab,
                     font=FONT_TXT2, justify='LM', no_clip=True)
    print(f'合并图例（手画）: 框 x {_xl:.2f}..{_xr:.2f}, y {_yb:.2f}..{_yt:.2f}'
          f'（{LEGEND_W_CM} x {_h_cm:.2f} cm，{len(_rows)} 行）；行 = ' + ' | '.join(_rows))

out = os.path.join(CFG['output_dir'], OUT_NAME + ('' if MULTI_VER else ('_' + '_'.join(SEL_GROUPS) if SEL_GROUPS else '')))
if 'out' in CFG: out = CFG['out']
if SAVE_PNG:
    _png_opts = {'resize': '+m' + CFG['PNG_MARGIN']} if CFG.get('PNG_MARGIN') else {}
    fig.savefig(out + '.png', dpi=OUT_DPI, **_png_opts)
if SAVE_PDF:
    fig.savefig(out + '.pdf')
print('saved:', out + ('.png' if SAVE_PNG else '') + (' / .pdf' if SAVE_PDF else ''))
