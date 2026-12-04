# templates/ —— 步 3 子阵 F-K

## 本目录两份东西, 来源不同

| 内容 | 来源 | 校验 |
|---|---|---|
| 七类绘图母本 `approved_sources/*.py` + `plot_approved_fk.py` | 由 `approved_sources.json` 登记的原绘图脚本复制参数化而来, **不来自 GitHub**; 原文件分属 Zhou et al. (2021) XA 复现链 与 西南印度洋脊 Mw6.2 事件链 | registry 存原路径 + 原 SHA256 + 副本 SHA256; 入口执行前核副本 hash, 原文件在盘上时另核原 hash |
| 前置参数复算与 demo `fk_geometry.py` / `step3_fk_driver.m` / `step3_fk_demo.py` / `step3_fk_subarray_map.py` | 本项目自写; 真正的反演在 Octave + SEIZMO (`https://github.com/g2e/seizmo`, tag `0.6.16-Otgontenger`) 的 `fk/fk4d.m`、`fk/fkvolume.m` 里 | 本目录脚本不含扫描算法 |

⚠️ 四图定版 (Z/R/T 三张单图 + 一张横排总图) 的母本**不在本目录**: 它是同一事件后续分支的 `mg_slowness/source.py` (带 `--s8-summary` / `--s8-summary-wide`), 路径见 registry 或 `../SKILL.md`「源码取自哪里」③. 本目录的 `approved_sources/mg_slowness.py` 是七类中的单组慢度版, 没有 `--s8-summary` 入口 (`grep -c s8-summary` 可验).

⚠️ 换机器/换工作区: registry 里的原路径按当年登记的盘位记录, 只是**出处凭证**, 不是运行依赖. 原文件不在本机时入口只告警 (`[warn] ... 仅核副本 hash`), 副本 SHA256 仍严格核; 加 `--strict-origin` 才把它升级为失败. `--list-origin` 打印每个母本在本机的解析结果与校验状态 (`match` / `relocated` / `mismatch` / `missing`). 要换取用位置就显式更新 `source` + `source_sha256`, 不改 hash 去凑.

⚠️ 事件目录若被重组/改名, 同名脚本可能已分叉, 不会自动跟进 registry.

## 当前确认的出图要求 (优先于旧通用 demo)

新交付的 F-K 慢度图以 `../SKILL.md` 的四图定版为准：Z/R/T 三张独立 PNG，加同源横排总图，色标在总图下方。直接调用绘出定稿的原 `mg_slowness/source.py` 两个入口，沿用同一面板函数及元素参数。本目录的旧 MG `final` 和 Zhou 上下两格入口保留用于原版复现，不会自动生成新定版四图，不用它们代交。

滑窗网格沿用相同入口。若母本参数区仍写死组名，仅接通 `SUMMARY_GROUP`、`SUMMARY_WINDOW_TAG`、`SUMMARY_PANELS`、`SUMMARY_WIDE_NAME` 和 `SUMMARY_BEAM_FILES`（逻辑 tag 到原网格路径）；陆地时基、分量、窗口从原生文本头读取，不把起止时间改成整窗标签。换宽网格后，参考慢度文字可能相压，只调 `SUMMARY_PHASE_LABEL_OFFSETS`，不移动虚线圈或参考方位；角点刻度互压仅调 `SUMMARY_Y_TICK_PAD`。有明确低慢度判据时才传 `SUMMARY_MIN_BAZ_SLOW`，图上标 `BAZ undefined`，不报一个确定方向。默认不设这些覆盖项，保留母图版式。

用户明确要求以绿色十字替代绿虚圈时，在原 `mg_slowness/source.py` 的两种汇总入口设 `FK_SUMMARY_PHASE_CROSS=1`，加 `_绿色十字` 后缀另存。用当前图已经声明的慢度和方位放点，保留数值标签与原时窗、色标和波束；说明十字是理论参考，不是实测峰或转换点定位。只换标记时不重算转换点、海程校正或波束。若另行按候选转换点计算理论值，分别写明每个点的陆段距离及方位来源，不把原参考值或陆段梯度冒充新的转换点预测。

