# 归档台站并入剖面 + 毛刺 QC（2026-09-02，Madagascar 2013-08-17 Mw6.2）

用户需求链：①"包含南非大陆台站的波形剖面图，独立归一化" → ②"画全时段的，只画南非大陆那些台站（应该很多吧），体现信号不好" → ③"纵轴从2000开始，对台站压制，筛选去毛刺高的波形"。

## 归档台站结构（archive_non_madagascar/）

- 事件目录下 `archive_non_madagascar/` 存放被归档的非岛内台站：`raw/`、`sacprocess/`（`remove_response/` + `envelope/`）、`station_manifest.json`、`README.txt`。
- **envelope 缓存格式与岛内台站完全一致**：npz keys = `time`(-600~3600s 相对发震), `waveform_z/r/t`, `envelope_z/r/t`, `delta`, `t_off`, `band_low/high`, `smooth_seconds`。可直接复用现有加载逻辑。
- 本事件南非大陆台站共 48 个：**XK 台阵 41**（SAFARI，赞比亚/马拉维/莫桑比克一带）+ **宽带 5**（GT.BOSA/GT.LBTB/II.SUR/AF.GRM/IU.LSZ）+ **XV.MAPH/SENA**（莫桑比克）。
- ⚠️ DGOS 虽在 archive 里但 lon=49.36 落在马达加斯加岛内 → 岛内外判定用包围盒 `(43≤lon≤60 且 -26≤lat≤-11)`，避免误收/误剔。

## 关键实现（plot_unbinned_waveform_profiles.py 上扩展，不新写脚本）

1. `--south-africa`：并入 5 个宽带台（`SA_STATIONS` 字典，坐标从 archive resp SAC 头 stla/stlo 取）。
2. `--south-africa-only`：扫描 archive 全部 `*_envelope_2-8Hz.npz`，跳过岛内包围盒 → 其余全部视为南非大陆台站。
3. **走时必须用 `lib/arrivals.compute_theoretical_arrivals` 重算**（与 step1 同口径，TauP P/S + tt_t T-P/T-S），不能照抄 stations.csv（只有岛内站）。
4. 输出文件名加后缀 `_withSA` / `_SAonly`（`SA_OUT_SUFFIX` 全局变量），不覆盖原 25 站版本。
5. 全时段剖面纵轴改 **epicentral distance**（`ycol="dist"`）时，AMP_KM 必须放大（60 而非 8.4），否则波形在 2300–3650km 量级下不可见。
6. 纵轴 `y_min=2000` 跳过无台站空白段，聚焦台站分布区间。

## 毛刺检测（比 3×P98 可靠得多）

- ❌ `|w| > 3*P98`：会把真实 P/S 强信号误判为毛刺（宽脉冲振幅同样大），南非台站普遍报 0.2–0.5% 假阳性。
- ✅ **3 点中值滤波残差**：`resid = |w − median_filter(w, size=3)|`；窄脉冲（毛刺）残差大、宽脉冲（真实信号）残差小。
  - `spike% = mean(resid > 5 * P98(resid)) * 100`
  - 阈值 0.05%：48 站剔除 16 个（B11ET/B12SS/B1665/B17CI/MAPH/Q01MP/Q05ML/W02NB/W03BL/W04VR/W15SS/Z02PP/Z07FW/Z08MF/Z09CG/Z10KW），保留 32 站。
  - GRM（land=129km）spike 0.039% 保留、T 波明显；其余大陆台 SNR 极低 → per-trace 独立归一化正好体现"信号不好"。
- `clip_amp=3`：P98 归一化后波形裁剪到 ±3，压制残留毛刺尖峰，避免零星尖峰拉伸波形主体。
- 看起来密布尖峰的包络不一定对应原始样点毛刺。用避开理论震相的多段背景窗比较三分量包络起伏与信号窗/背景 RMS，并回查原始样点的中值残差；仅将持续背景异常与离散脉冲分别记录，不把阈值超限台全部当坏台。筛选版仅从两种时基共用的站表中排除确认台，不回写缓存、不改归一化和时间窗。

## Python 陷阱（本次踩到）

- **argparse help 字符串含裸 `%`** → `ValueError: badly formed help string`。改写文案（如"上限(百分号)"）或 `%%` 转义。
- **同一函数内重复 `global` 声明且中间有赋值** → `SyntaxError: name ... is assigned to before global declaration`。合并为函数开头一次 `global`，分支内只赋值。

## 运行命令与验证

```
python plot_unbinned_waveform_profiles.py --south-africa-only \
    --max-spike-pct 0.05 --clip-amp 3 --y-min 2000
```

输出 `profile_4_waveform_full_origin_unbinned_pertrace_SAonly.png`（32 站，300dpi）。台站筛选日志会打印 `skip (spike X.XX% > 0.05%): STA`，便于调阈值复查。

## 后续迭代（同一会话后半段，2026-09-02）

用户连续三轮收紧：①\"统一归一化吧\" → ②\"纵轴从2000开始+压制+筛毛刺\" → ③\"压制最大波形，从2400开始画，只显示 SNR>8 台站\"。

