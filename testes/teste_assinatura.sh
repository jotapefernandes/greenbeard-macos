#!/bin/bash
# Confere que a verificação de assinatura do atualizar.sh aceita o pacote certo e recusa um pacote alterado.
# Uso: testes/teste_assinatura.sh   (precisa da chave privada de releases em ~/.ssh/greenbeard_release)
set -u
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
CHAVE="$(grep -m1 "^CHAVE=" atualizar.sh | cut -d"'" -f2)"
echo "$CHAVE" > "$T/chave"
git archive --prefix=greenbeard-macos/ -o "$T/p.tar.gz" HEAD
ssh-keygen -q -Y sign -f ~/.ssh/greenbeard_release -n file "$T/p.tar.gz" 2>/dev/null
ok=0
if ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$T/p.tar.gz.sig" < "$T/p.tar.gz" >/dev/null 2>&1; then
  echo "  ok   pacote assinado é aceito"; else echo "  FALHA pacote assinado foi recusado"; ok=1; fi
echo "x" >> "$T/p.tar.gz"
if ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$T/p.tar.gz.sig" < "$T/p.tar.gz" >/dev/null 2>&1; then
  echo "  FALHA pacote alterado foi aceito"; ok=1; else echo "  ok   pacote alterado é recusado"; fi
ssh-keygen -q -t ed25519 -N "" -f "$T/outra" >/dev/null
git archive -o "$T/q.tar.gz" HEAD
ssh-keygen -q -Y sign -f "$T/outra" -n file "$T/q.tar.gz" 2>/dev/null
if ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$T/q.tar.gz.sig" < "$T/q.tar.gz" >/dev/null 2>&1; then
  echo "  FALHA assinatura de outra chave foi aceita"; ok=1; else echo "  ok   assinatura de outra chave é recusada"; fi
exit $ok
