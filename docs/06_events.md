# 06 — Eventos de Domínio & Integração (`siglog-track`)

Consulte o catálogo oficial em [`corporate/event_catalog.md`](../../../corporate/event_catalog.md).

**Mensageria:** exchange `siglog.events` (topic, durável) e routing key `track.<evento_snake_case>`. O envelope
corporativo tem `eventType`, `version` (`"1.0"`), `eventId` (UUID v4), `occurredAt` (UTC ISO-8601), `producer`
(`"siglog-track"`) e `payload`.

- **Schema formal:** [`contracts/events.schema.json`](../contracts/events.schema.json), com JSON Schema 2020-12 e um `$defs` por evento.
- **Exemplos:** [`docs/events/`](events/), um `.json` por evento, validados pelo CI da plataforma e por `tests/contract/`.

## Eventos Publicados por `siglog-track`
| `eventType` | Routing key | Consumidores | Quando |
| --- | --- | --- | --- |
| **`SensorTemperaturaAlerta`** (catálogo #6) | `track.sensor_temperatura_alerta` | Fleet, WMS, Customer | 3 leituras seguidas fora da faixa de temperatura |
| **`SinistroRegistrado`** (catálogo #9) | `track.sinistro_registrado` | Fleet, Finance, Customer, People | `POST /incidents` |
| `SensorUmidadeAlerta` (extensão) | `track.sensor_umidade_alerta` | Fleet, Customer | 3 leituras seguidas acima da umidade máxima |
| `SensorAlertaEncerrado` (extensão) | `track.sensor_alerta_encerrado` | Finance, Customer | condição voltou à faixa; traz `duracaoSegundos` |
| `PosicaoAtualizada` (extensão) | `track.posicao_atualizada` | Fleet, Customer | posição do celular do motorista (`POST /positions`) ou leitura com GPS |
| `CargaChegouAoDestino` (extensão) | `track.carga_chegou_ao_destino` | Fleet, WMS, Customer | o rastreador entrou no raio do destino (geofencing); sai uma vez por destino |
| `DispositivoOffline` (extensão) | `track.dispositivo_offline` | Fleet | sensor sem sinal por 60 s |
| `TemperaturaAtualizada` (extensão) | `track.temperatura_atualizada` | — (alto volume; usar REST) | toda leitura |

As extensões usam o mesmo envelope e ficam fora dos 10 eventos do catálogo. Quem não precisa delas não cria binding.

## Eventos Consumidos por `siglog-track`
Fila **`track.eventos`** (quorum, DLQ `track.eventos.dlq` via `siglog.events.dlx`), declarada pelo próprio Track:

| `eventType` | Routing key | Efeito no Track |
| --- | --- | --- |
| `CargaRecebidaNoCD` | `wms.carga_recebida_no_cd` | carga `RECEBIDA_NO_CD` |
| `CargaExpedida` | `wms.carga_expedida` | carga `EXPEDIDA` (manifesto, volumes) |
| `ViagemIniciada` | `fleet.viagem_iniciada` | cargas `EM_TRANSITO`; os sensores da carga herdam `viagemId` e `veiculoId` |
| `MotoristaEscalado` | `people.motorista_escalado` | motorista associado às cargas da viagem |

**Idempotência:** o `eventId` processado é registrado (`processed_events`), e um evento repetido recebe ack sem reprocessar.
**Erros:** JSON inválido, envelope incompleto ou payload sem os campos obrigatórios recebem nack sem requeue e vão para a DLQ.

## Exemplos de Payload (Contrato Corporativo Obrigatório)

### `SensorTemperaturaAlerta` (publicado)
```json
{
  "eventType": "SensorTemperaturaAlerta",
  "version": "1.0",
  "eventId": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dc000",
  "occurredAt": "2026-10-15T18:45:12Z",
  "producer": "siglog-track",
  "payload": {
    "dispositivoId": "IOT-TEMP-402",
    "viagemId": "VGM-2026-0088",
    "cargaId": "CRG-2026-0311",
    "temperaturaAtualC": 9.4,
    "limiteMinC": 2.0,
    "limiteMaxC": 8.0,
    "latitude": -8.0476,
    "longitude": -34.877,
    "severidade": "MEDIA",
    "tipo": "TEMPERATURA_ALTA",
    "alertaId": "ALT-3f2b8c",
    "veiculoId": "VEI-042",
    "tipoCarga": "VACINA",
    "inicioViolacao": "2026-10-15T18:44:52Z"
  }
}
```

### `SinistroRegistrado` (publicado)
```json
{
  "eventType": "SinistroRegistrado",
  "version": "1.0",
  "eventId": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dc001",
  "occurredAt": "2026-10-15T18:45:12Z",
  "producer": "siglog-track",
  "payload": {
    "sinistroId": "SIN-7A1C90D2",
    "viagemId": "VGM-2026-0088",
    "cargaId": "CRG-2026-0311",
    "tipoSinistro": "AVARIA",
    "latitude": -8.0476,
    "longitude": -34.877,
    "descricao": "Porta do bau aberta durante a viagem",
    "boletimOcorrencia": null,
    "registradoEm": "2026-10-15T19:02:10Z"
  }
}
```

### `SensorAlertaEncerrado` (publicado, extensão)
```json
{
  "eventType": "SensorAlertaEncerrado",
  "version": "1.0",
  "eventId": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dc003",
  "occurredAt": "2026-10-15T18:45:12Z",
  "producer": "siglog-track",
  "payload": {
    "alertaId": "ALT-3f2b8c",
    "dispositivoId": "IOT-TEMP-402",
    "cargaId": "CRG-2026-0311",
    "veiculoId": "VEI-042",
    "viagemId": "VGM-2026-0088",
    "tipo": "TEMPERATURA_ALTA",
    "valorExtremo": 10.5,
    "inicioViolacao": "2026-10-15T18:44:52Z",
    "fimViolacao": "2026-10-15T18:52:12Z",
    "duracaoSegundos": 440
  }
}
```

### `CargaChegouAoDestino` (publicado, extensão)
```json
{
  "eventType": "CargaChegouAoDestino",
  "version": "1.0",
  "eventId": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dc007",
  "occurredAt": "2026-10-15T18:45:12Z",
  "producer": "siglog-track",
  "payload": {
    "dispositivoId": "CEL-MOTORISTA",
    "cargaId": "CRG-2026-0311",
    "veiculoId": "VEI-042",
    "viagemId": "VGM-2026-0088",
    "destino": "Hospital da Restauracao",
    "latitude": -8.0631,
    "longitude": -34.8711,
    "distanciaMetros": 142.7,
    "raioMetros": 200.0,
    "chegadaEm": "2026-10-16T08:51:30Z"
  }
}
```

### `ViagemIniciada` (consumido, produzido pelo Fleet)
```json
{
  "eventType": "ViagemIniciada",
  "version": "1.0",
  "eventId": "4c2a8e10-7b3f-4d6a-9e21-0f5b8c7d3a90",
  "occurredAt": "2026-10-15T13:05:00Z",
  "producer": "siglog-fleet",
  "payload": {
    "viagemId": "VGM-2026-0088",
    "rotaId": "ROT-2026-0042",
    "veiculoId": "VEI-042",
    "motoristaId": "MOT-0019",
    "cargas": [
      "CRG-2026-0311"
    ],
    "previsaoChegadaAt": "2026-10-16T09:00:00Z"
  }
}
```
