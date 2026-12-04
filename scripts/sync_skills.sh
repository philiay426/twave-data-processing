#!/usr/bin/env bash
# 把 ~/.hermes/skills/seismic 下的 skill 同步进仓库并双推（GitHub + Gitee）。
# 用法: scripts/sync_skills.sh ["提交信息"]
#
# 同步名单 = 数据处理流程 skill + 被引用的出图规范 skill。
# 🔴 衰减相关（twave-attenuation）**故意不在名单里**：含完整 Q 反演引擎与判据，
#    配套数据尚未发表，只在本地保留，绝不推送。
# 🔴 fdsn-temporary-array-acquisition 是一次性下载工具，也不推。
# 提交身份不写死：用本机 git config 的 user.name / user.email；
# 想临时覆盖就设 GIT_AUTHOR_NAME / GIT_AUTHOR_EMAIL（git 也读这两个变量）。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${SKILL_SRC:-$HOME/.hermes/skills/seismic}"
SKILLS=(twave-processing seismic-twave-analysis single-station-analysis fk-array-analysis plotting-standards record-section-plotting seismic-paper-reproduction)
# 禁止出现在仓库里的 skill（防止误改名单把未发表的引擎推出去）
FORBIDDEN=(twave-attenuation seismic-attenuation-inversion)
MSG="${1:-chore: sync skills from ~/.hermes}"

cd "$REPO"

# 提交身份: 环境变量优先, 否则读本机 git config; 都没有就报错, 不硬编一个名字
AUTHOR_NAME="${GIT_AUTHOR_NAME:-$(git config --get user.name || true)}"
AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-$(git config --get user.email || true)}"
if [[ -z "$AUTHOR_NAME" || -z "$AUTHOR_EMAIL" ]]; then
  echo "缺提交身份: 先 git config user.name / user.email, 或设 GIT_AUTHOR_NAME / GIT_AUTHOR_EMAIL" >&2
  exit 1
fi

for d in "${SKILLS[@]}"; do
  if [[ ! -d "$SRC/$d" ]]; then
    echo "缺 $SRC/$d" >&2; exit 1
  fi
  for bad in "${FORBIDDEN[@]}"; do
    if [[ "$d" == "$bad" ]]; then
      echo "拒绝同步 $d: 该 skill 含未发表的衰减引擎, 禁止推送" >&2; exit 1
    fi
  done
  # 源路径的尾斜杠必须保留, 否则 rsync 会在目标下套一层同名目录
  # --delete 只清目标目录里源端已删的文件；__pycache__ 不跟着走
  rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' "$SRC/$d/" "skills/seismic/$d/"
done

# 仓库里绝不能留衰减 skill 的残骸（历史上 twave-crustal-attenuation / seismic-attenuation-inversion 推过）
for bad in "${FORBIDDEN[@]}"; do
  if [[ -d "skills/seismic/$bad" ]]; then
    git rm -rq --cached "skills/seismic/$bad" 2>/dev/null || true
    rm -rf "skills/seismic/$bad"
    echo "已移除仓库内 $bad"
  fi
done

# 图件/PDF 由 .gitignore 排除，这里只加目录
git add -A skills README.md config/events.sample.yaml
if git diff --cached --quiet; then
  echo "无改动，跳过提交。"
else
  git -c user.name="$AUTHOR_NAME" -c user.email="$AUTHOR_EMAIL" \
      commit -q -m "$MSG"
  echo "已提交: $(git log --oneline -1)"
fi

echo "--- 推送"
git push origin main
git push gitee main
echo "--- 两边 HEAD"
echo "local : $(git rev-parse --short HEAD)"
echo "github: $(git ls-remote origin refs/heads/main | cut -c1-7)"
echo "gitee : $(git ls-remote gitee refs/heads/main | cut -c1-7)"
