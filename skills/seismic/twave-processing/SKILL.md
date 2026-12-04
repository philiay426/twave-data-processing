---
name: twave-processing
description: >
  T波数据处理全流程与出图规范：预处理、台站表与台站分布图、波形剖面、单台偏振、F-K 分析与各类成图版式。
---

# T波数据处理

本 skill 是 T 波**数据处理**总入口，只做三件事：把数据整理成可分析状态、做主流的台站/波形/偏振/F-K 分析、并按已认可母本出图。事件参数、台站名单、路径与结果留在事件自己的目录，不写进本 skill。

流程编号 = 事件目录编号，都挂在 `process_flow/` 下：`0` 数据处理 / `1` 台站表·台站分布图·剖面图 / `2` 单台分析 / `3` F-K。

## 第一步：预处理、台站分布与剖面

加载 `seismic-twave-analysis`，使用其 templates 当前代码。

### 预处理

入口 `preprocess_one_station.py`，批量 `run_batch_preprocess.py`。六张 PNG 均为 7.2 x 7.2 in / 300 dpi / 2160 x 2160 px，显示 0 至该台 T-S+500 s：

| 后缀 | 固定口径 |
|---|---|
| 1_raw | Z/N/E 原始 counts，保留 DC，不归一化、不标到时 |
| 2_remove_response | Z/N/E 实际物理幅值，默认 VEL，不归一化，四到时 |
| 3_spectrogram | 未带通去响应 Z/R/T，全 Nyquist 频段，全记录三分量 dB 共同 P2/P95，viridis；12.8 s Hann，93.75% 重叠，2x nfft |
| 4_envelope | Z/R/T 黑色正包络，2-8 Hz 后 Hilbert 模及 6 s 均值平滑；整段同台三分量带通波形绝对值拼接 P98，同因子同纵轴从 0 起 |
| bandpass_2-8Hz | Z/R/T 实际带通幅值，不归一化、不叠包络 |
| packet | 单 Z 实际单位包络和 Welch SNR 窗；位移 Z 功率比，信号 T-P-20 至 T-S+100，等长噪声结束于 P-10 |

带通为整段四阶零相位 2-8 Hz 后切显示窗。packet SNR 与台站表 SNR 是不同量，不强行统一。输出 SAC/NPZ 的数据来源和量纲必须明确，**不凭目录名推断速度或位移**。

### 台站分布与剖面

代码、台站表、分布图和剖面平铺一个目录。入口 `step1_map_and_table.py`、`step1_record_sections_3x2.py`、`split_fig3_original.py`。

- 台站表 CSV/XLSX 和台站分布图沿当前模板。
- `波形包络图对齐前.png`、`波形包络图对齐后.png`：认可 Fig3 原图上下原样拆分，不使用后来重排的版本。新事件用 `seismic-twave-analysis/templates/plot_fig3_record_sections.py` 读取本次事件的实测包络缓存和台站表，再按本次渲染的 `cut_y` 拆分；裁切工具不能代替数据生成链。
- `波形剖面图.png/pdf`：仅 Z 的 2-8 Hz 总览；真实震中距排序及纵坐标，绝对计时（相对发震、不扣海洋走时）。各台 0 至本台 T-S+500 s，总横轴覆盖最晚截止时间。不标震相、不加到时图例。
- 总览保留整段同台三分量共同 P98，显示比例 10 km；7.1 x 12 in / 600 dpi；图框 left=.105/right=.985/bottom=.07/top=.94；刻度 11 pt，轴标题 13 pt 加粗，Z 标题 18 pt 加粗，面板 11 pt；横轴 200 s 主刻度，xlabel labelpad=8 pt。非 1:1，不再擅自调整波形与布局。
- 总览脚本默认只输出总览，不重画历史包络分支。固定最终文件名，不追加版本串。

## 第二步：单台偏振分析

加载 `single-station-analysis`，只用该模块当前模板 `polarization_rose_geo.py` 和 `polarization_fullscan_3panel.py`，不自行另造方法或调用旧图单。

每台保留六图：

1. 从预处理复制时频图 `3_spectrogram`。
2. 从预处理复制三分量包络图 `4_envelope`。
3. `rose_geo_TP_TS`：理论 T-P/T-S 各 +/-25 s 宽窗玫瑰。
4. `polarization_fullscan`：R 占比、T 占比、线性度与平面度三行扫描。
5. `rose_geo_PS_pm2s`：理论 P/S 各 +/-2 s 窄窗玫瑰。
6. `rose_geo_TP_TS_pm5s`：理论 T-P/T-S 各 +/-5 s 窄窗玫瑰。

两种新增窗复用当前玫瑰版式：上排两个地理方位玫瑰，下排 Z/R/T 包络和窗。2-8 Hz，PCA 1 s / 0.25 s，analytic 协方差和 lambda1 权重。相位到时从 CSV 读取，不做偏振引导挑窗。`PHASE_PAIR=PS HALF=2` / `PHASE_PAIR=TP_TS HALF=5`；原宽窗 `HALF=25` 保留。预处理其余四图不复制，原件不动。水平轴向玫瑰不冒充 P 波三维入射角诊断。

