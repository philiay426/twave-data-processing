# 从 Hermes 会话库恢复已删除的事件绘图脚本

场景：事件目录里的专用绘图脚本（`plot_*.py`）被清理删除，只剩 `__pycache__/*.pyc` 和成品 PNG。
用户要求"只改一个参数重画"（如 `amp_km`、`T_MIN/T_MAX`）时，必须恢复脚本再改，而不是用 PIL 拉伸成品图或调用旧通用模板。

## 1. 检索会话库

库：`~/.hermes/state.db`（SQLite，用只读 URI 连接）
表：`messages`；关键列：`id, session_id, role, content, tool_calls, tool_name, timestamp`

```python
import sqlite3, json
con = sqlite3.connect('file:~/.hermes/state.db?mode=ro', uri=True)
cur = con.cursor()
name = 'plot_global_normalized_snr_suppressed'   # 目标脚本名（不含 .py）
cur.execute("SELECT id, role, tool_calls, content FROM messages "
            "WHERE content LIKE ? OR tool_calls LIKE ? ORDER BY id",
            (f'%{name}%', f'%{name}%'))
for mid, role, tc, content in cur.fetchall():
    if not tc:
        continue
    for c in json.loads(tc):
        fn = c.get('function', {})
        if fn.get('name') in ('write_file', 'patch'):
            args = json.loads(fn['arguments'])
            if name in args.get('path', ''):
                print(mid, fn['name'])
                if fn['name'] == 'write_file':
                    print(args['content'])            # 完整脚本
                else:
                    print('OLD>>>', args['old_string'])
                    print('NEW>>>', args['new_string'])
```

要点：
- assistant 消息的正文（`content` 列）**不含**工具调用；`write_file`/`patch` 的参数在 **`tool_calls` 列**（JSON 字符串，需二次 json.loads）。
- tool 角色消息的 content 是工具结果（含 patch diff），可用于交叉验证。
- 按 id 升序应用所有 patch：初始 `write_file` 内容 → 依次用 old_string→new_string 替换。

## 1b. 会话库没有 write_file 时：从 `__pycache__/*.pyc` 恢复常量

`write_file` 不一定在会话库里（可能经 execute_code/heredoc 创建，或会话已被压缩）。此时 `__pycache__/*.cpython-314.pyc` 仍保留最终代码对象的全部常量，用 `marshal` 可直接读取（无需反编译器）：

```python
import marshal, types
data = open(pyc_path, 'rb').read()
code = marshal.loads(data[16:])          # 跳过 pyc 头（3.7+ 为 16 字节）
def walk(co):
    for c in co.co_consts:
        if isinstance(c, str):            print('STR:', repr(c))
        elif isinstance(c, (int, float)) and c not in (0, 1): print('NUM:', repr(c))
        elif isinstance(c, types.CodeType): walk(c)
walk(code)
```

- 字符串常量给出：OUT 路径、标题、xlabel/ylabel、图例文案、颜色、台站集合（如 `CPSM`/`FOMA`/`BITY`）、键名（`waveform_z`/`envelope_z`/`time`）；
- 数字常量给出：`SNR_MIN`、`BIN_KM`、`SUPPRESS_FACTOR`、`amp_km` 系数、`TMIN`、dpi、`subplots_adjust`、图例字号等；
- 由此可 1:1 重建脚本（配合同事件姊妹脚本的结构，如 envelope_black 与 snr_suppressed 共享分箱/归一化逻辑）。
- 2026-08-23 实测：`plot_global_normalized_envelope_black.py` 会话库中无 write_file，靠 pyc 常量成功重建。

## 1c. 🔴 重建后必须核对图幅（pyc 可能是中间版本）

pyc 记录的是**最后一次编译**的版本，不一定是生成锁定图的最终版。重建后先不改参数、用原参数重跑，核对输出尺寸与锁定 PNG 是否一致：

- 本案例：pyc 中 `fig_h = span * 0.22` → 输出高 4906；而锁定图是 `fig_h = span / 55` → 4916×3170。锁定图是 8-18 最终版，pyc 是 8-17 中间版。
- 处理：以锁定图尺寸为准调整 fig_h 公式，再验证标题 OCR 与台站数；确认一致后才改 `amp_km` 出变体。
- 若尺寸对不上且不确定最终公式，先报告差异，不要直接宣称“同标准重绘”。

## 2. 重建与验证

1. 重建脚本后，先把当前成品锁定 PNG `cp` 到同目录备份（`.bak`），**再**重跑；没有备份就覆盖 = 原图字节永久丢失。
2. 用原参数（amp_km 等不变）重跑，验证：
   - 输出 PNG 尺寸一致（如 4916×3170）；
   - 标题 OCR 一致（如 "SNR >3 dB | 20 km binning | CPSM/FOMA ×0.6"）；
   - 分箱台站数一致；
   - 字节 hash 通常不同（matplotlib 渲染/字体版本差异），必须向用户如实说明"图面等效、非逐字节还原"，不要声称逐字节还原。
3. 再改目标参数生成新版本（如 `amp_km = 0.42 * BIN_KM * 1.6`），其他逻辑一字不动。
4. 恢复的脚本写回事件目录，供后续直接改参数。

## 3. 相关教训（2026-08-23 马达加斯加案例）

- 归档目录里的源图也可能被中途误覆盖（例如把临时 2985×2448 输出 cp 到归档 4916×3170 源图上）；恢复一致性用 `process_flow/` 里未动的锁定副本回填归档。
- 全盘搜索找不到备份时，要坦诚告知用户字节级锁定已不可还原，并说明图面是否等效。
- 用户对"只改波形比例"的验收标准：图幅尺寸、台站间距、坐标轴、字体都不变，只有波形振幅变大。
