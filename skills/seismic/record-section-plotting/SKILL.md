---
name: record-section-plotting
category: seismic
description: >-
  记录剖面图绘制规范：陆地计时对齐、统一全局P98、异常台剔除、不等间距纵轴、振幅标尺。
---

## 当前 T 波项目定版优先规则

本项目已确认图件优先于本 skill 历史通用方案. 对齐前/后包络图直接拆分认可 Fig3, 不重画; 总览固定为单 Z、2-8 Hz、真实震中距排序、相对发震绝对计时、各台 0 至本台 T-S+500 s, 不标 T-P/T-S 和图例, 7.1 x 12 in, 600 dpi, 横轴 200 s 刻度. 不使用旧 3x2 或自行套用方图/三分量布局. 出图前查母本和源码, 出图后核对文件数、DPI、台站数、坐标和时间窗.

多台站逐条波形上下排列的剖面图（区别于分箱版 `waveform_proflie.py`）。
用户对画法的迭代要求（2026-08-14 马达加斯加 2013-08-17 SWIR 案例定版）。

## 0. 🔴 时间轴 bug 自检（先于一切）

### 0a. 刻度必须**先设范围+刻度、再画数据**（否则自查脚本报假重叠）

`fk-array-analysis/scripts/check_fig_text_overlap.py`（不在本 skill 下）用 `findobj(Text)` 抓**整个 figure 的文字对象**。若在 `ax.plot(...)`
之后才 `set_xlim/set_xticks/set_ylim`，自动定位器已经建过一批刻度 Text；后设的刻度只复用前 N 个，
**多出来的残留对象仍被找到**，它们全堆在面板左缘、只差几像素 → 被报成“文字互压”。

实测（马达加斯加 3列x2行记录剖面，25 台）：报 `相交 6`（顶排「1200」×「800」、底排「-1000」×「0」各 3 处，
57 / 6.6 px²），而那两对相隔 400/1000 s，几何上不可能相交。诊断特征：**重叠的两条 `t.axes` 都是 None、
且 x1 完全相同**（右对齐到面板左缘）。修法：把 xlim/ylim + 显式 `set_xticks/set_yticks`（刻度必须裁在范围内）
全部提到画数据之前 → 相交降为 0、文字数 227→179，图看起来一模一样。

> 另一条已记录的同类坑：自动定位器会把**超出 xlim 的刻度**也建成 Text（虽不绘制），
> 同样被报“出框”；显式 `set_xticks` 裁到范围内即可。

分箱版 `waveform_proflie.py` 旧版有 `sac_o` 缺陷：`sac_o = getattr(..., 0)` 缺失时
走 `else: t = np.arange(len(data))*delta` → 时间轴从**数据开始**起算（可能比发震早 600s），
T-P 窗口画成全噪声（2026-08-05 实测：CPSM 正确窗 env 2.6e-07 vs 错误窗 1.35e-07 纯噪声）。
修复：`_parse_origin_from_filename` + `starttime - EV_ORIGIN` fallback（模板已改）。
**自检：T-P/T-S 虚线附近无能量隆起 → 先查时间轴，再看频段/噪声。**

## 0b. 频段选择看噪声环境（不是固定规则）

- 南非大陆/近岸：2-8 Hz 近岸段信号清晰（0-250 km 沿 T-P/T-S 虚线能量带）
- 马达加斯加长路径 + 海浪微震强：0.5-2 Hz 会被微震污染（信号弥散），2-8 Hz 反而干净
- 定版流程：先 2-8 Hz 试跑，若近岸无信号再切 0.5-2 Hz 对比；两版都存再定主图

## 1. 横轴对齐 = 陆地计时开始（不是 T-P 对齐）

> ⚠️ 出图分两级：**过程检查图**（默认，只要求文字不重叠/不出框 + 轴带单位 + 字号可读 + 不覆盖原图）
> 与 **期刊交付图**（尺寸/DPI/矢量/文字极简/降饱和配色，**只在用户点名“按期刊要求检查/修改图”时执行**）。
> 完整定义见 `plotting-standards` skill 的「〇、出图规范分两级」。

用户明确："不是对齐 T-P 到时，是从那个理论到时计算的陆地计时开始对齐"。

```python
# 陆地计时的零点是海洋传播结束时刻, 不是 T-P 的陆段走时.
t0_land = ocean_km / 1.48       # ocean_km 从所用几何的台站表读取, 单位 km.
t_rel = t_abs - t0_land         # t=0 为理论转换时刻, 单位 s.
tp_land = tt_tp - t0_land       # T-P 在陆地计时坐标中的位置.
# xlabel: 'Time since arrival at the conversion point (s)'
```

共用转换点重算后, 海洋段应取震中到该点的同一条路径长度; 陆地段逐台取该点到台站的距离, 不能用震中距减海洋距代替折线路径。

按 F-K BAZ 增做转换点距离剖面时, 从指定分量和旋转方式的峰值表取完整 BAZ, 复用项目共用点取法, 不把逐台示意线截断点当成独立定位。每栏用自己的共用点重算距离与海段零点, 各自按真实距离排序。固定旋转用原 T, 逐来向旋转若要展示峰值格对应的波形, 对带通的原 R/T 重投影后画波形, 不从包络恢复; 两栏用共同 P98 与显示标尺。若只比较几何, 则固定波形投影并注明, 不将两种比较混称。

## 1b. 🔴 R/T 旋转的 BAZ 口径：全链统一用真实大圆（旧产物必须核对）

- 唯一正确口径 = **台站端**方位角（台站→震源）`gps2dist_azimuth(stla, stlo, evla, evlo)[1]`
  = geographiclib `GEOD.Inverse(ev, st)["azi2"] + 180`。
- **自检（任何旋转/造数据脚本都加一行）**：逐台 `abs(baz_used − gps2dist_azimuth(...)[1]) < 0.1°`，
  不满足就是错口径。别靠肉眼比图。
- 历史坑（根因，别再重犯）：`lib/arrivals.py: dist_az()` 曾写 `baz = (az + 180)` 用 `azi1`（**震源端**
  初始方位角）而非 `azi2` ⇒ 全台阵偏 6.0–13.0°（G1 十台 10.2–12.1°，均值 11.3°）。
  差值就是大圆弧沿路径的方位角旋转量 ≈ `Δλ · sin φ_mid`（Clairaut）。
  ⚠️ **不是**「平底公式漏 cos 纬度」——那个归因是错的，别再写进文档。
- 受 `baz` 影响的产物 = **一整条链**，改口径必须整链重跑、不能混用新旧：
  `lib/arrivals.py` → `stations.csv` 的 `baz`（连带 `snr_r/snr_t`）→ `sacprocess/envelope/*.npz` 的
  `waveform_r/t`、`envelope_r/t` → 单台图与全部 R/T 剖面/频谱剖面 → F-K 输入
  `envelope_0.25LPF/envelope_lp_all_28_{R,T}/*.sac` → beam 文件与 F-K 图件。
- 不受影响：`az` 列（震源端初始方位角）、`dist`、`land_km/ocean_km`（走真大圆路径）、`tt_*`（只用距离）。
  **Z 分量逐字节不变** —— 把它当「没被误改」的对照（重跑前后 `array_equal` 应为 True）。
- 现状：该链已统一为真实口径。见到 `baz` 落在 122–130°（真实 134.5–140.1°）、或跨链 R/T 差 15–28%，
  那就是**旧口径产物**，重跑，不要在画图时折中。
- 跨链核对判据（见文末 §验证自检）：逐点一致（机器精度）= 同口径、可重用；差十几个百分点 = 口径不同，
  追到根因再画图。
- 只做形态 QC 的波形图别碰 R/T（默认 Z/N/E），理由与实现见 §17。
- **横向旋转不变量**：偏振/入射角只用 Z 与 R/T 的**矢量关系**（`obs_baz = 理论 baz + 拾取窗内 R-T 角`），
  换 baz 时两边同步平移 ⇒ **偏振 BAZ / 入射角结果不受本节的 BAZ 口径修正影响**，不需要跟着重跑；
  复核方式 = 换 baz 前后逐点差值应为 0.00°。要怀疑的是「拾取窗」本身，不是方位口径。

## 2. 纵轴按实际陆地距离比例分布（非等间距）

```python
yc = y_base + (land_km - land_min) * y_scale   # y_scale 如 0.18 km→图单位
# 台站标签带 (land_km) 数值；y 轴标注范围 [min–max]
```

## 3. 统一归一化（全局 P98，保留台站间相对振幅）

所有台站共用 `global_p98 = max(各台窗口内包络P98)`，窗口 = 剖面横轴范围。

### 3a. 独立归一化（per-trace P98）vs 统一归一化（global P98）—— 2026-08-26 定版

用户要求"独立归一化版本"+"统一归一化版本"并存时（马达加斯加 Mw6.2 案例）：

- **统一归一化**：窗口内全部台站拼接后取 P98 → 保留台站间相对振幅（profile_4/5 默认）。
- **独立归一化（per-trace）**：每台站用**自己窗口内 P98** → 弱信号台站波形不再被强台站压平，用于看弱台波形形态。不保留跨台相对振幅，不能用于衰减比较。
- 两种都要出时：统一版留相对振幅，独立版看弱台，**不得互相覆盖**。
- 命名后缀：`_globalP98`（统一）/ `_pertrace`（独立），如 `profile_5_waveform_twave_unbinned_pertrace.png`、`profile_6_envelope_twave_unbinned_R_globalP98.png`。
- **竖构图（--tall，2026-09-02 用户指定"高14:宽11.5"）**：组会/汇报 PPT 里剖面图常要求竖构图。`plot_unbinned_waveform_profiles.py` 已加 `--tall`：`TALL_FIGSIZE = (11.5, 14.0)`（宽×高），只对 `plot_envelope_twave` 生效（包络剖面），输出到 `profiles/tall/` 子目录（不覆盖横版）。⚠️ 竖构图时 FONT_SCALE 也要按新宽度缩放（`TALL_FIGSIZE[0]/7.48` 并重跑 `_apply_rcparams`），否则字体太大；main 里 `if args.tall` 分支只画 Z/R/T 三张 pertrace，不要走 `--only-requested` 全量。
- 权威实现：事件目录 `profiles/plot_unbinned_waveform_profiles.py`（未分箱、默认 25 站全保留），`load_waveforms`/`load_envelopes` 参数化 `comp`(z/r/t)+`norm`(global/pertrace)，`--only-requested` 一次出 8 张（2026-08-27 起：Z 波形 global+pertrace、Z/R/T 包络各 global+pertrace——**Z 也要包络版**，`_name_suffix(..., always_comp=True)` 保证 Z 包络文件名带 `_Z` 前缀），`--snr-min N` 过滤弱台站（2026-08-26 加：SNR>3 时 25→22 站，剔除 BAEL/SBV/BARY；**多档阈值并存时自动输出到 `profiles/snr{N}/` 子目录**，如 snr3/snr6/snr8，文件名带 `_snrN` 后缀）。`--south-africa`（2026-09-02 加）：并入归档南非大陆台站 BOSA/LBTB/SUR/GRM/LSZ（读 `archive_non_madagascar/sacprocess/envelope/` 同格式 npz + `lib/arrivals` 重算走时，per-trace 独立归一化，文件名带 `_withSA` 不覆盖原版；详见 `references/unbinned-profile-comp-norm.md`）。
  - `--zrt-compare`（2026-09-02 加）：**马达加斯加台站 Z/R/T 三分量包络并排对比图**——1×3 子图、`figsize=(32,14)`（高:宽=14:32）、三列共享陆地距纵轴、横轴陆地计时终点 **500s**（`land_tmax=500.0`，临时改全局 `LAND_TMAX` 画完恢复）、**per-trace 独立归一化**（`--norm` 默认 pertrace；用户明确"独立归一化"）、**全部文字不加粗**（子图标题/总标题/x/y 轴标签/台站名都不带 `fontweight="bold"`，用户明确"无需加粗表头和文字内容"）、**台站名只标在 T 列（第 3 子图）波形右侧**（`ax.text(LAND_TMAX-8, y+amp*0.25, sta, ha="right")`，Z/R 列不标台站名）。输出 `profile_6_envelope_zrt_compare_{pertrace,globalP98}.png`。
  - `--south-africa-only`（2026-09-02 加）：**只画南非大陆台站**的全时段剖面——扫描 archive 全部缓存、用包围盒 `(43≤lon≤60 且 -26≤lat≤-11)` 排除岛内台（如 DGOS），纵轴改震中距 `ycol="dist"`（此时 AMP_KM 必须放大，60 而非 8.4，否则波形不可见），输出 `_SAonly` 后缀。体现"信号不好/台站间振幅差异"时用 **global P98**（用户 2026-09-02 明确"统一归一化"）；`--snr-min` 组合时南非台站可能只剩 1-2 站（SNR>8 实测 Z01TG+GRM），`load_rows` 的 `len(rows)<3` 保护需在 sa_only 分支放宽到 ≥1；⚠️ `--snr-min` 会把输出切到 `profiles/snr{N}/` 子目录。详见 `references/archived-stations-and-spike-qc.md`。
  - 配套参数（2026-09-02 加）：`--max-spike-pct 0.05` 毛刺台站剔除、`--clip-amp 3` P98 归一化后振幅裁剪、`--y-min 2000` 纵轴下限跳过空白段。**毛刺检测用 3 点中值滤波残差**（`resid=|w−median_filter(w,3)|`，窄脉冲=毛刺、宽脉冲=真实 P/S 信号；`|w|>3*P98` 会把真实强信号误判为毛刺，不可用）。`--station-table`（同会话加）：生成南非台站 18 列信息表 `stations_SAonly.xlsx`（微软雅黑格式同 step1，含 SNR_Z/R/T、SPIKE%、KEEP，`--snr-min` 组合输出到 snr 子目录）。完整流程与 48→32 站实测、表格生成与坑见 `references/archived-stations-and-spike-qc.md`。
