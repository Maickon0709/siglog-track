# 11 — Avaliação Arquitetural — ATAM (`siglog-track`)

## Atributos de Qualidade Prioritários
1. **Disponibilidade** — nenhuma leitura pode se perder, porque a cadeia fria é auditada.
2. **Desempenho** — o alerta precisa sair em segundos.
3. **Segurança** — a localização da carga é um dado sensível (risco de roubo).
4. **Manutenibilidade** — seis squads integrando ao mesmo tempo, com contrato estável.
5. **Escalabilidade** — de 10 para 10.000 sensores.

## Árvore de Utilidade e Cenários
| Atributo | Cenário (Estímulo -> Resposta) | Tática Arquitetural | Risco / Ponto de Sensibilidade | Trade-off |
| --- | --- | --- | --- | --- |
| Disponibilidade | RabbitMQ cai durante a viagem -> leitura aceita (202) e salva no histórico | Leitura gravada antes de publicar; reconexão automática; métrica `track_erros_publicacao_total` | Eventos do período não chegam aos consumidores | Simplicidade agora vs. ⏳ padrão Outbox para reenviar |
| Disponibilidade | Mensagem malformada de outro squad -> fila continua andando | ACL valida o envelope; nack sem requeue para a DLQ `track.eventos.dlq` | Mensagem na DLQ precisa de análise manual | Robustez vs. operação extra |
| Desempenho | Pico de leituras (frota inteira liga junto) -> p95 < 300 ms | Endpoint leve: valida, aplica a regra em memória e publica; consumidores são assíncronos | Lock global no repositório limita o paralelismo | Simplicidade vs. particionar por `dispositivoId` |
| Segurança | Leitura falsa ou consulta anônima de localização -> 401/403 | `X-Device-Key`, `X-API-Key` por squad, Pydantic | Chave estática precisa de rotação | Cabe no ESP32 vs. mTLS (mais seguro, mais pesado) |
| Manutenibilidade | Catálogo corporativo muda um campo -> só a ACL muda | ACL entre domínio e linguagem publicada; contrato testado (`tests/contract/`) | Duas nomenclaturas (interna e corporativa) | Isolamento vs. tradução extra |
| Escalabilidade | De 10 para 10.000 sensores -> escala horizontal | API stateless + exchange topic (cada squad escala o próprio consumidor) | Estado de violação ainda em memória | ⏳ mover o estado para o MongoDB |
| Consistência | `ViagemIniciada` chega antes de `CargaExpedida` -> status correto | Status da carga só avança; eventos idempotentes por `eventId` | Dados de etapas atrasadas chegam depois | Consistência eventual vs. ordenação garantida |