保留七类图: (1) 逐台波形及真实分析窗, (2) 单子阵慢度图, (3) 子阵区域地图, (4) 多子阵慢度图, (5) 地图/坐标表/实际输入波形组合, (6) Z/R/T 三阶段处理链, (7) 多子阵两阶段处理链比较. 分别复用 Zhou 复现和马达加斯加已有源码与认可样式, 不用本目录 step3_fk_demo.py 的慢度+输入波形拼图替代. 只是图型固定, 子阵、窗、分量、时基、频带、网格仍按事件调整. 七类母本已通过 `plot_approved_fk.py` 实际绘图验收, 7 类共 10 张 PNG, 不是同一事件的新分析结果. 本轮仅验收绘图封装, 不代表新事件分析或整个任务完成. 下文旧参数“铁律”只代表原分支, 不强制覆盖不同母本. 不能把样图的计时或频率合并规则混在另一分支.


## 七类统一绘图入口

入口: 本目录下的 `plot_approved_fk.py`（相对路径, 换安装位置不用改）。
源码副本: 同目录 `approved_sources/{zhou_windows,mg_slowness,mg_map,zhou_slowness,zhou_combination,mg_chain,zhou_chain}.py`。
`approved_sources.json` 保存每个母本的 `source_relpath`（相对**数据根**, 不是绝对路径）、原源码 SHA256、`copy_file`、副本 SHA256 及各分支必填字段。入口不执行 runpy、不调用固定案例原脚本、不复制旧图; 子进程实际执行参数化副本内原绘图主体。原案例脚本不改动。

运行命令（`FK_ORIGIN` = 数据根, 即 `case/<事件>/...` 的上一级）:

```bash
export FK_ORIGIN=<数据根>          # 例如你的共享盘挂载点
export TMPDIR=<本地可写目录>        # 共享盘上直接画图易踩写锁

python ~/.hermes/skills/seismic/fk-array-analysis/templates/plot_approved_fk.py \
    --list-origin                  # 先看 7 个母本在本机是 match/relocated/mismatch/missing

python ~/.hermes/skills/seismic/fk-array-analysis/templates/plot_approved_fk.py \
    --config <你的 config.json>

python .../plot_approved_fk.py --config <cfg> --jobs mg_map mg_slowness   # 只跑某几类
```

`output_root` 必须不存在, 已存在即拒跑 (不覆盖旧图)。`approved_config.schema_example.json` 为无案例路径的必填字段骨架, `REQUIRED` 不是可运行值。主入口只画图, 不自动修改频带、慢度网格、分析窗或重新运行 F-K 引擎。

### 同事件 Zhou 来源分支与真实引擎链