- 🔴 **SNR 筛选：按分量重算，不要以为读一列就完**（2026-08-26 用户定稿："有几个台站 R/T 分量振幅比 Z 大，所以信噪比要另外计算"）：
  - 口径（2026-10-14 起）：**统一噪声基准 SNR** = 20log10( 信号窗 RMS / 阵列噪声中位数 )，2–8 Hz 整段带通后切窗。`stations.csv` 主列 `snr_u` 即此口径（T 分量）；`snr/snr_z/snr_r` 是自噪对照列。完整参数与两个坑 → seismic-twave-analysis `references/snr-unified-noise-baseline.md`。
  - 分量原因：R/T 分量振幅常大于 Z（本案例 ZOBE Z=6.2/R=18.7/T=20.3、SBV Z=5.6/R=9.2、BERG Z=8.0/R=11.4），用 Z 的 SNR 会低估 R/T 台站。
  - **做法**：`plot_unbinned_waveform_profiles.py` 的 `--only-requested --snr-min N` 按分量筛选——`load_rows(snr_min, comp)`：comp=None 读 csv 的 `snr_u`；comp='z'/'r'/'t' 走 `_resp_snr_components()`（读 resp.sac 原始波形 → `compute_snr_unified()`，**直接 import step1 复用 `compute_rms_pair`/`snr_db`**，分母由 csv 头注释解析）。Z 剖面用 SNR_Z、R 包络用 SNR_R、T 包络用 SNR_T。
  - 快速查看三分量 SNR 表：`--print-snr`（逐站打印 SNR_Z/SNR_R/SNR_T + 所用分母）。验证：2026-10-14 重算 25 台与 csv 的 snr_u/snr_uz/snr_ur 最大差 **0.1 dB**（仅四舍五入），≥6 dB 计数一致。
  - 旧 Welch 口径（`compute_snr_welch_time`、`~references/per-component-snr.md`）已废弃，仅存档；旧的"csv snr 不可信（窗口偏移 600 s）"也随 `compute_rms_pair(t_off=...)` 修复而失效——**现行 csv 的 `snr_u` 可信**。
- R/T 包络剖面：读 npz `envelope_r`/`envelope_t`，黑色 fill(alpha≈0.16)+line，同 profile_1 风格。
- ⚠️ 与 §5b 的差别：§5b 的 per-trace 用于**分箱**剖面；本节 per-trace 用于**未分箱**剖面（用户本次明确要未分箱+独立归一化），两者归一化逻辑相同但分箱/纵轴不同。
- npz 缓存键（`waveform_z/r/t`、`envelope_z/r/t`）、脚本函数签名与 5 张输出清单详见 `references/unbinned-profile-comp-norm.md`。

## 4. 🔴 异常台站剔除必须先做（否则绑架全局 P98）

去响应损坏的台站（如 FOMA P98=1.9e25）会把所有波形压扁成平线。
方法：先算各台 P98 → `bad = P98 > median*1000 or P98<=0` → 剔除并打印。

**顺序陷阱**：先算 P98 剔除异常台，**再**定 `n = len(traces)`。
若提前用 `len(traces)` 定 n，剔除后 n 偏大 → 振幅全被压小。

## 5. 🔴 振幅标尺陷阱（用户当场发现"波形看不见"）

❌ `amp = 0.9 / land_span`（陆地跨度 628km → amp=0.0014，波形压成直线）

✅ `amp = 0.42 * min(相邻台站land间距) * y_scale`
    —— 相邻台站最小间距决定波形振幅，清晰且不重叠。

### 5a. 用户要求“波形比例调大”时

- 先确认目标是**显示比例**，而不是改变数据归一化、时间轴、台站筛选或物理量；默认只增大绘图振幅系数 `amp`。
- **先定位权威生成代码**：目标 PNG 可能由事件专用脚本、归档源图或固定驱动复制生成；不得直接调用旧版通用模板替代。若找不到源码，先从驱动脚本、同目录文件、版本/会话记录恢复；不能假定旧 `step1` 函数就是原图标准。
- **必须区分目标图类型**：`profile_1` 包络图和 `profile_2` 全局归一化波形图可能使用同一分箱但不是同一套显示代码；不要因为通用 `step1` 里存在 `amp = 30` 就断定 `profile_2` 的振幅参数也是 30。若专用源码缺失，先报告当前只能确认的参数；不要编造源脚本或直接用不兼容模板重绘。
- 先记录原图的横轴范围、图幅、平滑窗口、台站筛选、归一化和输出尺寸；只修改显示振幅参数，其他参数必须保持一致。若只能对栅格图做后处理，必须明确这是显示层缩放，并保持原横轴/刻度内容不变。
- ❌ **禁止用 PIL/ImageMagick 纵向拉伸成品 PNG 来模拟 amp 放大**（2026-08-23 用户当场发现）：拉伸会把台站间距、坐标轴刻度、字体比例一起放大，用户反馈"图片比例都不对，应该只改波形比例啊"。正确做法是恢复生成脚本、只改 `amp_km`（如 `0.42*BIN_KM*1.6`）后重跑，图幅尺寸保持不变（如 4916×3170）。
- 脚本被删时，从 Hermes 会话库恢复原脚本（见 §9），不要用旧通用模板或拉伸图顶替。
- 保持全局 P98、到时、相对振幅关系和数据处理不变；优先将 `amp` 适度放大（例如 30→45），不要隐式改用逐台站归一化。
- 放大后检查相邻台站波形是否严重重叠；若重叠，优先增加图高或回调 `amp`，不要改变归一化逻辑。
- **参数化避免临时脚本副本**（2026-08-23 起马达加斯加 profile_1/2 已实现）：主脚本加 `--amp-factor`（波形/包络显示倍数）与 `--fill-alpha`（包络填充透明度），变体输出自动带 `_1.6x` 后缀；不要为每个倍数复制 `/tmp/xxx_1.6x.py`，用完即删。示例：`python3 plot_global_normalized_envelope_black.py --amp-factor 1.6 --fill-alpha 0.08`。
- 🔴 **更新锁定标准图后必须同步归档源图**：当 `generate_step1_figures.py` 从 `archive_non_madagascar/process_flow/1_station_distribution_all74/` **复制**到 process_flow 时，只改 process_flow 不更新归档，下次生成会用旧版覆盖回来。改完三张剖面图后用 `cp` 同步归档，并 `sha256sum` 核对三对文件一致（2026-08-23 实测）。
- 用户要求“另外搞一个图”时，必须保留原目标文件，使用明确后缀（如 `_amp45`）输出新图；禁止用临时重绘结果覆盖原图。
- 先确认用户指定的是事件目录中的最终图（如 `profile_1_*.png`）还是 archive 源图；两者不能混淆。若最终图由 driver 从 archive 复制，须明确只更新目标副本，或同步更新源图后再复制。
- **先定位真实事件专用生成脚本和标准参数**：`generate_step1_figures.py` 可能只是复制/重命名 driver，不能作为绘图源；不要用旧通用脚本替代事件专用图。必须核对原图的横轴范围、滤波频段、包络平滑窗口、P98定义、图幅和台站数。
- 若真实源脚本缺失，不能声称“同标准重绘”。保守方案是保留原 PNG 的横轴、刻度、标题、图例和绘图区 x 范围，只做显示层纵向放大，并明确这不是重新计算包络；不得把旧模板生成的不同标准图冒充原图变体。
- 在任何修改前先复制原文件到同目录的明确备份名，并记录尺寸/修改时间；不要把已修改文件误称为原图备份。
- 必须实际重绘用户指定的目标文件，并检查文件存在、尺寸/时间戳已更新；若脚本输出临时文件，先复制/重命名到目标路径再报告完成。
- 报告时同时给出原图与新图的实际路径，以及实际使用的源脚本、`amp`、滤波/平滑参数、横轴范围和台站数，避免用户无法区分变体。
- 🔴 **改图只改用户要求的地方**（2026-08-23 明确要求：“注意改图我没说的地方不要改”）：用户只要求“波形比例放大”就只改振幅系数，不顺手改 fig_h/输出名/平滑窗口/图例等；用户只要求“阴影淡化”就只改填充 alpha，其他参数一律不动。

### 5c. 全记录剖面：事件前窗口与横轴上限

当用户要求“从事件前 10 分钟开始、横轴到 2000 s”时，使用事件起算坐标：

```python
T_MIN = -600.0
T_MAX = 2000.0
m = (time >= T_MIN) & (time <= T_MAX)
```

先检查已有缓存或 SAC 时间轴确实覆盖 `-600 s`；本案例的缓存字段 `time` 是相对事件起算，且可覆盖 `-600 s`。横轴修改只应通过 `set_xlim(T_MIN, T_MAX)` 或对应源码参数完成，不要裁剪数据后重新推断 origin。

全记录图仍需保持原有震中距排序/分箱、全局 P98、2–8 Hz 波形、包络平滑、到时标记和显示压制参数；如目标图由已删除的事件专用脚本生成，应优先从会话记录或归档脚本恢复该脚本，再只改 `T_MIN/T_MAX`。

- 真正的统一全时段版不能只改 `xlim`：同步将用于实际裁剪的逐台显示终点设为公共上限，保留真实缺口和采样终点。横轴右端只剩少数道时，先比较逐台原始记录终点与实际绘制终点，区分缺档和人为截窗。用新后缀保存图与逐台表，不覆盖原逐台截窗版。
- 陆地计时绘图超过缓存截窗时, 优先找生成该缓存的上游整段带通同分量记录. 先验各台 `SAC b-o-ocean_km/V_OCEAN` 后的覆盖和数据缺口, 按原时间网格在有效范围内插值, 与旧缓存公共段核对时间和波形. 仅改变绘图窗, 不重复滤波、不外推或补零、不改引擎输入.

本次案例的恢复线索和验证要点见 `references/madagascar-full-origin-window.md`。

## 5b. 独立归一化需要分箱和固定振幅标尺

当目标是检查每个弱台站的波形形态时，可用**每台站独立 P98**；这不保留跨台相对振幅，不能用于衰减比较。

- 按用户指定宽度分箱（常用 10 或 20 km），每档取 SNR 最高台站；即使不设 SNR 最小阈值，也用此规则避免相同/极近陆地距离导致振幅标尺趋近 0。
- 纵轴放在分箱中心；右侧标签写明实际选中台站及其原始陆地距离。
- 波形/包络振幅按分箱宽度固定：`amp = 0.42 * bin_km`（20 km 分箱即 ±8.4 km），清晰且不相邻重叠。
- 常规 T 波窗可用黑色 2–8 Hz 波形 + 上侧单边红色半透明 Hilbert 包络及红线；到时用转换至陆地计时后的连续拟合虚线，不画圆点或各台短竖线。

全记录的陆地计时版本（-200 至 +600 s、纯单边 6 s 包络、P/S/T-P/T-S 四条拟合线）见 `references/full-record-land-time.md`。

### 5d. 用户明确要求“未分箱、未做 SNR 筛选、无包络线”的原始台站剖面

这是检查完整台站阵列与原始波形形态的独立图类，**不得沿用默认的分箱选优、SNR 阈值或包络叠加逻辑**。

