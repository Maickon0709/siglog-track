# 01 — Visão do Produto (`siglog-track`)

- **Squad:** Squad 03 — Rastreamento de Cargas & Telemetria IoT
- **Módulo:** `siglog-track`
- **Integrantes:** ✏️ A PREENCHER (nome completo — papel: PO, Scrum Master, Dev, DevOps, QA)

## Problema de Negócio
Cargas sensíveis (vacinas, alimentos resfriados e congelados) estragam quando a cadeia fria quebra durante a viagem.
Hoje a operadora só descobre o problema **na entrega**, quando o cliente reclama ou o registrador de temperatura
é lido. Não há prova de que a carga ficou na faixa certa, nem aviso a tempo de agir. A posição da carga também
não fica visível para o cliente nem para a torre de controle.

**Declaração de visão.** Para operadores logísticos e clientes que transportam cargas sensíveis, o SIG-Log Track
é um serviço de rastreamento e telemetria IoT. Ele recebe dados de **sensores físicos** (ESP32 + DHT22) em tempo
real, detecta quebras na cadeia fria e avisa os outros módulos da plataforma. Ao contrário de planilhas e
registradores lidos só na chegada, o Track detecta o problema **durante a viagem**.

## Público-Alvo e Personas
| Persona | Perfil | Objetivo | Dor | Como o Track ajuda |
| --- | --- | --- | --- | --- |
| **Carla**, operadora da torre de controle | 32 anos, monitora 40 caminhões por turno | Saber na hora quando uma carga sai da temperatura | Descobre o problema quando o cliente reclama | Dashboard Grafana com temperatura ao vivo e `SensorTemperaturaAlerta` |
| **Rafael**, gerente de qualidade de um laboratório (cliente) | 45 anos, responde pela integridade das vacinas | Comprovar que a carga ficou entre 2 e 8 °C | Precisa de evidência para auditoria da ANVISA | Histórico por carga e alertas com duração (`GET /shipments/{id}/history`, `/alerts`) |
| **João**, motorista | 50 anos, usa o celular nas paradas | Ser avisado antes que a carga estrague | Não tem visibilidade do baú | O Fleet recebe `SensorTemperaturaAlerta` e avisa o motorista |

### Matriz CSD
| Certezas | Suposições | Dúvidas |
| --- | --- | --- |
| Cargas sensíveis têm faixa de temperatura definida | 3 leituras seguidas evitam alarme falso | Qual o intervalo ideal entre leituras? |
| O sensor perde sinal em alguns trechos | O Finance usa a duração da violação no faturamento | Quem vincula o sensor à carga: WMS ou Fleet? |
| Outros squads dependem dos nossos eventos | A operadora prefere alerta a relatório | O motorista quer o aviso por ligação ou por app? |

> Validação: roteiro e registro das entrevistas em [`ux/roteiro_entrevistas.md`](ux/roteiro_entrevistas.md) ✏️ (aplicar e preencher).

### Solução de UX (protótipo)
Protótipo navegável de média fidelidade em [`ux/prototipo.html`](ux/prototipo.html) (abrir no navegador), com dados no
formato da API do Track:

| Tela | Persona | Para quê |
| --- | --- | --- |
| ![Torre de controle](ux/tela-painel.png) **Torre de controle** | Carla | Todas as cargas em trânsito, temperatura e alertas em uma lista |
| ![Detalhe da carga](ux/tela-carga.png) **Detalhe da carga** | Carla → João (via Fleet) | Alerta, gráfico com a faixa, posição, linha do tempo dos eventos e ação de registrar sinistro |
| ![Auditoria](ux/tela-auditoria.png) **Auditoria** | Rafael | % do tempo na faixa, violações com duração e exportação para a ANVISA |

Torre de controle em funcionamento hoje: dashboard Grafana provisionado (print com dados do simulador abaixo).

![Dashboard Grafana do Track](ux/grafana-dashboard.png)

## Proposta de Valor e Objetivos
| Objetivo | KPI |
| --- | --- |
| Detectar violação de temperatura rapidamente | `SensorTemperaturaAlerta` publicado em até 30 s (3 leituras de 10 s) |
| Evitar alarme falso | Pico isolado não gera alerta (teste `test_monitoramento.py`) |
| Integrar a plataforma | Fleet, WMS, Finance, Customer e People consomem os eventos só pelo contrato corporativo |
| Ser observável | Logs JSON, métricas Prometheus e dashboard Grafana de cada leitura |
| Responder rápido | p95 < 300 ms no K6 |

## Escopo Inicial (MVP) e Não-Escopo
**Dentro:** cadastro e vínculo de sensores, recepção de telemetria (temperatura, umidade, bateria, GPS),
detecção de violação e de sensor offline, `SensorTemperaturaAlerta`, `SinistroRegistrado`, histórico e consultas,
status da carga a partir de `CargaRecebidaNoCD`, `CargaExpedida`, `ViagemIniciada` e `MotoristaEscalado`.

**Fora:** roteirização e aviso ao motorista (Fleet), cobrança e indenização (Finance), notificação ao cliente
final (Customer), escala de motoristas (People), conferência no CD (WMS).
