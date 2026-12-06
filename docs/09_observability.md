# 09 — Observabilidade (`siglog-track`)

## Três Pilares
1. **Logs Estruturados (✅):** JSON no stdout, um por linha, com `timestamp`, `level`, `service=siglog-track`, `event`, `eventId`, `cargaId` e `correlation_id`:
   ```text
   {"timestamp": "2026-10-15T18:45:12Z", "service": "siglog-track", "event": "SensorTemperaturaAlerta", "level": "INFO", "eventId": "9b1d…", "cargaId": "CRG-2026-0311", "correlation_id": "CRG-2026-0311"}
   ```
   Uma mensagem rejeitada para a DLQ gera log `ERROR` com o stack trace.
2. **Métricas (Prometheus, ✅):** endpoint `/metrics`, coletado a cada 5 s (`monitoring/prometheus/prometheus.yml`).
3. **Traces Distribuídos (OpenTelemetry + Jaeger, ⏳):** plano com `opentelemetry-instrumentation-fastapi` e `-pika`, propagando `traceparent` nos headers das mensagens do RabbitMQ.

## Métricas expostas
| Métrica | Tipo | Uso |
| --- | --- | --- |
| `track_leituras_total{device_id}` | counter | Taxa de leituras (Rate) |
| `track_eventos_publicados_total{evento}` | counter | Eventos publicados por `eventType` |
| `track_eventos_consumidos_total{source,evento}` | counter | Eventos de WMS, Fleet e People processados |
| `track_erros_publicacao_total` | counter | Falhas com o broker (Errors) |
| `track_alertas_ativos` | gauge | Alertas em aberto |
| `track_temperatura_celsius{device_id,shipment_id}` | gauge | Temperatura ao vivo |
| `track_umidade_percent{device_id,shipment_id}` | gauge | Umidade ao vivo |
| `track_dispositivos_online` | gauge | Sensores online |
| `track_chamadas_por_squad_total{squad}` | counter | Uso da API por squad |
| `track_posicoes_total{shipment_id}` | counter | Posições recebidas do celular do motorista |
| `track_distancia_destino_metros{shipment_id}` | gauge | Distância até o destino (geofencing) |

⏳ Duração HTTP (Duration do RED) virá com a instrumentação OpenTelemetry.

## Dashboards (Grafana)
`monitoring/grafana/dashboards/siglog-track.json` é provisionado automaticamente pelo `docker compose` em
http://localhost:3000, pasta *SIG-Log*. Ele mostra temperatura e umidade por sensor, alertas ativos, sensores
online, leituras por minuto, eventos publicados e consumidos, e falhas.

## Evidência ponta a ponta
`python -m scripts.teste_ponta_a_ponta`, com o compose no ar, confere sensor → RabbitMQ → filas → schema,
eventos do WMS e do Fleet → status da carga, DLQ, Prometheus e Grafana.
