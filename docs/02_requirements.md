# 02 — Requisitos Funcionais e Não-Funcionais (`siglog-track`)

## Requisitos Funcionais (RF)
| ID | Requisito | User Story / Caso de uso | Prioridade | Status |
| --- | --- | --- | --- | --- |
| RF-01 | Cadastrar um sensor e vinculá-lo a carga, veículo e viagem | UC01 — `POST /devices` | Alta | ✅ |
| RF-02 | Receber leituras de temperatura, umidade, bateria e posição do sensor físico | UC02–UC04 — `POST /sensor-readings` | Alta | ✅ |
| RF-03 | Aplicar a faixa de temperatura e umidade conforme o tipo de carga | UC07 | Alta | ✅ |
| RF-04 | Publicar `SensorTemperaturaAlerta` após 3 leituras seguidas fora da faixa | UC08 | Alta | ✅ |
| RF-05 | Encerrar o alerta quando a condição normalizar, informando a duração | UC08 — `SensorAlertaEncerrado` | Média | ✅ |
| RF-06 | Detectar sensor sem comunicação (padrão 60 s) | `DispositivoOffline` | Média | ✅ |
| RF-07 | Consultar localização atual, histórico e alertas da carga | UC05–UC06 | Alta | ✅ |
| RF-08 | Atualizar o status da carga a partir de `CargaRecebidaNoCD`, `CargaExpedida`, `ViagemIniciada` e `MotoristaEscalado` | UC09 — `GET /shipments/{id}` | Alta | ✅ |
| RF-09 | Registrar sinistro em trânsito e publicar `SinistroRegistrado` | UC10 — `POST /incidents` | Alta | ✅ |
| RF-10 | Detectar carga fora da rota | depende da rota do Fleet (`RotaOtimizada`) | Baixa | ⏳ |
| RF-11 | Resumo da condição da carga na entrega (pico de temperatura e tempo fora da faixa) para quem faz a descarga | entrevista com logística (30/11) | Média | ⏳ |
| RF-12 | Rastrear a carga em tempo real pelo GPS do celular do motorista, com permissão de localização | UC11 — página `/motorista`, `POST /positions` | Alta | ✅ |
| RF-13 | Geofencing: avisar a chegada ao destino (raio configurável) | UC12 — `PUT /shipments/{id}/destination`, `CargaChegouAoDestino` | Média | ✅ |
| RF-14 | Página de acompanhamento ao vivo: mapa, trajeto, temperatura, status do pedido, alertas e sinistros | UC13 — página `/acompanhar`, `GET /tracking/live/{id}` | Alta | ✅ |

### Critérios de aceitação (Gherkin)
```gherkin
Funcionalidade: Alerta de temperatura
  Cenário: Três leituras seguidas acima da faixa
    Dado um sensor vinculado a uma carga do tipo VACINA (2 a 8 °C)
    Quando o sensor envia 9.0, 9.5 e 10.5 °C
    Então o Track publica SensorTemperaturaAlerta com severidade ALTA
    E o alerta aparece como ATIVO em GET /alerts

  Cenário: Pico isolado não gera alerta
    Dado o mesmo sensor
    Quando o sensor envia 9.0 °C e depois 5.0 °C
    Então nenhum SensorTemperaturaAlerta é publicado

Funcionalidade: Status da carga
  Cenário: Carga sai do CD e inicia viagem
    Dado que o WMS publicou CargaExpedida para a carga CRG-1
    Quando o Fleet publica ViagemIniciada com a carga CRG-1
    Então GET /shipments/CRG-1 responde status EM_TRANSITO com viagem, veículo e motorista

Funcionalidade: Rastreamento em tempo real
  Cenário: Caminhão chega ao destino
    Dado a carga CRG-1 com destino no Hospital (raio de 200 m)
    Quando o celular do motorista envia uma posição a 50 m do destino
    Então o Track publica CargaChegouAoDestino uma única vez
    E o portal do cliente mostra o status OUT_FOR_DELIVERY
```

## Requisitos Não-Funcionais (RNF)
- **Desempenho:** latência p95 < 300 ms em `POST /sensor-readings` com 50 VUs (validar no K6, `10_load_test.md`).
- **Disponibilidade & Resiliência:** idempotência no consumo de eventos RabbitMQ (`eventId` registrado); mensagens inválidas vão para a DLQ `track.eventos.dlq`; leitura nunca é perdida se o broker cair (fica no histórico e a falha é medida).
- **Segurança:** `X-Device-Key` no sensor, `X-API-Key` por squad nas consultas, validação estrita de entrada (Pydantic), container sem root.
- **Observabilidade:** logs estruturados JSON, métricas Prometheus em `/metrics`, dashboard Grafana; traces OpenTelemetry ⏳.
- **Qualidade:** cobertura de testes ≥ 75 % (`pytest --cov=src`), `flake8` e `black` sem erros.
- **Portabilidade:** sobe com um único `docker compose up --build`.
