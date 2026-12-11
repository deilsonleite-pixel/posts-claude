# Fluxo único das Centrais (vale para toda thread, chat, rotina e skill)

Regra do Deilson, 15 e 16/10/2026, com a plataforma atualizada em 11/12/2026. Este arquivo é a fonte única: as rotinas, as threads e as skills seguem o que está aqui, sem interpretação própria. Se outro texto contradisser este, vale este.

## Plataforma de postagem (Deilson, 11/12/2026)

Toda postagem sai só pelo mLabs, nos três clientes (Marcelão, Cunha Law e MT4). Nenhuma outra plataforma recebe peça nova, e nenhum texto, skill, rotina ou memória deve indicar outra. O que já estava agendado antes de 11/12/2026 fica como está: não apague, não mova e não recrie.

## Item 4 do projeto (texto final do Deilson, 16/10/2026 19h20 UTC)

Nenhum thread aprova, dá "Pode postar" nem agenda por conta própria. Quem aprova é o Deilson na Central. Existe um único botão, "Pode postar", e o sistema decide o que fazer pela marca e pela data da peça:
a) Peça marcada "urgente" (para hoje/agora): publica na hora no Instagram e no Facebook, pelo mLabs, sem agendar. O cartão mostra "URGENTE: sai na hora ao clicar Pode postar".
b) Data próxima (até o fim da semana atual): vai na hora para o mLabs, agendada na data e hora da peça.
c) Semana seguinte: a rotina de sexta libera e entrega ao executor do mLabs.
Urgente é adicional: nunca altera nem substitui o que já está programado. A marca "urgente" só muda por pedido de alteração.

## Como cada caso é executado

| | a) URGENTE | b) DATA PRÓXIMA | c) SEMANA SEGUINTE |
|---|---|---|---|
| Marca na peça | `pecas/<id>.urgente = true`, `data` = hoje | sem `urgente`, data até o domingo da semana atual | sem `urgente`, data a partir da segunda seguinte |
| Ao clicar "Pode postar" | mLabs publica agora, IG e FB | mLabs agenda na data e hora da peça, na hora do clique | `fluxo/<id>.fila`; a rotina de sexta libera e entrega |
| Quem executa | thread executor do mLabs do cliente, pela fila (FILA.md) | thread executor do mLabs do cliente | rotina de sexta (FILA.md) + thread executor do mLabs |

Quem pede "para hoje", "urgente" ou "publicar agora" (em qualquer thread, chat ou na Central) gera peça com `urgente = true`. Não existe outro botão nem outro caminho.

Ao agendar ou publicar, o executor grava em `fluxo/<id>.plat` de cada rede `{st:"externo", quando, rev, aut, ext:{plataforma:"mlabs", id}}` e o evento "agendado".

## Regras comuns
1. Toda peça nova (post ou carrossel) entra na Central da Cunha Law em `pecas/<id>` + `fluxo/<id>`, status "proposta", com slides, legenda, hashtags e fontes oficiais. Reels nunca: são do Deilson.
2. Aprovar NÃO publica nem agenda. Só o "Pode postar" do Deilson, na Central, autoriza (`fluxo/<id>.aut`).
3. Nenhuma thread, rotina ou skill aprova, dá "Pode postar", agenda ou publica por conta própria.
4. Post e carrossel vão sempre para Instagram E Facebook.
5. Pedido de alteração vai para `fluxo/<id>.alt` e para a fila (ALTERACOES.md). Urgente com alteração: o executor trata primeiro, mantém `urgente = true`, e a peça volta para aprovação.
6. Quem decide o que entregar ao mLabs é o script `fluxo_worker.py` (FILA.md); quem agenda ou publica no mLabs é o thread executor do cliente.
7. Horário da peça = Orlando; a Central converte para Brasília. Confira o dia da semana no calendário antes de dar data.
8. Status e aprovação vivem só na Central.

## Gatilho e falhas (Deilson, 21/10/2026)

- Não existe rotina de hora em hora. "Pode postar" de peça da semana atual (até domingo) é a ordem: a Central avisa o thread executor do mLabs do cliente, que agenda na hora. Semana seguinte: rodada de sexta. O que já está agendado fica como está.
- Tentar até agendar: falha temporária no mLabs repete. Falha que repetir não resolve vira "FALHA NO AGENDAMENTO" na Central E aviso imediato ao Deilson (peça, data/hora, motivo, o que fazer), pela skill aviso-urgente.
