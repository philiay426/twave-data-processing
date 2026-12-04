# -*- coding: utf-8 -*-
"""老工作盘「出图代码」盘点器（只用标准库）

用途：拿到作者/前辈留下的整盘代码，回答两个问题——
  ① 每张图是谁画的（图 ↔ 脚本）；② 哪些图没有脚本（孤儿，得自己重写）。

用法：
  python3 inventory_legacy_plot_code.py <代码根> [<代码根> …]
例：
  python3 inventory_legacy_plot_code.py <旧工作区>/obs_data/<事件>_* \
                                        <旧工作区>/simulated_T_waves

输出三段：
  一、每个 .m 的绘图调用统计（figure/plot/imagesc/saveas/print/m_proj/pssac…）+
      脚本里的字面量输出名（拼出来的名字抓不到，这是已知限制）；
  二、盘上留下的图片文件（.fig/.eps/.ps/.png/.pdf）按图族归组；
  三、给定工具箱目录时列出自带的 plot* 函数（“当年可用的出图工具”）。

与论文图对号的做法见 references/reproduction-work-conventions.md §3c：先用 pdftotext 把图注当规格，
拿图注里的颜色/零时/坐标词回本表找对应实现；输出名拼出来的脚本，只能按图的内容特征对，不能按文件名反查。
"""
import os
import re
import sys
import glob
from collections import Counter, defaultdict

# 绘图相关调用：命中越多的脚本越可能是“出图脚本”
PLOT_CALLS = [
    'figure', 'plot(', 'imagesc', 'image(', 'pcolor', 'contourf', 'contour(', 'semilogy',
    'loglog', 'm_proj', 'm_coast', 'm_scatter', 'polarplot', 'pssac', 'psxy', 'psmeca',
    'pscoast', 'psimage', 'grdimage', 'saveas', 'print(', 'exportgraphics', 'wysiwyg',
]
IMG_EXT = ('.fig', '.eps', '.ps', '.png', '.pdf', '.jpg', '.jpeg', '.tif', '.tiff')
# 顺带有参数价值的输入/驱动文件，列出来便于“参数 → 文件”溯源
PARAM_EXT = ('.sh', '.bash', '.csh', '.pl', '.py', '.dat', '.txt', '.par', '.history')


def read_text(path, limit=2_000_000):
    """容忍编码/二进制；只读前 limit 字节。"""
    try:
        with open(path, 'rb') as f:
            raw = f.read(limit)
        return raw.decode('utf-8', 'ignore')
    except OSError:
        return ''


def scan_scripts(roots):
    """每个脚本：绘图调用计数 + 字面量输出名。"""
    rows = []
    for root in roots:
        for p in sorted(glob.glob(os.path.join(root, '**', '*.m'), recursive=True)):
            if os.path.basename(p).startswith('._'):       # AppleDouble 垃圾
                continue
            txt = read_text(p)
            counts = {c: len(re.findall(re.escape(c), txt)) for c in PLOT_CALLS}
            counts = {k: v for k, v in counts.items() if v}
            outs = sorted(set(re.findall(r"'([^'\n]{2,60}\.(?:fig|eps|ps|png|pdf))'", txt))
                          | set(re.findall(r'"([^"\n]{2,60}\.(?:fig|eps|ps|png|pdf))"', txt)))
            rows.append((p, counts, outs, os.path.getsize(p)))
    return rows


def scan_images(roots):
    """盘上留下的图片文件，按“图族”（去掉数字/日期）归组。"""
    fam = defaultdict(list)
    for root in roots:
        for p in sorted(glob.glob(os.path.join(root, '**', '*'), recursive=True)):
            b = os.path.basename(p)
            if b.startswith('._') or not p.lower().endswith(IMG_EXT):
                continue
            key = re.sub(r'[0-9]+', 'N', os.path.splitext(b)[0])
            key = re.sub(r'N+', 'N', key).strip('_- ')
            fam[key].append(b)
    return fam


def scan_toolbox_plots(roots):
    """工具箱自带的出图函数（当年可用的出图工具）。"""
    found = []
    for root in roots:
        found += [p for p in glob.glob(os.path.join(root, '**', 'plot*.m'), recursive=True)
                  if not os.path.basename(p).startswith('._')]
    return sorted(found)


def main(argv):
    roots = [os.path.abspath(a) for a in argv[1:]] or [os.getcwd()]
    missing = [r for r in roots if not os.path.isdir(r)]
    if missing:
        print('!! 目录不存在:', *missing)
        return 2
    print('# 盘点根:', *roots)

    print('\n=== 一、出图脚本（按绘图调用计数降序）===')
    rows = scan_scripts(roots)
    drawable = [r for r in rows if r[1]]
    for p, counts, outs, size in sorted(drawable, key=lambda r: -sum(r[1].values())):
        top = ', '.join(f'{k}×{v}' for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:8])
        print(f'{os.path.relpath(p, os.path.commonpath(roots)):<58} {size/1024:7.1f} KB  {top}')
        if outs:
            print(f'{"":>10}字面量输出名: ' + ', '.join(outs[:8]))
        else:
            print(f'{"":>10}字面量输出名: 无（输出名是拼出来的 → 只能按图的内容特征对号）')
    print(f'\n共 {len(rows)} 个 .m，其中 {len(drawable)} 个含绘图调用，'
          f'{len(rows)-len(drawable)} 个纯计算。')

    print('\n=== 二、盘上留下的图片（按图族）===')
    fam = scan_images(roots)
    for k in sorted(fam, key=lambda k: -len(fam[k])):
        ex = ', '.join(sorted(fam[k])[:6]) + (' …' if len(fam[k]) > 6 else '')
        print(f'{k:<44} {len(fam[k]):3d} 个   {ex}')
    print(f'\n图族 {len(fam)} 组 / 文件 {sum(len(v) for v in fam.values())} 个。'
          f'把左边这列图族逐个去上面找脚本，找不到的就是“有图无脚本”（孤儿，需自写）。')

    print('\n=== 三、工具箱自带的 plot* 函数（当年可用的出图工具）===')
    tb = scan_toolbox_plots(roots)
    if tb:
        for p in tb:
            print(' ', os.path.relpath(p, os.path.commonpath(roots)))
    else:
        print('  （无：若盘上有第三方工具箱，把它的根目录一并作为参数传入）')

    print('\n附：参数类文件（找“参数出自哪个文件哪一行”时用）')
    hits = Counter()
    for root in roots:
        for ext in PARAM_EXT:
            hits[ext] += len(glob.glob(os.path.join(root, '**', '*' + ext), recursive=True))
    for ext, n in hits.most_common():
        print(f'  {ext:<10} {n} 个')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
