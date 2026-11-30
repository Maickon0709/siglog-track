# ADR-004: Logs JSON, Prometheus/Grafana e OpenTelemetry/Jaeger

- **Squad / Escopo:** `siglog-track`
- **Data:** `2026-11-30`
- **Autores:** `@Maickon0709` ✏️ (adicionar os demais integrantes)

## Status

`Aceita` (traces ⏳)

## Contexto

O Track é o squad que mais precisa demonstrar observabilidade: logs, métricas e traces, com dashboard Grafana.

## Alternativas consideradas

1. **Alternativa A — Só logs:**
   - Prós: zero infraestrutura.
   - Contras: não mostra tendência nem alerta.
2. **Alternativa B — Stack ELK:**
   - Prós: busca poderosa em logs.
   - Contras: pesada para o compose do laboratório.
3. **Alternativa C — Prometheus + Grafana + OpenTelemetry/Jaeger (stack oficial):**
   - Prós: leve e pedida pela disciplina.
   - Contras: três ferramentas para manter.

## Decisão

Alternativa C: logs JSON no stdout (`service`, `event`, `cargaId`, `correlation_id`), métricas em `/metrics`,
dashboard provisionado em `monitoring/grafana/` e OpenTelemetry com Jaeger para os traces.

## Motivação

É a stack oficial e sobe com `docker compose up`, sem configuração manual.

## Consequências

### Positivas
- A temperatura ao vivo e os alertas aparecem no Grafana durante a demo.

### Negativas
- Rótulos por `device_id` crescem com o número de sensores. Mitigação: agregar por tipo de carga acima de algumas centenas de sensores.

## Como validar

O teste ponta a ponta confere `up{job="siglog-track"} == 1`, a métrica `track_eventos_consumidos_total` e o dashboard `siglog-track` no Grafana.
