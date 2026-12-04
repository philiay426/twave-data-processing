# templates/ - 当前总流程的第一步工具

总入口为 twave-processing/SKILL.md, 三步顺序以总入口为准: 第一步预处理及台站图/剖面, 第二步 single-station-analysis, 第三步 fk-array-analysis. 本文件以下早期“五步”只是旧技术小节编号, 不再作为总流程编号.

## 当前五步衔接 (优先于旧描述)

1. 预处理: 本 README 六图契约, preprocess_one_station.py.
2. 台站表/分布/剖面: 同目录放代码和图; Z 总览默认入口, 两张包络沿认可 Fig3 拆分.
3. 单台: single-station-analysis, 原宽窗玫瑰和扫描, 加 P/S +/-2 s 与 T-P/T-S +/-5 s 玫瑰; 只带入预处理时频和包络两图.
4. F-K: fk-array-analysis, 七类母本全部要: 窗口波形、单组慢度、区域子阵分布、多组慢度、地图表格输入组合、ZRT 三阶段处理链、多子阵两阶段处理链. 必须用 Zhou/MG 母本源码, 不用 demo 替代; 参数具体调整. 七图统一入口尚未完成封装.
5. 衰减: 不在发布范围, 本地专用见 `seismic/twave-attenuation`.

已确认图型不代表新事件全链已自动化; Fig3 与 F-K 母本已有可运行入口, 新事件仍需按实际数据接入.

> 全部走环境变量，**不改代码里的路径**；必填缺失直接 `SystemExit`。解释器 `~/miniforge3/envs/obspy/bin/python`。
> 目录里另有 `process_image.py`、`step1_station_table_and_map.py` 等**旧版**单图脚本，仅供参照；本流程沿用下表的定版入口。

| 脚本 | 作用 | 必填 | 可选 |
|---|---|---|---|
| `preprocess_one_station.py` | SAC → 去响应（速度）→ 2-8 Hz 带通 → 包络；出六张 1:1 图 + npz | `SRC`、`STA` | `OUT`、`FIG_OUT`、`ENV_OUT`、`FIG_STA`、`OUTPUT=VEL\|DISP` |
| `run_batch_preprocess.py` | 逐台 `subprocess` 批量调用，日志 `batch_log.txt` | `SRC`、`STA_LIST=A,B` | `OUT` |
| `step1_map_and_table.py` | `stations.csv` + `.xlsx` + 台站分布图（pygmt，600 dpi） | `T_BASE`、`EVENT_LAT`、`EVENT_LON` | `T_OUTDIR`、`T_MAPDIR`、`T_CSV`、`EVENT_DATE/MW/DEP`、`EXCLUDE_STA`、`LON_RANGE`、`CMT_*`、`MAP_*`、`MAP_TOPN=1` |
| `step1_record_sections_3x2.py` | 定版 Z 波形总览 PNG+PDF, 默认不重画包络; 包络用原 Fig3 上下拆分 | `T_BASE` | `T_OUTDIR`、`T_CSV`、`T_ENV`、`TT_MODE=proj\|const`、`T_XLIM_ABS`、`T_XLIM_LAND`、`T_NORM_WINDOW`、`T_AMP_ENV_KM`、`T_AMP_WAVE_KM` |

| `plot_fig3_record_sections.py` | 用认可六分图版式生成新事件的包络母图和裁切元数据 | `T_CSV`、`T_ENV`、`FIG3_OUT`、`FIG3_AMP_KM=绝对,陆地` | `FIG3_XLIM_ABS`、`FIG3_XLIM_LAND` |

步 1 的代码、台站表、分布图、三张剖面全部平铺同一文件夹. 剖面默认写脚本所在目录; 地图默认随 `T_OUTDIR`. 包络两图为同一批数据换排序和计时, 使用同一绝对参考窗求逐台逐分量峰值因子; 全时段波形仅画 Z 单面板, 各台显示 0 至该台表中 T-S+500 s, 总横轴覆盖最晚截止时间, 与预处理口径一致, 不含震前数据; 保留原同台三分量共同 P98 因子. `T_ONLY=full` 可只更新该图. 具体出图参数与 AGU 来源写在脚本注释中. 原脚本名保留, 不再默认输出 3x2; 旧 `T_OUT` 单文件参数改用 `T_OUTDIR`.

## 步 1 定版出图契约 (覆盖上文历史重排分支)

代码、台站表、地图、剖面平铺同目录. 最终名称为 `波形剖面图.png/pdf`、`波形包络图对齐前.png`、`波形包络图对齐后.png`, 地图名称保持原模板. 不追加版本后缀.