1. 从 `stations.csv` 读取全部记录；仅因对应波形缓存/数据文件不存在、窗口不覆盖或数据全为非有限值而跳过，并在运行输出中列出跳过原因。
2. 不读取或判断 `snr` 数值，不应用经度范围、`EXCLUDE_STATIONS`、距离分箱或“每箱 SNR 最高”规则；相同陆地距离的多个台站也必须全部保留。
3. 距离比例剖面的纵轴用每个台站的**实际** `land_km`，按 `land_km, station` 排序，不能替换为分箱中心；T 波图可在每条波形旁标出台站名。
4. 只绘制 `waveform_z`（或用户指定的分量），禁止 `fill_between`、`envelope_*` 曲线或任何 Hilbert 包络图例。为保留跨台振幅关系，仍在每张图各自横轴窗口内计算一次全局 waveform P98。
5. **全时段图**使用相对发震时刻（本案例 `-600–2000 s`）：T-P/T-S 含各台不同海洋路径，只绘制逐台理论到时圆点，不能拟合单条到时线。
6. **T 波时段图**使用陆地计时 `t_land = t_abs - ocean_km / 1.48`（本案例 `-100–700 s`）：T-P/T-S 可用强制过 `(0 s, 0 km)` 的理论拟合虚线；明确标注 `t=0` 为理论海洋段结束、陆地传播起点。
7. 输出文件名应清楚含 `unbinned`，例如 `profile_4_waveform_full_origin_unbinned.png` 和 `profile_5_waveform_twave_unbinned.png`，保留现有标准图不覆盖。

马达加斯加 Mw 6.2 的可复用实现参考：`process_flow/1_station_distribution/profiles/plot_unbinned_waveform_profiles.py`；它使用 2–8 Hz 去响应缓存，并按上述规则输出两图。⚠️ 2026-08-26 目录整理后脚本在 `profiles/` 子目录（见 §11a）。

### 5e. 独立台组的多分量波形剖面

- 混合新旧来源先统一物理量：已有速度 SAC 可复用；补入的原始记录配同 location 同通道的完整响应转速度。旧 SAC 若无法证明原始连续性, 优先与数据中心同事件的原生 miniSEED 核对缺口、样点网格及共同区间, 不从单个 SAC 的头段推断全窗连续。整段滤波后按 UTC 样点对齐三道，不用 SAC 文件名当发震时刻，不填真实缺口。比较跨分量相对振幅时，各列共用窗口内全局 P98 和同一物理振幅标尺。
- 近同距台站需要分道显示时，保留陆地距离排序并在每道标签中写真实距离，轴名为“台站及陆地距离”，不把道位置标成连续 km。不要擅自把已确认的连续距离图改版。
- 从逐道归一化的母图增做三分量全局版时，在原脚本加单独模式，沿用台站、时窗、到时和已带通的长记录。`p98 = np.percentile(np.abs(np.concatenate(windowed_traces)), 98)` 汇总全部台站及分量。`gain = half_spacing / (peak_all / p98)` 用全图最大的绝对振幅约束道间显示，画 `offset + (trace / p98) * gain`，不逐道调幅或削顶；新增面板后单独核对台名列与距离列的表头间距。
- 要求放大且不限幅时，改用显式固定 `gain`，不让全局最大峰值反向决定显示比例；根据 `offset + gain * trace / p98` 的实际极值扩展纵轴，而不是 `clip`。剔台仅作用于出图，先剔再算 P98；波形和单侧包络若要并排对照，用同源同旋转的长道先取 Hilbert 模、按项目指定窗长平滑再截窗，两图用同一波形 P98、显示系数和纵轴范围。
- 若短陆段 S 走时回退速度与 Love 相同，T-S 与 T-Love 理论到时可以重合。用逐台短标记时，上下分两段、横坐标不动；不误报为实测到时重合。
- 比较路径假设时先确认“直达”的定义。若指投影直线，注明投影；在线段上反投影、按球面累计弧长重采样后取地形，不能把图幅平面距离当传播距离。固定地形分辨率、海陆判据、走时函数；两栏共用同一套参考海段时移、台序、Z 样点和 P98，仅改逐台理论标记。另存各相 `t_alt - t_ref`，否则各自扣海段会把要比较的海段走时差消掉。

## 6. SNR 过滤与分箱选择

从 `stations.csv` 的 `snr` 列过滤；阈值必须写在图标题和运行输出中。按当前马达加斯加事件标准：

1. 先按陆地距离分箱（常用 20 km）；
2. 每个分箱选择 **SNR 最高**的台站；
3. 再绘图，纵轴使用分箱中心的陆地距离，起点为 0 km；
4. 异常台站可通过显式 `EXCLUDE_STATIONS` 剔除（如 BITY），不要只依赖 SNR 阈值。

如果用户指定 `SNR > N`，必须使用严格大于关系 `snr > N`，不是 `>=`。

> 🔴 **改阈值/频段等参数后必须同步标题字符串**（2026-08-23 实测）：脚本里的 `ax.set_title("...SNR >3 dB...")` 是写死的，不会随 `SNR_MIN` 自动变。只改 `SNR_MIN` 重绘后，用户会问“表头没变”。重绘后 OCR/检查标题，把 `"SNR >3 dB"` 这类旧值一并改成 `"SNR >6 dB"`（docstring 注释里的也要改，保持脚本自洽）。

> **SNR 跨表不一致排查**：同一事件新旧 `stations.csv` 的 SNR 值系统性不同时，通常是 SNR 窗口/口径版本不同（已实测复现归档表与当前方法的对应关系），历史版本表见 `references/snr-method-versions.md`。
> **现行口径（2026-10-14）** = 统一噪声基准：20log10(信号窗 RMS / 阵列噪声中位数)，2–8 Hz 整段带通后切窗；csv 主列 `snr_u`（19 列）。跨表比较前先确认列存在且分母相同。

## 6b. 统一归一化与局部显示压制

- **相对振幅分析**：所有分箱台站共享同一个窗口内全局 P98。
- 若个别台站主导全局 P98，用户可明确指定显示压制系数；压制只作用于指定台站，必须在图标题与输出中说明，不能隐式压制。
- **弱信号形态检查**：仅在用户明确要求时使用逐台 P98；该图不能用于台站间振幅比较。

### 6c. 台站看起来“特别高” ≠ 被放大（先查数据再下结论）

全局 P98 归一化保留各台站相对振幅。某台站波形/包络明显高于相邻台站时，先核对数值再回答用户：

1. 读该台站 2–8 Hz 波形 P98（`np.percentile(np.abs(waveform_z[m]), 98)`），与相邻台站比较；
2. 查压制集：只有压制集内台站被 ×0.6 等系数，其余一律 ×1.0；
3. 若该台站 P98 本来就大（如 TANS=4.2e-08 仅次于 CPSM），它在图里就是满幅显示，属于真实振幅而非放大；1.6×/1.43× 等显示系数对所有台站一视同仁，不改变相对比例。

确认后才向用户解释；若用户希望该台站也压制，把站名加进压制集即可。

## 7. 到时标注：按横轴坐标系选择

### 7-0. 🔴 先声明走时口径（它决定理论线落在哪）

| 口径 | 陆地段 | 差（626 km 陆地距实测） |
|---|---|---|
| 论文式(1) 恒速 | `land_km/6.0`(P)、`land_km/3.6`(S) | — |
| 本包默认（投影走时） | `tt_t()` = `pygmt.project` 大圆投影分段 + TauP(iasp91) 陆地段走时 | T-S 早 24 s、T-P 早 21 s |

- 两套**只在陆地段**不同（海洋段都是 `ocean_km/1.48`）：626 km 陆地距时 TauP 149.5 s（等效 4.19 km/s）vs 恒速 173.9 s —— 水平距离在 iasp91 里走折射波，平均速度高于 6.0/3.6。
- 同一台站两套到时会给出相反的"理论线是否落在观测包络峰上"结论（恒速式 T-S 压在包络主峰 1272.5 vs 峰 1278 s，93% 峰高；投影走时落在上升沿 1248.2 s，63%）。用户会拿论文图逐条对峰，**先弄清论文用哪套再画**。
- ⚠️ 换口径 = 重算 `stations.csv` 的 `tt_tp/tt_ts` 并整链重跑（剖面线、偏振窗、F-K 窗一起移动）；只在作图时换线会让两套口径并存。
- 复现论文图时按论文口径画（`process_image.py --tt-paper`），并在复现说明里注明本包默认口径与论文的差异。口径核证的完整流程（正文/SI 关键词检索、论文背后工具的源码、量化差异）见 skill `seismic-paper-reproduction`。

### 陆地计时剖面（推荐 T 波图）

横轴定义为 `t_land = t_abs - ocean_km / 1.48` 时，海洋段已扣除；T-P/T-S 只保留陆地传播项。用**强制过原点的最小二乘拟合线**，使两条线从 `(0 s, 0 km)` 出发，允许各台站理论走时存在少量残差：

```python
# x = 每个台站的 T-P 或 T-S 陆地计时；y = land_km
slope = np.sum(x * y) / np.sum(x**2)  # 强制 y = slope*x 通过原点
y_fit = np.linspace(0, land_max, 500)
x_fit = y_fit / slope
ax.plot(x_fit, y_fit, color=color, ls='--', lw=0.65)
```

- T-P=蓝、T-S=紫；默认使用连续细虚线，不画圆点或逐台站短虚线。
- 若横轴仍为相对发震时间，T-P/T-S 会包含不同海洋路径，**不能按陆地距离拟合一条线**；先转为陆地计时。
- P/S 在陆地计时坐标中不从 T 波上岸原点出发，通常不画过原点拟合线。

### 单台窗图

仅在单台图或不适合连续拟合时，才用圆点 + 短竖虚线；颜色：P 绿 / S 橙 / T-P 蓝 / T-S 紫。

### 相对发震时刻（origin-time）剖面：T-P/T-S 用黑/灰圆点（2026-08-23 用户定版）

横轴为相对发震时刻（`Time from event origin`，如 `profile_3_waveform_full_origin.png`）时：

- T-P/T-S 包含不同台站的海洋路径，**不要用单一直线拟合连接**（`np.polyfit(x, y, 1)` 会把不同海洋段路径差异错误平均，虚线偏离实际到时点）；
- 用户明确要求：**T-P 黑色圆点、T-S 灰色圆点**（`#666666`），带白边 `edgecolors='white'` 便于与波形/包络区分；
- P/S 仍保留理论到时虚线（绿/橙）；
- 图例用圆点样式标注：`Line2D(marker='o', color=c, markeredgecolor='white', lw=0, label='T-P theoretical arrival')`。

**标题/横轴不加粗（2026-09-02 用户定版）**：`profile_3_waveform_full_origin` 这类全时段剖面图的**图标题和 x 轴标签不加粗**（`fontweight='bold'` 去掉），y 轴标签保留加粗。实现于 `step1_profiles.py` 的 `plot_full_origin`：`ax.set_xlabel(..., fontsize=10*FONT_SCALE)`（无 bold）、`ax.set_title(..., fontsize=12*FONT_SCALE, pad=...)`（无 bold）、`ax.set_ylabel(..., fontweight='bold')` 保留。

### 7b. profile_3 风格复刻函数 `plot_full_p3style`（2026-09-02 加）

当用户说"按 profile_3 这个风格画"（针对任意台站集合——马达加斯加岛内或南非大陆）时，
用 `plot_unbinned_waveform_profiles.py` 的 `plot_full_p3style()` 复刻 profile_3 视觉风格：

- 灰波形 `#888888` lw0.35 alpha0.45 + 红包络 `#d62728`（fill alpha0.14 + line lw0.65）
- **P 绿虚线、S 橙虚线连线**（按 y 排序 plot，非拟合线）；**T-P 黑圆点、T-S 灰圆点**
- 纵轴 `ycol="dist"`（震中距），马达加斯加 y_min=1000、南非 y_min=2400（跳过空白段）
- 标题/x 轴标签不加粗（同 §7 profile_3 定版），y 轴标签加粗
- 支持 `suppress_stations`（如 CPSM/FOMA ×0.6 压制，图例注明）
- 调用：`--p3-style` + （默认马达加斯加 / `--south-africa-only`），配 `--snr-min 3`
  时马达加斯加 20 站、南非 6 站（GRM/Z01TG/B05MO/Z06GL/Z04NN/B10PP）
- 输出 `profile_3_waveform_full_origin_{snrN}_{Madagascar|SAonly}.png`

## 8. 波形+包络风格（BOSA 一致）

- 黑线波形 `lw=0.4` + 红色半透明填充包络 `fill_between(alpha=0.18)` + 红线 `lw=0.8`
- 包络：`uniform_filter1d(np.abs(hilbert(data)), size=max(int(5*sr), 3))`
- 🔴 **复用 npz 缓存时平滑窗长从缓存自身读，不要假设 `delta`**：`size = int(round(smooth_seconds/delta))`，两个键就在 npz 里；实测 20 sps → 120、40 sps → 240，若按"采样 0.25 s"去猜会算成 24/12、与缓存差一个量级，闭环自检（§8a 的 max|Δ| = 0）立刻失败。剖面直接沿用 `envelope_*` 缓存比按参数重算更稳，前提是先把这两个键打印出来核对。

### 8a. 🔴 包络平滑会压低峰值（不是 bug，也不是振幅量）

