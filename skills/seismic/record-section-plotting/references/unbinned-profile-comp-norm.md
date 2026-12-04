# 未分箱剖面：分量与归一化参数化（2026-08-26）

马达加斯加 Mw6.2 案例：用户要求"波形剖面独立归一化版本 + R/T 分量包络剖面（独立/统一归一化）"。
在原有脚本上扩展，未新写脚本。

## npz 包络缓存键（sacprocess/envelope/{STA}_envelope_2-8Hz.npz）

- `time`：相对事件起算统一时间轴（-600~3600s，84000 点 @0.05s）
- `waveform_z / waveform_r / waveform_t`：去响应后 2–8 Hz 速度波形
- `envelope_z / envelope_r / envelope_t`：对应 Hilbert 包络（6s 平滑）
- `delta, t_off, band_low, band_high, smooth_seconds`：处理参数

画 R/T 分量剖面直接读 `envelope_r`/`envelope_t`，无需重新旋转/滤波。

## 权威脚本：plot_unbinned_waveform_profiles.py

位置（2026-08-26 目录整理后）：`process_flow/1_station_distribution/profiles/plot_unbinned_waveform_profiles.py`
（脚本与全部 `profile_*.png` 已移入 `profiles/` 子目录；`stations.csv` 仍留根目录，下游 30+ 脚本硬依赖）。

扩展后的函数签名：

```python
load_rows(snr_min=None, comp=None, include_sa=False)     # include_sa: 并入归档南非台站（2026-09-02）
load_waveforms(rows, mode, comp="z", norm="global")      # comp: z/r/t; norm: global/pertrace
load_envelopes(rows, comp, norm="global")                # 包络版（T波时段陆地计时）
plot_full(rows, comp="z", norm="global", snr_min=None)   # profile_4_*（origin-time）
plot_twave(rows, comp="z", norm="global", snr_min=None)  # profile_5_*（land time）
plot_envelope_twave(rows, comp, norm="global", snr_min=None)  # profile_6_envelope_twave_unbinned_{R|T}_{globalP98|pertrace}.png
```

- `norm="global"`：窗口内全部台站拼接后取 P98（保留台站间相对振幅）
- `norm="pertrace"`：每台站用自己窗口内 P98（弱信号台站可见，不保留相对振幅）
- 文件名后缀：非默认项才追加 `_{R|T}`、`_pertrace`/`_globalP98`、`_snr{N}`（如 `_snr3`）
- CLI：`--only-requested` 一次出 5 张（波形 pertrace + R/T 包络 × global/pertrace）；`--snr-min N` 过滤

## SNR 筛选（2026-08-26 用户要求）

`--snr-min 3` → 25 站保留 22 站，剔除 BAEL(2.9)/SBV(1.3)/BARY(1.2)；
输出文件名自动带 `_snr3` 后缀，与全站版并存不覆盖。

- 判定用严格大于：`if snr_min is not None and float(row["snr"]) <= snr_min: continue`
- 阈值同时影响标题内 `norm_tag` 旁无需额外标注，但文件名后缀必须体现（`_snr3`）
- 运行：`python3 profiles/plot_unbinned_waveform_profiles.py --only-requested --snr-min 3`

### 多档阈值并存：自动分文件夹（2026-08-26 用户要求 "snr>3、>6 分文件夹放"）

用户要同时出多个 SNR 档位时，`--snr-min N` 输出自动落到 `profiles/snr{N}/` 子目录，避免根目录堆叠：

```python
# main() 开头，OUT_DIR 是模块级变量，必须先声明 global
global OUT_DIR
if args.snr_min is not None:
    OUT_DIR = OUT_DIR / f"snr{args.snr_min:g}"
OUT_DIR.mkdir(parents=True, exist_ok=True)
```

- 实测：`--snr-min 3` → `profiles/snr3/`（22 站）；`--snr-min 6` → `profiles/snr6/`（18 站，再剔除 ZOBE 5.1/MKVA 4.0/LAHA 3.4/TANS 3.1）
- 文件名仍带 `_snr{N}` 后缀（`profile_5_waveform_twave_unbinned_pertrace_snr6.png`），无筛选版保留在 `profiles/` 根目录
- 目录整理 §11a 的 profiles/ 下即含 `snr3/ snr6/` 子目录

## 包络版样式