- 顶层 `source_set="zhou2021"` 固定使用 `zhou_windows/zhou_slowness/zhou_chain/zhou_combination` 四个已认可 Zhou 绘图主体, 加 `mg_map/mg_slowness` 两个地图来源. 不运行 `mg_chain`, 不混用另一来源的处理链布局. 这些是 6 个源码 job, 不等于最终图数.
- 通过 `expected_figures=[{"class":"类别说明","path":"job/文件.png"}, ...]` 显式声明全部交付图; 两个逐组窗图可分别计为两个类别. 入口校验实际 PNG 集合与声明严格一致, `passed_jobs` 与 `passed_classes` 分开统计. `same_event_result=true` 仅由配置显式声明, 不再把同事件结果标为混合来源验收样图.
- 去台对照可用 `--jobs mg_map mg_slowness zhou_windows` 只出选台图、慢度图、实际分析窗, 不跑无关图. 为所选 job 配置本轮 beam、台表、实际输入, 并在 `input_manifest` 仅列出该批实际读取的文件. `expected_figures` 自动按所选 job 筛选, 仍须精确匹配 PNG 集合. 无 `--jobs` 时全套行为不变.
- `zhou_windows` 可传 `VALIDATION_INPUT=""` 跳过没有历史参考的旧案例自检, 不要伪造旧参考文件. 传 `EXACT_WINDOW=true` 后, 从真实 `fkinput_<tag>.txt` 复核 `fkwin_<tag>.txt` 的窗内样本; 语境索引必须减去其真实 `t0`. `TIME_XLABEL/SUBTITLE/FOOTER` 显式说明计时与来源. 宽范围语境若独立作包络, 必须标为未送检语境; 窗内若要声称逐点一致, 直接嵌入实际引擎导出样本并核验. `ARRIVAL_S` 可传 `{台名:[T-P秒,T-S秒]}` 加逐道蓝/紫虚线, 到时必须已换算到图的陆地计时轴, 不能拿来改变实际分析窗. `SHADE_ALPHA` 可单调窗带深浅.
- `zhou_chain.ENGINE_STAGES` 为 `{组名:{"bp":"真实中间样本文件","envelope":"真实包络中间样本文件","input":"实际送检文件"}}`. 使用与 `fkinput` 相同的头和逐台样本格式. 这个模式直接读取引擎的真实数值, 不重算 Hilbert/低通近似; `ENV_SMOOTH_S/LP_CUT` 可为 null, 表明旧近似链未使用. `BPF_TITLE/INPUT_TITLE/OUT_NAME` 显式配置分量和名称. `TT_LAB_YPAD/TT_TS_LAB_YPAD` 只调 T-P/T-S 文本位置, 近邻理论标记须用源码自检避免文字相压, 不改标记时间或面板布局. 用刻度定位器保留实际窗上下限, 不用 `set_xticks` 加窗外刻度（Matplotlib 会扩展轴域）.
- `zhou_slowness` 从真实 beam 坐标取得显示半宽, 可传 `GRID_RADIUS` 作一致性断言. 禁止把较宽输入网格裁成旧案例半宽. `THEORY_BY_PANEL` 为每面板的 `[[BAZ,慢度],...]`; `SHOW_GRID_MAX` 用圈标网格最大值, 贴边时用 `PANEL_NOTES` 说明, 不把它标成测量. 宽网格可用 `LIGHT_GRID/SLOW_TICK_STEP` 降低线条密度, `RIGHT_MM` 保证色标留边. 只调整显示时不重算或裁剪 beam. 面板标题应通过源码的文字尺寸自检; 优先缩短文案, 不重排布局.
- `mg_slowness.MODE="station"` 是已认可的地图与慢度双面板入口, 不是 `compose`; `COMPOSE_NAME` 控制名字. `mg_map` 继续使用原认可地图布局. 两者的事件坐标与图域由 CFG 显式给出.
- registry 同时保留原源码 SHA256 与安装副本 `copy_sha256`. 通用参数化修改后如实更新安装副本 hash, 不改原源码 hash 来绕过校验. 原源码移动时先找到 hash 完全相同的文件, 再更新 `source` 并保留 `source_previous_location`. 入口执行前校验二者, 把实际执行源码另存各 job 的 `source.py`, 保存顶层配置与输入 hash 清单.
- `input_manifest` 显式列出真实输入文件, 入口保存 SHA256. 输出根必须全新; 重跑使用新目录, 不移动/删除/拼接旧 PNG. 数值、解码和文字边界自检不等于视觉验收; 用户禁止视觉检查时应明确记录此限制.

### 输入约定及换事件