2–8 Hz 波形的振荡周期只有 0.125–0.5 s，而平滑窗 3–8 s 比它大 20–60 倍。对非负包络做长窗平均必然压峰，实测（同一 T-S 波包，包络峰 / 波形峰）：

| 包络后处理 | 包络 < 波形 的时间占比 | 包络峰 / 波形峰 |
|---|---|---|
| 裸 `\|Hilbert\|` | 0.0% | 1.00 |
| 3 / 6 / 8 s 矩形平均 | ~20.7% | 0.61 / 0.52 / 0.51 |
| 0.25 Hz 零相位低通 | 20.6% | 0.64 |
| 8 s 滑动最大值 | 0.0% | 1.05 |

规则：
- 包络线"钻进波形内部"先归因于平滑压峰，别去查数据；**平滑包络不能当振幅量用**（能量/衰减/相对振幅比较一律用裸包络）。
- 要包络严格包住波形 → 滑动最大值（`maximum_filter1d`）或 `--env-smooth 0`；要平滑又保峰 → 滑动最大后再叠加 1–2 s 短平均。
- ⚠️ 用包络峰对齐理论到时时必须写明平滑尺度：峰位随窗长移动（同一 T-S 波包 3 s → 1279.6 s、6 s → 1278.0 s、8 s → 1268.5 s）。
- 包络定义口径：`\|Hilbert\|`（解析信号模）与 Seizmo `solo/envelope.m` 的频域 `(1+sgn(ω))` 乘子等价；**闭环自检**：`np.abs(hilbert(waveform_z))` 应与 npz 的 `envelope_z` 逐点完全相同（max|Δ| = 0），按脚本参数从去响应 SAC 重算与存盘比应在浮点量级（1e-16；1e-12 量级说明落盘 float32 截断或输入不同）。
- **“0.25 Hz 低通相当于几秒平滑”**：0.25 Hz 四阶零相位低通 ≈ **3.1 s**（零相位 ENBW 4σ 折算；单向因果实现阶跃 10–90% 上升 1.55 s），而 6 s 矩形滑动平均 ≈ **6.9 s** —— 两者差一倍多，别把 `--env-mode lp` 与 `--env-smooth 6` 当同一尺度的替代。量法（换数据后自查）：`env_post.max()/env_raw.max()` 比峰值保持率、`(env_post < np.abs(x)).mean()` 比穿透时间占比。
- F-K 输入用的是另一条链（同一带通后 → 0.25 Hz 低通 → 抽到 2 Hz），与剖面 npz 的平滑窗不通用，两者不要互相比数值。

### 8b. `process_image.py` 开关速查（预处理图 / 包络 / 到时口径）

剖面图的上游是 `process_image.py`。它已内建一批开关，**变体不要另写脚本**（改图前先 `grep -n` 确认开关是否已存在）：

| 开关 | 作用 |
|---|---|
| `--only SA16,SA18` | 只处理指定台站 |
| `--figs 1_raw,2_remove_response,bandpass_2-8Hz,3_spectrogram,packet` | 只出指定图（`packet` 需同时加 `--packet`；默认不含） |
| `--skip-resp` | 不重写 `remove_response/*.sac`（只出图/包络） |
| `--out-suffix _sq` | 图件与包络 npz 加后缀 → **试验版本不覆盖正式产物**；用户确认后去掉后缀重跑即为覆盖 |
| `--xmax 2000` / `--square` | 横轴上界 / 1:1 方图（**作用于 raw、decon、bandpass、packet、spectrogram 五类**；2026-09 起 `plot_decon`/`plot_bandpass` 也读 `FIG_SQUARE`，写死的 `figsize=(FIG_W, FIG_H)` 是唯一要改的地方） |
| `--env-smooth SEC` | 包络平滑窗长（≤0 = 裸 `\|Hilbert\|`） |
| `--env-mode mean\|max\|lp` | 矩形平均（默认）/ 滑动最大值（严格包住波形）/ 0.25 Hz 低通（论文 F-K 口径）——压峰比见 §8a |
| `--tt-paper` / `--tt-both` | T-P/T-S 换成论文式(1) 恒速 / 同图叠画两套（实线=射线理论、点线=恒速） |
| `--packet` | 出波包图（2–8 Hz 波形 + 包络 + 到时线） |

- `FIG_XMAX` / `FIG_SQUARE` 是全部图型共用；新增图型照抄 `figsize = (FIG_W, FIG_W) if FIG_SQUARE else (FIG_W, FIG_H)` 一行即可。
- ⚠️ 各图型共用同一命名模板 `{sta}_{sfx}{ENV_SUFFIX}.png` ⇒ 不加 `--out-suffix` 时方图会**原地覆盖**同名的原比例图。要留下旧版先 `mv` 到 /tmp 备份再重跑（同类坑见 `references/wsl-share-png-write-lock.md`），跑完 `ls -la --time-style=full-iso` 核对时间戳真的更新了。
- 用户要求"整套图统一 1:1"时：五类图一次跑齐（`--figs 1_raw,packet,2_remove_response,bandpass_2-8Hz,3_spectrogram --packet --square`），原比例版本直接删/覆盖，旧版备份留在 /tmp 并在汇报里给出路径。
- 台站分布图（区域图 + 局部放大双面板、沙滩球、波来向大圆线段）的 PyGMT 配方与坑见 `references/pygmt-station-map.md`。
- 出图比例用 `bbox_inches='tight'` 时，1:1 目标会得到 ~0.97–1.02 的实际宽高比，属预期裁边，不是布局错。

## 9. 事件专用绘图脚本被删除后的恢复（Hermes session DB）

事件目录里的专用绘图脚本（如 `plot_global_normalized_snr_suppressed.py`、`plot_full_origin_distance_section.py`）被清理删除后，可从 Hermes 会话数据库恢复：

- 库：`~/.hermes/state.db`；表：`messages`；
- 检索 `tool_calls` 列（JSON，含 `write_file`/`patch` 调用参数）和 `content` 列包含脚本名的行；
- 提取初始 `write_file` 的完整 content，再按 id 升序应用该脚本的所有 `patch`（old_string→new_string）；
- 重建后先 **cp 备份现有锁定 PNG**，再用原参数重跑验证（对比输出 PNG 尺寸 + 标题 OCR + 分箱台站数；字节 hash 可能因 matplotlib 渲染版本不同而不一致，要向用户如实说明）；
- 恢复的脚本写回事件目录供后续直接改参数。
- **会话库没有 write_file 时**：从 `__pycache__/*.cpython-314.pyc` 用 `marshal.loads(data[16:])` + 遍历 `co_consts` 恢复全部字符串/数字常量，再重建脚本（2026-08-23 对 `plot_global_normalized_envelope_black.py` 实测成功）。⚠️ pyc 可能是中间版本：重建后核对图幅尺寸，若与锁定图不符（如 4906 vs 4916×3170），以锁定图尺寸为准调整 fig_h 公式。

完整 SQL 配方见 `references/recover-deleted-plot-scripts.md`。

⚠️ **重放 patch 时的提取陷阱（2026-10-15 实测）**：后续修改常用 execute_code 批量跑
`for i, (o, n) in enumerate([...])`，ops **内联在 enumerate 里而不是 `ops = [...]` 赋值**。
只找名为 `ops` 的 Assign 会漏掉这一批，恢复出的是**中间版本**（本次漏掉的两个 patch 恰是
`AMP_FRAC 0.80 -> 0.55` 和站名字号 `6.0*FONT_SCALE -> 6.0`，看图才发现字号不对）。
正确做法：`ast.walk` 扫**所有**「元素均为二元字符串元组的 List」，逐个 `.count(old)==1` 后替换。

⚠️ **恢复后必须做 md5 硬验证**：把恢复脚本 `importlib` 进去、覆盖其模块级 `OUTD` 到 `/tmp/ref` 跑既有模式，
再与磁盘上尚未被覆盖的旧 PNG 比 `md5` —— 相同才算恢复到位（本次 land/abs 命中 `1445789 / 1139926` 两个原字节数）。
比"看着像"可靠，也能一次证伪"我加的新功能改坏了既有图"。

## 10. 输出图件命名（2026-08-23 用户定版）

- 成品图文件名**不带地区/事件名**，只说明图的内容类型：
  - `profile_1_envelope_globalP98.png`、`profile_2_waveform_global_normalized.png`、`profile_3_waveform_full_origin.png`
  - `station_map_all_names.png`、`station_map_top3.png`
- 同图不同参数版本用清晰后缀（如 `_1.6x`）；废弃的临时版本直接删除，不留 `_same_standard`/`_amp45` 之类杂名。
- 改名后必须同步更新生成脚本（`generate_step1_figures.py` 等复制/移动映射）与事件锁定参考文档，避免复制链路断链。

## 11. 步1 脚本整合（2026-08-23 马达加斯加定版）

用户要求"第一步"整理成两个脚本（参数集中在文件顶部，便于以后修改）：

- **`step1_profiles.py`**：三张剖面图合一（图1 包络 / 图2 波形 / 图3 全时段 origin-time）。变体不再复制 /tmp 脚本，用参数生成：`--amp-factor 1.6/2.0`、`--fill-alpha 0.08`，输出自动带 `_1.6x`/`_2.0x` 后缀；`--envelope/--waveform/--full-origin` 可选单张。
- **`step1_map_and_table.py`**：台站表格（stations.xlsx/csv）+ 两张分布图（all_names/top3）；`--map-only` 只重画图。
  - 🔴 **`compute_station_rows` 必须带 `LON_MIN/LON_MAX` 经度过滤**（如马达加斯加 43–60E），否则会把全部台站写进表（实测漏掉过滤后 74 站全入表，而当前表应为 25 站）。
  - 表格 SNR（2026-10-14 起）：**统一噪声基准** = 20log10( 信号窗 RMS / 阵列噪声中位数 )，2–8 Hz 整段带通后切窗，实现在 `compute_rms_pair`/`snr_db`（csv 主列 `snr_u`；实现细节见 seismic-twave-analysis `references/snr-unified-noise-baseline.md`）。
    ⚠️ 旧的 `compute_snr_welch(data, delta, tt_p, tt_tp, tt_ts)`（信号窗 [T-P−20, T-S+100]）已于 2026-10-14 废弃，`references/snr-method-versions.md` 仅作历史存档。
- 旧脚本（plot_global_normalized_*.py、plot_full_origin_distance_section.py、plot_station_map_final_madagascar.py、step1_station_table_and_map.py、generate_step1_figures.py）已于 2026-08-23 删除：删除前 grep 确认事件目录内无其他 .py 引用，并同步清理 `__pycache__` 与 skill 锁定参考文档。

### 11a. 目录整理：maps_info/ + profiles/ 子目录（2026-08-26 用户要求）

> 🔴 **2026-09-28 已被新规范取代**：用户定稿「步1 全部平铺、不分子文件夹」——新事件的 `1_station_distribution/` 直接放 `station_map_*.png`、`stations.xlsx/csv`、剖面图与全部脚本（记录剖面 `plot_record_sections_abs_land.py` / `record_section_abs_land_3x2.png` 也平铺在此）。**已有事件仍保持 `maps_info/` + `profiles/`**（用户点名再改）。下面记录的是旧布局与迁移要点，用于读懂旧事件目录。

用户要求"分布图和信息放一起、剖面图放一起"，`1_station_distribution/` 已重组为：

```
1_station_distribution/
├── stations.csv              # ⚠️ 必须留在根目录！下游 30+ 脚本硬编码引用此路径
├── maps_info/                # 分布图 + 信息表 + 地图脚本
│   ├── station_map_{all_names,top3}.png
│   ├── stations.xlsx / stations_madagascar_only.xlsx
│   └── step1_map_and_table.py
└── profiles/                 # 全部剖面图 + 剖面脚本
    ├── profile_{1..6}_*.png
    ├── snr3/ snr6/            # SNR 筛选档位（--snr-min 3/6 自动生成，见 references/unbinned-profile-comp-norm.md）
    ├── step1_profiles.py
    └── plot_unbinned_waveform_profiles.py
```

- 🔴 **`stations.csv` 不可移动**：`process_flow/1_station_distribution/stations.csv` 被单台分析/转换点/FK 等 30+ 脚本硬编码引用（`grep -rn "1_station_distribution"` 可查），移动即破坏整个下游。
- 移动脚本后**必须同步改脚本内路径**：`step1_map_and_table.py` 的 xlsx/地图输出 `MAP_DIR=maps_info/`，但 `stations.csv` 仍写根 `OUT_DIR`（`write_station_table` 里 csv_path 单独用 `OUT_DIR / "stations.csv"`）；`step1_profiles.py` 与 `plot_unbinned_waveform_profiles.py` 的 `OUT_DIR` 改 `profiles/`，`CSV_PATH` 仍指根目录。
- 改完路径用 `py_compile` 三脚本 + 实际重跑验证输出落位、`stations.csv` 未被破坏。
- 以后运行：`python3 maps_info/step1_map_and_table.py`、`python3 profiles/step1_profiles.py`、`python3 profiles/plot_unbinned_waveform_profiles.py [--only-requested]`。

