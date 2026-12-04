#!/usr/bin/env python3
"""七类母本绘图入口. 只读配置与已有输入, 不运行反演, 不改科学参数.

通用化约定 (换机器 / 换事件都不需要改本文件):
  * 本文件不含任何绝对路径. 母本副本从本文件所在目录取,
    原源码路径来自 approved_sources.json 的 source_relpath,
    相对 <数据根> 解析; 数据根用环境变量 FK_ORIGIN 指定.
  * 校验分两级:
      副本 SHA256  —— 永远严格核对 (副本是真正的交付物)
      原源码 SHA256 —— 文件在本机时核对; 不在本机只告警
                      (换机器时原工作区通常不存在). --strict-origin 可升级为失败.
  * 输出目录必须全新, 已存在即拒跑 (不覆盖旧图 / 旧 manifest).
  * 只画图: 不改频带、不改慢度网格、不改分析窗、不重跑 F-K 引擎.

环境变量
  FK_ORIGIN     数据根 (原绘图脚本工作区所在盘的公共上级, 例如事件都挂在
                <FK_ORIGIN>/case/<事件>/... 下). 给出的相对路径拼在它下面.
  FK_JOB_JSON   本入口写给每个 job 子进程, 不手工设.
  TMPDIR        可选, 建议指到本地可写目录 (共享盘上写图易踩写锁).

用法
  python plot_approved_fk.py --config <config.json>
  python plot_approved_fk.py --config <config.json> --jobs mg_map mg_slowness
  python plot_approved_fk.py --list-origin [--strict-origin]
  python plot_approved_fk.py --config <config.json> --strict-origin
"""
import argparse, json, os, subprocess, sys, hashlib, shutil
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_specs(path=None):
    return json.loads((path or TEMPLATES / 'approved_sources.json').read_text())


