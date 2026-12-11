# Fila das Centrais (roda no clique de "Pode postar", em qualquer thread, e na rotina de sexta)

**Regra do Deilson (11/12/2026): toda postagem sai só pelo mLabs, nos três clientes (Marcelão, Cunha Law e MT4).** Nenhuma outra plataforma recebe peça. O que já estava agendado antes desta regra fica como está: não apague, não mova e não recrie nada já agendado.

Você roda sozinho, sem ninguém para responder. Não converse e não pergunte. Fuso de tudo: America/Sao_Paulo.
O endereço de cada Central e o thread executor do mLabs de cada cliente vêm no texto da rotina (não ficam neste repositório). Quem decide o que fazer é o script `rotinas/fluxo_worker.py`: você só executa o que ele mandar. Você não agenda, não publica e não cancela nada no mLabs: quem faz isso é o thread executor do cliente. Nunca mexa em "aprov" ou "aut" a não ser pela liberação de sexta (PASSO 0, no texto da rotina, roda antes do passo 1). Nunca mostre valores de credenciais.

`export CENTRAIS_TMP=/tmp/centrais` e use `D=$CENTRAIS_TMP/dump/<central>` como pasta de trabalho.

**Como rodar o script (regra de autorização, 21/10/2026):** sempre da raiz do repositório posts-claude, um comando por chamada, exatamente `python3 rotinas/fluxo_worker.py <comando> ...`, sem `cd ... &&` nem outro comando junto. É esse formato que a autorização do Deilson em `.claude/settings.json` libera.

**Nada espera rodada (Deilson, 21/10/2026):** quem recebe o Pode postar roda esta fila na hora, até não sobrar entrega. Só a peça da semana seguinte espera a sexta (fluxo.fila).

## Para cada Central (marcelao, depois cunha)

1. **Baixar.** `python3 rotinas/fluxo_worker.py preparar <central> $D`. Depois ArtifactData "list" com a url da Central, collection "fluxo", query {"limit":1000}, out_dir $D; repita para "pecas". Se a leitura falhar, anote no resumo final e passe para a próxima Central.

2. **Arte do Marcelão (antes do plano).** Para cada peça de "pecas" com data entre hoje e hoje+30 cujo `fluxo/<id>.aprov.on` é true e cujo `fluxo/<id>.midia.rev` é diferente de `pecas.rev` (ou 1): se a peça tem arte final (`imgs` ou `img`), baixe esses arquivos com Artifact "read" (url da Central, paths = os caminhos, out_dir $D/arte/<id>) e rode `python3 rotinas/fluxo_worker.py publicar-midia marcelao <rev> <id> <arquivos na ordem>`. Se ok=true, grave em fluxo/<id> (get + update com if_version) `{"midia": <midia do resultado>}`. Sem arte final: pule (a Central mostra "aguardando imagens"). Na Cunha Law não há este passo: a arte não passa pelo GitHub (Deilson, 09/11/2026) e o executor usa a arte da Central.

3. **Plano.** `python3 rotinas/fluxo_worker.py plano <central> $D`.

4. **Marcas.** Para cada item de "marcas": ArtifactData get fluxo/<doc> e update com if_version com o "patch" (conflito = pule). Para cada peça de "entregar", grave também um evento em "eventos", doc_id "rot-<AAAAMMDDHHMMSS>-<4 letras>", data {"item": doc, "acao": "entregue_ao_executor", "det": "mLabs · <redes e horários>", "por": "rotina", "em": <agora ISO Z>}.

5. **Entregar ao executor do mLabs.** Se "mensagem_executor" não estiver vazia, mande-a ao thread executor desta Central (endereço no texto da rotina) pelo conector Claude_Code_Remote: ache a sessão atual do thread (list_thread_sessions ou resolve_project_session com os ids da rotina) e use send_message. Junte ao texto, numa linha: "Agende cada peça no mLabs (perfil do cliente), nas redes e no horário de cada linha, com a legenda e a arte da rev indicada; URGENTE = publicar agora no mLabs. Antes, confira no mLabs se a peça já não está lá (não duplique). Depois grave em fluxo/<id>.plat de cada rede {st:\"externo\", quando, rev, aut, ext:{plataforma:\"mlabs\", id}} + evento \"agendado\"." Se você é o próprio thread executor desse cliente (o clique de Pode postar chegou a você), faça esse agendamento você mesmo, nesta ordem, em vez de mandar mensagem. Se não conseguir falar com o thread, use a skill **aviso-urgente** (título "⚠️ URGENTE – Centrais") e termine com a lista para o Deilson.

6. **Conferir se saiu.** Para cada item de "conferir": mLabs `get_post` (scheduleId = id), só leitura. Publicado → update fluxo/<doc> plat.<rede> com st "concluido" e sync = agora (if_version) + evento "publicado". Falhou → st "falha" com o erro em português simples + skill **aviso-urgente** ("post não foi ao ar"). Ainda agendado: não grave nada.

7. **Cancelar (peça excluída).** Para cada item de "cancelar": mande ao executor, como no passo 5, a linha "CANCELAR no mLabs: <doc> · <título> · <rede> id <id>" e peça para gravar plat.<rede> st "cancelado" depois de conferir. Você não cancela nada.

8. **Limpar (peça excluída sem post no mLabs).** Para cada item de "limpar": Artifact "list" scope "files" da Central → caminhos em $D/publicados.txt; `python3 rotinas/fluxo_worker.py limpar <central> $D <doc> --publicados $D/publicados.txt`; para cada id em "assets", Artifact "delete" (url da Central, path = id); se vier "repo_dir", remova essa pasta do repositório (git rm, commit, push); republique a Central sem os caminhos de "remover_do_artifact" (Artifact "read" e publish com files = {"<caminho>": null, ...}; conflito: leia de novo e repita uma vez); grave excluido.estado = "concluido" (ou "erro" com o motivo) e evento "arquivos_apagados".

9. **Status.** status/rotina: update {"fila_em": <agora ISO Z>}.

10. **Aviso.** Termine com uma mensagem curta e objetiva para o Deilson só se houver "avisos" do plano, falha nova ou executor inalcançável (o que aconteceu, em qual peça, o que fazer). Se tudo correu bem, termine só com "ok".
