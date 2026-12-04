# GMT 全球地形缓存

## 路径

| 分辨率 | 路径 | 大小 | 说明 |
|:---|:---|:---|:---|
| 15s (~450m) | `~/.gmt/server/earth/earth_relief/earth_relief_15s_p/` | 583 MB, 77 tiles | **主用** |
| 15s 海洋 | `~/.gmt/server/earth/earth_synbath/earth_synbath_15s_p/` | 12 MB, 2 tiles | 海洋高精 |
| 01m (~1.8km) | `~/.gmt/server/earth/earth_relief/earth_relief_01m_g/` | — | 回退 |
| GMT 总缓存 | `~/.gmt/server/earth/` | 8.4 GB | 全部 |

## pygmt 用法

```python
# 直接引用，GMT 自动从缓存加载，缓存未命中时自动下载
fig.grdimage(grid="@earth_relief_15s", ...)
```

## 分块遥感网格的裁切回退

`grdimage` 可直接引用远程网格。如果 PyGMT `grdcontour` 把 `@earth_relief_15s_p` 解析为瓦片目录并报 `GMT_FILE_NOT_FOUND`，用 `gmt grdcut @earth_relief_15s_p -R<同一地图范围> -G<临时目录>/relief.nc` 裁切原始瓦片，再把该 NetCDF 传给 `grdcontour`。这个回退保留原分辨率和像元配准；不要为了能跑改用另一套地形。用 `gmt grdcontour <临时网格> -C-1000, -An -D<输出>` 检查目标等深线确有线段，并核对顶点 Z 全等于 -1000 m。

## 震中至台站的海底地形剖面

- 用 `pyproj.Geod(ellps="WGS84").inv` 得到方位角和距离, 再用 `Geod.fwd` 沿测地线等距取经纬度. 将经纬度两列送入 `gmt grdtrack -G@earth_relief_15s_p -R<覆盖测线且带余量的区域> -fg -nl`. 采样间距与格网分辨率同量级即可. 抽样后核对两端、点数和 NaN, 保存距离、经纬度、高程表.
- 海山参考位置可用来找测线上的邻域, 不能替代测线取样. 区分参考点离线距离、沿线浅顶水深及文献所报海山顶水深. 若只经过坡脚, 不标成穿过浅顶.
- 与实测包络配图时分开标 `Time from origin (s)` 和 `Distance from epicenter (km)`. 地形剖面是几何测线, 不是反演声线; 不用同一条引线把包络峰与海山相连. 两个案例同一高程尺度, 若距离尺度不同要明示. 若包络各站独立归一, 只比较形态, 不比较跨台振幅或能量.
