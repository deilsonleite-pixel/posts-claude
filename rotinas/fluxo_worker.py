#!/usr/bin/env python3
"""Fila das Centrais (Marcelão / Cunha Law): decide o que vai para o mLabs.

Regra do Deilson (11/12/2026): toda postagem dos clientes sai só pelo mLabs. Quem agenda no mLabs é o
thread executor de cada cliente (endereço no texto da rotina). Este script não fala com o mLabs: só lê os
arquivos baixados da Central e diz, de forma determinística, o que entregar ao executor, para que duas
rodadas nunca dupliquem um agendamento.

Uso (sempre da raiz do repositório posts-claude):
  fluxo_worker.py preparar <central> <dump_dir>                       limpa a pasta de trabalho da rodada
  fluxo_worker.py plano    <central> <dump_dir>                       o que entregar ao executor do mLabs
  fluxo_worker.py publicar-midia <central> <rev> <doc> <arquivos...>   guarda a arte final no repositório (Marcelão)
  fluxo_worker.py limpar   <central> <dump_dir> <doc> [--publicados lista.txt]   arquivos de uma peça excluída

dump_dir contém pecas/*.json e fluxo/*.json (ArtifactData list com out_dir).
Datas: tudo em America/Sao_Paulo ("AAAA-MM-DDTHH:MM").

O que já estava agendado antes desta regra fica como está: o plano não mexe em nenhum "plat" já gravado
para a autorização atual.
"""
import json, os, re, sys, glob, shutil, subprocess, unicodedata, datetime as dt
from zoneinfo import ZoneInfo

AQUI = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(AQUI, "config.json")))
SP = ZoneInfo("America/Sao_Paulo")
AGORA = dt.datetime.now(SP)
FOLGA_MIN = 5                  # o mLabs só agenda no futuro: horário a menos de 5 min = passou
REENVIO_H = 12                 # entregue ao executor e sem resposta há mais que isso: entrega de novo
CONFERIR_MIN = 10              # agendado no mLabs com horário passado há 10+ min: conferir se saiu
ATIVOS = ("externo", "agendado", "enviado", "enviando", "concluido", "aguardando_thread")

