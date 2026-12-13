#!/bin/bash
set -euo pipefail
base=http://127.0.0.1:${PORT:-8080}
curl -fsS --max-time 10 "$base/health"
echo
curl -fsS --max-time 180 "$base/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-35b-a3b","messages":[{"role":"user","content":"Was ist 17 mal 23? Antworte nur mit der Zahl."}],"temperature":0,"max_tokens":64}' |
  python3 -c 'import json,sys
r=json.load(sys.stdin)
answer=r["choices"][0]["message"]["content"].strip()
print("Antwort:",answer)
if answer.rstrip(".")!="391": sys.exit("Unerwartete Antwort")
print("OK",r.get("timings",{}))'