### 11b. 频谱图剖面（Spectrogram Section，2026-08-27 用户定稿）

用户：将 SNR>8 的波形画三频谱图的波形剖面图，分别画 Z/R/T 的，直接将对应的图排列放两列，纵轴按照震中距排序。

- **图型**：不是波形/包络剖面，而是每台站一张**频谱图**（0-10 Hz、viridis、P2-P95 全局统一色标），按震中距排序排成 **2 列**（每列从上到下，先左列后右列；16 站=左8+右8，17 站=左9+右8）。
- **每分量一张大图**（Z/R/T 分开），不要在一张图里标识三分量。
- **时间基准（2026-09-02 用户定稿 = 0–2000 s，非全时段）**：用户先要 T 波窗口（陆地计时 [-100,700]s），随后明确"不要仅T波时段的，要全波形时段的"→ 曾改为相对发震时刻全时段（-600~3600s）；2026-09-02 用户再改 → **0–2000 s（相对发震）**：`LAND_TMIN, LAND_TMAX = 0.0, 2000.0`（理论到时都在 2000s 内，跑前先 `max(tt_tp, tt_ts)` 确认）。x 轴刻度 `MultipleLocator(400)`（0/400/800/1200/1600/2000）。⚠️ 全时段/0-2000s 下不能用陆地计时对齐（各台站时间轴会被平移不同量，失去统一可比性）；陆地计时只用于 T 波窗口剖面。
- **理论到时虚线（2026-09-02 用户定稿 = 统一白色、一前一后、不区分颜色）**：原 T-P 蓝 `#4d9fff` / T-S 紫 `#9467bd` 已否决，两条都画 `ax.axvline(tt, color="white", ls="--", lw=0.6, alpha=0.9)`（T-P 在前、T-S 在后），不要再分色。
- **图例（2026-09-02 用户定稿 = 表头文字右方紧贴）**：子图标题左侧 = 台站名+震中距（`ax.set_title(f"{sta} (dist km)", loc="left", ...)`），右侧紧贴图例 `ax.set_title("-- T-P -- T-S", loc="right", color="white", bbox=dict(fc="#333333", ec="none", alpha=0.75, pad=1.5))`。⚠️ 白字必须加深色底框（bbox），否则白字在白底标题区不可见（实测踩坑）；图例文字用 ASCII `--` 不用中文破折号（字体兼容）。
- 🔴 **数据源 = 去响应未带通 SAC，不是 npz 缓存**（2026-08-31 用户追问"要用去响应的波形频谱图"后修正）：直接读 `sacprocess/remove_response/*_resp.sac`（de-response 速度、未滤波），Z=BHZ，R/T=BHN/BHE 按 baz 旋转；**不能用 npz 缓存的 `waveform_{comp}`**（那是 2-8 Hz 带通后，频谱只在 2-8 Hz 有能量，画全频谱是错的）。台站匹配用 `*.{STA}.*BHZ*_resp.sac` 通配（G.FOMA.00.BHZ.Q 与 XV.ZOBE..BHZ.M 并存，双点模式匹配不上）；三分量采样数可能差 1（168001 vs 168000），取公共长度 `nl = min(len(trz.data), len(n), len(e))`。
- 实现：事件目录 `profiles/plot_spectrogram_sections.py`（`--snr-min 8` 默认，`--comp z|r|t` 可选单分量）。频谱参数与预处理 `plot_spectrogram` 同口径：hann、nperseg=12.8s、noverlap=93.75%、nfft=2×。
- **spectrogram 时间轴坑**：`scipy.signal.spectrogram` 的 ts 相对数据起点，映射到绝对时间用 `t_at_ts = t_abs[0] + ts`（不能自作聪明减 ts 中值）；掩码 `m` 是时间维 `(nt,)`，取数据用 `Sdb[:, m]`（不是 `Sdb[m]`，后者按行索引会维度错乱）；各台站频谱时间点数可能差 1（如 5235 vs 5236），全局 vmin/vmax 需 `ravel()` 后拼接，不能直接 `np.concatenate(Sdb[:,m])`（维度不齐报错）。
- 输出命名：`spectrogram_{COMP}_full_snr{N}.png` 在 `profiles/snr{N}/`（全时段版；旧 twave 版删除）。
- **布局索引**：两列排布用 `col_i, row_i = divmod(idx, nrow)`（`nrow=(n+1)//2`），即先排满左列再右列；不要写成 `divmod(idx, ncol)`（那是两行多列，会 IndexError）。
- **异常台站标记（2026-08-31 名单定稿）**：用户要求"那几个异常的台站名字下面画个线"——在台站名标题下加下划线。**异常定义 = Z 分量 SNR 小（≤8）但 R/T 分量 SNR 大（>8）**；马达加斯加实测名单 **SBV、ZOBE、MMBE、MAJA**（Z=-1.6~6.1 dB，R/T=9.5~20.1 dB）。判定脚本：读 stations.csv 的 snr/snr_r/snr_t 三列，`(snr_r>8 or snr_t>8) and snr<=8`。
- **布局间距（2026-08-31 用户定稿）**：两列排布 `hspace=0.54, wspace=0.22`（列间距保持默认 0.22 不动，只调行间距）；图高 `fh = 8.0 + 1.55*nrow`；显式 `gridspec_kw={"top":0.90, "bottom":0.08}`；**总标题紧贴第一行图上方、只留约 0.5 行空白**：`suptitle_y = gs_top + 0.5 * row_h`（`row_h = (gs_top-gs_bottom)/nrow`），不要用固定 y=0.97（会与第一行图之间留大片空白，用户明确要求"表头向下移动一些，不用留这么多空白"）。
- ⚠️ **台站数口径**：频谱剖面默认用 stations.csv 的 SNR（2026-10-14 起主列 `snr_u` = 统一噪声基准、19 列 csv），与剖面图 `_snr8` 系列（npz 带通 + 旧口径）可能差 1–2 站——两套口径并存时向用户说明；本项目自 2026-10-14 已统一到 `snr_u`，旧 `_snrN` 图仅存档。

## 12. 剖面图文字设置 = plotting-standards rcParams（2026-08-23 用户要求）

用户要求剖面图文字符合制图标准（`plotting-standards` skill 通用规范）。`step1_profiles.py` 已实现，新剖面脚本照抄此 rcParams 块：

```python
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
    'font.size': 9,
    'axes.labelsize': 10, 'axes.titlesize': 10,
    'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8,
    'axes.linewidth': 0.6,
    'xtick.direction': 'in', 'ytick.direction': 'in',
    'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})
```

- 轴标签 10pt（8–10 规范内；旧 11pt 超规范）、标题 12pt（10–12 内）、刻度 8pt、图例 8pt；
- 去上、右边框：`for spine in ('top', 'right'): ax.spines[spine].set_visible(False)`（只留左、下）；
- 图内文字全英文且物理量带单位（`Time from event origin (s)`、`Land distance (km)`）；
- ⚠️ 应用 rcParams + 去边框后，`bbox_inches='tight'` 输出尺寸会略变（如 4916×3170 → 4882×3131），属预期，不是 bug；改后必须 `cp` 同步归档源图并 sha256sum 核对。

## 13. 大图字号等比缩放 + 图例/标题/站名排版（2026-08-23 用户定版）

图幅 18 in 宽的工作图上，固定 8–10pt 文字在整体中显得极小（用户："整体图片很大，问题太小了，要保证比例不变"）。

- **字号随图宽等比缩放**：`FONT_SCALE = FIG_W_IN / 7.48`（期刊双栏 7.48 in 为基准，≈2.41），所有字号（font.size、轴标签、标题、刻度、图例、站名）乘以 FONT_SCALE；改大小调 `FIG_W_IN` 或基准即可。⚠️ `FONT_SCALE` 必须在 rcParams 块**之前**定义，否则 `NameError`（2026-08-23 实测）。
- **图例**：竖排单列（`ncol=1`），放在绘图区**右侧外边顶部**：`loc='upper left', bbox_to_anchor=(1.01, 1.0), borderaxespad=0`，并 `subplots_adjust(right=0.86)` 留出右侧条带。放图内右上角会盖住最上面的波形和台站名（用户明确纠正："最上面的波形和名字被盖住了"）。
- **图例文字简介化**：波形不进图例；包络只写 `Envelope`（不写 "6 s smooth"）；到时只写 `T-P theory` / `T-S theory`；压制项如 `CPSM/FOMA ×0.6`。
- **标题简介化**：只写剖面类型 + 事件信息，如 `Waveform profile | 2013-08-17 Mw 6.2`；去掉地区、SNR、分箱等冗余（细节进图例或脚本参数）。
- **用户说"表头文本太多"时（2026-08-27 定稿）**：剖面图标题默认砍掉 `Unbinned` 和 `2–8 Hz` 频段，保留核心三元组「类型 + (分量, 归一化) + 事件」，如 `Envelope profile (Z, global P98) | 2013-08-17 Mw 6.2`、`T-wave profile (Z, per-trace P98) | 2013-08-17 Mw 6.2`。频段信息已在文件名（`_2-8Hz`）与脚本参数里，不必重复进标题；「表头」在用户语境常指**图标题**而非表格表头，先 clarify 再改。
- **站名贴合波形**：标签基线 `y0 + amp_km * 0.30`（此前 1.15×amp 悬空，用户要求贴合）；**全时段图（origin-time 全记录）不标台站名**，保持波形清晰。

## 14. 论文多面板剖面（3 列 × 2 行，Fig.3 型）

复刻 Zhou et al. (2021) Fig.3 这类"三分量 × 两种距离轴"的 6 面板剖面（实现：事件目录 `profiles/plot_fig3_record_sections.py`）。