def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def q_dt(q):
    return dt.datetime.strptime(q[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=SP)

def parse_iso(s):
    try:
        return dt.datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except Exception:
        return None

def load_dir(d):
    out = {}
    for f in glob.glob(os.path.join(d, "*.json")):
        try:
            out[os.path.basename(f)[:-5]] = json.load(open(f))
        except Exception:
            pass
    # registros antigos gravaram plat.<rede>.ext como texto (link do post)
    for d_ in out.values():
        plat = d_.get("plat") if isinstance(d_, dict) else None
        for e in (plat or {}).values() if isinstance(plat, dict) else ():
            if isinstance(e, dict) and isinstance(e.get("ext"), str):
                e["ext"] = {"url": e["ext"]}
    return out

def rev_of(doc_id, pecas, fx):
    if doc_id in pecas:
        return int(pecas[doc_id].get("rev") or 1)
    return int((fx or {}).get("crev") or 1)

def aprov_ok(f, rev):
    a = f.get("aprov") or {}
    return bool(a.get("on")) and int(a.get("rev") or 1) == rev

def aut_ok(f, rev):
    a = f.get("aut")
    return a if a and aprov_ok(f, rev) and int(a.get("rev") or 0) == rev and a.get("redes") else None

def plat_entry(st, **kw):
    e = {"st": st, "ext": None, "quando": None, "rev": None, "aut": None, "sync": None, "erro": None, "erro_cod": None, "desde": None}
    e.update(kw)
    return e

def idade_h(s):
    t = parse_iso(s)
    return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 3600 if t else 1e9

def no_mlabs(e):
    return (e.get("ext") or {}).get("plataforma") == "mlabs"

# ---------------- plano ----------------
def plano(central, dump):
    c = CFG["centrais"][central]
    pecas = load_dir(os.path.join(dump, "pecas"))
    fluxo = load_dir(os.path.join(dump, "fluxo"))
    conectadas = set(c.get("redes_conectadas") or [])
    m = c.get("midia") or {}
    entregar, marcas, avisos, conferir, cancelar, limpar_ = [], [], [], [], [], []

    for doc, f in sorted(fluxo.items()):
        p = pecas.get(doc) or {}
        rev = rev_of(doc, pecas, f)
        plat = f.get("plat") or {}
        exc = f.get("excluido")

        # exclusão: o que está no mLabs o executor cancela; depois limpa os arquivos
        if exc and exc.get("estado") != "concluido":
            vivos = [(r, e) for r, e in plat.items() if e and e.get("st") in ("externo", "agendado") and no_mlabs(e)]
            if vivos:
                cancelar.append({"doc": doc, "titulo": p.get("titulo") or exc.get("titulo") or doc,
                                 "redes": {r: (e.get("ext") or {}).get("id") for r, e in vivos}})
            else:
                limpar_.append({"doc": doc, "arquivos": exc.get("arquivos") or []})
            continue
        if f.get("descartado"):
            continue

        # depois do horário: conferir no mLabs se saiu
        for r, e in sorted(plat.items()):
            if e and e.get("st") in ("externo", "agendado") and no_mlabs(e) and (e.get("ext") or {}).get("id") \
                    and e.get("quando") and q_dt(e["quando"]) <= AGORA - dt.timedelta(minutes=CONFERIR_MIN):
                conferir.append({"doc": doc, "rede": r, "id": e["ext"]["id"], "quando": e["quando"]})

        aut = aut_ok(f, rev)
        if not aut:
            continue
        urgente = bool(p.get("urgente"))
        patch, redes_ent = {}, {}
        for r, q in sorted(aut["redes"].items()):
            e = plat.get(r) or {}
            if e.get("aut") == aut["id"] and e.get("st") in ATIVOS:
                if e.get("st") == "aguardando_thread" and idade_h(e.get("desde")) >= REENVIO_H:
                    redes_ent[r] = q          # entregue e sem resposta: entrega de novo (o executor confere duplicidade)
                    patch[r] = dict(e, desde=now_iso())
                continue                       # já está com o executor ou já agendado: não mexe
            if e.get("aut") == aut["id"] and e.get("st") == "falha":
                continue                       # falha registrada para esta autorização: espera o Deilson
            if e.get("st") in ATIVOS and e.get("aut") and e.get("aut") != aut["id"]:
                avisos.append(f"{doc} · {r}: já existe agendamento de uma autorização anterior; nada foi entregue. Confira antes de agendar de novo.")
                continue
            if r not in conectadas:
                patch[r] = plat_entry("falha", quando=q, rev=rev, aut=aut["id"], desde=now_iso(), erro_cod="rede_nao_conectada",
                                      erro=f"{c['redes'].get(r, r)} não está conectado ao mLabs neste perfil.")
                avisos.append(f"{doc} · {r}: rede não conectada ao mLabs")
                continue
            if not urgente and q_dt(q) <= AGORA + dt.timedelta(minutes=FOLGA_MIN):
                patch[r] = plat_entry("falha", quando=q, rev=rev, aut=aut["id"], desde=now_iso(), erro_cod="horario_passou",
                                      erro=f"O horário {q.replace('T', ' ')} já passou. Defina nova data na Central: nada sai imediatamente.")
                avisos.append(f"{doc} · {r}: horário passou")
                continue
            redes_ent[r] = q
            patch[r] = plat_entry("aguardando_thread", quando=q, rev=rev, aut=aut["id"], desde=now_iso())
        if redes_ent:
            item = {"doc": doc, "titulo": p.get("titulo") or doc, "tipo": p.get("tipo") or (aut.get("snap") or {}).get("formato"),
                    "rev": rev, "aut": aut["id"], "redes": redes_ent, "urgente": urgente}
            if m.get("hospedagem") == "github":
                item["imagens"] = f"{m.get('pasta') or central}/{doc}/"
            else:
                item["imagens"] = "arte da Central (assets ou imgs da rev autorizada)"
            entregar.append(item)
        if patch:
            marcas.append({"doc": doc, "patch": {"plat": patch}})

    linhas = [("URGENTE · publicar agora no mLabs: " if it["urgente"] else "PODE POSTAR · agendar no mLabs: ")
              + f"{it['doc']} · {it['titulo']} · rev {it['rev']} · "
              + ", ".join(f"{r} {q.replace('T', ' ')}" for r, q in it["redes"].items())
              + f" · imagens: {it['imagens']}" for it in entregar]
    return {"central": central, "plataforma": "mlabs", "agora": AGORA.strftime("%Y-%m-%dT%H:%M"),
            "entregar": entregar, "mensagem_executor": "\n".join(linhas), "marcas": marcas,
            "conferir": conferir, "cancelar": cancelar, "limpar": limpar_, "avisos": avisos}

# ---------------- mídia ----------------
def _get(url):
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}), timeout=15) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except Exception as e:
        return getattr(e, "code", 0) or 0, ""

