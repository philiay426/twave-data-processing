# 按分量重算 SNR（per-component SNR，2026-08-26 用户定稿）

> ⚠️ **2026-10-14 起已被取代**：现行口径 =「统一噪声基准 SNR」——2–8 Hz **整段带通**后取窗内 RMS，
> 除以**阵列噪声中位数**；`plot_unbinned_waveform_profiles.py` 已改为 `compute_snr_unified()`
> （直接复用 step1 的 `compute_rms_pair`/`snr_db`），`compute_snr_welch_time()` 废弃。
> 完整参数见 seismic-twave-analysis `references/snr-unified-noise-baseline.md`；
> 本文的 Welch 口径、时间窗偏移 bug 描述仅作历史存档。
> **仍有效的结论**：按分量重算这件事本身（R/T 振幅常大于 Z），以及时间轴用 npz `time`。

马达加斯加 Mw6.2 案例：用户要求 SNR 筛选时"有几个台站 R/T 分量振幅比 Z 大，所以信噪比要另外计算"。
本文是 `references/unbinned-profile-comp-norm.md` 的配套细节（SKILL.md §3a 已有摘要）。

## 为什么不能直接用 stations.csv 的 snr

**1. csv 口径存在时间窗偏移 bug（最大发现）**

`step1_map_and_table.py` 的 `compute_snr_welch(data, delta, tt_p, tt_tp, tt_ts)` 内部：

```python
t = np.arange(len(data)) * delta      # ❌ 假设数据从发震时刻 (t=0) 开始
s_start = int(max(0, tt_tp - 20) / delta)
```

但 RESP SAC 从发震前 600s 开始（`sac.o=600` → 数据起点 = -600s）。于是信号窗索引
[tt_tp−20, tt_ts+100]（如 VINA [1005,1195]s）落在数据内，对应真实时刻 **405–595s**
（发震后 6–10 分钟），根本不是 T 波窗口。**stations.csv 的 snr 全部不可信**：
实测 VINA csv=20.6 dB，正确窗口仅 ~0.7–6 dB。

**2. R/T 分量振幅可大于 Z**

实测三分量 SNR（正确窗口，dB）：

| 台站 | SNR_Z | SNR_R | SNR_T |
|---|---|---|---|
| ZOBE | 6.2 | **18.7** | **20.3** |
| SBV | 5.6 | **9.2** | **9.8** |
| BERG | 8.0 | **11.4** | **10.7** |
| VOI | **39.2** | 17.9 | 14.3 |

→ ZOBE 这类台站按 Z 的 SNR 会被剔除，但 R/T 分量实际可用。剖面筛选必须按分量分别算。

## 正确实现（plot_unbinned_waveform_profiles.py 已内置）

```python
def compute_snr_welch_time(time, data, delta, tt_p, tt_tp, tt_ts, noise_width=300):
    """与 stations.csv 的 snr 同口径（Welch PSD 2-8Hz 能量比），但 time 为相对发震时刻数组。"""
    from scipy.signal import welch
    sr = 1.0 / delta
    s_mask = (time >= tt_tp - 20) & (time <= tt_ts + 100)
    actual_noise = max(20, min(noise_width, tt_p * 0.8))
    n_mask = (time >= tt_p - actual_noise) & (time <= tt_p)
    if s_mask.sum() < 8 or n_mask.sum() < 8:
        return 0.0
    d_sig = data[s_mask].astype(np.float64)
    d_noise = data[n_mask].astype(np.float64)
    f_sig, psd_sig = welch(d_sig, sr, nperseg=min(256, len(d_sig)))
    f_noise, psd_noise = welch(d_noise, sr, nperseg=min(256, len(d_noise)))
    e_sig = np.sum(psd_sig[(f_sig >= 2) & (f_sig <= 8)])
    e_noise = np.sum(psd_noise[(f_noise >= 2) & (f_noise <= 8)])
    if e_noise > 0 and e_sig > 0:
        ratio = e_sig / e_noise
        if ratio > 0 and np.isfinite(ratio):
            return 10 * np.log10(ratio)
    return 0.0
```