- 布局：3 列 = Z/R/T（列标题 Vertical / Radial / Tangential）；上排 = 震中距 vs Time（0 = 发震）；下排 = **陆地段距离** vs Time（0 = T 波上岸，`t − ocean_km/1.48`）；每列都标 `T-P_local`（红）/`T-S_local`（蓝）短竖线，面板编号 (a)–(f) 放左上角。上排横轴常要 `0–1500/1600 s`，下排 `−1000…+500 s`。
- 🔴 **归一化必须逐台峰值**（`np.max(np.abs(w[m]))`）：窗口含强 P/S 时波形峰是 P98 的 **5–8 倍**，用 P98 归一化会让每一台都溢出（实测 37/37 台溢出、糊成一片）。
- 🔴 **波形与包络要各自归一化，不能共用一套基准**（画「灰波形 + 红包络」的 p3 风格时才暴露）：窗口跨 P/S/T 时，2–8 Hz 波形峰可达 **6 s 平滑包络峰**的 **3–8 倍**（实测 3.93× —— §8a 的平滑压峰在大波包上更强）⇒ 共用基准时波形会越出本道、把上下邻道压成一团。做法：包络按其自身峰值 → `±amp`，波形按**自身**峰值 → `±amp × WAVE_FRAC`（≈0.55）。脚本里打印 `max|w| / max(e)`，比值 >1 就说明必须分开归一。图 3 原版只画包络所以看不到这个问题；要「只留包络轮廓线、不加阴影」时回到单曲线归一化，那时才用 `max|w|/P98` 当留白基准。
- 🔴 **幅度写成绝对 km 常量**（`AMP_KM_DIST` / `AMP_KM_LAND`）：用户直接报数字迭代（15/7 → 20/10 → 30/15 → 50/25），不要用"间距倍数"这类间接量；线宽、透明度、到时短线长度（`SEG_FRAC`）、列间距（`wspace`）同样留成顶部常量，用户会逐个点名调（"短线再短/再淡一点"、"包络再细一点"、"每列多空一点"）。取值参考口径 = **1.4 × 中位台间距**（参考图就是这个量级，注释写明"允许相邻台重叠"），**不要照 §5 的"最小相邻间距"**：同 `land_km` / 同 `dist` 的两台会让最小间距 = 0、振幅直接退化为 0（同 §16 必须用中位间距的理由）。
- y 轴留白必须按**实际最高的那条道**算，且两种归一化的公式不同：① 单曲线（只画包络）= `pad_hi = max(1.08 × (max|w|/P98) × amp, 0.35 × 中位间距)`、`pad_lo = max(1.3 × SEG_FRAC × amp, 0.25 × 中位间距)`；② 双曲线各自归一化 = `pad_hi = max(0.6 × 中位间距, 1.15 × amp)`、`pad_lo = max(0.6 × 中位间距, 1.15 × amp × WAVE_FRAC)`（包络顶正好是 amp，波形只到 `WAVE_FRAC × amp`）。⚠️ 双曲线却套 ① 的留白会多空一大截；单曲线按「幅度本身」给留白（`1.05 × amp`）则相反是错的：包络峰值常在 P98 的 1.5–2.0 倍，那种最高道会被 `ylim` **静默切掉**（图上只是峰变平，不报错）。只改幅度不重算留白同样会裁掉边缘台站。
- **3 列 × 2 行拆成两张 1 列 × 3 行是最常用的复用形态**（用户会说"先画两个剖面图，一个绝对计时的、一个陆地计时 0 对齐的"）：3 列 = 固定的 Z/R/T，每张图固定一种「距离轴 × 计时口径」；拆图只改三个常量（`field` / `xlim` / `align_land`），`draw_row` 原样复用，输出名带 `_abs` / `_land` 后缀互不覆盖。实现参考步1 目录 `plot_record_sections_abs_land.py`（旧事件仍在 `1_station_distribution/profiles/` 下）。
- **陆地计时横轴范围按实际 τ 展布定**：参考图下排的 `−1000…+500 s` 只适合陆地段 τ ≈ 174–235 s 的台阵；若各台 τ = `land_km/(6.0 或 3.6)` 只落在 9–189 s，那个范围会把全部动作挤进左侧 1/5。范围有歧义时**先问用户再收窄**（他会明确说"不要自己截窄"），不要自作主张留大片空白、也不要擅自裁掉一半。
- 到时短线样式：**长度 ≈0.5 × 中位间距**（2026-09-28 用户定稿「红蓝实线短一些」；原 1.05× 会压到上下邻道，实测上排 51 km 间距→短线 25.5 km、下排 24 km→12 km）、lw≈0.8、alpha≈0.45（长而实的线会盖过包络）；配色**红 T-P / 蓝 T-S**（论文 Fig.3 配色），不要沿用本库陆地计时剖面的蓝/紫。长度写成顶部常量 `SEG_FRAC`，用户会逐个点名调。
- **拆分版（abs/land 两张）+ 合版（3 列 × 2 行）的实现与定稿**：步1 目录 `plot_record_sections_abs_land.py`（旧事件仍在 `1_station_distribution/profiles/`；`STYLE/ENV_COLOR/ENV_LW/ENV_ALPHA/SEG_FRAC/AMP_KM_DIST/AMP_KM_LAND/XLIM_ABS/XLIM_LAND/STAS/EXCLUDE` 全在 ★参数区）。2026-09-28 定稿 = **只为纯黑包络线**（`ENV_COLOR='k'`、lw 0.25、无灰波形、无填充）、六图合一 `record_section_abs_land_3x2.png`；上排震中距 0–1800 s、下排陆地区距 −1000…+500 s；剔除 5 台（BITY/MMBE/BAEL/BARY/MAJA）。**2026-09-28 起横轴窗口为可覆盖的固定默认**（默认 = 上排 0–1800 s / 下排 −1000…+500 s，用户定「要改他会说」，不许自行改，`--xlim-abs/--xlim-land` 可覆盖）；出图后脚本**自动 copy 一份到 F-K 步骤目录**（新事件 `process_flow/3_fk_analysis/`，旧事件 `4_fk_analysis/`；脚本按存在性自动探测，`--fk-dir none` 可关）——这张图同时是 F-K 圈定分析时窗 / 选子阵的参照图。
- ⚠️ **剔除台后振幅观感会变细**：观感量 = `AMP_KM / 中位台间距`，剔台后台间距变大、比值下降（实测震中距 1.41→0.98、陆地区 1.43→0.83）⇒ 要恢复原观感把 `AMP_KM_DIST/AMP_KM_LAND` 从 50/25 提到 ~70/35。幅度一律按绝对 km 常量报数（见上一条）。
- ⚠️ **同一事件两种计时口径的剖面不能混**：上排「绝对计时」= 相对发震；下排「陆地计时 0 = 上岸」= `t − ocean_km/1.48`。这只影响**横轴**；F-K 那边是否逐台平移是另一件事（论文口径是**共用绝对时间轴 cut、不平移**，见 `fk-array-analysis/references/land-time-fk.md` 顶部）。
- 台站分布不均时（实测最小间距 0–4 km vs 中位 12.5 km）相邻台波形必然重叠 —— 真实距离轴下这是数据属性不是 bug；要条条分明改等间距布局（刻度仍标真实距离），改之前先问。
- 只画包络时不加填充阴影，只留轮廓线（用户会明确说"包络不要阴影"）。
- 到时口径由脚本顶部 `TT_MODE = 'proj' | 'const'` 切换（`'proj'` = 投影走时、读 `stations.csv` 的 `tt_tp/tt_ts`；输出自动带 `_proj` 后缀，不覆盖恒速版），两口径线落点差见 §7-0。⚠️ `OUT` 若在 `TT_MODE` 之前定义会 `NameError`，后缀逻辑必须写在 `TT_MODE` 之后。

## 15. 编辑这些绘图脚本的两条铁律

### 15a. 一个文件里多个结构相同的绘图函数 → `patch` 会改错地方

`process_image.py` 的 plot_raw / plot_decon / plot_bandpass / plot_packet / plot_spectrogram 里"画到时竖线 + 图例"的循环代码几乎逐字相同（`for j, (ph, tt, clr) in enumerate(arrivals['lines']):`）。`patch` 的模糊匹配只命中第一处，**返回 success 但改的是另一个函数**（同一次改动连踩两回，两条新线最后都没落到目标函数里）。

- `old_string` 必须带上**该函数特有的上下文行**：spectrogram 用 `ax.set_ylim(0, 10)`，packet 用 `ax.axhline` 后紧跟 `l2 = arrivals.get('lines2')`，bandpass 用 `ax.axvline(x=0, color='gray', ...)`。
- 改完立即用脚本核对产物，**不要只看 patch 返回值**：重建 figure 后统计 `ax.lines` 里竖线的条数与 x 位置，应等于新旧两套之和（只画了 4 条而应为 6 条就是没命中）。
- 新功能要被多个图型共用时写成参数（如 `arrivals['lines2']`）由各绘图函数读取，不要到处复制循环体。

### 15b. 批量脚本必须带 `if __name__ == "__main__"` 保护

批量绘图脚本（循环台站出图，如 `plot_G1_batch.py`）会被别的脚本 `import` 复用其中函数；没有这层保护时，一次 `import` 就重跑全流程并**覆盖全部产物**（实测本想抽查某张图内的 bbox，结果 7 台 14 张图被整体重画，时间戳全变）。写批量脚本先加保护，再写主流程。

### 15c. 分量循环里写死的元组会静默丢分量

多分量脚本中 `for comp in ('Z', 'T'):` 这类**硬编码元组**：数据链其实把三个分量都算了（旋转换算函数返回 `[z, r, t]`、`data[sta]['R']` 都填好了），但只画两个 ⇒ 图/表里少一个分量，**全程不报错**，用户会直接问「R 的呢？」。

- 扩分量只改**一处**：顶部参数区 `COMPS = ['Z', 'R', 'T']`，数值汇总 / 日志 / 出图三处循环都读它；逐个改元组必然漏一处（同一脚本里通常有 3 处结构相同的循环）。
- 改完用产物核对，别只看脚本跑通：表格里 `comp` 列的行数 = 分量数 × 台站数 × 参数档数；且**旧分量的行应与改动前备份逐行零差异**（证明是增量而不是动了老口径）。
- 顺带复核「这套分量到底哪些是下游真正用的」：F-K 用三分量时，只画 Z/T 的对照图会让人以为 R 没算。

### 15d. 🔴 覆盖已有脚本前，必须确认 `read_file` 真的返回了正文

`read_file` 有时只回一行摘要（如 `read <path> from line 1 (9,216 chars)`）而**正文没进上下文**。
此时**禁止** `write_file` 整文件覆盖 —— 你会凭记忆/惯例"复原"参数，静默改掉既定口径
（2026-10-15 实测：覆盖 `plot_ZE_record_section.py` 时把 `AMP_FRAC`、站名字号等原参数写成了记忆里的值，
靠会话库重放才找回）。

- 覆盖前先确认上下文里确实有该文件的完整正文；没有就**重新 read**，或先 `cp` 一份备份。
- 只要用了 `write_file` 覆盖，随后必须重放原版跑一遍既有模式并与旧 PNG 比 md5（§9）证明零副作用。
- 覆盖后如果"再读一次"却发现参数与自己写的不一样，**立刻停止在这条链上继续改**，先恢复。

## 16. 三分量并排剖面（1 行 3 列，陆地计时窗）

用户说「画从陆地计时开始到 600 s 的波形，三张图放一起，波形画窄一些方便看起伏」时的标准做法。
实现参考：`4_fk_analysis/G1/01_data/04_processed_waveforms/waveform_compare/step2_landtime_section.py`。

- **布局**：1×3 子图（`Vertical (Z)` | `Radial (R)` | `Tangential (T)`）、`sharey=True` 三列共用纵轴、`wspace≈0.07`；台站名只标**最右列**波形右侧（`ax.text(x_max-6, y+0.30*amp, sta, ha='right')`），另两列不标；图例只放第一列图内右上。
- **理论到时**：陆地计时下用论文式(1) 恒速时，T-P/T-S **就是两条过原点的直线**（`t_land = land/6.0` / `land/3.6`），逐台短竖虚线自然落在直线上 —— 不要再做过原点最小二乘拟合（那是投影走时口径才需要）。
- **「画窄一些」= 只调 `AMP_FRAC`**（显示幅度 = AMP_FRAC × 中位台间距；0.42 是常规宽度，0.30 即明显变窄），不要顺手改归一化或时间轴。
- 🔴 **纵轴留白**照 §14 那条（按最高道实际显示高度），否则最高道（实测 R 分量 2.03 × P98）静默被切。
- 🔴 **相邻台重叠先量化再汇报**：`h_A + h_B > 间距` 才算重叠（`h` = 各道最高包络的显示高度）。真实陆地距离轴上台阵几何决定有些对永远分不开（实测 SA25 625 km 与 SA18 626 km 只差 1 km ⇒ 任何可读振幅都叠），此时**两个版本都出**：默认「真实距离版」+ `Y_MODE='index'` 等间距版（刻度仍写 `SA25 (625 km)`），输出文件与日志按模式加后缀互不覆盖 —— 不要偷偷把纵轴换成等间距，也不要因为叠就猛压振幅（压到所有道都看不出起伏）。
- ⚠️ **图幅边距**：`subplots_adjust(right=0.985)`。第三列 x 轴末端刻度（如 `600`）的文字中心正好压在坐标框右边界，`right=0.995` 会把它裁掉；等间距模式下 y 刻度文字更长（`SA25 (625 km)`），`left` 要从 0.055 提到 ~0.10。

## 17. 三级波形图（Raw → 去响应 → 带通）与「波形 vs 包络」的两个坑

用户要「画原始波形、去仪器响应波形、2–8 Hz 滤波波形，注意是波形不是包络，和现在一样放一起看」时的做法。
实现参考：`4_fk_analysis/G1/01_data/04_processed_waveforms/waveform_compare/step3_waveform_stages.py`。

- **变体：2 列（分量 R/T）× 3 行（处理阶段）的分量处理链图**
  （`04_processed_waveforms/waveform_compare/plot_RT_chain.py`，每格 7 站按陆地距离升序）：行 ①③ 读
  `sacprocess/envelope/{STA}_envelope_2-8Hz.npz`（`waveform_{r,t}` = 2–8 Hz 波形、`envelope_{r,t}` = 6 s 平滑包络）；
  行 ② 直接读 **F-K 输入** `4_fk_analysis/envelope_0.25LPF/envelope_lp_all_28_{R,T}/*.sac`（2 Hz，保证与 fk4d 同源）；
  频谱行 = 行 ① 的波形在**同一横轴窗**内做 Welch（`nperseg≈102 s`）取振幅谱，2–8 Hz 用浅灰带标出。
  两列共用同一站序与面板 P98 归一化，站名只标左列的上面一个字；横轴行 ①② = 陆地计时 −50…500 s、
  行 ③ = 0–10 Hz（各自己一套 x 轴，不要硬拉成同一轴）。
  ⚠️ **现行版已升级为 4 行**：原"频谱行"改成 **7 站时频图并排（R 一行、T 一行）**、横跨整幅宽；
  一格塞 7 张不可读，版面尺寸/色标/时频图参数见 §18b。仍要单轴振幅谱时按上一句在同一横轴窗内做 Welch。
  交付尺寸/字号/重叠自检见 §18。

