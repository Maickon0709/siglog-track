# Squad 03 — `siglog-track` (Rastreamento de Cargas & Telemetria IoT)

Módulo integrante da plataforma **SIG-Log** (ADS 4º Período — Análise de Sistemas II / Universo).
Ele responde a duas perguntas: **"Onde está a carga?"** e **"A carga está dentro das condições adequadas?"**

Um **sensor físico** (ESP32 + DHT22/DHT11) envia temperatura, umidade e bateria, e o **celular do motorista** (página
`/motorista`) envia a posição GPS em tempo real. O Track detecta as anomalias, avisa a chegada ao destino (geofencing)
e publica eventos corporativos no RabbitMQ para os outros squads. A página `/acompanhar` mostra tudo ao vivo.

## Informações do Módulo
- **Bounded Context:** Rastreamento de Cargas & Telemetria IoT
- **Integrantes:** Maickon Henrique Baptista dos Santos · Gabriel Felipe Santana Dos Santos · Arthur Luiz dos Santos Ferreira da Silva
- **Persistência Oficial:** MongoDB ([ADR-002](docs/adr/ADR-002-banco-de-dados.md)). O repositório atual roda em memória ⏳
- **Porta Padrão (Dev):** `8003`
- **Eventos Publicados:** `SensorTemperaturaAlerta`, `SinistroRegistrado` (+ extensões: `SensorUmidadeAlerta`, `SensorAlertaEncerrado`, `PosicaoAtualizada`, `CargaChegouAoDestino`, `DispositivoOffline`, `TemperaturaAtualizada`)
- **Eventos Consumidos:** `CargaRecebidaNoCD`, `CargaExpedida`, `ViagemIniciada`, `MotoristaEscalado`
- **Stack:** Python 3.11, FastAPI, OpenAPI 3.0, RabbitMQ, Docker, pytest (≥ 75 %), Flake8/Black, Trivy, Prometheus + Grafana, K6

```mermaid
flowchart LR
    ESP["ESP32 + DHT22"] -- "HTTP :8003" --> TRK["siglog-track"]
    CEL["Celular do motorista\n/motorista (GPS)"] -- "HTTPS :8443" --> TRK
    TRK -- "/acompanhar (ao vivo)" --> WEB["Torre de controle\ne cliente"]
    TRK -- "SensorTemperaturaAlerta\nSinistroRegistrado" --> BUS(("siglog.events"))
    BUS -- "CargaRecebidaNoCD · CargaExpedida\nViagemIniciada · MotoristaEscalado" --> TRK
    TRK -- "/metrics" --> PROM["Prometheus"] --> GRAF["Grafana"]
```

## Estrutura do Módulo
| Pasta | Conteúdo |
| --- | --- |
| `docs/` | Documentação `01_product_vision.md` a `11_atam.md`, [`openapi.yaml`](docs/openapi.yaml), [`events/`](docs/events/) (exemplos) e [`adr/`](docs/adr/) |
| `src/` | `domain/` · `application/` · `infrastructure/` · `api/` · `config/` |
| `tests/` | `unit/` · `integration/` · `contract/` |
| `contracts/` | [`events.schema.json`](contracts/events.schema.json) (JSON Schema dos eventos publicados) |
| `monitoring/` | Prometheus, dashboard Grafana e filas de demonstração do RabbitMQ |
| `firmware/` | Firmware Arduino do ESP32 |
| `scripts/` | Simulador do sensor, consumidor de exemplo, teste ponta a ponta, K6, geradores de contrato |

## Como executar

### 1. Pré-requisitos (uma vez, em Debian/Ubuntu)
```bash
bash scripts/instalar_sistema.sh   # Docker + compose + buildx + acesso à porta USB (pede sudo)
```
Depois saia da sessão e entre de novo.

### 2. Subir tudo
```bash
cp .env.example .env               # opcional: troque as chaves
docker compose up -d --build
```
| Serviço | Endereço |
| --- | --- |
| API + OpenAPI 3.0 | http://localhost:8003/docs |
| Acompanhamento ao vivo (mapa, temperatura, pedido) | http://localhost:8003/acompanhar/PED-001 |
| Rastreador do motorista (no celular) | https://&lt;ip-do-pc&gt;:8443/motorista |
| RabbitMQ | http://localhost:15672 (guest/guest) |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 → pasta *SIG-Log* |

### 3. Vincular o sensor à carga
```bash
curl -X POST localhost:8003/devices -H 'Content-Type: application/json' -H 'X-API-Key: dev-track' \
  -d '{"deviceId":"IOT-001","shipmentId":"CRG-001","tipoCarga":"VACINA"}'
```
Faixas padrão: VACINA 2–8 °C · RESFRIADO 0–7 °C / ≤ 90 % · CONGELADO ≤ −18 °C · AMBIENTE 15–30 °C / ≤ 70 %.
Quando o Fleet publica `ViagemIniciada` com essa carga, o sensor herda a viagem e o veículo.

