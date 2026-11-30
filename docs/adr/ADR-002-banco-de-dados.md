# ADR-002: MongoDB como persistência do Track

- **Squad / Escopo:** `siglog-track`
- **Data:** `2026-11-30`
- **Autores:** `@Maickon0709` ✏️ (adicionar os demais integrantes)

## Status

`Aceita` (implementação ⏳: hoje o repositório é em memória, com a mesma interface)

## Contexto

A telemetria gera muitas escritas pequenas (uma leitura a cada 10 s por sensor), com campos opcionais (umidade,
GPS, bateria). A plataforma permite MongoDB ou PostgreSQL para o Track (Database-per-Service).

## Alternativas consideradas

1. **Alternativa A — PostgreSQL (+ TimescaleDB):**
   - Prós: o mesmo banco dos outros squads; SQL.
   - Contras: esquema rígido para leituras com campos opcionais; extensão extra para séries temporais.
2. **Alternativa B — MongoDB:**
   - Prós: documento semiestruturado; *time-series collection*; índice `2dsphere` para posição.
   - Contras: banco diferente dos demais squads.
3. **Alternativa C — InfluxDB:**
   - Prós: feito para séries temporais.
   - Contras: fora da stack oficial; ruim para alertas, cargas e sinistros.

## Decisão

MongoDB, com as coleções `dispositivos`, `leituras` (*time-series*, `timeField: timestamp`, `metaField: dispositivoId`,
índice `2dsphere`), `alertas`, `cargas`, `sinistros` e `processed_events`, esta última para a idempotência dos eventos consumidos.

## Motivação

É a opção oficial que melhor encaixa em IoT: aceita leituras sem migração e cobre histórico e localização.

## Consequências

### Positivas
- Histórico por carga e consulta geoespacial nativas.

### Negativas
- Até a implementação, os dados se perdem ao reiniciar o container. Mitigação: `RepositorioMongo` com a mesma interface de `RepositorioEmMemoria` e o serviço `mongodb` no compose.

## Como validar

Os testes de integração rodam contra o `RepositorioMongo` (via `mongomock` ou um container), e o teste ponta a ponta sobrevive a um `docker compose restart track`.
