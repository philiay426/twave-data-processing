# templates/ —— 步 2 单台分析

当前流程在原两图基础上增加两个严格理论窗版本, 不进行偏振引导挑窗:
- `PHASE_PAIR=PS HALF=2`: `{STA}_rose_geo_PS_pm2s.png`, P/S 理论中心各 +/-2 s.
- `PHASE_PAIR=TP_TS HALF=5`: `{STA}_rose_geo_TP_TS_pm5s.png`, T-P/T-S 理论中心各 +/-5 s.
- 两者均复用 `polarization_rose_geo.py`, 2-8 Hz 整段带通、PCA 1 s / 0.25 s、analytic 协方差、lambda1 权重及原版式不变. 相位到时逐台读 CSV.
- 原 `PHASE_PAIR=TP_TS HALF=25` 宽窗玫瑰及扫描图保留. 单台目录另外只复制预处理的时频图与三分量包络图, 不复制其余四图.


> 环境变量进、路径不进代码；必填缺失 `SystemExit`。

| 脚本 | 作用 | 必填 | 可选 |
|---|---|---|---|
| `polarization_rose_geo.py` | 两个地理方位玫瑰（T-P / T-S）+ Z/R/T 包络时窗；PCA 滑窗 | `SRC`、`STA` | `CSV`、`NET`、`OUT`、`HALF=25`、`PWIN=1`、`PSTEP=0.25`、`FMIN/FMAX`、`EVENT_TIME`、`PAD_PRE/PAD_POST`、`SMOOTH_N` |
| `polarization_fullscan_3panel.py` | 竖排三栏（R 占比 / T 占比 / 线性度+平面度）全时段扫描 | `SRC`、`STA` | `CSV`、`NET`、`OUT`、`PSTEP=0.25`、`FMIN/FMAX`、`HALF` |

目录里另有 `polarization_analysis.py`、`pca_polarization.py`、`full_scan_polarization.py` 等**旧版**，
本流程只认上表两个（PCA 滑窗 = `--method cov` 口径）。

**两个模板已内置的鲁棒处理（换事件不必改代码）**：① 通道族按 `BH/HH/EH/SH` 自动探测（ZE 等 HH 台网）；
② 去响应后个别台三分量 `npts`/`b` 差 1 个采样（实测 BAND/MKVA/MMBE/SOLA/TANS）时，N/E 用 np.interp 重采到 Z 栅格，
否则布尔时间掩膜长度不匹配直接 `IndexError`。

**输出契约**：可用台清单 + 每台剔除理由；`rt_angle_med_deg` 有 180° 模糊，只报 `%180` 轴向角。