def resolve_origin(spec, origin_root=None):
    """把 registry 的 source_relpath 解析到本机.

    返回 dict(declared=相对路径, resolved=绝对路径或 None, exists, sha256, status)
    status: match | relocated | mismatch | missing
    """
    rel = spec.get('source_relpath', '')
    want = spec.get('source_sha256', '')
    resolved = None
    if origin_root and rel:
        cand = Path(origin_root) / rel
        if cand.exists():
            resolved = str(cand)
    if resolved is None:
        return dict(declared=rel, resolved=None, exists=False, sha256=None, status='missing')
    h = _sha(resolved)
    if want and h != want:
        return dict(declared=rel, resolved=resolved, exists=True, sha256=h, status='mismatch')
    return dict(declared=rel, resolved=resolved, exists=True, sha256=h,
                status='relocated' if origin_root else 'match')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', help='配置 JSON (骨架见 approved_config.schema_example.json)')
    ap.add_argument('--jobs', nargs='+', help='只渲染配置里的指定 job; expected_figures 随之过滤')
    ap.add_argument('--strict-origin', action='store_true', help='原源码缺失也判失败 (默认只告警)')
    ap.add_argument('--list-origin', action='store_true', help='只打印原源码解析与校验结果, 不出图')
    a = ap.parse_args()

    specs = load_specs()
    origin_root = os.environ.get('FK_ORIGIN', '').strip() or None

    if a.list_origin:
        bad = 0
        for s in specs:
            r = resolve_origin(s, origin_root)
            bad += r['status'] in ('missing', 'mismatch')
            print(f"{s['id']:18s} {r['status']:9s} {r['resolved'] or r['declared']}")
        print(f"\nFK_ORIGIN={origin_root!r}  未通过={bad}")
        return 0 if bad == 0 else 1

    if not a.config:
        ap.error('需要 --config (或 --list-origin)')
    cfg = json.loads(Path(a.config).read_text())
    out = Path(cfg['output_root']).resolve()

    source_set = cfg.get('source_set', 'mixed_legacy')
    if source_set == 'zhou2021':
        selected = {'zhou_windows', 'zhou_slowness', 'zhou_chain', 'zhou_combination',
                    'mg_map', 'mg_slowness'}
        specs = [s for s in specs if s['id'] in selected]
        if not a.jobs and set(cfg['jobs']) != selected:
            raise ValueError('zhou2021 必须显式配置四个 Zhou 来源与两个地图来源')
    elif source_set != 'mixed_legacy':
        raise ValueError('未知 source_set: ' + source_set)

    if a.jobs:
        keep = set(a.jobs)
        unknown = keep - ({s['id'] for s in specs} & set(cfg['jobs']))
        if unknown:
            raise ValueError('Unknown or unconfigured jobs: ' + ', '.join(sorted(unknown)))
        specs = [s for s in specs if s['id'] in keep]

    expected = cfg.get('expected_figures', [])
    if a.jobs and expected:
        expected = [i for i in expected if Path(i['path']).parts[0] in keep]
        omitted = keep - {Path(i['path']).parts[0] for i in expected}
        if omitted:
            raise ValueError('No expected figures for: ' + ', '.join(sorted(omitted)))

    out.mkdir(parents=True, exist_ok=False)      # 已存在即报错, 不覆盖旧产物
    shutil.copyfile(a.config, out / 'config.json')
    manifest = {'purpose': cfg.get('purpose', ''),
                'source_set': source_set,
                'same_event_result': bool(cfg.get('same_event_result', False)),
                'origin_root': origin_root,
                'jobs': [], 'input_files': []}
    for raw in cfg.get('input_manifest', []):
        p = Path(raw).resolve()
        manifest['input_files'].append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': _sha(p)})

    for spec in specs:
        key = spec['id']
        job = dict(cfg['jobs'][key])
        dest = out / key
        dest.mkdir()
        job['output_dir'] = str(dest)
        if key == 'zhou_slowness':
            job['OUT'] = str(dest)
        if key == 'mg_slowness':
            job['FIGS'] = str(dest)
            job['TMP'] = str(dest / 'scratch')
        missing = [k for k in spec.get('required', []) if k not in job]
        if missing:
            raise ValueError(f'{key}: missing {missing}')
        jp = dest / 'parameters.json'
        jp.write_text(json.dumps(job, ensure_ascii=False, indent=2))

        # 母本副本从当前安装位置解析 —— 不依赖任何开发目录绝对路径
        script = TEMPLATES / 'approved_sources' / spec.get('copy_file', f'{key}.py')
        if not script.exists():
            raise ValueError(f'{key}: 安装目录缺母本副本 {script.name}')
        actual_hash = _sha(script)
        if spec.get('copy_sha256') and actual_hash != spec['copy_sha256']:
            raise ValueError(f'{key}: 安装源码副本 SHA256 不匹配, 拒绝执行')
        shutil.copyfile(script, dest / 'source.py')

        origin = resolve_origin(spec, origin_root)
        if origin['status'] == 'mismatch':
            raise ValueError(f'{key}: 原源码 SHA256 与登记值不符 ({origin["resolved"]}), 拒绝执行')
        if origin['status'] == 'missing':
            msg = f'{key}: 原源码不在本机 (缺 <FK_ORIGIN>/{origin["declared"]}), 仅核副本 hash'
            print('[warn]', msg, flush=True)
            if a.strict_origin:
                raise SystemExit(msg)

        env = dict(os.environ, FK_JOB_JSON=str(jp))
        env.update(cfg.get('environment', {}))
        with (dest / 'run.log').open('w') as log:
            result = subprocess.run([sys.executable, str(script)], env=env,
                                    stdout=log, stderr=subprocess.STDOUT)

        figures = []
        from PIL import Image
        for p in sorted(dest.glob('*.png')):
            with Image.open(p) as im:
                im.verify()
            figures.append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': _sha(p)})
        manifest['jobs'].append({'id': key, 'returncode': result.returncode,
                                 'status': 'PASS' if result.returncode == 0 and figures else 'FAIL',
                                 'source': spec, 'origin': origin,
                                 'inputs': job, 'figures': figures})
        (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
        print(key, result.returncode, len(figures), flush=True)

    manifest['figure_count'] = sum(len(j['figures']) for j in manifest['jobs'])
    manifest['passed_jobs'] = sum(j['status'] == 'PASS' for j in manifest['jobs'])
    if expected:
        manifest['figure_classes'] = [dict(i, status='PASS' if (out / i['path']).is_file() else 'FAIL')
                                      for i in expected]
        actual = {str(Path(f['path']).relative_to(out)) for j in manifest['jobs'] for f in j['figures']}
        manifest['exact_figure_set'] = actual == {i['path'] for i in expected}
        classes = {r['class'] for r in manifest['figure_classes']}
        manifest['passed_classes'] = sum(
            all(r['status'] == 'PASS' for r in manifest['figure_classes'] if r['class'] == c)
            for c in classes)
        manifest['class_count'] = len(classes)
    else:
        manifest['passed_classes'] = manifest['passed_jobs']
        manifest['exact_figure_set'] = True
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print('类别', manifest['passed_classes'], '实际 PNG', manifest['figure_count'], flush=True)
    ok = (manifest['passed_jobs'] == len(specs) and manifest['exact_figure_set']
          and manifest['passed_classes'] == (manifest.get('class_count') if expected else len(specs)))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
