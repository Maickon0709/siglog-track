# 07 — Arquitetura do Módulo (`siglog-track`)

## Visão de implantação
```mermaid
flowchart LR
    ESP["ESP32 + DHT22"] -- "HTTP :8003\nX-Device-Key" --> API
    CEL["Celular /motorista\n(GPS)"] -- "HTTPS :8443\nX-Device-Key" --> API
    WEB["/acompanhar\n(torre e cliente)"] -- "a cada 2 s, X-API-Key" --> API
    subgraph track["container siglog-track (FastAPI, Python 3.11, usuário não-root)"]
      API["src/api"] --> APP["src/application\nServicoTelemetria"]
      APP --> DOM["src/domain\nDispositivo · Carga · Sinistro"]
      APP --> INF["src/infrastructure\nACL · publicador · consumidor · repositório · métricas"]
    end
    INF -- "AMQP: track.*" --> MQ(("RabbitMQ\nsiglog.events"))
    MQ -- "fila track.eventos\n(wms.*, fleet.*, people.*)" --> INF
    PROM["Prometheus"] -- "GET /metrics" --> API
    PROM --> GRAF["Grafana"]
    SQ["outros squads"] -- "HTTP X-API-Key" --> API
```

## Estilo Arquitetural (Clean / Hexagonal / DDD em Camadas)
| Camada | Pasta | Responsabilidade |
| --- | --- | --- |
| Domain | `src/domain/` | Regras puras: faixas, violação, alerta, offline, status da carga, sinistro. Sem dependências externas |
| Application | `src/application/` | Casos de uso (`ServicoTelemetria`): orquestra domínio, repositório, ACL e publicador |
| Infrastructure | `src/infrastructure/` | ACL corporativa, RabbitMQ (publicador e consumidor com DLQ), repositório, métricas Prometheus |
| API | `src/api/` | Rotas FastAPI, schemas Pydantic, autenticação (`seguranca.py`), OpenAPI 3.0 (`openapi30.py`), logs JSON, páginas `paginas/motorista.html` e `paginas/acompanhar.html` |
| Config | `src/config/` | Variáveis de ambiente |

## Estrutura do repositório
| Pasta | Conteúdo |
| --- | --- |
| `docs/` | Documentos 01–11, `openapi.yaml`, `events/` (exemplos) e `adr/` |
| `contracts/` | `events.schema.json` (JSON Schema dos eventos publicados) |
| `src/`, `tests/` | Código e testes (`unit/`, `integration/`, `contract/`) |
| `monitoring/` | Prometheus, dashboard Grafana e definições de demonstração do RabbitMQ |
| `firmware/sensor_esp32/` | Firmware Arduino do sensor físico |
| `scripts/` | Simulador do sensor, consumidor de exemplo, teste ponta a ponta, K6, geradores de contrato |

## Variáveis de ambiente
Veja [`.env.example`](../.env.example).

| Variável | Padrão | Uso |
| --- | --- | --- |
| `APP_PORT` | `8003` | Porta HTTP |
| `HTTPS_PORT` | `8443` | Porta HTTPS no mesmo processo (`src/servidor.py`), para o celular liberar a localização |
| `HTTPS_CERT` / `HTTPS_KEY` | `certs/track.crt` / `certs/track.key` | Certificado de `scripts/gerar_certificado.sh` (sem ele, só o HTTP sobe) |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/%2F` | Broker |
| `RABBITMQ_EXCHANGE` | `siglog.events` | Exchange corporativo |
| `CONSUMIR_EVENTOS` | `false` (`true` no compose) | Liga o consumo da fila `track.eventos` |
| `DEVICE_API_KEY` | `troque-esta-chave` | Chave do sensor (**trocar em produção**) |
| `SQUAD_API_KEYS` | `wms=dev-wms,...` | Uma chave por squad (**trocar em produção**) |
| `OFFLINE_SEGUNDOS` | `60` | Limite para `DispositivoOffline` |

## ADRs do Módulo
Seguem o [`corporate/adr_template.md`](../../../corporate/adr_template.md):

| ADR | Decisão |
| --- | --- |
| [ADR-001](adr/ADR-001-arquitetura-do-servico.md) | Microsserviço FastAPI em camadas DDD; o sensor fala só HTTP |
| [ADR-002](adr/ADR-002-banco-de-dados.md) | MongoDB para telemetria (persistência oficial do Track) |
| [ADR-003](adr/ADR-003-rest-vs-mensageria.md) | REST para sensor e consultas; eventos corporativos via `siglog.events`, com ACL |
| [ADR-004](adr/ADR-004-observabilidade.md) | Logs JSON + Prometheus/Grafana + OpenTelemetry/Jaeger |
| [ADR-005](adr/ADR-005-seguranca.md) | `X-Device-Key` no sensor e `X-API-Key` por squad |
