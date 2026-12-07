#!/bin/bash
# Uma rodada de melhoria: compila, testa e, só se passar, salva em versoes/ e instala.
# Uso: ./rodada.sh <número> <nome-curto>
set -e
cd "$(dirname "$0")"
PY="/Library/Application Support/Greenbeard/venv/bin/python"
[ -x "$PY" ] || PY="$HOME/Library/Application Support/Greenbeard/venv/bin/python"
[ -x "$PY" ] || PY=/usr/bin/python3
"$PY" -m py_compile codigo/greenbeard.py
"$PY" testes/teste_app.py codigo/greenbeard.py
V="$(grep -m1 '^VERSAO' codigo/greenbeard.py | cut -d'"' -f2)"
mkdir -p versoes/programa && cp codigo/greenbeard.py "versoes/programa/v${V}_r$1_$2.py"
./instalar.sh
sleep 4
grep "permissão" "$HOME/Library/Logs/Greenbeard.log" | tail -1
tail -20 "$HOME/Library/Logs/Greenbeard.log" | grep -iE "traceback|error|erro" | grep -v CoreDrag && { echo "ERRO NO LOG"; exit 1; } || true
kill -0 "$(cat "$HOME/Library/Application Support/Greenbeard/mouse.pid")" 2>/dev/null && echo "RODANDO v$V"
