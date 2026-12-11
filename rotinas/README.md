# Rotinas das Centrais (Marcelão e Cunha Law)

Código e instruções das rotinas do claude.ai que levam o que foi aprovado e autorizado ("Pode postar") nas Centrais
para o mLabs, a única plataforma de postagem (Deilson, 11/12/2026). Quem agenda no mLabs é o thread executor de cada cliente;
a fila decide o que entregar, confere se saiu e limpa exclusões.

- `FLUXO.md` — regra única urgente x agendado (vale para toda thread, rotina e skill).
- `fluxo_worker.py` — lógica determinística (não guarda credenciais e não fala com o mLabs).
- `test_fluxo.py` — cenários: `python3 rotinas/test_fluxo.py`.
- `mlabs_put.py` — envio de uma imagem para o endereço de upload que o mLabs devolve.
- `FILA.md`, `ALTERACOES.md`, `SEMANAL.md` — instruções lidas por cada rotina.
- Os endereços das Centrais e dos threads executores ficam só no texto das rotinas, não neste repositório público.
