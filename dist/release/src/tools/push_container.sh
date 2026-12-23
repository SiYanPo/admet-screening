#!/usr/bin/env bash
# A6: 容器 push 脚本（不含任何凭据）
# 用途：把本地 admet-screening 镜像推到 GHCR 或 Docker Hub
# 凭据：从环境变量读取，不写入本文件、不写入 shell 历史
#
# 用法：
#   export REGISTRY_USER=<your-username>
#   export REGISTRY_TOKEN=<your-token-or-pat>
#   bash tools/push_container.sh ghcr        # 推到 GHCR
#   bash tools/push_container.sh dockerhub   # 推到 Docker Hub
#
# 安全约束：
#   - 脚本内不含任何 token / password 字面量
#   - 不把 token 回显到 stdout
#   - 不把 token 写入日志
#   - 用户注册后只需提供 username；token 由用户自己 export

set -euo pipefail

REGISTRY="${1:-ghcr}"
IMAGE="admet-screening"
TAG="${TAG:-v5.0}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

: "${REGISTRY_USER:?请先 export REGISTRY_USER}"
: "${REGISTRY_TOKEN:?请先 export REGISTRY_TOKEN}"

case "$REGISTRY" in
  ghcr)
    SERVER="ghcr.io"
    TARGET="${SERVER}/${REGISTRY_USER}/${IMAGE}:${TAG}"
    ;;
  dockerhub)
    SERVER="docker.io"
    TARGET="${SERVER}/${REGISTRY_USER}/${IMAGE}:${TAG}"
    ;;
  *)
    echo "未知 registry: $REGISTRY (可选 ghcr | dockerhub)" >&2
    exit 2
    ;;
esac

command -v docker >/dev/null || { echo "docker 未安装" >&2; exit 3; }

echo "[A6] 目标: ${TARGET}"
echo "[A6] 来源: ${REPO_ROOT}/docker/"

# 登录：用 --password-stdin，避免 token 出现在命令行与历史
printf '%s' "$REGISTRY_TOKEN" | docker login "$SERVER" \
  --username "$REGISTRY_USER" --password-stdin >/dev/null

# 构建：使用仓库内 Dockerfile（若有）；否则用内置最小 Dockerfile
if [ -f "${REPO_ROOT}/docker/Dockerfile" ]; then
  DFILE="${REPO_ROOT}/docker/Dockerfile"
  CTX="${REPO_ROOT}"
else
  DFILE="${REPO_ROOT}/docker/Dockerfile.min"
  CTX="${REPO_ROOT}"
  cat > "$DFILE" <<'DOCKEREOF'
FROM python:3.13-slim
WORKDIR /opt/admet
COPY . /opt/admet
RUN pip install --no-cache-dir -r requirements.lock.txt 2>/dev/null || pip install --no-cache-dir rdkit numpy scipy scikit-learn pandas pyyaml requests beautifulsoup4 pytest
ENTRYPOINT ["python", "-m", "adt"]
DOCKEREOF
fi

echo "[A6] 构建镜像..."
docker build -f "$DFILE" -t "$TARGET" "$CTX"

# 构建后自检：必须有可执行文件且 --help 不报 import 错
echo "[A6] 自检..."
docker run --rm "$TARGET" env-audit --quiet || {
  echo "镜像内环境自检失败，停止 push" >&2
  exit 4
}

# 取 digest 并落盘（digest 不是秘密，可写）
DIGEST="$(docker image inspect "$TARGET" --format '{{index .RepoDigests 0}}' 2>/dev/null || true)"
[ -z "$DIGEST" ] && DIGEST="$(docker images --digests --format '{{.Digest}}' "$TARGET" | head -1)"

echo "[A6] 推送..."
docker push "$TARGET"

mkdir -p "${REPO_ROOT}/out_audit"
python - "$TARGET" "$DIGEST" "$REGISTRY" <<'PYEOF'
import json,sys,datetime,os
target,digest,reg=sys.argv[1:4]
p="out_audit/container_release.json"
try:
    old=json.load(open(p,encoding="utf-8"))
except Exception:
    old=[]
old.append(dict(target=target,digest=digest,registry=reg,
                pushed_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
json.dump(old,open(p,"w",encoding="utf-8",newline="\n"),ensure_ascii=False,indent=2)
print("[A6] digest 已记录:",p)
PYEOF

echo "[A6] 完成: ${TARGET}"
echo "[A6] 注意：请把 out_audit/container_release.json 加入投稿包，不要提交 token。"