黑色 `fill_between(alpha≈0.16)` + 黑线（同 profile_1 风格），T-P/T-S 理论拟合虚线保留，
台站名贴合波形（`y0 + AMP_KM*0.25`），图例在右侧外边（`bbox_to_anchor=(1.01, 1.0)`）。

## 输出（马达加斯加案例 5 张，全部 25 站未分箱）

| 图 | 文件名 | 归一化 |
|---|---|---|
| 波形（独立） | `profile_5_waveform_twave_unbinned_pertrace.png` | per-trace P98 |
| R 包络（统一） | `profile_6_envelope_twave_unbinned_R_globalP98.png` | global P98 |
| R 包络（独立） | `profile_6_envelope_twave_unbinned_R_pertrace.png` | per-trace P98 |
| T 包络（统一） | `profile_6_envelope_twave_unbinned_T_globalP98.png` | global P98 |
| T 包络（独立） | `profile_6_envelope_twave_unbinned_T_pertrace.png` | per-trace P98 |

## 并入归档台站（--south-africa，2026-09-02 用户要求"包含南非大陆台站"）

马达加斯加 Mw6.2 案例：非岛内台站 2026-08-18 归档到 `archive_non_madagascar/`，
归档目录**保留完整处理链**（raw/、sacprocess/remove_response/、sacprocess/envelope/*.npz）。
2026-09-02 用户要"画一个包含南非大陆台站的波形剖面图，独立归一化"→ 在权威脚本上加
`--south-africa` 选项（不改脚本名、不新写脚本）。

- **关键前提**：归档 npz 缓存与岛内缓存同格式
  `keys=[time, envelope_z/r/t, waveform_z/r/t, delta, t_off, band_low, band_high, smooth_seconds]`，
  `time` 相对发震时刻（-600~3600s）。采样率不齐没关系（BOSA/LBTB 40Hz、SUR/LSZ/GRM 20Hz），
  剖面图按时间轴逐点画，不要求同采样率。
- **实现**：脚本顶部加 `ARCHIVE_CACHE_DIR = BASE / "archive_non_madagascar/sacprocess/envelope"`
  与 `SA_STATIONS` dict（站名→坐标，取自归档 SAC 头 stla/stlo）。
  `load_rows(..., include_sa=True)` 在 CSV 台站后循环 SA_STATIONS：查缓存存在 → 用
  `lib/arrivals.compute_theoretical_arrivals(EVLO,EVLA,EVDP,stlo,stla)` 重算走时
  （TauP P/S + tt_t T-P/T-S，与 step1 同口径；**归档台站不在 stations.csv，不能直接读表**）→
  构造同字段 dict（snr/snr_r/snr_t 置空）→ cache 指向归档 npz。
- **CLI**：`--south-africa` → Z 波形 pertrace + Z 包络 pertrace 两张图；
  `SA_OUT_SUFFIX="_withSA"` 追加文件名（`_name_suffix` 里），**避免覆盖原 25 站版本**。
  输出：`profile_5_waveform_twave_unbinned_pertrace_withSA.png`、
  `profile_6_envelope_twave_unbinned_Z_pertrace_withSA.png`（30 站）。
- **南非 5 台站清单**：GRM(AF, land=129km)、BOSA(GT, 689)、SUR(II, 654)、LBTB(GT, 799)、LSZ(IU, 1156)。
- **物理验证（画前先算 SNR，防图上纯噪声）**：GRM（离海岸最近）SNR_Z=15.8 dB 最强，
  SUR/LBTB/BOSA（land 650-800km）±2 dB，LSZ（land 1156km）≈0 —— 与 T 波陆地衰减规律一致，
  支持"南非宽带台站仅最靠近海岸者可见"的判断。
- **注意**：合并后纵轴 land_km 跨度大（岛内 54–682 + 南非 129–1156），岛内台站密集、
  南非台站分散，GRM(129km) 会插在岛内台站中间。需要分开画或调比例时改 AMP_KM 或分两次调用。
- 完整细节（坐标、走时表、SNR 表、实现要点）→ `seismic-twave-analysis/references/madagascar-mw62-sa-stations-profile.md`（用户自有 skill，若不可写则以此节为准）。

## 陷阱

- 给脚本加 argparse 时必须同时补 `import argparse`（本案例 NameError）。
- 系统 python3 (3.14) numpy 不可用 → 用 `~/codex/venv/bin/python3`。
- read_file 可能把含中文/特殊字符的 UTF-8 脚本误判为 binary → 用 python 或 `file` 确认。