### 4. Rastreamento em tempo real (GPS do celular)
O celular só libera a localização em `https`. Gere o certificado (uma vez por rede) e reinicie o Track:
```bash
bash scripts/gerar_certificado.sh && docker compose restart track
```
No celular, na mesma rede do PC, abra `https://<ip-do-pc>:8443/motorista`, aceite o aviso do certificado
(Avançado → Continuar), digite a carga e a chave do rastreador (`DEVICE_API_KEY`) e toque em **Iniciar rastreamento**.
Na torre de controle, abra `http://localhost:8003/acompanhar/PED-001` (chave do squad) e use **Definir destino no mapa**
para o geofencing: ao entrar no raio, o Track publica `CargaChegouAoDestino`.
Sem celular: `python -m scripts.simular_rota` faz o caminhão andar até o destino.

### 5. Ligar o sensor
- **Físico:** veja [Firmware](#firmware-esp32).
- **Simulado:** `python scripts/simular_sensor.py --falha`

### 6. Teste de ponta a ponta (demo)
Com o compose no ar, o script confere o caminho sensor → eventos nas filas `demo.fleet`, `demo.finance` e
`demo.customer` (validados contra o schema), o ciclo WMS → People → Fleet do status da carga, o sinistro,
a DLQ, o Prometheus e o Grafana:
```bash
python -m scripts.teste_ponta_a_ponta
```

## Para os outros squads
Vocês não precisam do nosso código. Bastam o contrato e uma **chave de API** (header `X-API-Key`), que o Squad 03 entrega a cada squad por canal privado.
- Eventos: [`docs/06_events.md`](docs/06_events.md), [`contracts/events.schema.json`](contracts/events.schema.json) e [`docs/events/`](docs/events/)
- API REST: [`docs/openapi.yaml`](docs/openapi.yaml) ([`docs/05_api_contract.md`](docs/05_api_contract.md))
- Consumidor de exemplo: [`scripts/consumidor.py`](scripts/consumidor.py)

## Firmware ESP32
| Sensor DHT | ESP32 |
| --- | --- |
| VCC / + | 3V3 |
| DATA / OUT | GPIO 4 (D4) |
| GND / − | GND |

```bash
cp firmware/sensor_esp32/config.example.h firmware/sensor_esp32/config.h   # Wi-Fi, IP do PC e a chave
arduino-cli compile --fqbn esp32:esp32:esp32 firmware/sensor_esp32
arduino-cli upload  --fqbn esp32:esp32:esp32 -p /dev/ttyUSB0 firmware/sensor_esp32
arduino-cli monitor -p /dev/ttyUSB0 -c baudrate=115200
```
Com DHT11, troque `DHT_TIPO` para `DHT11` no `config.h`. O ESP32 e o PC precisam estar na mesma rede.
Ao trocar de rede (ex.: roteador do celular), ajuste `WIFI_SSID`/`WIFI_SENHA` e rode `bash scripts/gravar_sensor.sh`:
ele coloca o IP atual do PC no `config.h`, compila e grava.
O `config.h` tem a senha do Wi-Fi e **nunca** vai para o Git.

## Desenvolvimento e qualidade
Os mesmos comandos do CI da plataforma, rodados dentro desta pasta:
```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
black src/ && flake8 src/ --max-line-length=120
PYTHONPATH=. pytest --cov=src --cov-report=term-missing --cov-fail-under=75 tests/
python -m scripts.exportar_openapi        # depois de mudar qualquer rota
python -m scripts.gerar_contrato_eventos  # depois de mudar qualquer payload
```

## Status
| Entrega | Situação |
| --- | --- |
| Sensor físico + API + eventos no padrão corporativo | ✅ |
| Consumo de `CargaRecebidaNoCD`, `CargaExpedida`, `ViagemIniciada` e `MotoristaEscalado` | ✅ |
| `SinistroRegistrado` (`POST /incidents`) | ✅ |
| Rastreamento em tempo real pelo GPS do celular (`/motorista`, `POST /positions`) | ✅ |
| Geofencing do destino (`CargaChegouAoDestino`) e painel ao vivo (`/acompanhar`) | ✅ |
| Testes unit/integration/contract (cobertura ≥ 75 %) | ✅ |
| OpenAPI 3.0, docs 01–11, ADRs | ✅ (campos ✏️ para o squad completar) |
| Docker (não-root, < 150 MB), Compose, Prometheus, Grafana | ✅ |
| MongoDB | ⏳ hoje em memória |
| OpenTelemetry + Jaeger | ⏳ |
| Resultados do K6 | ⏳ |

## Referências Corporativas
- [Catálogo de Eventos](../../corporate/event_catalog.md)
- [Context Map Corporativo](../../corporate/context_map.md)
- [Template de ADR](../../corporate/adr_template.md)
- [Guia de Contribuição](../../CONTRIBUTING.md)
