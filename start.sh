#!/bin/bash
# OfferLens 启动脚本：读取 backend/.env 环境变量后启动服务
# 监听 PORT 环境变量（默认 8000），绑定 0.0.0.0
cd "$(dirname "$0")/backend"
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi
exec python3 -m uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
