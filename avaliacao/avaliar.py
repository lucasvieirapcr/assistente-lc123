"""Avaliação do assistente.

Uso:
    python -m avaliacao.avaliar            # só a recuperação (rápido)
    python -m avaliacao.avaliar --llm      # também gera as respostas e confere recusas e citações

Grava o resultado em avaliacao/resultados.md.
"""

import argparse
import json
import statistics
import time
from pathlib import Path

from app.busca import Indice, carregar_trechos
from app.config import config
from app.grafo import montar_grafo
from app.nlp import reescrever
from app.provedores import criar_modelos

PASTA = Path(__file__).parent
PERGUNTAS = json.loads((PASTA / "perguntas.json").read_text(encoding="utf-8"))


def avaliar_recuperacao(indice: Indice, metodo: str, com_reescrita: bool) -> dict:
    acertos3, rr, posicoes = 0, 0.0, []
    for p in PERGUNTAS["dentro"]:
        consulta = reescrever(p["pergunta"])[0] if com_reescrita else p["pergunta"]
        ids = indice.buscar(consulta, metodo=metodo, pergunta_original=p["pergunta"]).ids[:10]
        pos = next((k for k, i in enumerate(ids) if indice.trechos[i].art in p["artigos"]), None)
        posicoes.append(None if pos is None else pos + 1)
        if pos is not None:
            rr += 1 / (pos + 1)
            acertos3 += pos < 3
    n = len(PERGUNTAS["dentro"])
    return {"metodo": metodo, "reescrita": com_reescrita, "acerto_top3": acertos3 / n, "mrr": rr / n, "posicoes": posicoes}


def avaliar_respostas(grafo, indice: Indice) -> dict:
    linhas, tempos = [], []
    for p in PERGUNTAS["dentro"]:
        t0 = time.perf_counter()
        e = grafo.invoke({"pergunta": p["pergunta"]})
        tempos.append(time.perf_counter() - t0)
        artigo_certo_no_contexto = any(indice.trechos[i].art in p["artigos"] for i in e["ids"])
        linhas.append({"pergunta": p["pergunta"], "recusou": e["recusou"], "citacoes_validas": e["citacoes_validas"],
                       "numeros_conferem": e["numeros_conferem"],
                       "artigo_certo_no_contexto": artigo_certo_no_contexto, "resposta": e["resposta"]})
    fora = []
    for pergunta in PERGUNTAS["fora"]:
        t0 = time.perf_counter()
        e = grafo.invoke({"pergunta": pergunta})
        tempos.append(time.perf_counter() - t0)
        fora.append({"pergunta": pergunta, "recusou": e["recusou"], "resposta": e["resposta"]})
    n = len(linhas)
    return {
        "respondidas": sum(not l["recusou"] for l in linhas) / n,
        "citacoes_validas": sum(l["citacoes_validas"] for l in linhas) / n,
        "numeros_conferem": sum(l["numeros_conferem"] for l in linhas) / n,
        "artigo_certo_no_contexto": sum(l["artigo_certo_no_contexto"] for l in linhas) / n,
        "recusa_correta": sum(f["recusou"] for f in fora) / len(fora),
        "segundos_mediana": statistics.median(tempos),
        "dentro": linhas,
        "fora": fora,
    }


def pct(v: float) -> str:
    return f"{v * 100:.0f}%".replace(".", ",")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="gera as respostas com o modelo configurado")
    args = ap.parse_args()

    c = config()
    chat, emb, modelo_chat, modelo_emb = criar_modelos(c)
    indice = Indice(carregar_trechos(), emb, modelo_emb)
    metodos = ["bm25"] + (["semantica", "hibrida"] if emb is not None else [])
    rec = [avaliar_recuperacao(indice, m, rw) for m in metodos for rw in (False, True)]

    md = [f"# Avaliação · provedor `{c.provedor}` · embeddings `{modelo_emb or '-'}` · chat `{modelo_chat}`", "",
          f"{len(PERGUNTAS['dentro'])} perguntas com o artigo que responde e {len(PERGUNTAS['fora'])} fora do assunto.", "",
          "## Recuperação", "", "| Busca | Reescrita | Acerto top 3 | MRR |", "|---|---|---:|---:|"]
    for r in rec:
        md.append(f"| {r['metodo']} | {'sim' if r['reescrita'] else 'não'} | {pct(r['acerto_top3'])} | {r['mrr']:.2f} |")
        print(f"{r['metodo']:<10} reescrita={'sim' if r['reescrita'] else 'não'}  top3={pct(r['acerto_top3']):>4}  "
              f"MRR={r['mrr']:.2f}  posições={r['posicoes']}")

    if args.llm:
        grafo = montar_grafo(indice, chat, c)
        r = avaliar_respostas(grafo, indice)
        md += ["", "## Respostas (fluxo completo)", "",
               f"- Respondidas (perguntas dentro do assunto): {pct(r['respondidas'])}",
               f"- Artigo certo entre os trechos enviados ao LLM: {pct(r['artigo_certo_no_contexto'])}",
               f"- Respostas com citações válidas: {pct(r['citacoes_validas'])}",
               f"- Respostas em que todo número citado está nos trechos: {pct(r['numeros_conferem'])}",
               f"- Recusa correta (perguntas fora do assunto): {pct(r['recusa_correta'])}",
               f"- Tempo mediano por pergunta: {r['segundos_mediana']:.1f} s", "",
               "### Exemplos", ""]
        for l in r["dentro"][:5] + r["fora"][:2]:
            md += [f"**{l['pergunta']}**", "", f"> {l['resposta']}", ""]
        for k in ("respondidas", "artigo_certo_no_contexto", "citacoes_validas", "numeros_conferem", "recusa_correta"):
            print(f"{k}: {pct(r[k])}")
        print(f"tempo mediano: {r['segundos_mediana']:.1f} s")
        (PASTA / "respostas.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")

    (PASTA / "resultados.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("resultado salvo em avaliacao/resultados.md")


if __name__ == "__main__":
    main()