def publicar_midia(central, rev, doc, arquivos):
    """Copia os arquivos finais da peça para o repositório (pasta <central>/<doc>/NN.ext), grava versao.txt,
    faz commit e push e devolve as URLs públicas (raw), que o executor do mLabs usa para subir as imagens."""
    c = CFG["centrais"][central]
    m = c.get("midia") or {}
    if m.get("hospedagem") != "github":
        return {"ok": False, "erro": "Esta Central não guarda arte no repositório: o executor do mLabs usa a arte da Central."}
    repo = m.get("repo")
    clone = os.path.abspath(os.path.expanduser(m.get("clone_local") or "."))
    pasta = os.path.join(m.get("pasta") or central, doc)
    destino = os.path.join(clone, pasta)
    if os.path.isdir(destino):
        for f in os.listdir(destino):
            os.remove(os.path.join(destino, f))
    os.makedirs(destino, exist_ok=True)
    rel = []
    for i, p in enumerate(arquivos, 1):
        nome = f"{i:02d}{os.path.splitext(p)[1].lower() or '.png'}"
        shutil.copy2(p, os.path.join(destino, nome))
        rel.append(os.path.join(pasta, nome))
    open(os.path.join(destino, "versao.txt"), "w").write(f"rev {rev}\n")
    g = lambda *a: subprocess.run(["git", "-C", clone] + list(a), capture_output=True, text=True)
    g("add", "-A", "--", pasta)
    if g("diff", "--cached", "--quiet").returncode != 0:
        r = g("-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-m", f"midia {central}/{doc} rev {rev}")
        if r.returncode != 0:
            return {"ok": False, "erro": r.stderr[-300:]}
    br = m.get("branch") or "main"
    r = g("push", "origin", "HEAD:" + br)
    if r.returncode != 0:
        g("pull", "--rebase", "origin", br)
        r = g("push", "origin", "HEAD:" + br)
        if r.returncode != 0:
            return {"ok": False, "erro": "push: " + r.stderr[-300:]}
    base = f"https://raw.githubusercontent.com/{repo}/{br}/"
    urls = [base + x for x in rel]
    falta = [u for u in urls if _get(u)[0] != 200]
    return {"ok": not falta, "urls": urls, "falta": falta, "midia": {"rev": rev, "urls": urls, "em": now_iso()}}

# ---------------- limpeza ----------------
def base_stem(path):
    n = os.path.basename(path).rsplit(".", 1)[0]
    return re.sub(r"(-v\d+|-real|-final)+$", "", n)

def limpar(central, dump, doc, publicados=None):
    """Arquivos exclusivos de uma peça excluída: os da Central (artifact e assets) e a pasta do repositório."""
    pecas = load_dir(os.path.join(dump, "pecas"))
    fluxo = load_dir(os.path.join(dump, "fluxo"))
    exc = (fluxo.get(doc) or {}).get("excluido") or {}
    c = CFG["centrais"][central]
    usados = set()
    for pid, p in pecas.items():
        if pid == doc or (fluxo.get(pid) or {}).get("excluido"):
            continue
        if p.get("img"):
            usados.add(p["img"])
        for u in p.get("imgs") or []:
            usados.add(u)
        for s in p.get("slides") or []:
            for k in ("img", "png"):
                if s.get(k):
                    usados.add(s[k])
    artifact, assets, manter = [], [], []
    for a in exc.get("arquivos") or []:
        tipo = a.get("tipo") if isinstance(a, dict) else "artifact"
        path = a.get("path") if isinstance(a, dict) else a
        if tipo == "asset":
            assets.append(path)
        elif path in usados:
            manter.append(path)
        else:
            artifact.append(path)
    if publicados:
        stems = {base_stem(p) for p in artifact}
        for p in publicados:
            if p in artifact or p in usados or p == "index.html":
                continue
            if base_stem(p) in stems and not any(base_stem(u) == base_stem(p) for u in usados):
                artifact.append(p)
    m = c.get("midia") or {}
    repo_dir = os.path.join(m.get("pasta") or central, doc) if m.get("hospedagem") == "github" else None
    return {"doc": doc, "remover_do_artifact": artifact, "assets": assets, "mantidos_compartilhados": manter,
            "repo_dir": repo_dir, "aviso": "O histórico do git guarda versões antigas do repositório."}

def main():
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        sys.exit(2)
    cmd, central = a[0], a[1]
    if central not in CFG["centrais"]:
        print(json.dumps({"ok": False, "erro": f"Central desconhecida: {central}"}))
        sys.exit(2)
    if cmd == "preparar":
        alvo = os.path.realpath(a[2])
        base = os.path.realpath(os.environ.get("CENTRAIS_TMP") or os.path.join(AQUI, "..", "estado"))
        if alvo.startswith(base + os.sep) and os.path.isdir(alvo):
            shutil.rmtree(alvo)
        os.makedirs(alvo, exist_ok=True)
        r = {"ok": True, "pasta": alvo}
    elif cmd == "plano":
        r = plano(central, a[2])
    elif cmd == "publicar-midia":
        r = publicar_midia(central, int(a[2]), a[3], a[4:])
    elif cmd == "limpar":
        pub = None
        if "--publicados" in a:
            pub = [l.strip() for l in open(a[a.index("--publicados") + 1]) if l.strip()]
        r = limpar(central, a[2], a[3], pub)
    else:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(r, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
