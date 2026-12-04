#!~/miniforge3/envs/obspy/bin/python
"""事件事实卡: 把 "某年某月某事件" 变成一句可直接抄用的事件描写.

用法 (必须用装了 pygmt + geographiclib 的解释器):
    python event_factsheet.py \\
        --date 1997-04-28 --lat -42.4134 --lon 42.6807 --depth 10 \\
        --mag 6.6 --time 12:07:38 --landmark "Marion Island:-46.90:37.75"

写事件描写前跑它, 三件事按依赖顺序:
    1) 查 USGS 目录: place / mag / magType / depth / eventid. 一律用目录口径, 不凭记忆写.
    2) 到地标的大地线距离 (geographiclib): 目录 place 是宽泛区域名, 必须量化成真实距离.
    3) 沿震中经度的 N-S 海底地形剖面 (pygmt @earth_relief_15s): 脊轴 = 浅带,
       两侧跌到深海平原 -> 判断 "位于某脊上" 这类构造归属写法站不站得住.

符号约定: 注释与打印串只用 ASCII 符号 (汉字保留); 只有最后那句交付用的
中文描写保留度数符号 ° (抄进文稿需要), 这是唯一例外.
"""
import argparse
import json
import subprocess
from datetime import datetime, timezone

import numpy as np


def query_catalog(date, lat, lon, minmag=4.5, radius_km=300.0):
    """USGS FDSN event API -> 目录里的 place / mag / depth / eventid."""
    url = ("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"
           f"&starttime={date}T00:00:00&endtime={date}T23:59:59"
           f"&latitude={lat}&longitude={lon}&maxradiuskm={radius_km}"
           f"&minmagnitude={minmag}&orderby=magnitude")
    try:
        out = subprocess.run(["curl", "-s", "--max-time", "30", url],
                             capture_output=True, text=True, check=True).stdout
        feats = json.loads(out)["features"]
    except Exception as exc:            # 无网/被拦时不阻断, 退回命令行参数
        print(f"[warn] FDSN query failed: {type(exc).__name__}: {exc}")
        return None
    if not feats:
        print("[warn] catalog returned no event for this date/box")
        return None
    f = feats[0]
    p, g = f["properties"], f["geometry"]["coordinates"]
    return {"eventid": f["id"], "place": p.get("place"), "mag": p.get("mag"),
            "magtype": p.get("magType"), "magauthor": p.get("magAuthor"),
            "depth": g[2], "lat": g[1], "lon": g[0], "time_ms": p.get("time")}


def geodesic_km(lat1, lon1, lat2, lon2):
    """大地线距离/方位. 不要用平底经纬差 (高纬能差 20% 以上)."""
    from geographiclib.geodesic import Geodesic
    r = Geodesic.WGS84.Inverse(lat1, lon1, lat2, lon2)
    return r["s12"] / 1000.0, r["azi1"]


def relief_profile(lat, lon, dlon=0.1, dlat=3.0, step_deg=0.2):
    """沿震中经度的海底地形 N-S 剖面 (取每行最浅值当脊轴候选).
    返回 (事件点深度, [(lat, 最浅深度), ...])。
    """
    import pygmt
    region = [lon - dlon, lon + dlon, lat - dlat, lat + dlat]
    grid = pygmt.datasets.load_earth_relief(resolution="15s", region=region)
    z = grid.values
    glat, glon = grid.lat.values, grid.lon.values
    k = int(np.argmin(np.abs(glon - lon)))
    at_event = float(z[int(np.argmin(np.abs(glat - lat))), k])
    stride = max(1, int(round(step_deg / abs(glat[1] - glat[0]))))
    rows = [(float(glat[i]), float(np.nanmin(z[i, :]))) for i in range(0, len(glat), stride)]
    return at_event, rows


def hemi(lat, lon):
    # 交付句里的度符号是唯一例外, 其余打印串保持 ASCII
    ns = "S" if lat < 0 else "N"
    ew = "W" if lon < 0 else "E"
    return f"{abs(lat):.4f}°{ns}", f"{abs(lon):.4f}°{ew}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="YYYY-MM-DD (UTC)")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--depth", type=float, default=None)
    ap.add_argument("--mag", type=float, default=None, help="论文用的震级, 用于对比目录值")
    ap.add_argument("--time", default=None, help="UTC HH:MM:SS, 不给就用目录发震时刻")
    ap.add_argument("--name", default="", help="目录 place 的中文/正式名, 进描写句")
    ap.add_argument("--landmark", action="append", default=[],
                    help='"Name:lat:lon" 可重复; 目录 place 只是区域名, 要量化')
    ap.add_argument("--no-relief", action="store_true")
    a = ap.parse_args()

    print("=== 1. catalog ===")
    cat = query_catalog(a.date, a.lat, a.lon)
    if cat:
        print(f"  eventid = {cat['eventid']}")
        print(f"  place   = {cat['place']}")
        print(f"  mag     = {cat['mag']} {cat['magtype']} ({cat['magauthor']})")
        print(f"  coords  = {cat['lat']}, {cat['lon']}  depth = {cat['depth']} km")
        if a.mag is not None and cat["mag"] is not None and abs(a.mag - cat["mag"]) > 0.05:
            print(f"  !! paper M {a.mag} vs catalog M {cat['mag']}: 写两个值并标来源")

    print("=== 2. landmark distance (geodesic) ===")
    for spec in a.landmark:
        try:
            name, la, lo = spec.rsplit(":", 2)
            d, azi = geodesic_km(a.lat, a.lon, float(la), float(lo))
            print(f"  {name}: {d:.0f} km, azimuth from event = {azi:.0f} deg")
        except Exception as exc:
            print(f"  [warn] bad --landmark {spec!r}: {type(exc).__name__}")

    if not a.no_relief:
        print("=== 3. seafloor relief along event longitude ===")
        try:
            at_event, rows = relief_profile(a.lat, a.lon)
            print(f"  depth at epicentre = {at_event:.0f} m")
            for la, d in rows:
                print(f"  lat {la:8.2f}  shallowest {d:7.0f} m")
            # rows[i][1] 是负数(深度), 越大越浅. 事件比脊轴深 1500 m 以上就提示
            crest = max(rows, key=lambda t: t[1])
            print(f"  shallowest crest in window = {crest[1]:.0f} m at lat {crest[0]:.2f}")
            if at_event < crest[1] - 1500:
                print("  -> epicentre lies >>1500 m below the crest: do NOT write 'on the ridge'")
            else:
                print("  -> epicentre is within the crest band: 'on the ridge axis' is defensible")
        except Exception as exc:
            print(f"  [warn] relief profile failed: {type(exc).__name__}: {exc}")

    print("=== 4. ready-to-paste sentence ===")
    t = a.time
    if t is None and cat and cat["time_ms"]:
        t = datetime.fromtimestamp(cat["time_ms"] / 1000.0, tz=timezone.utc).strftime("%H:%M:%S")
    mag = a.mag if a.mag is not None else (cat["mag"] if cat else None)
    dep = a.depth if a.depth is not None else (cat["depth"] if cat else None)
    place = a.name or (cat["place"] if cat else "")
    ys, xw = hemi(cat["lat"] if cat else a.lat, cat["lon"] if cat else a.lon)
    line = f"{a.date} {t or ''} UTC, {place} Mw {mag} earthquake, epicentre {ys}, {xw}"
    if dep is not None:
        line += f", depth {dep:g} km."
    print("  " + line)
    print("  (中文版按 skill 的三档成句改写: 最简一句 / 带台阵关系段 / 论文原句)")


if __name__ == "__main__":
    main()
