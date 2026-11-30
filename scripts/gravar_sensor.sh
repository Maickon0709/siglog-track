#!/usr/bin/env bash
# Grava o firmware no ESP32 apontando para o IP atual deste PC.
# Use ao trocar de rede (ex.: roteador do celular na apresentacao):
#   1. conecte o PC na mesma rede que o ESP32 vai usar
#   2. ajuste WIFI_SSID e WIFI_SENHA em firmware/sensor_esp32/config.h
#   3. bash scripts/gravar_sensor.sh
set -euo pipefail
cd "$(dirname "$0")/.."

CONFIG=firmware/sensor_esp32/config.h
PORTA=${PORTA:-/dev/ttyUSB0}
[ -f "$CONFIG" ] || { echo "Crie $CONFIG a partir de config.example.h"; exit 1; }

IP=$(ip route get 1.1.1.1 | grep -oP 'src \K[0-9.]+')
sed -i -E "s|^(#define GATEWAY_URL\s+)\"[^\"]*\"|\1\"http://$IP:8003/sensor-readings\"|" "$CONFIG"
echo "Sensor vai enviar para http://$IP:8003"

arduino-cli compile --fqbn esp32:esp32:esp32 firmware/sensor_esp32
arduino-cli upload --fqbn esp32:esp32:esp32 -p "$PORTA" firmware/sensor_esp32
echo "Pronto. Acompanhe com: arduino-cli monitor -p $PORTA -c baudrate=115200"