- 包络两图: 直接用 `split_fig3_original.py` 上下拆分认可的 Fig3 原 PNG; 不自行重排, 不改曲线/坐标/归一化/标注. 环境变量 `FIG3_SOURCE`、`FIG3_SPLIT_Y` 必填, `FIG3_OUTDIR` 可选; 显示变体用 `FIG3_SUFFIX` 另存. 新事件先用 `plot_fig3_record_sections.py` 生成同版式母图, 再把其 `Fig3_split_metadata.json` 中的 `cut_y` 传给原裁切工具, 不沿用其他事件的像素行. 输入沿用下方站表与 Z/R/T 缓存字段, 直接用已有 2-8 Hz、6 s 平滑包络, 两排共用发震后 0-1800 s 的逐台逐分量峰值. `tt_tp/tt_ts` 仅读台站表, 陆地计时与理论到时标记同步扣海洋走时. 默认显示窗沿认可母图. 显示尺度通过 `FIG3_AMP_KM` 给定; 用户只要求调整包络显示高度时, 只改此比例并重新绘制母图, 不改变归一化、分量、平滑或时窗, 不采用削峰. 此归一化图用于对比波包形态, 不用于跨台或跨分量振幅比较.
- Z 总览: `step1_record_sections_3x2.py` 默认只生成此图; 真实震中距排序与纵坐标, 相对发震的绝对计时. 各台显示 0 至本台表中 T-S+500 s, 只画 2-8 Hz Z 波形, 无到时标记或图例. 整段同台 Z/R/T 波形共同 P98 因子保留, 不擅自改峰值归一化. 显示比例 10 km.
- 其他数据源接定版 Z 总览: 直接调用 `step1_record_sections_3x2.py`，不要用仅 Z 的初筛缓存冒充定版输入。转换为无 BOM 的 `T_CSV`，保留真实 `dist_km, land_km, ocean_km, tt_tp, tt_ts` 并写 `sta`；`T_ENV` 中每台 NPZ 同时提供发震计时 `time`、同一实际采样格点的 `waveform_z/r/t` 和 `envelope_z/r/t`（`T_ONLY=full` 也读取这些字段）。仪器分量用实际通道方位转 ZNE，再按台站到震源的反方位转 R/T；不以补零或复制 Z 代替水平分量。已有图件时另给空 `T_OUTDIR`，保留定版文件名。模板日志中的 `T_NORM_WINDOW` 不用于总览 P98，后者取整段 Z/R/T。
- 总览限幅变体（不改默认）: `T_AMP_WAVE_KM` 调整整体显示比例，`T_WAVE_CLIP_KM` 对叠加台站距离前的波形偏移做正负对称限幅；均为绘图坐标上的 km，不改波形缓存或 P98。按实际台站距离和限幅后的极值设置 `T_WAVE_YLIM_KM=min,max`、`T_WAVE_YTICK_KM`，保留真实距离轴。用 `T_WAVE_SUFFIX` 另存；选限幅值前核算超限比例及目标时窗是否被削峰。图用于看形态，不从限幅图读取峰值。
- 总览版式: 7.1 x 12 in, 600 dpi PNG + PDF; left=.105, right=.985, bottom=.07, top=.94; 刻度 11 pt, 轴标题 13 pt 加粗, Z 标题 18 pt 加粗, 面板编号 11 pt; 横轴每 200 s 一刻度, xlabel labelpad=8 pt. 不限 1:1. 参数和用途均写入代码注释, 后续直接运行而非目视套图.

## 第三步: 单台分析

完成预处理和台站分布/剖面后, 直接调用现有 `single-station-analysis` skill, 沿用其已有模板、方法参数和输出约定. 不在本步骤另造单台分析代码或重设计图件. 本处“第三步”是流程顺序, 单台分析目录仍为 `2_single_station_analysis`, 不改为 `3_single_station_analysis`. 读取本次上游实际数据路径和台站表, 不把旧事件默认路径带入. 用户仅确认流程衔接时, 不自动启动计算.

## 步 0 六图固定输出

执行 `preprocess_one_station.py`, 不另写绘图脚本或目视套图. 逐图口径和绘图参数已在代码头部与绘图块中文注释中固定:

| 文件后缀 | 固定口径 |
|---|---|
| `1_raw` | Z/N/E, 原始 counts, 保留 DC, 不归一化, 无震相到时 |
| `2_remove_response` | Z/N/E, 默认速度实际振幅, 不归一化, 四到时 |
| `3_spectrogram` | 未带通去响应 Z/R/T, 全 Nyquist 频段与全记录共同 P2/P95 dB 色限, viridis, 12.8 s Hann / 93.75% 重叠 / 2x nfft |
| `4_envelope` | Z/R/T, 2-8 Hz 四阶零相位带通后 Hilbert 模及 6 s 均值平滑; 整段三分量带通波形共同 P98; 仅黑色正包络, 统一纵轴从 0 起 |
| `bandpass_2-8Hz` | Z/R/T 实际带通振幅, 不归一化、不叠包络; 各分量自动纵轴 |
| `packet` | 单面板 Z 实际单位包络, 标局部峰和四到时; SNR 来自位移 Z 的 Welch 功率比; 信号 T-P-20 至 T-S+100, 等长噪声结束于 P-10 |

共同画布 7.2 x 7.2 in / 300 dpi / 2160 x 2160 px, 不用 tight bbox 裁成非方图. 横轴 0 至 T-S+500 s. 除原始图外标四到时. 原始及去响应图各分量自动纵轴. `packet` SNR 只用于此旧口径 QC, 不是统一阵列噪声基准 SNR. 不覆盖历史参考图, 不自动同步事件副本.

**交接物（下游契约）**

- `envelope/<STA>_envelope_2-8Hz.npz`：`time`、`waveform_z/r/t`、`envelope_z/r/t`
- `stations.csv`：`sta, lat, lon, dist_km, land_km, ocean_km, tt_p, tt_s, tt_tp, tt_ts, snr_db, baz`

**口径**：时间轴 `t = b - o`；速度 m/s；`land_km` 是投影陆段（不是震中距）；SNR 口径全表只准一种。

**事件坐标必须给**：`EVENT_LAT/EVENT_LON` 缺了直接 `SystemExit`（用 (0,0) 兜底会把震中距、到时、SNR 窗全部算错，
实测 39 台全被判 SNR<6 dB）。深度变量名 `EVENT_DEP`，也接受 `EVENT_DEPTH`。
规模参考：39 台约 1.5 min；343 台约 6 min（TauP 逐台 + 600 dpi 底图）。