- 顶层必填 `output_root`, `purpose`, `environment`, `jobs`. 环境需提供可写 `TMPDIR`; 使用上述 ObsPy 环境中的 NumPy/Scipy/Matplotlib/ObsPy/Xarray/PyGMT/GMT. 地图使用已有 GMT 海岸线及地形缓存, 或允许 GMT 下载数据.
- 每个 job 都是一个独立数据语境, 不应把本次 Zhou 和 MG 数据解读成同一事件. `HERE` 为只读输入根, `FKDIR` 为 MG 三文件夹根, `EV` 为事件根. 入口生成独立 `output_dir`, 并强制覆写 `OUT`/`FIGS`/`TMP` 到此次输出目录.
- `zhou_windows`: `GROUPS` 每项为 `[显示标签, fkwin文件名, 输出PNG名]`, `BEAMS` 可明确指定输入目录. 保留 fkwin 的 `npts/delta/t0/kztime/o_sync/win` 头; 旧案例的额外自检可用 `VALIDATION_INPUT` 指定真实参考, 没有时传空字符串跳过, 不应伪造旧案例文件. `W0/W1/MARGIN_S` 显式提供; 实际窗绘制仍以导出头的 win 为准, 不能通过画图篡改输入窗.
- `mg_slowness`: `DATA/PARAM/BEAMS` 可覆写为新目录; 必填 `LAYOUTS` 为原脚本 cells/nr/nc/adjust 字典, cells 为 `[group, tbase, component, window_tag]`. 波束名 `beam_<group>_<tbase>_<comp>_<window_tag>.txt`, 理论表保持原 `subarray_geometry.csv` 字段. `FIG_GROUP`、`SHOW_REF_BAZ` 显式给出. 图内 land 黑线和预测十字来自表内陆地走时梯度/预测慢度, 不是大圆 BAZ. `PLOT_MODE=final` 保留原 paper/int/auto 三种色标输出, 不修改 beam.
- `mg_map`: 台站表在 `EV/process_flow/1_station_distribution/stations.csv`, `CSV/PARAM` 可覆写. 显式给出事件坐标、机制、图域、选组、地形网格. 图上 BAZ 来自震中至质心的真实大圆, 与 MG land 慢度参考线不同. 背景 QC 可单独用 `DATA/station_arrivals.csv` 给 `sta,excluded`，不得混写为本组引擎输入；为空时跳过 PyGMT 空向量层，不补造台站。地图细节参数仍可按原参数名覆写。仅看选台时可用岛内局部图域, 关闭 `DRAW_EPICENTER/DRAW_LINE/SHOW_BAZ_LABEL`。`STA_LABEL_OFFSET_DEG` 为 `{台名:[经度偏移,纬度偏移]}`, 只移标签不移三角; `BACKGROUND_LEGEND=true` 将未入选的合格站与质控排除站区分。图域缩小时, 按实际墨卡托比例设置 `LEGEND_DEG_LAT_CM`, 不能沿用区域图默认比例。核对彩色三角与该次引擎进料名单一致。
- `zhou_slowness`: `PANELS` 每项为 `[面板号, 标签, beam绝对路径, 理论BAZ]`, `U_THEORY` 为理论慢度列表. 原版保持上下两面板及各自色标; 当前不是任意 N 面板布局器.
- `zhou_combination`: 显式传入 `DISK`、`STATION_SAC_GLOB`、`GRD`、`EVENT`、`S`、`inp`、地图图域/刻度/标签及 `WAVE_XLABEL`. SAC 头提供实际站坐标, `inp` 是真实送检的文本波形, 不能用相似包络代替.
- `mg_chain`: `GROUPS/COMPS/T_LAND/LP_HZ/V_OCEAN/SORT_BY_LAND/Y_MODE` 必填; 读取处理后 `input_{Z,R,T}/*.SAC`、几何表和台站陆海距离表. `SRC/PARAM` 可覆写. 不在这里去响应或重跑旋转.
- `zhou_chain`: `GRP` 显式给两组名单, `SAC_PATTERN` 使用 `{sta}` 占位, `CSV/PREP/BEAMS` 指向新数据. `STATION_SET/W0/W1/V_OCEAN/V_P/V_S/ENV_SMOOTH_S/LP_CUT` 显式提供; 两组版式和处理算法不改. 空参考文件名表示没有匹配 fkwin 参考, 自检跳过而不是声称输入逐点等同.
- 其余原参数区同名键可以在 job 中覆写. 这是一组保持母本结构的格式适配器, 不是任意数据格式自动识别器. 新事件必须先产生相同格式的真实 beam/输入表及 SAC, 严格核对时基和分析口径. 不把旧表/旧 marker 自动带入新事件.
- T 波 F-K 配置只接收陆地计时的分析输入和慢度网格作为新交付数据; 不另配发震计时 job. `zhou_windows` 会沿用第一组计算的 `AXLIM`, 同一 job 只放显示范围兼容的子阵. 慢度图理论方向取扣海程后走时场的梯度, 不拿地图大圆 BAZ 代替. `zhou_slowness` / `mg_slowness` 在换 `HERE` 前准备认可母本的 `her_cmap.txt`, 因源码会在处理部分可配置色标前读取该文件.
- 从 Octave 导出 beam 时逐行排列 y, 同一行 x 升序变化最快. `B(iy,ix)` 必须与 `(x(ix),y(iy))` 配对; 直接用矩阵的列优先 `(:)` 导出给 Python 重塑会错位. 原生输入要出多阶段叠画时, 带通波形与 Hilbert 包络用同一归一化约定; 若引擎先 `normalize` 后求包络, 导出归一化后的真实带通样本, 不将物理量波形与无量纲包络放到同一纵标.
- 若对齐后要写 SAC, 同台组使用明确的参考时间、`b` 与 `o`; 创建新头比在旧 SAC 上只改 ObsPy `starttime` 安全. 已从真实时标插值到同一网格的窗口可直接交 SEIZMO, 避免再次同步导致偏移. 扣海程派生时基不冒充原始 UTC; 窗图明确时间基准.

