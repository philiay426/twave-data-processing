# 频谱图剖面：数据源与绘图要点（2026-08-27 用户定稿）

马达加斯加 Mw6.2 案例：`plot_spectrogram_sections.py`（`profiles/snr{N}/spectrogram_{Z,R,T}_full_snr{N}.png`）。

## 🔴 数据源：必须用去响应未带通 SAC（用户当场纠正）

**❌ 不要用 `sacprocess/envelope/*.npz` 的 `waveform_z/r/t` 画频谱图**：
npz 缓存里存的是 **2–8 Hz 带通后**波形（process_image.py 的 `filt['Z']`），
频谱图会只在 2–8 Hz 有能量，0–2 Hz 和 8–10 Hz 是地板噪声 → 不是真频谱图。

**✅ 正确数据源**：`sacprocess/remove_response/*_resp.sac`（去响应后未带通速度）：
- Z = BHZ；R/T = BHN/BHE 按 baz 旋转（`r=n·cos(br)+e·sin(br)`, `t=-n·sin(br)+e·cos(br)`）
- 时间轴用 SAC o 修正：`t_off = sac.b - o_val`（有效时），`t_rel = arange(npts)*delta + t_off`

自检：若频谱图在 2–8 Hz 以外全空 → 数据源用了带通缓存。

## 台站文件匹配坑

- 文件名不统一：`G.FOMA.00.BHZ.Q.2013.229.162231_resp.sac` 与 `XV.ZOBE..BHZ.M..._resp.sac` 并存
- 匹配必须用 `glob.glob(f"{RESP_DIR}/*.{sta}.*BHZ*_resp.sac")`（星号包住道段），
  不能写死 `{NET}.{STA}..BHZ` 或双点 `..`
- 三分量采样数可能差 1（168001 vs 168000）→ 旋转前取公共长度
  `nl = min(len(z), len(n), len(e))`，全部截到 `:nl`

## scipy.signal.spectrogram 细节

- ts 相对数据起点 → 绝对时间 `t_at_ts = t_abs[0] + ts`（t_abs 是相对发震的完整时间轴）
- 时间掩码 `m` 是 `(nt,)` 形状 → 取数据用 `Sdb[:, m]`（不是 `Sdb[m]`，会按行索引报维度错）
- 各台站频谱时间点数可能差 1（5235 vs 5236）→ 全局 vmin/vmax 用 `ravel()` 后拼接，
  不能直接 `np.concatenate(Sdb[:, m])`（维度不齐报 ValueError）
- 频谱参数与预处理同口径：hann、nperseg=12.8s、noverlap=93.75%、nfft=2×、viridis、P2-P95

## 坐标轴偏好（用户 2026-08-27 两次纠正）

1. "横轴时间轴在最下面的波形显示即可，纵轴的频率标识只需在中间标注一次即可"
2. 纠正："刻度还是都要标注的，我是说文字不需要重复标注"

**最终口径**：**每个子图都保留完整数字刻度**；只有**轴标题文字**不重复——
- x 轴标题 `Time from origin (s)` 只放每列最下面一行
- y 轴标题 `Freq (Hz)` 只放左列中间一行（`mid_row = nrow // 2`）
- 实现用条件 `if row_i == nrow - 1: set_xlabel(...)`，**不要**用 `tick_params(labelbottom=False)`
  （那会连数字刻度一起隐藏，用户明确不要）

## 布局：两列（用户 2026-08-27 说"按照两列排序"）

- 台站按震中距排序，**先排满左列再右列**：`col_i, row_i = divmod(idx, nrow)`，
  `nrow = (n+1)//2`（16 站=左8+右8，17 站=左9+右8）
- ❌ 不要写成 `divmod(idx, ncol)`（那是两行多列，会 IndexError）

## 异常台站标记

用户说"Z分量振幅很小、R/T分量却很大的台站"要加下划线。判据（与用户确认）：
**R 或 T 分量 SNR > 阈值 且 Z 分量 SNR ≤ 阈值**（用三分量 SNR 表判断）。

马达加斯加 Mw6.2 实测（阈值 8）：**SBV、ZOBE、MMBE、MAJA**（Z SNR≤8 但 R/T SNR>8）。
实现：matplotlib 标题 `f"$\\underline{{{sta}}}$  ({dist:.0f} km)"`。

## 标题精简（用户"表头文本太多"）

- 频谱剖面标题：`Spectrogram profile (Z, SNR>8) | 2013-08-17 Mw 6.2`
- 通用剖面标题砍掉 `Unbinned` 和 `2–8 Hz`（见 SKILL.md §13）：保留「类型 + (分量, 归一化) + 事件」

## 口径提醒

频谱剖面默认用 stations.csv 的 SNR（未带通 SAC 口径）→ 与 npz 带通口径的 `_snr8`
波形/包络剖面站数可能差 1（实测 snr8 频谱 Z=16 vs 波形 Z=15），先核对口径再向用户说明。
