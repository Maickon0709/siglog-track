# ADR-003: REST para sensor e consultas; eventos corporativos via siglog.events, com ACL

- **Squad / Escopo:** `siglog-track`
- **Data:** `2026-11-30`
- **Autores:** `@Maickon0709` ✏️ (adicionar os demais integrantes)

## Status

`Aceita` (substitui a versão anterior, que seguia a convenção própria do WMS: `siglog.tracking.events` e routing `tracking.x.y.v1`)

## Contexto

O sensor envia leituras; Fleet, WMS, Finance, Customer e People reagem a elas. A plataforma publicou o catálogo
corporativo (`corporate/event_catalog.md`), com exchange único `siglog.events`, routing `<modulo>.<evento_snake_case>`
e envelope `eventType/version/eventId/occurredAt/producer/payload`, validado pelo CI.

## Alternativas consideradas

1. **Alternativa A — Tudo REST (o Track chama a API de cada squad):**
   - Prós: simples de depurar.
   - Contras: acoplamento temporal; o Track teria que conhecer todos os consumidores.
2. **Alternativa B — Tudo mensageria (o sensor publica via MQTT/AMQP):**
   - Prós: desacoplado.
   - Contras: credenciais do broker no ESP32; sem validação antes de aceitar a leitura.
3. **Alternativa C — Híbrido:** sensor → REST; Track ↔ squads por eventos corporativos; consultas por REST.

## Decisão

Alternativa C. O Track publica em `siglog.events` (`track.sensor_temperatura_alerta`, `track.sinistro_registrado` e
extensões) e consome da fila própria `track.eventos` (quorum, DLQ `track.eventos.dlq`), que ele mesmo declara.
O domínio usa nomes internos; a **ACL** (`src/infrastructure/acl_corporativa.py`) traduz na saída e valida o envelope na entrada.

## Motivação

HTTP é o mais simples e confiável no ESP32 e permite autenticar e validar a leitura. Eventos desacoplam os squads.
A ACL isola o domínio de mudanças no catálogo corporativo.

## Consequências

### Positivas
- Qualquer squad consome criando a própria fila, sem falar com o Track.
- Mensagem fora do contrato vai para a DLQ sem travar a fila.

### Negativas
- Consumidores precisam ser idempotentes (`eventId`), e o Track também é.
- Mudança *breaking* exige `version: "2.0"` e período de convivência.

## Como validar

`tests/contract/` valida cada evento publicado contra `contracts/events.schema.json`; o CI da plataforma valida
`docs/events/*.json` e os blocos JSON do `06_events.md`; `scripts/teste_ponta_a_ponta.py` confere filas, bindings e DLQ no RabbitMQ real.
