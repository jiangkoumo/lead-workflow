#!/bin/bash
# 在副本机器上跑：从源机器把一个工作流仓库（通用层或某个项目层）连 .git 同步过来，再按清单核对。
# 用法：sync.sh <源主机:源路径> <本地路径>      例：sync.sh build-host:/srv/agent-workflow ~/agent-workflow
set -e
SRC=${1:?源 主机:路径}; DEST=${2:?本地路径}
mkdir -p "$DEST"
rsync -a --delete "$SRC/" "$DEST/"
cd "$DEST" && shasum -a 256 -c MANIFEST.sha256 --quiet && echo "一致：$(wc -l < MANIFEST.sha256) 个文件，提交 $(git rev-parse --short HEAD)"
