# 10 — Testes de Carga e Performance — K6 (`siglog-track`)

Script: [`scripts/load/k6_sensor.js`](../scripts/load/k6_sensor.js). Ele simula vários sensores enviando
`POST /sensor-readings`, o endpoint crítico, e consulta o histórico.

## Cenários de Teste (K6)
- **Smoke Test:** 1 VU por 30 s, para validar a função mínima.
- **Load Test:** 50 VUs por 2 min, a carga nominal.
- **Stress / Spike Test:** subida até 200 VUs e volta, para ver o comportamento sob pico e a recuperação.

```bash
docker compose up -d --build
k6 run -e CENARIO=smoke  scripts/load/k6_sensor.js
k6 run -e CENARIO=load   scripts/load/k6_sensor.js
k6 run -e CENARIO=stress scripts/load/k6_sensor.js
```

## Metas de Desempenho (SLOs)
| Cenário | VUs | Duração | p95 Alvo | Taxa de Erro Máx. |
| --- | --- | --- | --- | --- |
| Smoke — `POST /sensor-readings` | 1 | 30s | < 300ms | < 1% |
| Load — `POST /sensor-readings` | 50 | 2m | < 300ms | < 1% |
| Stress — `POST /sensor-readings` | até 200 | 2m | < 800ms | < 5% |

## Resultados
| Cenário | Média | p95 | p99 | Req/s | Erros |
| --- | --- | --- | --- | --- | --- |
| Smoke | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ |
| Load | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ |
| Stress | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ |

Anexem prints do Grafana durante cada execução.
