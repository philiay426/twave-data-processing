# 陆地计时包络剖面图：定版规则 + 参数配方

## 坐标与到时线

所有台站先转入陆地计时坐标：

```python
t_land = t_abs - ocean_km / 1.48
```

全时段图也必须使用该坐标，不能改回相对发震时间；否则不同台站的海洋路径差异会使 T-P/T-S 线性拟合严重偏移。

T-P/T-S 理论线若需从陆地起点开始，用过原点最小二乘：

```python
# x=t_land_arrival, y=land_km; 强制通过 (0 s, 0 km)
slope = np.sum(x * y) / np.sum(x ** 2)
y_fit = slope * x_fit
```

这允许少量理论走时残差，但使两条线严格从 `(0 s, 0 km)` 出发。P/S 不应强行过这个原点。

⚠️ **恒速口径（论文式(1)）不需要拟合**：`V_P=6.0 / V_S=3.6` 时陆地计时到时就是 `land/6.0` 与 `land/3.6`，即两条**过原点直线**；拟合只在投影走时口径（TauP 陆地段偏快，见 SKILL.md §7-0）下才用。

## 推荐显示规则（马达加斯加 2013-08-17 定版）

- 横轴窗口可按任务设为陆地计时 `-200 ~ +600 s`。
- 纵轴从 `0 km` 开始，仍按陆地距离比例排列。
- 20 km 分箱；每档选 SNR 最高台站；可用 `SNR > 2 dB`。
- 弱台站可使用每台站独立 P98 归一化。
- 显示单边红色包络与透明填充，不显示黑色波形。
- 包络来自预处理缓存，2–8 Hz，Hilbert 包络后 6 s 平滑。
- T-P/T-S 用细虚线（`lw≈0.65–0.75`），不使用圆点或每台站短竖虚线。

## 缓存一致性

剖面图优先读取 `sacprocess/envelope/{STA}_envelope_2-8Hz.npz`。缓存必须含正确的相对发震时间轴、带通波形、包络、频带及平滑秒数；不要在剖面图中再次滤波而与预处理图不一致。

## 三分量并排（1×3）+ 陆地计时窗 0–600 s（Zhou2021 G1 定版）

用途：把 F-K 实际输入的那套包络换到陆地计时坐标系看，三分量并排以便比较分量间起伏与到时。
实现：`4_fk_analysis/G1/01_data/04_processed_waveforms/waveform_compare/step2_landtime_section.py`。

### 参数区（可直接照抄，用户会逐个点名调）

```python
STAS = ['SA16','SA17','SA18','SA22','SA23','SA25','SA29']   # G1 (southern)
COMPS = ['Z','R','T']          # ★ 一处常量，三处循环都读它（见 SKILL.md §15c）
T_LAND = (0.0, 600.0)          # 陆地计时横轴
V_OCEAN = 1.48; V_P, V_S = 6.0, 3.6
NORM = 'global'                # 'global'（21 条道合并 P98，保留分量/台站相对振幅）| 'pertrace'
Y_MODE = 'land'                # 'land' 真实陆地距离（项目默认）| 'index' 台站等间距
AMP_FRAC = 0.30                # 显示幅度 = AMP_FRAC × 中位台间距（0.42 常规，0.30 = 画窄）
SEG_FRAC = 0.45; LW = 0.55
FIG_W, FIG_H, DPI = 13.0, 7.4, 300
```

### 数据与时间轴

data = `envelope_0.25LPF/envelope_lp_all_28[_R|_T]/{STA}_env_lp.sac`（2–8 Hz → |Hilbert| → 0.25 Hz 低通 → 2 Hz，即 `fk4d` 的实际输入；Z 目录含全部台站，R/T 目录只含 G1 七台）。

```python
t_abs = (b - o) + np.arange(npts) / sr      # b=0, o=599.951 ⇒ 自发震前 600 s 起
t_land = t_abs - ocean_km / 1.48            # 逐台用自己的 ocean_km
m = (t_land >= 0) & (t_land <= 600)         # 2 Hz ⇒ 每道 1200 点（实测覆盖 0.2–599.9 s）
```

⚠️ 时间轴用 `(b − o)` 口径，不要用 `starttime` 反推（两者可差几十 ms，且本数据集 starttime 容易被误当成发震时刻）。

### 实测数值（G1，2026-09-16）

- 窗口内 21 条道合并 P98 = **8.426e-09**；最高道 = R SA29 = **2.03 × P98**（所以留白必须按它给）。
- land 625–847 km，中位台间距 31 km ⇒ `amp = 0.30 × 31 = 9.3 km`。
- 包络峰（陆地计时）：Z 151–243 s、R 156–257 s、T 155–267 s；理论 T-P 104–141 s、T-S 174–235 s（式(1)）。
- 包络峰在 T-S 之后的台（SA25/SA29 等）与提前的台（SA18）都有 ⇒ 不要用低通包络峰去读到时（见 waveform_compare README 的 LPF 对比）。

### 重叠量化（画之前先算，别等用户发现）

```python
# h = 各道最高包络的显示高度（y 轴单位）
h = {s: np.abs(cache[comp, s][1]).max() / g98 * amp for s in order for comp in COMPS}
near = max(h[s] for s in ...)  # 取该台所有分量里最高的那条
for a, b in zip(order, order[1:]):
    gap = land[b] - land[a]          # 'index' 模式下 gap = 1
    print(a, b, gap, hmax[a] + hmax[b], '★重叠' if hmax[a] + hmax[b] > gap else 'ok')
```

G1 实测：SA25–SA18 间距 1 km、SA16–SA23 15 km、SA22–SA29 17 km 三对重叠（道高 10–19 km）；换 `Y_MODE='index'` 后 0.61 < 1 全部分开。

### 机械自检（不违反「不自我视觉检查」）

```python
from PIL import Image
import numpy as np
im = np.asarray(Image.open(png).convert('L')); h, w = im.shape
ink = im < 250
rows, cols = np.where(ink.any(1))[0], np.where(ink.any(0))[0]
print(rows[0], rows[-1], cols[0], cols[-1],
      rows[0] <= 0 or cols[0] <= 0 or rows[-1] >= h - 1 or cols[-1] >= w - 1)  # True = 被裁
```

用 `marshal`/`importlib` 直接 `import` 主脚本并在 import 后改模块级 `Y_MODE` 再调 `main()`，可以在不复制脚本的前提下出第二模式；⚠️ 跑完删掉 `__pycache__`，且日志名要带模式后缀，否则后跑的模式覆盖前一模式的日志。
