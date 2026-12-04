# 台站分布图（PyGMT）—— 区域图 + 局部放大双面板配方

课题/子阵分布图（左：区域图 + 震源机制解 + 一条中心传播线；右：局部放大 + 台站名 + 波来向）的
可复用实现：`<case>/process_flow/4_fk_analysis/plots/plot_G1_fk_schematic.py`（输出进子阵目录）。
用户对这类图的迭代要求很短很具体（“三角变小/某组标红/范围保持不变/不要表格/标台站名”），
**只改被点名的那一项，其余保持**。

## 1. 面板与投影

- 左图 `projection="M15c"` 麦卡托或等积；region 给整片洋盆（例 `[12, 50, -46, -15]`），**改动前先问**——
  用户会明确说“截取范围保持现在一样大”。
- 右图放大到子阵台站包围盒外扩 1° 左右（例 `[20.3, 27.2, -30.3, -25.6]`）；两个面板单独建 `pygmt.Figure()`，
  各自 `frame`，不要用 subplot 硬拼（刻度/比例不同）。
- 面板字母：`fig.text(x=..., y=..., text="a", justify="TL", font="10p,Helvetica-Bold,black")`。
- 图内文字全部英文（本库通用要求）。pygmt≥0.18 选面板用 `fig.set_panel(panel=(r, c))`，`text` 没有 `box` 参数。

## 2. 地形与配色

- `fig.grdimage(grid="@earth_relief_01m", region=..., projection=..., shading=True, cmap="gray")`：
  首次会自动下载并进入 GMT 缓存（**离线/无网时先预热一次**）。放大面板用细网格（01m/15s），
  区域图用 01m 即可；粗网格在放大面板里会糊成一块。
- 陆/海对比不够时叠加 `fig.grdcontour(..., levels=[-5000,-3000,-1000,0])`（细、灰）而不是换配色。
- 台站三角：`fig.plot(x=..., y=..., style=f"t{size}c", fill=colors, pen="0.3p,black")` ——
  **参数名是 `fill`，不是 `color`**；红/灰分组**分两次调用**（各自不同 fill），不要塞一个数组。
- 震源机制解：`fig.meca(spec=[lon, lat, depth_km, strike, dip, rake, mag], convention="aki", scale="0.6c")`。
  取 GCMT/PDE 的矩张量解算出的 NP 参数；**脚本注释里写的机制可能与数值不一致——以数值为准**，改完核对注释。

## 3. 台站名（用户反复调的一项）

- `fig.text(x=lon, y=lat - off, text=names, justify="MT", font="7.5p,Helvetica-Bold,black")`，
  `off` 按三角大小给（三角 0.5c 时标签到三角底边约 0.15°，**三角放大后标签要跟着下移**，否则盖住三角）。
- 白描边版 = `pen="0.03c,white"`（细版）；用户说“不用白色框”就去掉 `pen`。
- 密集横排台站（同纬度、经度间距 0.7–1° < 6–7p 标签宽 ~0.8–0.9°）全放正下方**必然重叠**：
  这是布局物理限制，不要为此改投影/换位置算法；要解决只能标部分、或加 `LABEL_POS` 参数整体换方向。

## 4. 波来向：画大圆线段，不要手画箭头

背景：用户会问“台阵那边这红色箭头什么情况？删去”，随后要求“直接把对应虚线截取一部分放过来就行，不用箭头”。
结论：**方向用“震中→质心”那条大圆本身表达**（左图同款红色虚线，右图截一段），比箭头稳且与左图自洽。

```python
import numpy as np
from geographiclib.geodesic import Geodesic
inv = Geodesic.WGS84.InverseLine(EVLA, EVLO, clat, clon)      # 震中 → 子阵质心（左图那条线）
s = np.linspace(inv.s13 - 5e5, inv.s13 + 4e5, 200)            # 质心前后各取一段
seg = [inv.Position(d) for d in s]                            # Position 可外推到 s13 之外
fig.plot(x=[p["lon2"] for p in seg], y=[p["lat2"] for p in seg], pen="1.2p,red3,-")
```

坑：
- `GeodesicLine`（`InverseLine` 的返回对象）**没有 `.azi2`/`.azimuth2` 属性**（读到会 AttributeError）；
  想续接不要转 `DirectLine(azi2=...)`，直接 `Position(d)` 外推即可。
- 端点**一律由大圆算出来**，不要手填经纬度：手填端点等于自带一个方位误差（与 `stations.csv` 的 `baz` 列偏西 11° 同源）。
- 用户说“画到 X 台站的右下角”时：在**离 X 最近的那条大圆**上取点，再沿来向回退一段（例 80 km）作为端点。
  大圆常常平行偏过 X 数十公里，取不到严格的正东南点 ⇒ 汇报里给出端点相对 X 的 Δlon/Δlat 与距离，并说明这一取舍。
- GMT 会自动把线段裁到 frame 内（不需要手写掩码）；截段要看起来“斜穿面板”就取足够长（±5e5 m 量级）。

## 5. 自检（不做视觉审查，只做脚本级）

- 端点/线段采样点落在 region 内的比例（例 188/240）；关键点相对目标台站的 Δlon/Δlat 符号是否符合口头要求。
- 标签是否有 `pen`（要不要白框）、三角尺寸参数（左/右面板可不同：0.34c / 0.5c）。
- 改图后核对 PNG/PDF **mtime**（共享盘静默失败见 `wsl-share-png-write-lock.md`）。
