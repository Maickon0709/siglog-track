# 08 — Segurança e DevSecOps (`siglog-track`)

## Controles Obrigatórios
- **Zero Segredos:** nenhum segredo no código. `.env` e `firmware/sensor_esp32/config.h` (senha do Wi-Fi) estão no `.gitignore`; só os arquivos `.env.example` e `config.example.h` são versionados.
- **Container Seguro:** `Dockerfile` multi-stage com `python:3.11-slim` e usuário não-root (`USER appuser`); pacotes do sistema atualizados no build.
- **Scan de Vulnerabilidades:** Trivy no CI da plataforma (falha em `CRITICAL`).
- **Validação & Autorização:** Pydantic com faixas físicas (temperatura de −60 a 100 °C, latitude/longitude válidas), comparação de chaves em tempo constante (`hmac.compare_digest`) e menor privilégio por squad.

## Autenticação e Autorização
| Quem | Como se autentica | O que pode |
| --- | --- | --- |
| Sensor ESP32 | `X-Device-Key` | Só `POST /sensor-readings` |
| Celular do motorista (`/motorista`) | `X-Device-Key` digitada na página (fica só no aparelho) | Só `POST /positions` |
| WMS, Fleet, Track | `X-API-Key` do squad | Consultar e vincular sensores (`POST /devices`) |
| Fleet, Track | `X-API-Key` do squad | Registrar sinistro (`POST /incidents`) |
| Finance, Customer, People | `X-API-Key` do squad | Só consultas (escrita retorna 403) |

As chaves ficam em `SQUAD_API_KEYS` (`squad=chave,...`), geradas com
`python -c "import secrets; print(secrets.token_urlsafe(32))"` e entregues a cada squad por canal privado.
Cada chamada conta em `track_chamadas_por_squad_total{squad}`.

## Matriz de Riscos (STRIDE / OWASP API Top 10)
| Ameaça | Exemplo no Track | Mitigação | Status |
| --- | --- | --- | --- |
| **S**poofing (API2: Broken Authentication) | Alguém envia leituras falsas fingindo ser o sensor | `X-Device-Key`; chave por squad nas consultas | ✅ |
| **T**ampering | Leitura com valores absurdos para disparar ou esconder alertas | Validação Pydantic com faixas físicas; 3 leituras seguidas para alertar | ✅ |
| **R**epudiation | Squad nega ter registrado um sinistro | Log JSON com o squad autenticado + métrica por squad | ✅ |
| **I**nformation disclosure (API3) | Localização de cargas exposta (risco de roubo) | Todas as consultas exigem `X-API-Key`; HTTPS no gateway | ✅ / ⏳ HTTPS |
| **D**enial of service (API4: Unrestricted Resource Consumption) | Flood de leituras | `limit` máximo no histórico (5000); histórico limitado por carga | ✅ / ⏳ rate limit |
| **E**levation of privilege (API5: Broken Function Level Authorization) | Finance tentando vincular sensor | `exigir_squad()` retorna 403 | ✅ |
| Mensagem maliciosa no broker (API10: Unsafe Consumption of APIs) | Evento sem envelope ou com payload quebrado | ACL valida o envelope; a mensagem vai para a DLQ sem travar a fila | ✅ |

## Pontos de atenção
- **Localização do motorista:** o navegador só envia a posição depois que o motorista toca em **Permitir**, e só enquanto a página `/motorista` está aberta com o rastreamento iniciado. O botão **Parar** encerra o envio.
- **HTTPS do laboratório:** o certificado de `scripts/gerar_certificado.sh` é autoassinado (o celular mostra um aviso uma vez). Em produção, use um certificado de uma autoridade confiável.
- As chaves `dev-*` e o `DEVICE_API_KEY` padrão servem só para desenvolvimento.
- `guest/guest` no RabbitMQ só vale localmente.
- Sem HTTPS na rede do laboratório, as chaves trafegam em texto. Isso é aceito no laboratório, mas não em produção.
