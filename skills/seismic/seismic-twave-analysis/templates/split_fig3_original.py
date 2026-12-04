#!/usr/bin/env python3
"""直接上下拆分已认可的 Fig3, 不重绘/缩放/改变原图风格.
必填 FIG3_SOURCE 与 FIG3_SPLIT_Y (原图中两排间空白带内的像素行).
FIG3_OUTDIR 可选, 默认源图同目录. FIG3_SUFFIX 可选, 用于另存显示变体.
参数由调用端提供, 不内置事件路径.
输出保持原 DPI, 全像素不变; 仅供已有原图拆分, 不是新事件的绘图引擎.
"""
import os
from pathlib import Path
from PIL import Image

def main():
    src = os.environ.get('FIG3_SOURCE', '').strip()
    y = os.environ.get('FIG3_SPLIT_Y', '').strip()
    if not src or not y:
        raise SystemExit('必须设置 FIG3_SOURCE 和 FIG3_SPLIT_Y')
    src = Path(src)
    out = Path(os.environ.get('FIG3_OUTDIR', str(src.parent)))
    suffix = os.environ.get('FIG3_SUFFIX', '')
    if '/' in suffix or '\\' in suffix:
        raise SystemExit('FIG3_SUFFIX 不接受路径分隔符')
    cut = int(y)
    with Image.open(src) as im:
        if not 0 < cut < im.height:
            raise SystemExit('FIG3_SPLIT_Y 必须位于源图内部')
        out.mkdir(parents=True, exist_ok=True)
        for side, box in (
            ('前', (0, 0, im.width, cut)),
            ('后', (0, cut, im.width, im.height)),
        ):
            fp = out/f'波形包络图对齐{side}{suffix}.png'
            im.crop(box).save(fp, dpi=im.info.get('dpi', (300, 300)))
            print(fp)

if __name__ == '__main__':
    main()
