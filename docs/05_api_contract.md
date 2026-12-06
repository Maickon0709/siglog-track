# 05 — Contrato de API REST / OpenAPI 3.0 (`siglog-track`)

Especificação formal: [`openapi.yaml`](openapi.yaml) (**OpenAPI 3.0.3**). Ela é gerada a partir do código com
`python -m scripts.exportar_openapi`, e o teste `tests/contract/test_contrato_eventos.py::test_openapi_publicado_esta_atualizado`
falha se uma rota mudar sem regerar o arquivo. Com o serviço no ar, a documentação interativa fica em `http://localhost:8003/docs`.

## Endpoints
🔑 = header `X-API-Key` do squad (401 sem chave ou com chave inválida, 403 sem permissão).

| Método | Rota | Descrição | Autenticação | Status Codes |
| --- | --- | --- | --- | --- |
| `GET` | `/health` | Healthcheck do serviço | Pública | `200` |
| `GET` | `/metrics` | Métricas Prometheus | Interna | `200` |
| `POST` | `/sensor-readings` | Leitura do sensor físico (ESP32) | `X-Device-Key` | `202`, `401`, `404`, `422` |
| `POST` | `/devices` | Vincula sensor a carga, veículo e viagem | 🔑 WMS, Fleet, Track | `201`, `401`, `403`, `422` |
| `GET` | `/devices/{deviceId}` | Estado do sensor (online, alertas ativos) | 🔑 | `200`, `401`, `404` |
| `GET` | `/shipments/{cargaId}` | Status da carga (UC09) | 🔑 | `200`, `401`, `404` |
| `GET` | `/shipments/{cargaId}/location` | Última posição | 🔑 | `200`, `401`, `404` |
| `GET` | `/shipments/{cargaId}/history?limit=` | Histórico de leituras | 🔑 | `200`, `401`, `422` |
| `GET` | `/tracking/orders/{pedidoId}` | Rastreamento por pedido para o portal do cliente (`status` + `events[]`, formato pedido pelo Customer) | 🔑 | `200`, `401`, `404` |
| `POST` | `/positions` | Posição GPS do rastreador (celular do motorista); publica `PosicaoAtualizada` e `CargaChegouAoDestino` | `X-Device-Key` | `202`, `401`, `404`, `422` |
| `PUT` | `/shipments/{cargaId}/destination` | Define o destino e o raio do geofencing | 🔑 WMS, Fleet, Track | `200`, `401`, `403`, `404`, `422` |
| `GET` | `/tracking/live/{pedidoOuCarga}` | Painel ao vivo: status, posição, trajeto, destino, temperatura, alertas, sinistros e linha do tempo | 🔑 | `200`, `401`, `404` |
| `GET` | `/alerts?shipmentId=` | Alertas ativos e encerrados | 🔑 | `200`, `401` |
| `POST` | `/incidents` | Registra sinistro e publica `SinistroRegistrado` | 🔑 Fleet, Track | `201`, `401`, `403`, `422` |
| `GET` | `/incidents?cargaId=` | Sinistros registrados | 🔑 | `200`, `401` |

## Páginas (fora do OpenAPI)
| Rota | Para quem | O que faz |
| --- | --- | --- |
| `/motorista` | Celular do motorista (abrir em `https://<ip-do-pc>:8443`) | Pede a permissão de localização e envia `POST /positions` a cada 3 s |
| `/acompanhar/{pedidoOuCarga}` | Torre de controle e cliente | Mapa com o caminhão e o trajeto, temperatura ao vivo, etapas do pedido, alertas, sinistros e linha do tempo (atualiza a cada 2 s) |

## Padrão de Erros
Os erros seguem o formato padrão do FastAPI, `{"detail": "..."}`:

| Status | Quando | Exemplo de `detail` |
| --- | --- | --- |
| `401` | Sem `X-API-Key`/`X-Device-Key` ou chave inválida | `"X-API-Key ausente ou invalida"` |
| `403` | Squad sem permissão para a operação | `"squad 'finance' nao tem permissao para esta operacao"` |
| `404` | Sensor, carga ou posição inexistente | `"dispositivo nao registrado: faca POST /devices primeiro"` |
| `422` | Validação Pydantic ou regra de domínio | `"sinistro de ROUBO exige o numero do boletim de ocorrencia"` |

> ⏳ Evolução: migrar para RFC 7807 (`application/problem+json`, com `type`, `title`, `status` e `detail`).