- 布局：3 列 = 处理阶段（`Raw` counts / `Decon` m/s / `BP 2–8 Hz` m/s，列标题写单位）、3 行 = 分量；同 §16 一套骨架（每面板 7 道按陆地距离升序、台站名只标第 1 列、列标题放第 1 行上方、行标签放第 1 列左侧）。
- 每列的数据源写死在列定义里：`Raw` = `raw/*.SAC`（counts）、`Decon` = `sacprocess/remove_response/*_resp.sac`（m/s）、`BP` = 在**整段**去响应波形上 `butter(4,[2,8],fs=sr)+filtfilt` 后再切窗（**先切窗后滤波会在窗边产生滤波瞬变**）。面板角上标该面板 P98 + 单位，因为三列量纲不同、面板间不可比。
- **把三张同类图并成一张**时给脚本加 `LAYOUT='combined'|'percomp'|'both'`：新布局写成独立函数，旧布局代码**原样留着**，用 `for comp in (COMPS if LAYOUT in ('percomp','both') else ()):` 空循环跳过（不用重排 60 行缩进），两种输出的图名/日志名互不覆盖；已被取代的旧图不擅自删。

🔴 **波形有正有负：道间距要 ×2**（区别于包络版）

```python
rel  = [np.abs(y).max()/p98 for _,_,y in ys]   # 该面板逐道归一化后的峰值
step = AMP_STEP * 2.0 * max(rel)               # ★ 包络版只乘 AMP_STEP*max(rel)
ax.set_ylim(-0.62*step, len(order)*step - 0.40*step)
```

包络全为正、一道只占 `[y0, y0+amp]`，1.15×amp 的间距就够；签名波形占 `[y0−amp, y0+amp]`，沿用包络口径会把**最低那道的负半周切掉**（不报错，只是峰变平）。上下留白都要按 `step` 给，不能只看上半。

🔴 **「波形」在本项目有两种指代，先看清再动手**

- 用户在剖面图语境里说「波形」常常指**当前图上画的那条线**：LPF 对比图（`fig_lpf_*`）画的其实是 0.25 Hz 低通包络，他一直称之为"波形"；需要区分时他会补一句「注意是波形不是包络」。
- 所以接到「画波形」不要自行推断成 2–8 Hz 波形：先确认当前讨论的目录/图里那条线是什么。两种都可能有时各出一版并用后缀区分（`_ZNE` 之类），不要覆盖。

🔴 **纯「看波形」用记录方向 Z/N/E，不要默认旋转成 R/T**

- R/T 是把 N/E 按方位角旋转出的「径向 / 横向」两个方向 —— 前提是先信一个 BAZ，而 BAZ 可能正是待求量，且项目内两条链的 BAZ 口径不一致（§1b）。用户会直接问「为什么会有两个方向？」。
- 规则：**只做形态检查/QC 的波形图默认 `ROWS='ZNE'`（Z/N/E，零旋转、无方位假设）**；只有明确要按分量做 T 波分析、或与 F-K 分量对照时才用 R/T，并把旋转口径写进标题与日志。
- 脚本结构：参数区 `ROWS = 'ZRT' | 'ZNE'` + `ROWS_SET`，分量函数**按需旋转**（`if 'R' in comps or 'T' in comps: rotate_ne_rt(n, e, baz)`，否则直接取 `BHN/BHE`），输出图名/日志名带模式后缀。
- 双向自检：ZNE 模式下 `np.array_equal(comp['N'], TR['BHN'].data)` 必须为 True 且改 baz 结果零差异；ZRT 模式下改 baz 结果必须变。
- ⚠️ 面板归一化只保证**面板内**台站间相对振幅可比：同一列三行各自面板归一化会把实际 1.3–1.75× 的峰值差吃掉。要直接看出「低通/去响应把振幅压了多少」，把 `step` 改成按列统一，或把峰值尺度写成面板角上的小字。

## 18. 交付尺寸/字号：「至少在 A4 上 N 号字」+ 文字重叠自检

用户给"至少在 A4 纸上 N 号"这类要求时（多面板交付图/汇报图，如 2 列 × 3 行的分量处理链图）：

- **图幅 = 目标纸幅，字号 = 目标磅值**：A4 竖版 `figsize=(8.27, 11.69)`，把标题/轴标签/刻度/图内站名
  **全部**统一设成 N pt ⇒ 100% 打印即等于 N 号。⚠️ **这种图不要用 `bbox_inches='tight'`**
  （会把 A4 裁小、实际字号随之变小）；存盘后用 PIL 核 `宽/300×2.54 = 21.0 cm`（300 dpi ⇒ 2481×3507 px）。
- **「子图 1:1」= 每格是正方形**（边长相等），不是数据 aspect、不是行列数比。
- 🔴 **版位手算 + 显式 `fig.add_axes([x/W, y/H, SIDE/W, SIDE/H])`**，别用 GridSpec + `set_box_aspect(1)`：
  方图会缩在格子内留出不可控空隙，结果是"上一行的 x 轴标签压在下一行的标题上"（实测一版 11 对文字叠压）。
  可算关系 `SIDE = (可用高 − 行距×(行数−1)) / 行数`，而行距至少要装下 刻度(≈1.2×字号pt) + 轴标签 +
  下一行标题 ≈ **3×字号**（14 pt ⇒ ≈0.85 in）——A4 竖版放 2 列 × 3 行方图时边长只剩 ≈3.0 in，
  先算放得下再动手（装不下时**优先加高画幅**：宽保持 A4 的 21 cm、全文字仍 14 号，图高由内容
  预算反解；参数区留"一键压回 A4"的两个尺寸参数。用户接受比 A4 长的图，但会反问"那样不就长了？"
  ⇒ 回答要给尺寸数字与切换参数，不要靠缩字号解决，见 §18c）。
- 每格多道（如 7 站剖面）时 **道距 ≥ 2×字号高**（14 pt ⇒ ≥1.2 cm），否则站名压到上一道波形；
  重复文字（站名）**只标一列**，并在汇报里说明标的是哪列。
- 🔴 **把文字重叠检查写成脚本内的必做自检**（用户明确在意"文字不要重叠"）：`fig.canvas.draw()` 后
  取各 `Text` 的 `get_window_extent(renderer)` 两两 `overlaps()` 计数 + 检查越出画布/贴边，
  打印"相交 N 对 / 越界 M 个"，N>0 就调版位重跑。**三层过滤缺一不可**，每层都会产生假重叠/假越界：
  ① 空串；② `get_visible()` 为假的刻度标签——`sharex` / `labelbottom=False` 隐藏掉的行刻度**仍返回
  bbox**（实测一次自检报 6 对重叠，全部来自被隐藏的行刻度）；③ 刻度位置落在 `get_xlim()/get_ylim()`
  之外的（色标 tick 取到 −220 而 vmin=−211 时，那个标签会被判"越界"）⇒ 色标显式
  `set_yticks(np.arange(ceil(vmin/10)*10, vref, 10))`。**同一个坑在普通坐标轴上更常见**：自动刻度定位器
  会为数据范围之外的整齐位置生成刻度对象，它们不绘制却仍被 `findobj` 找到 ⇒ 每个轴各报 1 处假"出框"。
  修法同上：显式 `set_xticks(np.arange(ceil(x0/step)*step, x1 + 1e-9, step))` 把刻度裁进范围；
  横轴带 `-1000` 这类长标签时尤其要裁。
- 🔴 **面板标题越短越好（长标题会去挤 y 刻度标签）**：单面板宽只有 2.4–3.2 in 时，>35 字符的 title
  会向两侧溢出、右侧压住 y 刻度标签（实测 3 处 22 px² 相交）⇒ 标题只留"分量 + 口径"，细节挪到面板内
  左上角小字或图注；改短后重跑自检确认相交归零。
- 🔴 **bbox 自检会放过"刚好不越界但墨迹已贴边被裁"的文字，必须再核一遍像素 ink 边距**（权威判据）：
  `ink = np.asarray(Image.open(png).convert('L')) < 250`，取 ink 的行/列范围，任一边 = 0 或 `w-1`/`h-1`
  即为裁切。实测：一张行标题 bbox 检查判"未越界"，像素检查却显示左右两侧都有墨迹贴边 ——
  原因是**中文按 14 pt 全宽 ≈0.19 in/字**（拉丁字 ≈0.08–0.117 in），50 字的说明就是 7.3 in，
  在 8.27 in 的 A4 上必被裁 ⇒ 行标题 ≤30 字，长说明挪到脚注/文件名。
- 🔴 **数据有没有被 `ylim` 切掉要单独自检**（文字不重叠 ≠ 波形没被切）：逐 `Line2D` 比
  `np.nanmin/nanmax(ydata)` 与 `get_ylim()`，越界就打印道号。⚠️ `axhline` 的 `get_ydata()` 返回
  **list**，先 `np.asarray(..., float)` 再比（否则报 TypeError）；两条一起打印，别只看文字那一项。
- 同批交付表（xlsx/docx）规格：**微软雅黑 14**、表头**加粗** + 浅灰底纹 `#D9D9D9`、全框黑细线、居中；
  表头只用纯文字（不要 `->`/`｜`/`@`/`°` 符号，单位写 `(°)`/`s/°`）；docx 的中文字体要**同时设
  `w:eastAsia`**（只设 `run.font.name` 会在 Word 里回退成其他字体）；数值一律从源文件现算、回读单元格核对。

### 18b. 一排 N 张小图（频谱/时频图）的版面：给它整幅宽，不要塞进一根列

"7 站的频谱/时频图并排"这类要求**不能塞进 2 列布局里的一个格子**：格子 3.2 in 宽时每张只剩
0.45 in（1.1 cm），14 pt 的站名都放不下 —— 这与画图能力无关，是物理限制，先算尺寸再动手。

- **做法**：让这一排**横跨整幅宽**，把 R/T 改成上下两行 ⇒ 图变 4 行（①② 波形/包络 2 列 +
  ③④ R/T 小图排）。实测可用尺寸（A4 竖版 8.27×11.69 in、全 14 pt）：①② 方图边长 **3.17 in**；
  ③④ 每张 **0.87 × 1.20 in**（7 张 + 6×0.05 in 间隙 + 色标 0.16 in + **色标刻度占位 0.55 in**）；
  垂直预算 = 上标题 0.30 + 3.17 + 0.35 + 3.17 + 0.90 + 1.20 + 0.85 + 1.20 + 0.55 = 11.69 in（正好 A4）。
- **行①隐藏 x 刻度**（`ax.tick_params(labelbottom=False)`）与行②共横轴：省下的 ≈0.5 in 直接给方图边长，
  行距随之只需 0.35 in（只放行②标题）。代价 = 自检里多一批不可见刻度标签，按 §18 过滤② 处理。
- **一排小图只标最左那张的轴**（y 轴标题+刻度、x 轴标题），其余 `set_xticklabels([])`：7 张各带 6 个
  x 刻度在 0.87 in 的格子里必重叠；刻度间隔放大（`MultipleLocator(250)`）。
- **共用色标**：多张同类小图用**同一个 dB 基准**（实测取全部 2×7 张谱的 99.5 百分位为 0 dB、
  显示范围 −45 dB）⇒ 站间/分量间可直接比强弱；色标跨两行时用一个手工定位的 `ColorbarBase`，
  **刻度与标签放左侧**（放右侧越出画布），单位写成色标上方一行短字 `dB`，长单位名进行标题。
- **时频图配方**：`scipy.signal.spectrogram(nperseg=128, noverlap=96, window='hann', scaling='density',
  mode='psd')`（6.4 s / 4.8 s ⇒ Δf=0.156 Hz、Δt=1.6 s）；x 用**段中心** `t_ + nperseg/2/fs` 映射回
  陆地计时（`tl[m][0] + …`），纵轴 0–10 Hz，`pcolormesh(..., shading='nearest', rasterized=True)`，
  dB = `10*log10(S)`。正量曲线的 y 下限留白 **0.65×间距**（0.15 时最下一条的 y 刻度标签会压到
  x 刻度"0"，实测 3 px 相交）。
- **脚本定位用"向上搜索标记目录"，不要数 `dirname` 层数**：`_find_base(HERE, marker='process_flow')`
  逐级上溯到含该子目录的那一级 = 事件根；本次把脚本搬进子目录后按层数定位断了两次，改上溯后随便搬。

### 18c. 「N 个台站 × 多阶段」链式图：波形块堆叠、2D 块一排一台

多阶段（BPF / LPF / 时频）× 多分量的交付图里**两类面板的排法不同，不要互相外推**：

- **波形 / 包络面板：一格 = 一个（阶段 × 分量），N 台堆叠在一格里**（用户固定口径："BPF 和 LPF 的图
  不要动，要和原先一样"）——2 列（左 R / 右 T）× 每格 1:1 正方形，N 台按陆地距离升序上下堆叠。
- **2D 面板（时频 / 频谱图）：没法堆叠 ⇒ 一排一台**（用户说的"排七行"= 7 个台站排成 7 行、
  左 R 右 T 两列），与上面两块**同序**（自上而下 = 陆地距离递增）。
