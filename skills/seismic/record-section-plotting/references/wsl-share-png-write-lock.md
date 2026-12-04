# WSL 共享盘 PNG 写入锁（OSError: Invalid argument）

## 症状

在 `<数据根>/`（Windows NTFS 共享盘，WSL 挂载）保存 PNG 时偶发：

```
OSError: [Errno 22] Invalid argument: '.../profile_5_..._snr8.png'
```

matplotlib/PIL `savefig`/`Image.save` 打开文件 `w+b` 失败，但文件存在、可 `mv`、可读。

## 根因（2026-08-27 马达加斯加 snr8 实测）

Windows 端（宿主机）正用图片查看器/资源管理器**打开着该 PNG** → NTFS 写入锁：
- `mv`/`rename` 成功（目录操作不冲突）
- `open(filename, 'w+b')` 失败（文件被 Windows 进程独占写）

批量重画时常见：上一次生成的旧图被用户点开看，重跑覆盖就撞锁。

## 处置（已验证）

1. 把被锁文件**移走**再重跑，而不是重试覆盖：
   ```bash
   cd .../profiles/snr8/
   mkdir -p /tmp/snr8_backup
   mv *.png /tmp/snr8_backup/     # 目录操作不冲突，能成功
   cd .. && python3 plot_unbinned_waveform_profiles.py --only-requested --snr-min 8
   ```
2. 整目录先移走再整体重跑，避免逐个文件撞锁。
3. 备份可留 /tmp（WSL 内），或提示用户关闭图片查看器。

## 预防

- 批量重跑前先问/提示用户关闭正打开的图；
- 输出新文件名（带版本后缀）不覆盖旧文件时天然免疫；
- 写入失败时先试 `mv`（能成 → 是写锁不是目录问题），再重跑，不要盲试多次覆盖。