### 实测验收

最后一次全绿: `run_07_generic/` (通用化之后, 只给 `FK_ORIGIN=<数据根>`, 母本无任何绝对路径)。
全部 7 个分支退出码 0, `manifest.json` 程序统计 `passed_classes=7`, `figure_count=10`。每个分支有 `parameters.json` 与完整 `run.log`, PNG 通过 Pillow 解码校验, SHA256/字节数写入 manifest。先前 run_01…run_06 保留, 不覆盖。

| 类别 | 最终目录内相对输出 |
|---|---|
| Zhou 波形分析窗 | `zhou_windows/fig_fk_window_G1_south.png`, `zhou_windows/fig_fk_window_G2_north.png` |
| MG 单组慢度 | `mg_slowness/fig_fkmap_final.png`, 另有 `_clim_int` / `_clim_auto` |
| MG 子阵地图 | `mg_map/fig_subarray_map_<组名>.png` |
| Zhou 多组慢度 | `zhou_slowness/fig_own_fkmap_repro.png` |
| Zhou 地图表实际输入 | `zhou_combination/fig_window_and_stations.png` |
| MG ZRT 三阶段 | `mg_chain/fig_env_chain_<组名>.png` |
| Zhou 多组两阶段 | `zhou_chain/fig_window_chain_G1G2_dedup.png` |

**换事件时最容易踩的三个配置项**（run_04→run_07 就是逐个撞出来的, 都是"配置没跟上", 不是代码 bug）:

1. `HERE` / `FKDIR` / `EV` 必须按**目标事件的实际目录结构**给。同一事件的旧结构有 `process_flow/` 一层, 新结构（马达加斯加 2026-11 定稿）没有 — 照抄旧配置会指向不存在的目录。
2. `CSV`（台站表）不一定在 `<EV>/process_flow/1_station_distribution/stations.csv`。新结构下是 `<EV>/1_station_distribution/stations.csv`, 必须显式传 `CSV`。
3. `SEL_GROUPS` / `FIG_GROUP` / `GROUPS` 的组名是**事件自己的**, 不是母本的 `S5`。组名对不上时源码打印 `SEL_GROUPS=[...] 在 subarray_geometry.csv 里没有对应组` 并 exit, 不会静默出空白图。

边界/仍缺项: 本轮没有新事件全链数据验收, 没有重算 beam; 使用原案例已导出的 beam、波形文本、处理后 SAC、地形缓存。两阶段 dedup 的 fkwin 对照原本为空, 不能声称该分支逐点匹配 legacy9 的输入。后续应在实际新事件配置下验证全套同源输入; 不将绘图验收记为整体任务完成。