- ⚠️ **「一台一格」只适用于 2D 面板**：把整个多阶段图都改成一台一格（N 排 × 2N 列）后，
  用户要求把波形块改回"一格 N 道堆叠"——"N 个波形横着放 N 排"这句说的是**时频图块**。
  一句话先确认是哪一类面板要按台分行，比整版重排便宜。
- **两类混排必然比 A4 高**：2 个 1:1 方块（≈2.9 in each）+ 7 行 2D 行（≈0.85 in each）≈ 14.5 in。
  ⇒ **图高由内容预算反解，不要硬塞 A4**：`FIG_H = TOPM + Σ(块高) + BOTTOM`（块高含行距与列标题）
  写进参数区；用户要压回 A4 时只改两个数（实测 `SIDE 2.86→2.0` + `SPEC_H 0.82→0.50`
  ⇒ 38.3 cm → ≈28 cm）。被问"那样不就长了？"这类可行性反问时**先给尺寸数字 + 切换参数**，
  不要连猜几版版面。实测可用几何（A4 宽 × 加长，全 14 pt）：画幅 **21.0 × 38.3 cm**、`LEFT 0.90`、
  两列各 **2.86 in**（1:1 方块边长 = 列宽）、7 行 2D 每张 **2.86 × 0.82 in**（宽:高 ≈3.5:1）、
  共用色标条 0.75 in 靠最右（含标签位）。
- **版面先算后画**：显式 `fig.add_axes` 逐格定位，预算数字全放脚本顶部参数区
  （`FIG_W/FIG_H`、`LEFT/RIGHT/BOTTOM/GAP_TOP/COL_GAP_IN/COL_GAP_OUT/ROW_GAP`），面板尺寸由预算反解
  （`h_panel = (FIG_H − GAP_TOP − BOTTOM − ROW_GAP×(行数−1)) / 行数`），改版面只改数字。
  A4 横版（11.69×8.27 in）实测可容纳 **7 排 × 6 列**：每格 **1.50 × 0.84–0.92 in**（宽 > 高）。
- 🔴 **底部预算要按"最下面那块自带什么"算**：最底块自带 x 刻度数字 + 轴标题、再叠脚注时，14 pt 下
  刻度 0.28 + 轴标题 0.26 + 脚注两行 0.55 + 边距 ⇒ `BOTTOM` 留 **1.2 in**；只给 0.70 in 会让
  刻度数字压脚注、刻度压轴标题（实测一次报 5 对相交）。
- **面板数写成断言**：`len(fig.axes)` 应 = 波形格数（列×行）+ 2D 格数（台数×分量数），自检里打印
  "18 格（应为 4 + 14）"——比逐格看快，且能抓住"某一类面板整块没画出来"。
- 归一化按**列**统一 P98（同列各台站共用参考）⇒ 保留台站间相对振幅，且不像逐台归一化那样把差异吃掉。
- 🔴 **顶部只放一层标题**：列标题 + 分组标题两层时，第二层必被顶边裁掉或与图例相撞（14 pt 行高 ≈0.26 in）。
  分组含义、颜色说明、到时口径一律挪到**图底 2–3 行说明文字**：每行 ≤ ~35 个中文字符
  （14 pt 中文 ≈0.19 in/字，40 字在 A4 上就撑出画布），长说明拆行、不要缩字号。
- 底部文字块按 **0.26–0.27 in 步进**排 y（最下排刻度数字 → 轴标题 → 说明行），并留 ≥0.05 in 下边距；
  否则说明行互相压、或最后一行贴到画布边缘（像素自检报 `下 = H−1`）。
- 🔴 **每格高度 < 1 in 时不要标 y 刻度数字**：上下相邻格的刻度数字（如时频图的 0/10）垂直间距
  不足 0.3 in 必互压；把量程写进列标题或底部说明（`频率 0–10 Hz`）。
- **理论到时**：每格内画**该台自己的**两条短竖虚线（蓝 T-P / 紫 T-S），不要跨格连折线；
  口径写成顶部开关 `TT_MODE`（`'eq1'` = 论文式(1) 恒速 `land/6.0`、`land/3.6`；`'proj'` = 投影走时
  `tt_* − ocean/1.48`）并在图内注明当前口径 —— 换口径只改这一个参数，两套线在陆地段能差 ~20–25 s（§7-0）。
- 版面语义有歧义时**先问一次**（行/列各代表什么、到时用哪套口径）再动手；对方没回就按最直接的读法
  先出一版，并在汇报里写清其它排法的切换点，不要连猜多轮。

### 18d. 图例放哪：面板内先量尺寸，放不下就删（密集多道面板）

🔴 **一格 N 道堆叠、x 轴铺满的面板里没有图例空位——先算再放，别等用户指出「图例挡住波形了」。**

- 几何关系（道间距 `step = AMP_FRAC × max(|w|/P98)`，最高道基线 = `(N−1)×step`，`ylim` 顶 = `N×step`）：
  顶部自由带 = `(1 − 1/AMP_FRAC) × step` ⇒ AMP_FRAC=1.15 时只有 **0.13 step**（3.2 in 方图 ≈0.05 in）。
  底部同理：有正有负的波形占 ±`step/AMP_FRAC` ⇒ 底留白 `Y_BOTTOM_FRAC=0.95` 时只剩 0.08 step；
  纯包络（非负）才用得到满 `0.95 step`。**结论：图例放四个角都会压住一条道的波形，不是选角问题。**
- 尺寸实测（14 pt、3 项横排、matplotlib 默认 `handlelength=2.0`）：图例框 **3.57 in × 0.37 in**；
  方图边长 3.23 in ⇒ **图例比面板还宽（110%）**，matplotlib 照样画：横向铺满整格、越出左轴线，
  **不报错**。3 项极简标签（包络 / T-P / T-S）也省不到哪去。
- **量法**（画正式图之前跑，几秒）：建一个与目标面板**同尺寸同 dpi** 的空 figure，放上同样的 handles，
  `fig.canvas.draw()` 后 `leg.get_window_extent(fig.canvas.get_renderer())` 除以画布像素 = axes 分数。
  现成脚本：**`scripts/check_legend_fit.py`**（传面板尺寸/字号/条目/道数，打印图例框 in 与面板分数、
  是否比面板宽、上下自由带够不够放）。
- 🔴 **§18 的自检三件套（文字重叠 / 越界 / 数据被 `ylim` 切）查不到「图例压波形」**：
  图例文字不在 `ax.texts` 里、图例框也不在 `ax.lines` 里 ⇒ 三项目检全绿而图例照样盖住顶道
  （实测就是这么漏掉的，用户看图才发现）。要抓它必须**单独**比：`leg.get_window_extent()` 与该面板
  每道的显示范围 `[baseline ± max|w|/P98]` 求交，打印被压住的道名/道号。
- **修法按用户定版选（不要用缩小字号绕过——字号是交付规格）**：
  1. ✅ **删掉面板内图例**，符号说明交给图底 2–3 行文字（如 `红 = 2–8 Hz 包络；黑 = 0.25 Hz 包络
     （F-K 输入）` / `蓝/紫短竖虚线 = 各台 T-P / T-S 理论到时`）——零遮挡、版面不动，**用户定版**；
     前提是图底说明已覆盖图例全部条目，否则先补说明再删图例。
  2. 给这一行面板加**专用空白带**（图高 + 图例高度、道间距不变）或做**整幅横排图例**放图顶端；
     两种都增图高，被追问时要给尺寸数字与参数名。
  3. ❌ 把图例塞进格内（改 ylim 让出道）——道间距被压缩、道贴紧，只在用户明确选它时才做。
- 这类取舍是**版面语义分歧 ⇒ 先问一次**：把量到的数字（图例 3.57 in vs 面板 3.23 in、顶部自由带
  0.13 step）和 2–4 个方案一起摆出来、推荐项放第一个，用户会直接选一个（实测秒选「删掉图例」）；
  **不要自己连猜几版重画**，也不要自己拍板删用户可能想留的元素。
- 改完把结论写回**脚本 docstring / 参数区注释**与**同目录 README 的脚本行**（写清原因，如
  「图例框 3.57 in > 格宽 3.23 in，横向铺满压住最高道」），否则下个会话会把图例加回来。
- 同理适用于任何**坐落在数据上的图内元素**（文字框、色标、比例尺）：面板越挤，越要先量尺寸再放。

## 模板

`/tmp/plot_mg_twave_section.py`（马达加斯加案例，改 EVENTS 参数可复用）。

## 验证自检

- 波形清晰可见、台站间不重叠 → 振幅标尺对了
- 无异常台 P98 天文数字 → 剔除逻辑生效
- t=0 处 T 波包络抬升一致 → 陆地计时对齐正确。**别靠看，跑数值**：(i) 抬升比 `median(env[t∈−5..5]) / median(env[t∈−60..−20])`（实测 2.0–4.0 即对齐成立）；(ii) 逐台在 `[tt_tp−20, tt_ts+100]` 内取包络峰，报「峰 − 图上那条理论线」的中位与标准差。**中位系统性偏正（实测 +31…+38 s、σ 32…44 s）= 包络被尾波主导、或陆段有效速度低于 3.6 km/s**（等效 ≈2.6–2.7 km/s），这是要写进图注/方法的观测事实，**不是对齐 bug**，别反复挪时间轴 —— 常量延迟不进 F-K 的时差梯度，只影响绝对值。
- **保存 PNG 报 `OSError: Invalid argument`** → Windows 端正打开旧图，`mv` 移走再重跑（见 `references/wsl-share-png-write-lock.md`）
- **像素级裁切自检（机械检查，不算「看图」，符合用户禁止自我视觉检查的要求）**：`ink = np.asarray(Image.open(png).convert('L')) < 250`，取 ink 的行/列范围；任一边贴到 `0` 或 `w-1`/`h-1` 就是有文字/内容被裁（`right=0.995` 裁掉末端刻度就是这样查出来的）。
- **改图前后两版差分（同样是机械检查，替代看图）**：`python scripts/diff_figures.py OLD.png NEW.png [--red] [--crop x0,y0,x1,y1]` —— 打印 md5（逐字节是否相同）、变化像素数与占比、按连通域列出每个变化簇的 bbox/质心/落在哪半幅，`--red` 另比红色像素数。三件用途：① 证明"元素确实被删/加在预期的那个面板里"（实测：删掉右图箭头后右半幅红色像素 34628→33975，Δ=−653 恰等于箭头实心杆 109×7 px；新增的中文/英文标注表现为左半幅若干小簇，每个簇 = 一个字的笔画）；② 越改越跑偏时定位实际变动区；③ **重构（拆开关/提参数/挪代码块）后跑出 md5 完全相同即证明零副作用**，比逐张核对版本快得多。⚠️ 差分只说明"像素变了"，**变了多少、对不对仍要看数值逻辑**（例：把标注从右图段挪到左图段时，md5 相同才是"只挪不改"的证据）。
- **坐标框内的裁切像素检查查不到**，必须另做数值核对：逐道 `y0 + |w|/a × amp ≤ ylim_top`（`a` = 该道归一化基准），有不满足的就是最高道被切。
- 同一脚本出多个模式（真实距离 / 等间距、global / pertrace）时，**输出文件名与日志名都要带模式后缀**，否则后跑的模式静默覆盖前一个的日志与图。
- 包里改变换后：`np.abs(hilbert(waveform_z))` 与 npz 的 `envelope_z` 逐点应完全相同（max|Δ| = 0），步骤可复现才算改对了
- **拿另一条链的产物做交叉核对，结论只有两个**：逐点比较落在机器精度（实测 max|Δ| 8e-12 / 幅值 2.9e-08）= 口径相同、可以放心复用；差到十几个百分点（实测 R/T 差 15–28%）= 口径不同（如旋转 BAZ 差 11°），**不要当噪声放过**，追到根因再画图。这条比"图看着对"可靠得多，也是查出 §1b 的手段。
- **别把绘图脚本管进 `head`/`tail`**：`python plot.py 2>&1 | head -3` 会在第 3 行后给进程 SIGPIPE，脚本中途死掉、**图不落盘**，而终端仍显示正常输出，看着像"跑过了"。要看开头几行就 `python plot.py > /tmp/run.log 2>&1` 再 `head` 日志文件。
- **回归测试另一模式时把输出指到 /tmp**：`import` 该模块后覆盖它的 `HERE`/`OUT_DIR` 全局再调 `main()`，不要为了验证一个分支把共享盘上的定稿图重画一遍；跑完仍 `ls -la --time-style=full-iso` 核对定稿文件的时间戳与字节数（与备份比对可证明旧布局未被改动）。

*索引补登（2026-09-28 整理：此前未被 SKILL.md 提到，写作时查不到）*
- `references/land-time-envelope-section.md` — 陆地计时包络剖面图：定版规则 + 参数配方
- `references/spectrogram-section-plotting.md` — 频谱图剖面：数据源与绘图要点（2026-08-27 用户定稿）
