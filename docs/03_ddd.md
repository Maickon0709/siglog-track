# 03 — Modelagem DDD (`siglog-track`)

## Linguagem Ubíqua (Glossário)
| Termo | Definição no Contexto `siglog-track` |
| --- | --- |
| Dispositivo | Sensor físico (ESP32 + DHT22) identificado por `dispositivoId` (`deviceId` na API) |
| Leitura | Uma medição: temperatura, umidade, bateria, posição e horário |
| Faixa | Limites aceitáveis de temperatura e umidade para um tipo de carga (VACINA 2–8 °C, RESFRIADO 0–7 °C, CONGELADO ≤ −18 °C, AMBIENTE 15–30 °C) |
| Violação | Sequência de leituras fora da faixa |
| Alerta | Violação confirmada por 3 leituras seguidas; publicado como `SensorTemperaturaAlerta` |
| Severidade | `MEDIA` (até 2 °C ou 10 pontos de umidade além do limite) ou `ALTA` (acima disso) |
| Offline | Sensor sem enviar leituras além do limite (60 s) |
| Carga | Volume rastreado (`cargaId` no catálogo, `shipmentId` na API do Track) |
| Status da carga | `AGUARDANDO` → `RECEBIDA_NO_CD` → `EXPEDIDA` → `EM_TRANSITO`; só avança |
| Sinistro | Ocorrência crítica em trânsito: acidente, roubo, avaria, extravio |

## Agregados, Entidades e Value Objects
| Tipo | Classe | Arquivo | Invariantes |
| --- | --- | --- | --- |
| **Agregado** | `Dispositivo` | `src/domain/monitoramento.py` | Um alerta ativo por tipo de violação; alerta só após 3 leituras seguidas; `DispositivoOffline` emitido uma única vez até o sensor voltar |
| **Agregado** | `Carga` | `src/domain/carga.py` | O status nunca volta, mesmo com eventos fora de ordem (entrega *at-least-once*) |
| **Entidade** | `Sinistro` | `src/domain/sinistro.py` | Tipo válido; `ROUBO` exige boletim de ocorrência |
| Value Object | `Leitura` | `monitoramento.py` | Imutável |
| Value Object | `Faixa` | `monitoramento.py` | Imutável, padrão por tipo de carga |
| Entidade interna | `Violacao` | `monitoramento.py` | Guarda início e valor extremo do alerta |

## Comandos → Eventos (Event Storming)
| Ator | Comando | Agregado | Evento publicado |
| --- | --- | --- | --- |
| WMS / Fleet / operador | RegistrarDispositivo | Dispositivo | — (log `DispositivoRegistrado`) |
| Sensor | EnviarLeitura | Dispositivo | `TemperaturaAtualizada`, `PosicaoAtualizada` |
| Política (3 leituras fora) | — | Dispositivo | **`SensorTemperaturaAlerta`** / `SensorUmidadeAlerta` |
| Política (voltou à faixa) | — | Dispositivo | `SensorAlertaEncerrado` |
| Relógio (monitor) | VerificarOffline | Dispositivo | `DispositivoOffline` |
| Fleet / operador | RegistrarSinistro | Sinistro | **`SinistroRegistrado`** |
| WMS (externo) | `CargaRecebidaNoCD`, `CargaExpedida` | Carga | — (status `RECEBIDA_NO_CD`, `EXPEDIDA`) |
| Fleet (externo) | `ViagemIniciada` | Carga + Dispositivo | — (status `EM_TRANSITO`; sensor herda viagem e veículo) |
| People (externo) | `MotoristaEscalado` | Carga | — (motorista da viagem) |

## Serviços de Domínio e Repositórios
- **Funções de domínio puras:** `processar_leitura()` e `verificar_offline()` recebem estado e leitura e devolvem eventos, sem I/O.
- **Serviço de aplicação:** `ServicoTelemetria` (`src/application/`) orquestra repositório, domínio, ACL e publicador.
- **Repositório:** `RepositorioEmMemoria` (`src/infrastructure/repositorio.py`), com dispositivos, histórico, alertas, cargas, sinistros e `processed_events`. O alvo é MongoDB ([ADR-002](adr/ADR-002-banco-de-dados.md)).
