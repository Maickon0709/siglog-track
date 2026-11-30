# 04 — Context Map Local (`siglog-track`)

Consulte o mapa corporativo em [`corporate/context_map.md`](../../../corporate/context_map.md).

```mermaid
flowchart LR
    ESP["ESP32 + DHT22\n(sensor físico)"] -- "HTTP POST /sensor-readings" --> TRK
    WMS["siglog-wms"] -- "CargaRecebidaNoCD / CargaExpedida" --> BUS
    FLT["siglog-fleet"] -- "ViagemIniciada" --> BUS
    PPL["siglog-people"] -- "MotoristaEscalado" --> BUS
    BUS(("RabbitMQ\nsiglog.events")) -- "fila track.eventos" --> TRK["siglog-track"]
    TRK -- "SensorTemperaturaAlerta / SinistroRegistrado" --> BUS
    BUS --> FLT
    BUS --> WMS
    BUS --> FIN["siglog-finance"]
    BUS --> CUS["siglog-customer"]
    BUS --> PPL
```

## Relacionamentos Upstream / Downstream
| Contexto Parceiro | Direção | Padrão DDD | Canal | Contrato |
| --- | --- | --- | --- | --- |
| `siglog-wms` | Upstream | Published Language + ACL | RabbitMQ | consome `CargaRecebidaNoCD`, `CargaExpedida` |
| `siglog-fleet` | Upstream | Published Language + ACL | RabbitMQ | consome `ViagemIniciada` |
| `siglog-people` | Upstream | Published Language + ACL | RabbitMQ | consome `MotoristaEscalado` |
| `siglog-fleet` | Downstream | Published Language | RabbitMQ | recebe `SensorTemperaturaAlerta`, `SinistroRegistrado` |
| `siglog-wms` | Downstream | Published Language | RabbitMQ | recebe `SensorTemperaturaAlerta` |
| `siglog-finance` | Downstream | Published Language | RabbitMQ | recebe `SinistroRegistrado` |
| `siglog-customer` | Downstream | Published Language + Open Host Service | RabbitMQ + REST | recebe `SensorTemperaturaAlerta`, `SinistroRegistrado`; consulta `GET /shipments/{id}/location` |
| `siglog-people` | Downstream | Published Language | RabbitMQ | recebe `SinistroRegistrado` |
| Sensor ESP32 | Upstream | Conformist | HTTP | o firmware segue o formato definido pelo Track |

## Anti-Corruption Layer (ACL)
`src/infrastructure/acl_corporativa.py` separa o domínio do Track da linguagem publicada da plataforma:

- **Saída:** o domínio gera eventos com nomes internos (`AlertaTemperatura`, `deviceId`, `shipmentId`, `tripId`).
  A ACL converte para o catálogo: `SensorTemperaturaAlerta` com `dispositivoId`, `cargaId`, `viagemId`,
  `temperaturaAtualC`, `limiteMinC` e `limiteMaxC`, e severidade `MEDIA`/`ALTA`.
- **Entrada:** antes de qualquer regra, `ler_envelope()` exige as 6 chaves (`eventType`, `version`, `eventId`,
  `occurredAt`, `producer`, `payload`). Os tratadores leem só os campos do catálogo (`cargaId`, `viagemId`,
  `cargas[]`...). Evento fora do contrato vai para a DLQ, e evento de outro tipo é ignorado (ack).
- `ViagemIniciada.cargas[]` aceita tanto `["CRG-1"]` quanto `[{"cargaId": "CRG-1"}]`, porque o catálogo não fixa o formato.
