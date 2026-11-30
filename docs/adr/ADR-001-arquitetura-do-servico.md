# ADR-001: Microsserviço FastAPI em camadas DDD, com sensor falando só HTTP

- **Squad / Escopo:** `siglog-track`
- **Data:** `2026-11-30`
- **Autores:** `@Maickon0709` ✏️ (adicionar os demais integrantes)

## Status

`Aceita`

## Contexto

O Track recebe dados de sensores físicos (ESP32) e precisa publicar eventos para cinco squads, com regras de
domínio claras e testáveis. A stack oficial é Python 3.11 + FastAPI, e o semestre é curto.

## Alternativas consideradas

1. **Alternativa A — Script único que recebe e publica:**
   - Prós: rápido de escrever.
   - Contras: regra misturada com I/O, impossível de testar isoladamente.
2. **Alternativa B — Microsserviço em camadas (API, Application, Domain, Infrastructure):**
   - Prós: domínio puro e testável; é o padrão pedido em `07_architecture.md`.
   - Contras: mais arquivos.
3. **Alternativa C — Hexagonal completa, com portas e adaptadores para tudo:**
   - Prós: máximo isolamento.
   - Contras: cerimônia demais para o tamanho do módulo.

## Decisão

Alternativa B. `src/domain` não importa nada de infraestrutura, e o ESP32 fala só HTTP com o serviço, nunca direto com o RabbitMQ.

## Motivação

O domínio fica testável sem broker (100 % de cobertura em `src/domain`). O FastAPI gera o OpenAPI, e o sensor não
precisa de biblioteca AMQP nem de credenciais do broker.

## Consequências

### Positivas
- Trocar repositório ou broker afeta só `src/infrastructure`.
- Regras de alerta testadas em milissegundos.

### Negativas
- O serviço é o ponto único de entrada da telemetria. Mitigação: API stateless, com escala horizontal planejada (ATAM).

## Como validar

`tests/unit/test_monitoramento.py` roda sem rede; `flake8`, `black` e `pytest --cov-fail-under=75` passam no CI.
