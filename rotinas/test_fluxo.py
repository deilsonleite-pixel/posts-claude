#!/usr/bin/env python3
"""Cenários do fluxo, sem internet: python3 rotinas/test_fluxo.py  (sai com erro se algum falhar)."""
import json, os, shutil, subprocess, sys, tempfile, datetime as dt
from zoneinfo import ZoneInfo

W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fluxo_worker.py")
SP = ZoneInfo("America/Sao_Paulo")
FUT = (dt.datetime.now(SP) + dt.timedelta(days=5)).strftime("%Y-%m-%dT12:00")
PAST = (dt.datetime.now(SP) - dt.timedelta(days=1)).strftime("%Y-%m-%dT12:00")
NOW = dt.datetime.now(dt.timezone.utc)
iso = lambda d: d.isoformat().replace("+00:00", "Z")
falhas = []

def roda(central, fluxo, pecas=None):
    d = tempfile.mkdtemp()
    os.makedirs(d + "/fluxo"); os.makedirs(d + "/pecas")
    for k, v in fluxo.items():
        json.dump(v, open(f"{d}/fluxo/{k}.json", "w"))
    for k, v in (pecas or {}).items():
        json.dump(v, open(f"{d}/pecas/{k}.json", "w"))
    r = json.loads(subprocess.check_output(["python3", W, "plano", central, d]))
    shutil.rmtree(d)
    return r

def aut(redes=("instagram", "facebook"), q=FUT, aid="A1", rev=1):
    return {"id": aid, "rev": rev, "redes": {r: q for r in redes}, "por": "u", "em": iso(NOW), "snap": {"formato": "post"}}

def doc(a, plat=None, **kw):
    f = {"aprov": {"on": True, "rev": 1}, "aut": a, "plat": plat or {}}
    f.update(kw)
    return f

def ok(nome, cond, r):
    if not cond:
        falhas.append(nome)
        print("FALHOU:", nome, json.dumps(r, ensure_ascii=False)[:600])
    else:
        print("ok:", nome)

P = {"x": {"rev": 1, "titulo": "Peça X", "tipo": "post"}}

for central in ("marcelao", "cunha"):
    r = roda(central, {"x": doc(aut())}, P)
    ok(f"{central}: Pode postar novo vai para o executor do mLabs", len(r["entregar"]) == 1 and r["plataforma"] == "mlabs"
       and r["marcas"][0]["patch"]["plat"]["instagram"]["st"] == "aguardando_thread", r)
    ok(f"{central}: mensagem ao executor fala em mLabs", "agendar no mLabs" in r["mensagem_executor"], r)

r = roda("marcelao", {"x": doc(aut())}, P)
ok("marcelao: imagens no repositório", r["entregar"][0]["imagens"] == "marcelao/x/", r)
r = roda("cunha", {"x": doc(aut())}, P)
ok("cunha: imagens da Central", "Central" in r["entregar"][0]["imagens"], r)

ext = {"st": "externo", "quando": FUT, "rev": 1, "aut": "A1", "ext": {"plataforma": "mlabs", "id": "123"}}
r = roda("cunha", {"x": doc(aut(), {"instagram": ext, "facebook": ext})}, P)
ok("já agendado no mLabs: nada a fazer", not r["entregar"] and not r["marcas"], r)

antigo = {"st": "agendado", "quando": FUT, "rev": 1, "aut": "A1", "ext": {"id": "999"}}
r = roda("cunha", {"x": doc(aut(), {"instagram": antigo, "facebook": antigo})}, P)
ok("agendamento antigo da mesma autorização fica como está", not r["entregar"] and not r["marcas"], r)

r = roda("cunha", {"x": doc(aut(aid="A2"), {"instagram": antigo})}, P)
ok("agendamento de autorização anterior: aviso, sem entregar aquela rede",
   r["entregar"][0]["redes"].keys() == {"facebook"} and any("autorização anterior" in a for a in r["avisos"]), r)

esp = {"st": "aguardando_thread", "quando": FUT, "rev": 1, "aut": "A1", "desde": iso(NOW)}
r = roda("cunha", {"x": doc(aut(), {"instagram": esp, "facebook": esp})}, P)
ok("já entregue há pouco: não repete", not r["entregar"], r)
velho = dict(esp, desde=iso(NOW - dt.timedelta(hours=13)))
r = roda("cunha", {"x": doc(aut(), {"instagram": velho, "facebook": velho})}, P)
ok("entregue há mais de 12 h sem resposta: entrega de novo", len(r["entregar"]) == 1, r)

r = roda("cunha", {"x": doc(aut(q=PAST))}, P)
ok("horário passou: falha, nada entregue", not r["entregar"] and r["marcas"][0]["patch"]["plat"]["instagram"]["erro_cod"] == "horario_passou", r)
r = roda("cunha", {"x": doc(aut(q=PAST))}, {"x": dict(P["x"], urgente=True)})
ok("urgente: entrega para publicar agora", r["entregar"] and r["entregar"][0]["urgente"] and "URGENTE" in r["mensagem_executor"], r)

r = roda("marcelao", {"x": doc(aut(redes=("instagram", "threads")))}, P)
ok("rede não conectada: falha só nela", r["entregar"][0]["redes"].keys() == {"instagram"}
   and r["marcas"][0]["patch"]["plat"]["threads"]["erro_cod"] == "rede_nao_conectada", r)

r = roda("cunha", {"x": {"aprov": {"on": True, "rev": 1}, "aut": aut(rev=1)}}, {"x": dict(P["x"], rev=2)})
ok("autorização de outra versão: nada", not r["entregar"] and not r["marcas"], r)
r = roda("cunha", {"x": {"aprov": {"on": False, "rev": 1}, "aut": aut()}}, P)
ok("sem aprovação: nada", not r["entregar"], r)

pass_ext = dict(ext, quando=PAST)
r = roda("cunha", {"x": doc(aut(q=PAST), {"instagram": pass_ext})}, P)
ok("horário passou no mLabs: conferir se saiu", r["conferir"] and r["conferir"][0]["id"] == "123", r)

r = roda("cunha", {"x": doc(aut(), {"instagram": ext}, excluido={"estado": "pendente"})}, P)
ok("excluída com post no mLabs: cancelar", r["cancelar"] and r["cancelar"][0]["redes"] == {"instagram": "123"} and not r["entregar"], r)
r = roda("cunha", {"x": doc(aut(), {}, excluido={"estado": "pendente", "arquivos": ["a.png"]})}, P)
ok("excluída sem post: limpar arquivos", r["limpar"] and r["limpar"][0]["doc"] == "x", r)

if falhas:
    print(f"\n{len(falhas)} cenário(s) falharam")
    sys.exit(1)
print("\ntodos os cenários passaram")