- **归一化选择**：体现\"信号不好/台站间振幅差异\"时用 **global P98**（统一归一化，`norm=\"global\"`），强台波形大、弱台贴基线；per-trace 只能看每站形态。SA-only 分支默认改 global（文件名 `_globalP98_SAonly`）。
- **SNR 筛选与 SA-only 组合**：`--snr-min 8` 时南非大陆台站只剩 **Z01TG（SNR 21.2，赞比亚 land=1104km）和 GRM（SNR 15.8）2 站** → `load_rows` 的 `len(rows)<3` 保护抛 `RuntimeError`。修复：`sa_only` 分支放宽到 `len(rows)>=1`。
- ⚠️ **`--snr-min` 会切输出目录**：`OUT_DIR` 自动变成 `profiles/snr{N}/`（如 `snr8/`），SA-only 文件在 `profiles/snr8/profile_4_waveform_full_origin_unbinned_globalP98_snr8_SAonly.png`，不在 profiles/ 根目录。找文件时先看 snr 子目录。
- **Z01TG 信号真实性验证**：远台 SNR 高不一定是毛刺——对比信号窗（T-P−20 ~ T-S+100）与噪声窗（T-P 前）RMS，Z01TG 信号 RMS 为噪声 12 倍 → 真实 T 波。高 SNR 远台需逐站验证，不能凭距离推断。
- **AMP_KM 在 global 下也要放大**：global P98 归一化后弱台波形更小，SA-only 用 `amp_km=60.0`；若弱台仍贴基线，可继续增大。
- 最终命令：`--south-africa-only --snr-min 8 --max-spike-pct 0.05 --clip-amp 2 --y-min 2400`（clip 从 3 收到 2 进一步压制最大波形）。

## 台站信息表（--station-table，同一会话末段 2026-09-02）

用户画完 SNR 筛选图后要求"再做一个台站信息表格"→ 在 `plot_unbinned_waveform_profiles.py` 加 `--station-table`，生成 `stations_SAonly.xlsx`（不画图）。

- **18 列**：STA, NET, LAT, LON, DIST(km), LAND(km), OCEAN(km), AZ(°), BAZ(°), P(s), S(s), T-P(s), T-S(s), SNR_Z(dB), SNR_R(dB), SNR_T(dB), SPIKE%, KEEP
- **格式与 step1 stations.xlsx 完全一致**：标题行 16 号微软雅黑加粗居中（合并 18 列）、中文表头 14 号黑字、英文表头 14 号蓝底白字(4472C4)、数据 14 号居中、全框黑色细线、SNR_Z≥阈值列浅绿(C6EFCE)高亮。宽 12-14 的列用 `get_column_letter` 设置。
- **SNR_R/SNR_T 必须从 resp SAC 旋转重算**（复用 `_rotate_rt(n, e, baz)`：R = N·cos(baz)+E·sin(baz)，T = -N·sin(baz)+E·cos(baz)），不是读缓存——缓存 waveform_r/t 是带通后的，SNR 口径要用未带通？⚠️ 实测本项目直接对缓存 waveform_r/t 调 `compute_snr_welch_time` 也可行（与剖面图同口径），旋转法用于与 step1 表格严格一致。
- **网络名**从 resp 文件名第一个点分隔段取（`GRM→AF`、`LBTB→GT`）。
- 输出两份：根目录 32 站全表（`stations_SAonly_spike0.05.xlsx`）+ snr 子目录筛选版（`snr8/stations_SAonly_snr8_spike0.05.xlsx`，2 站），标题统计随 `--snr-min` 变化。

### 台站表新踩的坑

- **标题的 `snr_ok` 统计必须在数据循环之后构建**：标题 cell 先创建空值（设字体/合并），数据循环里累计 `snr_ok`，循环结束后再 `info.value = title`——否则 `UnboundLocalError: cannot access local variable 'snr_ok'`（在循环前引用）或标题永远显示 0 站。
- **模块级 `EVLA/EVLO/EVDP` 要在文件顶部定义**：`load_rows` 内部有局部同名变量，但表格函数/标题直接引用时 `NameError: name 'EVLA' is not defined`。脚本顶部统一加 `EVLA, EVLO, EVDP = -34.887, 54.128, 10.9`。
- `snr_min=None` 时标题不要显示 `SNR≥0dB: N站`（无意义）——只在 `snr_min is not None` 时拼那段。
- 验证：`openpyxl.load_workbook` 读回，核对 `ws.max_row - 3 == 台站数`、标题统计与实际数据一致、SNR≥8 行高亮存在。

## 摘要台站数字口径核查（同一会话末，2026-09-02）—— 避免误报"摘要写错了"

CGU 摘要《利用地震T波反演马达加斯加地壳衰减结构》(<文献目录>/) 写：
"两次事件分别有 29 站和 49 站信噪比（SNR）≥3 dB 的台站记录到清晰的 T 波波包"

核查结论：**摘要数字正确**，口径是 SNR≥3dB + **全量台站**：
- Mw6.3 (2013-07-22)：`process_flow/1_station_distribution/stations.csv` 67 站中 SNR≥3 = **29 站** ✓
- Mw6.2 (2013-08-17)：`archive_non_madagascar/process_flow/1_station_distribution_all74/stations.csv` 74 站中 SNR≥3 = **49 站** ✓
- 用户看到的"21 个可用" = 当前岛内筛选后 25 站（`process_flow/1_station_distribution/stations.csv`）中 SNR≥3 = **21 站**（不同口径，不矛盾）

教训：报告/质疑台站数前先确认口径（全量 vs 岛内筛选、SNR 阈值 3/6/8），摘要数字与当前筛选结果不同不代表摘要写错；Mw5.8 (2013-08-25) 事件目录只有 raw（未跑 process_flow），11 站数字待单独确认。

