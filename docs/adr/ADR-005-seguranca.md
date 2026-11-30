# ADR-005: X-Device-Key no sensor e X-API-Key por squad

- **Squad / Escopo:** `siglog-track`
- **Data:** `2026-11-30`
- **Autores:** `@Maickon0709` ✏️ (adicionar os demais integrantes)

## Status

`Aceita`

## Contexto

O sensor é um microcontrolador com pouca memória. As consultas expõem a localização de cargas (risco de roubo), e
seis squads chamam a API.

## Alternativas consideradas

1. **Alternativa A — Sem autenticação:**
   - Prós: nenhum esforço.
   - Contras: qualquer um envia leituras falsas ou lê posições.
2. **Alternativa B — Chave por header (`X-Device-Key` no sensor, `X-API-Key` por squad):**
   - Prós: cabe no ESP32; identifica e revoga um squad sem afetar os outros.
   - Contras: chave estática precisa de rotação.
3. **Alternativa C — mTLS no sensor + OAuth2/JWT entre squads:**
   - Prós: o mais forte.
   - Contras: certificado por dispositivo e servidor de identidade, pesados para o semestre.

## Decisão

Alternativa B, com comparação em tempo constante (`hmac.compare_digest`) e autorização por squad: só WMS, Fleet e
Track vinculam sensores; só Fleet e Track registram sinistros. Somam-se a isso o container sem root e o Trivy no CI.

## Motivação

Barra envio anônimo e acesso sem identificação com custo mínimo no firmware, e a métrica
`track_chamadas_por_squad_total` mostra quem usa a API.

## Consequências

### Positivas
- Revogar um squad é trocar uma variável de ambiente.

### Negativas
- Sem HTTPS na rede do laboratório, a chave trafega em texto. Mitigação: HTTPS no gateway em produção e JWT para usuários finais.

## Como validar

`tests/integration/test_autenticacao.py` cobre 401 sem chave ou com chave errada e 403 por squad sem permissão.
