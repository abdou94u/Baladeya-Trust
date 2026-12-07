#!/bin/sh
set -e

echo "== migrations =="
python manage.py migrate --noinput

if [ "${SEED_DEMO:-1}" = "1" ]; then
  echo "== seed demo =="
  python manage.py seed_demo --reset
fi

echo "== attente de l'EVM (Anvil) =="
python - <<'PY' || true
import os, time
from web3 import Web3
url = os.environ.get("WEB3_RPC_URL", "http://anvil:8545")
for _ in range(30):
    try:
        if Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 1})).is_connected():
            print("EVM prêt :", url)
            break
    except Exception:
        pass
    time.sleep(1)
PY

echo "== déploiement du contrat (best-effort) =="
python blockchain/deploy.py || true

echo "== uvicorn (ASGI : GraphQL + SSE) =="
exec python -m uvicorn config.asgi:application --host 0.0.0.0 --port 8000
