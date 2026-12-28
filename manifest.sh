#!/bin/bash
# 在源仓库上生成 MANIFEST.sha256（只算本仓库已跟踪的文件，嵌套仓库如 ui-verify 不算），副本同步后用它核对。用法：manifest.sh [仓库目录，默认本目录]
cd "${1:-$(dirname "$0")}" || exit 1
git ls-files | grep -vx MANIFEST.sha256 | sort | xargs sha256sum > MANIFEST.sha256
echo "MANIFEST.sha256: $(wc -l < MANIFEST.sha256) 个文件，提交 $(git rev-parse --short HEAD 2>/dev/null)"