- 关键差异：`time` 用 **npz 缓存的 `time` 数组**（相对发震，-600~3600s），
  不是 `np.arange(len(data))*delta`。
- 数据源：npz 缓存 `waveform_z/r/t`（去响应 2–8 Hz 速度），与剖面图同源。
- `load_rows(snr_min=None, comp=None)`：`comp=None` 读 csv snr（旧行为兼容）；
  `comp='z'/'r'/'t'` 用对应分量波形重算。筛选严格 `snr > snr_min`。

## 调用方式

```bash
# 打印三分量 SNR 表（不画图）
python3 profiles/plot_unbinned_waveform_profiles.py --print-snr

# 按分量 SNR 筛选出 5 张图（Z 图用 SNR_Z、R 包络用 SNR_R、T 包络用 SNR_T）
python3 profiles/plot_unbinned_waveform_profiles.py --only-requested --snr-min 8
```

- `--only-requested` 内部对每张图**分别** `load_rows(comp=...)`，不能共用一个 rows 列表。
- 输出自动落到 `profiles/snr8/`（`--snr-min N` 重定向 OUT_DIR 到 `snr{N}/` 子目录）。

## 实测结果（马达加斯加 Mw6.2，25 站）

| 档位 | Z 站数 | R 站数 | T 站数 | 备注 |
|---|---|---|---|---|
| snr3 | 22 | 22 | 22 | BAEL/SBV/BARY 剔除 |
| snr6 | 18 | 18 | 18 | 再剔除 ZOBE/MKVA/LAHA/TANS（按 Z 口径） |
| snr8 | **15** | **17** | **17** | R/T 比 Z 多 2 站（ZOBE/SBV/BERG 等 R/T 强于 Z 被保留） |

⚠️ 注意：按分量重算后**各分量保留的台站集合不同**，图中台站数随分量变化是正常的。

## 影响范围与最终处置（2026-08-27 用户确认）

此 bug 影响**所有基于 stations.csv snr 的下游**：snr3/snr6/snr8 剖面、单台 Top-N 选站、
转换点分析选站。

**用户已确认"重新计算并更新 stations.csv"**（2026-08-27）：
- step1 `compute_snr_welch` 加 `t_off` 参数修复窗口偏移；`compute_station_rows` 读三分量、
  `_rotate_rt` 旋转后新增 `snr_r`/`snr_t` 列 → stations.csv 由 13 列变 **15 列**
  （`...,snr,snr_r,snr_t,lon,lat,baz`），xlsx 同步（A1:O1、宽度 15、边框 max_col=15）；
- 重算前 `cp stations.csv stations.csv.bak_old_snr`；只更新表格 `--table-only`（不画地图）；
- 更新后分布图（station_map_*.png）SNR 色标仍旧值，需重跑默认模式同步。

**两套口径差异（向用户说明，勿静默混用）**：
- stations.csv（step1，未带通 SAC）= 权威台站表口径；修复后 `load_rows(snr_min, comp)` 的
  `comp='z'` 直接读 csv snr 列、`comp='r'/'t'` 读 snr_r/snr_t 列即可，无需现场重算；
- npz 缓存（waveform_z/r/t 是带通 2–8 Hz 后）= 与剖面图数据同源，数值略不同
  （如 VINA csv Z=6.1 vs npz 0.7）；
- 频谱图剖面（plot_spectrogram_sections.py）默认用 csv 口径 → 与 `_snr8` 波形/包络剖面
  （npz 口径）站数可能差 1（如 Z 16 vs 15）。发现差异先核对口径再向用户说明。

**2026-08-27 起 `--only-requested` 输出 8 张**（不再是 5 张）：Z 波形 global+pertrace、
Z/R/T 包络各 global+pertrace（Z 也要包络版；`_name_suffix(..., always_comp=True)` 保证
Z 包络文件名带 `_Z` 前缀）。
