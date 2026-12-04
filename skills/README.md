# T 波数据处理 skill（Hermes）

一套可拆可合的 T 波**数据处理 + 出图规范**流程：做完整流程时按三步走，只做其中一段时单独用对应模块。
这些目录是 Hermes Agent 的 skill（`SKILL.md` + `templates/` + `references/`），拷进
`~/.hermes/skills/seismic/` 即可生效，不需要改代码里的路径——所有模板都吃环境变量。

> 本仓库定位：**数据处理脚本备份 + 出图规范**。不含衰减（Q）反演引擎，那部分为本地专用、不对外发布。

## 分层

| 层 | skill | 管什么 | 什么时候加载 |
|---|---|---|---|
| **编排** | `twave-processing` | 三步顺序、步间契约、跨步铁律、图件总清单、出图规范总则 | 做完整流程时 |
| **模块** | `seismic-twave-analysis` | 步 0 预处理（去响应/滤波/包络/六图）、步 1 台站表与走时/剖面 | 只要数据、只要表 |
| | `single-station-analysis` | 步 2 单台四类证据、PCA 偏振、拾取 | 只判断单台可用性 |
| | `fk-array-analysis` | 步 3 台阵 F-K（几何→引擎→慢度图→判据） | 只求来向/慢度 |
| **出图** | `plotting-standards` | 制图总原则（rcParams、字号、线宽、配色、P98、图例、命名） | 画任何图 |
| | `record-section-plotting` | 分图种版式：记录剖面、包络剖面、时频剖面、陆地计时对齐、SNR 口径 | 画剖面/包络图 |
| | `seismic-paper-reproduction` | 论文复现流程与口径核对 | 复现论文图 |

## 源码取自哪里

| 内容 | 来源 |
|---|---|
| `skills/seismic/{twave-processing,seismic-twave-analysis,single-station-analysis,fk-array-analysis,plotting-standards,record-section-plotting,seismic-paper-reproduction}/` | 由 `~/.hermes/skills/seismic/` 同步而来（`scripts/sync_skills.sh`，rsync）；本地实际使用以 `~/.hermes/skills/seismic/` 为准 |
| F-K 波束引擎 | 不在此仓库：SEIZMO 0.6.16-Otgontenger（<https://github.com/g2e/seizmo>），Octave 里跑 `fk/fk4d.m` / `fk/fkvolume.m` |
| F-K 七类绘图母本 | 不在此仓库：由 `fk-array-analysis/templates/approved_sources.json` 登记的原绘图脚本复制参数化而来 |
| F-K 四图定版入口 | 不在此仓库：南部八台事件的 `mg_slowness/source.py`（`--s8-summary` / `--s8-summary-wide`） |

## 三步

```
0 预处理      原始 SAC -> 去响应(速度) -> 2-8 Hz 带通 -> 包络 + 六张 QC 图
1 台站表      走时(TauP)、陆/海段(-1000 m 等深线)、SNR、分布图、记录剖面
2 单台分析    波形/SNR/偏振/质点运动 四类证据 -> 可用台清单 + 剔除理由
3 子阵 F-K    fk_geometry.py 现算 u_pred/smax -> Octave `fkmap` 引擎 -> 慢度图 + 峰表
```

（上面编号 `0-3` 即事件目录 `process_flow/` 下的目录编号。）

步 3 的预测慢度**由算法现算**（`u_pred = 111.195 / V_T`，`smax = 1.4·u_pred`，
`f_hi = min(F_MAX, C/smax)`），换地区只改视速度与时窗，不手填网格。

## 安装

```bash
git clone https://github.com/philiay426/twave-data-processing.git
mkdir -p ~/.hermes/skills/seismic
cp -r twave-data-processing/skills/seismic/* ~/.hermes/skills/seismic/
```

依赖：Python（ObsPy / NumPy / Matplotlib / PyGMT）、Octave + SEIZMO（仅步 3 引擎）。
模板解释器统一 `python`，Octave 用 `conda run -n <env> octave-cli`。

事件清单不入库：仓库只带 `config/events.sample.yaml`，自己 `cp` 成 `config/events.yaml` 再填，
或用 `T_CONFIG` 指向任意私有配置。F-K 的绘图母本出处用 `FK_ORIGIN=<数据根>` + `--list-origin` 核对。

## 模板清单

| 步 | 脚本 | 必填环境变量 |
|---|---|---|
| 0 | `preprocess_one_station.py` | `SRC`、`STA` |
| 0 | `run_batch_preprocess.py` | `SRC`、`STA_LIST` |
| 1 | `step1_map_and_table.py` | `T_BASE` |
| 1 | `step1_record_sections_3x2.py` | `T_BASE` |
| 2 | `polarization_rose_geo.py` | `SRC`、`STA` |
| 2 | `polarization_fullscan_3panel.py` | `SRC`、`STA` |
| 3 | `fk_geometry.py` | `FK_STAS`、`FK_VT`、`T_CSV`(或 `FK_SAC`) |
| 3 | `step3_fk_driver.m` | `FK_SEIZMO`、`FK_DATA`、`FK_TWIN`、`FK_VT`(或 `FK_SMAX`) |
| 3 | `step3_fk_demo.py` | `T_BASE`、`FK_STAS` |
| 3 | `plot_approved_fk.py` | `FK_ORIGIN` + `--config <JSON>` |

缺必填直接 `SystemExit`，不会静默用某个案例的默认值；每个目录的 `templates/README.md`
有完整的可选变量表。

## 出图规范（三层）

出图不是"好看就行"，是**可复现的版式契约**。加载顺序：

1. `plotting-standards` — 总原则：rcParams、字体、线宽、配色、P98 归一化、图例、图名约定。
2. `record-section-plotting` — 分图种：记录剖面、包络剖面、时频剖面、陆地计时对齐、SNR 口径。
3. 各模块 `templates/` 里已定版的绘图代码与中文注释。

铁律：已指定母本的图原样复用；新图不覆盖旧图；运行后核对文件数/尺寸/DPI/关键文字/坐标范围；
必须执行原绘图主体，不复制旧 PNG 冒充。

## 说明

- 本仓库只放**方法与模板**：不含具体事件的路径、台站名单、测值或结论。
- 衰减（Q0/alpha）反演部分**不在本仓库**，为本地专用 skill，配套数据尚未发表。
- 判据写在 skill 里（如 `A_d/A_c >= 1`、主次峰差 > 1 dB、BAZ 差 < 5 deg），
  执行时按判据出结论，不按结果挑台。
