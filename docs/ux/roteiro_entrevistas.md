# Roteiro de entrevistas — validação das personas e da Matriz CSD

Objetivo: transformar as **suposições** e **dúvidas** da Matriz CSD (`docs/01_product_vision.md`) em certezas ou descartes.
Faça de **2 a 4 entrevistas de 10 minutos**, uma por persona. Pode ser presencial, por WhatsApp (áudio) ou por chamada.

| Persona | Quem entrevistar (exemplos acessíveis) |
| --- | --- |
| Carla, operadora | Alguém que trabalha com logística, despacho, torre de controle ou monitoramento de frota |
| Rafael, qualidade (cliente) | Farmacêutico(a), funcionário(a) de farmácia, posto de vacinação, laboratório ou distribuidora de alimentos |
| João, motorista | Motorista de caminhão, de aplicativo de entregas ou entregador refrigerado |

## Abertura (1 min)
> "Estamos fazendo um projeto da faculdade sobre monitorar a temperatura de cargas como vacinas e alimentos durante o transporte. Posso fazer umas perguntas rápidas? Não vou usar seu nome."

## Perguntas
**Para todos**
1. Você já viu ou soube de uma carga que estragou por temperatura? O que aconteceu e quando descobriram?
2. Hoje, como vocês sabem se a carga ficou na temperatura certa? (planilha, registrador, nada?)

**Carla (operação)**
3. Se a temperatura sair da faixa, em quanto tempo você precisa saber para dar tempo de agir?
4. O que é pior: receber um alarme falso ou receber o aviso atrasado? *(valida a regra das 3 leituras seguidas)*
5. Você prefere um alerta na hora ou um relatório no fim do dia?

**Rafael (qualidade/cliente)**
6. Que prova vocês precisam guardar para auditoria (ANVISA, cliente)? Por quanto tempo?
7. Um relatório com "% do tempo dentro da faixa + lista de violações com duração" resolveria? O que falta? *(mostre a tela "Auditoria" do `prototipo.html`)*

**João (motorista)**
8. Como você gostaria de ser avisado se o baú esquentar? (ligação, app, mensagem)
9. Em que trechos o sinal de celular costuma cair? *(valida o alerta de sensor offline)*

**Fechamento (para todos):** mostre a tela "Torre de controle" e pergunte: "O que você entendeu dessa tela? O que mudaria?"

## Registro (preencham depois de cada entrevista)
| # | Data | Persona | Perfil do entrevistado (sem nome) | Principais respostas | O que confirma ou muda na CSD |
| --- | --- | --- | --- | --- | --- |
| 1 | 30/11/2026 | Carla (operação) | Profissional de logística, entrevista por WhatsApp | Temperatura afeta principalmente medicamentos e refrigerados; o sensor não identifica o produto avariado (quem confirma é quem abre a caixa e olha o indicador); sugere limite configurável (ex.: 30 °C) com notificação; para carga comum, o histórico de calor ajudaria a explicar produto derretido na descarga | Confirma faixa por carga e limite configurável; posiciona o Track como evidência, não como conferência; amplia para carga comum (tipo AMBIENTE); gera o RF-11 (resumo na entrega) |
| 2 | | | | | |
| 3 | | | | | |

## Hipóteses a validar
| Suposição / dúvida da CSD | Pergunta | Resultado |
| --- | --- | --- |
| 3 leituras seguidas evitam alarme falso sem atrasar demais | 3 e 4 | |
| A operadora prefere alerta a relatório | 5 | Parcial: quer notificação ao passar do limite **e** indicador na descarga |
| O cliente precisa de histórico com duração da violação | 6 e 7 | Confirmado em parte: o histórico serve de evidência na descarga |
| O motorista quer ser avisado durante a viagem | 8 | |
| O sensor perde sinal em alguns trechos | 9 | Não respondido |

Depois das entrevistas, mova as linhas confirmadas para "Certezas" na Matriz CSD do `docs/01` e ajuste as personas.
