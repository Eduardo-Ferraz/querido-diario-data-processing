"""Compara o separador do DOM/ES, sobre o texto do Apache Tika, com os titulos
impressos em branco sobre a faixa colorida no PDF. Imprime so cidades e contagens."""
import collections, csv, hashlib, io, sys, time, types, urllib.request
import fitz
sys.path.insert(0, ".")
pacote = types.ModuleType("tasks"); pacote.__path__ = ["tasks"]; sys.modules["tasks"] = pacote
util = types.ModuleType("tasks.utils"); exec(open("tasks/utils/territories.py", encoding="utf-8").read(), util.__dict__)
util.get_checksum = lambda s: hashlib.md5(s.encode()).hexdigest(); util.batched = None; sys.modules["tasks.utils"] = util
from segmentation import get_segmenter
UA = {"User-Agent": "Mozilla/5.0"}
def baixa(u, **k): return urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **k.pop("headers", {})}, **k), timeout=180).read()
T = csv.DictReader(io.StringIO(baixa("https://raw.githubusercontent.com/okfn-brasil/querido-diario/main/querido_diario_raspadores/gazette/resources/territories.csv").decode()))
T = [{"id": r["id"], "territory_name": r["name"], "state_code": r["state_code"], "state": ""} for r in T]
import importlib.util
_e = importlib.util.spec_from_file_location("anterior", "medicao/separador_anterior.py"); _m = importlib.util.module_from_spec(_e); _e.loader.exec_module(_m)
A = _m.ESAssociacaoMunicipiosSegmenter(T)
S = get_segmenter("3200000", T); K = S._get_slugs_by_name_key()
nome = {util.get_territory_slug(t["territory_name"], "ES"): t["territory_name"] for t in T if t["state_code"] == "ES" and t["id"] != "3200000"}
tot = collections.Counter(); vistas = set()
for linha in open(f"medicao/{sys.argv[1]}.txt"):
    dia, ident = linha.split()
    pdf = baixa(f"https://ioes.dio.es.gov.br/portal/edicoes/download/{ident}")
    doc = fitz.open(stream=pdf, filetype="pdf")
    velho = "diariomunicipal" in "".join(doc[k].get_text() for k in range(1, min(6, len(doc))))
    gab, aberto = [], velho
    for p in doc:
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = "".join(x["text"] for x in l["spans"]).strip(); s = l["spans"][0]
                if s["color"] != 16777215 or s["size"] <= 9: continue
                if t in ("Prefeituras", "Câmaras"): aberto = True
                elif t == "Entidades Municipais": aberto = False
                elif aberto and S._get_name_key(t) in K: gab.append(nome[K[S._get_name_key(t)]])
    t0 = time.time(); texto = baixa("http://localhost:9998/tika", data=pdf, method="PUT", headers={"Content-Type": "application/pdf", "Accept": "text/plain"}).decode(); tt = time.time() - t0
    todas = texto.splitlines(); vs = S._is_old_layout(todas); L = S._remove_pdf_bookmarks(todas, *([S.RE_SIGNATURE] if vs else [S.RE_ACT_END, S.RE_SIGNATURE])); fora = sum(len(x.strip()) for x in todas[len(L):]); toc = sum(len(x[1].strip()) for x in doc.get_toc()); marcas = [(i, nome[s]) for i, s in (S._find_old_layout_marks(L) if vs else S._find_marks(L)) if s]; ach = [n for _, n in marcas]; seg = S.split_text_by_territory(texto)
    falta = collections.Counter(gab) - collections.Counter(ach); sobra = collections.Counter(ach) - collections.Counter(gab)
    ant = A.split_text_by_territory(texto); mudou = sorted(nome[c] for c in set(ant) | set(seg) if ant.get(c) != seg.get(c)); curto = sum(1 for x in todas if __import__("re").fullmatch(r"(?:.*\s)?Protocolo \d{1,5}", x.strip()))
    tot.update(formato_errado=int(velho != vs), edicoes_diferentes_da_anterior=int(bool(mudou)), protocolos_curtos=curto, edicoes=1, gabarito=len(gab), achou=len(ach), falta=sum(falta.values()), sobra=sum(sobra.values()), mesma_ordem=int(gab == ach)); vistas |= set(ach)
    print(dia, "antigo" if velho else "novo", len(doc), "pag", "gabarito", len(gab), "achou", len(ach), "cidades", len(seg), f"texto coberto {100*sum(map(len, seg.values()))//max(1,len(texto))}%", "MUDOU", mudou, "FALTA", dict(falta), "SOBRA", dict(sobra), "" if gab == ach else "ORDEM DIFERENTE", f"tika {tt:.0f}s cortado do fim {fora} letras, marcadores {toc}", flush=True)
    cheias = [x.strip() for x in L if x.strip()]
    usadas = {i for i, _ in marcas}
    if falta or sobra:
        ind = [i for i, x in enumerate(L) if x.strip()]
        for n, i in enumerate(ind):
            cid = L[i].strip()
            if S._get_name_key(cid) in K and nome[K[S._get_name_key(cid)]] in set(falta) | set(sobra):
                viz = [L[ind[j]].strip() if 0 <= j < len(ind) else "" for j in (n - 2, n - 1, n + 1, n + 2)]
                # so a forma da linha vizinha, sem o conteudo dos atos
                forma = [v if len(v) < 32 and not any(c.isdigit() for c in v) and v.istitle() is False and v[:1].isupper() and v.split()[0] in ("Aviso", "Ata", "Adjudicação", "Dispensa", "Resultado", "Inexigibilidade", "Página", "Prefeitura", "Câmara") else ("Protocolo" if "Protocolo" in v else "cabecalho" if S._is_page_header(v) else v if v in S.KNOWN_ACT_TYPES | S.CITY_SECTIONS | S.OTHER_SECTIONS else f"<{len(v)} letras>") for v in viz]
                print("    ", cid, "marcada" if i in usadas else "NAO marcada", forma)
    time.sleep(1)
print(dict(tot), "cidades vistas", len(vistas))