## 第三步：F-K 台阵分析

加载 `fk-array-analysis`。T 波 F-K **只在扣掉逐台海程走时的陆地计时轴上**分析和出图（`t_land = t - L_ocean/1.48`），不另算、不另出发震计时版本。

必出七类图：

| 图件 | 认可母本版式 |
|---|---|
| 波形及分析时窗 | 单子阵逐台堆叠，真正窗口带与边界说明 |
| 单子阵慢度图 | 每套 Z、R、T 各一张单图，加一张 Z/R/T 横排总图，色标下方共用；母本是 `mg_slowness/source.py` 的 `--s8-summary` / `--s8-summary-wide`，路径与 hash 见 `fk-array-analysis` 的「源码取自哪里」③ |
| 子阵区域分布图 | 子阵 / 其他 / 剔除台，震源和等深线 |
| 多子阵慢度图 | 各子阵按同一四图定版输出；上下两格仅用于原版复现或指定对照 |
| 子阵与实际输入组合图 | 地图、坐标表、真正送入引擎的波形 |
| 三分量处理链 | 3x3：Z/R/T，带通 / Hilbert / 低通 |
| 多子阵处理链比较 | 2x2：子阵分列，带通加包络 / 低通包络分行 |

固定图型和陆地计时口径，**不固定事件参数**。子阵、分量、时窗、扫描频带、网格、色标按具体分析调整并记录。不把单台 +/-5 s 直接当 F-K 窗。载波带通、包络低通与扫描频带分开记录。`fkmap` 相干频率合并与 `fk4d` 平均不得混用。图与实际引擎输入必须同源。反演一律走 **Octave + SEIZMO**（`fkmap` / `fk4d`，<https://github.com/g2e/seizmo>），不另写扫描器。

关键量（出处见 `fk-array-analysis`）：

```
u_pred = 111.195 / V_T            # s/deg, V_T 取 1.48 km/s 时约 75.1
C      = 111.195 / (2 * d_min)    # 主瓣半宽, s/deg
SMAX   = 1.4 * u_pred             # 本项目自定经验余量, fk_geometry.py:91
f_hi   = min(F_MAX, C / SMAX)
```

## 出图规范（强制约束）

出图不是"好看就行"，是**可复现的版式契约**。三层分工，加载顺序就是这个顺序：

| 层 | skill | 管什么 |
|---|---|---|
| 总原则 | `plotting-standards` | rcParams、字体、线宽、配色、P98 归一化、图例、图名约定、六图契约 |
| 分图种 | `record-section-plotting` | 记录剖面、包络剖面、时频剖面、陆地计时对齐、SNR 口径、共享盘写锁 |
| 单模块母本 | `seismic-twave-analysis` / `single-station-analysis` / `fk-array-analysis` | 各自 templates 里已定版的绘图代码与参数 |

铁律：

1. **已指定母本的图必须原样复用母本版式**——分面、坐标、字体层级、归一化、标注位置都不改。不用"通用期刊标准"推翻已确认版式，不临时重设计，不用 demo 顶替缺失入口。
2. 每次新出图前先加载对应模块 + `plotting-standards` 当前优先规则，**读取绘图块的参数及中文注释后执行**。
3. 已确认图的字号、边距、时窗、分面、归一化、命名不能自行变化。
4. 绘图脚本里必须写明：分量、时间轴、窗口、归一化、排序、字号、画布、文件名。
5. 新图不覆盖已确认旧图；版本变化用新文件名或先归档。
6. 运行后核对输出文件数、尺寸/DPI、关键文字、坐标范围与窗口——脚本成功不等于版式正确。
7. 七类 F-K 图走 `fk-array-analysis/templates/plot_approved_fk.py --config <JSON>`；四图定版走 `source.py` 入口。**必须执行原绘图主体，不复制旧 PNG 冒充。**

各图种的具体数值（画布、dpi、图框、刻度字号、色限、线宽、字体文件）以对应 skill 的定版段落为准，本文件不重复抄写以免两处不一致。

## 执行约定

- 旧文件不进入当前路由。不并列堆放"历史默认值"和当前默认值供任意挑选。
- 不凭文档写好就宣称全链可自动跑通。预处理、总览、单台六图、F-K 七类图均已真实运行；新事件的 Fig3 生成链与 F-K 输入格式仍需按实际数据衔接。
- 计算数据时间为 `b - o + n*delta`；有效 `o=0` 不能误判缺失。
- 数值、单位与筛选只来自实际源码/日志。不往主流程加额外自检代码；项目原有自检保留。
- 已认可图不主动目视审图。
- 事件参数一律走环境变量，不写死在模板里：`SRC`、`SRC_LIST`、`EVENT`、`ORIGIN`、`T_CODE_ROOT`、`T_CONFIG`、`T_CASE_ROOT`、`STATIONS_CSV`、`EVENT_LATLON`、`FK_ORIGIN`、`FK_BEAMS`、`FK_LAND_DIR`。缺参直接报错，不静默用案例默认值。
