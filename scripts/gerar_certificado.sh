#!/usr/bin/env bash
# Gera um certificado HTTPS autoassinado para o celular abrir https://<ip-do-pc>:8443/motorista
# (o navegador so libera a localizacao em https). Rode de novo se o IP do notebook mudar e reinicie o track:
#   bash scripts/gerar_certificado.sh && docker compose restart track
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p certs

IPS=$(hostname -I 2>/dev/null || true)
SAN="DNS:localhost,IP:127.0.0.1"
for ip in $IPS; do
  case "$ip" in *:*) ;; *) SAN="$SAN,IP:$ip" ;; esac
done

openssl req -x509 -newkey rsa:2048 -nodes -days 365 -sha256 \
  -keyout certs/track.key -out certs/track.crt \
  -subj "/CN=siglog-track" -addext "subjectAltName=$SAN" 2>/dev/null
# O container roda com outro usuario: a chave (so de desenvolvimento) precisa ser legivel.
chmod 644 certs/track.key certs/track.crt

IP=$(ip route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") print $(i + 1)}')
echo "Certificado criado em certs/ para: $SAN"
echo "No celular (mesma rede), abra: https://${IP:-<ip-do-notebook>}:8443/motorista"