> 引擎是 Octave/SEIZMO（`fk4d`）；本目录只放“算几何 + 出图”。必填缺失 `SystemExit` / `error`。
>
> **换新事件的已验证适配（马达加斯加 merged 数据集）**：① 通道族不能写死 `BH`：`prep_bp28.py` /
> `derive_geometry_params.py` 已按 `BH/HH/EH/SH` 自动探测（ZE 等 HH 台网），缺 N/E 的台只出 Z；
> ② 手动窗 `win_fixed` 的 SMAX 填 `0` 表示用自动档（按该组 u_pred 现推）；
> ③ 组名不能写死：`SEL_GROUPS` / `FIG_GROUP` / `GROUP` 等默认为旧案例的 S5，换组要同步改，
> 否则 `subarray_geometry.csv` 里找不到组会直接 exit。

| 脚本 | 作用 | 必填 | 可选 |
|---|---|---|---|
| `fk_geometry.py` | **先跑这个**：台站坐标 + `V_T` → `d_min`/孔径/`C`/`u_pred`/`smax`/`spts`/分辨率地板/理论 BAZ，打印并写 `fk_geometry.csv` | `FK_STAS`、`FK_VT`、`T_CSV` 或 `FK_SAC`（其一） | `FK_SMAX`、`FK_SPTS=301`、`FK_FMAX=0.04`、`EVENT_LAT/LON`、`T_OUTDIR` |
| `step3_fk_driver.m` | Octave 驱动：SAC 目录 → `beam_<TAG>.txt` + `fkinput_<TAG>.txt` | `FK_SEIZMO`、`FK_DATA`、`FK_TWIN="W0,W1"`、`FK_VT` 或 `FK_SMAX` | `FK_C`、`FK_FMAX`、`FK_TAG`、`T_OUTDIR`、`FK_SPTS`、`FK_FRNG`、`FK_SPS=20` |
| `step3_fk_demo.py` | 读波束网格出慢度图 + `fk_peaks_<TAG>.csv`，列全部局部极大并打印几何判据 | `T_BASE`、`FK_STAS` | `FK_TAG`、`T_OUTDIR`、`EVENT_LAT/LON`、`FK_WIN`、`FK_VT` 或 `FK_SMAX` |
| `step3_fk_subarray_map.py` | 子阵分布图（子阵 + 沙滩球 + 大圆射线，600 dpi） | `T_BASE`、`SUB1` | `SUB2`、`T_OUTDIR`、`EVENT_*`、`CMT_*`、`REGION` |

**参数铁律**：`smax = 1.4·u_pred`、`u_pred = 111.195/V_T`、`f_hi = min(F_MAX, C/smax)`、`C = 111.195/(2·d_min)`。
换地区只改 `FK_VT`（视速度）与 `FK_TWIN`（时窗），不许手填 `smax` 与 `frng`。
出处: `u_pred`、`C`、`f_hi` 是数学式子（球面度换算 111.195 km/deg + 空间 Nyquist, 见 `../references/fk-parameter-selection.md` §2/§4b）；`smax = 1.4·u_pred` 是**本项目自定的经验余量**（源码 `fk_geometry.py:91`），不是文献定理; 报数时按此标注.
若项目网格采用 TauP 射线参数，先确认 P、S 两个参考解均有限。短陆段某相无解时，可显式切换到项目已有陆段走时场拟合 (`grad`) 同时求两相参考慢度，再按项目原公式推导 `smax` 和 `f_hi`；记录切换原因。不得让 NaN 参与 `max` 或把无解当零慢度。

**已知边界**：`f_hi = C/smax` 是无混叠上界，9 台稀疏子阵常算出 0.017 Hz 量级，低于 T 波常用带（≥0.02 Hz）。
此时不能**静默截断**——要么接受混叠并在结果里写明（本项目定版就是这样：`smax=30 s/deg`、频带上界 0.04 Hz，
峰值 25.19 s/deg @133.1°），要么加台/缩短孔径后再报。截到 0.017 Hz 会得到 15.6 s/deg @145.8° 的错峰（已实测）。
