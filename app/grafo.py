"""Fluxo do assistente orquestrado com LangGraph:

    reescrever -> recuperar -> (tem base?) -> gerar
                                          \\-> recusar
"""

import re
import time
from typing import TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph

from .busca import Indice
from .config import Config
from .nlp import reescrever, tokens

PROMPT_SISTEMA = (
    "Você é um assistente que tira dúvidas de pequenos empresários sobre a Lei Complementar 123/2006 "
    "(Estatuto da Microempresa e da Empresa de Pequeno Porte).\n"
    "Regras:\n"
    "1. Use apenas o que está escrito nos trechos. Não acrescente informação de fora, como sites, órgãos ou passos "
    "que os trechos não citam.\n"
    "2. Se algum trecho trata do assunto da pergunta, responda com o que ele diz, mesmo que a resposta seja parcial.\n"
    "3. Comece pela resposta direta e termine cada frase com o número do trecho usado, como [1] ou [2].\n"
    "4. Só se nenhum trecho tiver relação com a pergunta, responda exatamente: "
    "\"Não encontrei base na LC 123/2006 para responder.\"\n"
    "5. Escreva frases completas em linguagem simples, até 4 frases, em português do Brasil. "
    "Nunca responda só com o número do trecho."
)

# Exemplo resolvido (few-shot) com um artigo real que não está no índice: mostra o formato sem vazar resposta.
EXEMPLO_PERGUNTA = (
    "Trechos da lei:\n[1] Art. 70. As microempresas e as empresas de pequeno porte são desobrigadas da realização de "
    "reuniões e assembleias em qualquer das situações previstas na legislação civil, as quais serão substituídas por "
    "deliberação representativa do primeiro número inteiro superior à metade do capital social.\n\n"
    "Pergunta: Minha microempresa precisa fazer assembleia de sócios?"
)
EXEMPLO_RESPOSTA = (
    "Não. A microempresa não precisa fazer reuniões nem assembleias [1]. No lugar delas, vale a decisão dos sócios "
    "que somam mais da metade do capital social [1]."
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", PROMPT_SISTEMA),
        ("human", EXEMPLO_PERGUNTA),
        ("ai", EXEMPLO_RESPOSTA),
        ("human", "Trechos da lei:\n{contexto}\n\nPergunta: {pergunta}"),
    ]
)

RECUSA = "Não encontrei base na LC 123/2006 para responder."


class Estado(TypedDict, total=False):
    pergunta: str
    consulta: str
    termos_extras: list[str]
    ids: list[int]
    posicoes: dict[int, tuple[int | None, int | None]]
    cobertura: float
    similaridade_max: float | None
    recusou: bool
    resposta: str
    citacoes_validas: bool
    numeros_conferem: bool
    tokens_entrada: int
    tokens_saida: int
    ms_busca: float
    ms_llm: float


def numeros_conferem(resposta: str, contexto: str) -> bool:
    """Checagem de fidelidade barata: todo valor, percentual ou prazo citado na resposta precisa existir nos trechos.

    Pega o tipo de erro mais perigoso num assunto como este, que é o modelo inventar um número.
    """
    sem_citacoes = re.sub(r"\[\d+\]", " ", resposta)
    numeros = {n.rstrip(".,") for n in re.findall(r"\d[\d.,]*", sem_citacoes)}
    return all(n in contexto for n in numeros)


def resposta_extrativa(indice: Indice, consulta: str, ids: list[int], max_frases: int = 3) -> str:
    """Sem LLM: escolhe as frases dos trechos que mais compartilham termos com a pergunta."""
    q = set(tokens(consulta))
    frases = []
    for fonte, i in enumerate(ids[:3]):
        for ordem, f in enumerate(re.split(r"(?<=[.;])\s+(?=[A-Z§IVX])", indice.trechos[i].texto)):
            t = tokens(f)
            acertos = {x for x in t if x in q}
            if len(t) >= 4 and acertos:
                frases.append((len(acertos) / len(t) ** 0.5 + (0.05 if fonte == 0 else 0), fonte, ordem, f.strip()))
    escolhidas = sorted(sorted(frases, reverse=True)[:max_frases], key=lambda x: (x[1], x[2]))
    return " ".join(f"{f} [{fonte + 1}]" for _, fonte, _, f in escolhidas) or RECUSA


def montar_grafo(indice: Indice, chat: BaseChatModel | None, c: Config):
    def no_reescrever(e: Estado) -> Estado:
        consulta, extras = reescrever(e["pergunta"])
        return {"consulta": consulta, "termos_extras": extras}

    def no_recuperar(e: Estado) -> Estado:
        t0 = time.perf_counter()
        r = indice.buscar(e["consulta"], pergunta_original=e["pergunta"])
        ids = r.ids[: c.trechos_no_contexto]
        return {
            "ids": ids,
            "posicoes": {i: (r.posicao_bm25.get(i), r.posicao_semantica.get(i)) for i in ids},
            "cobertura": indice.cobertura(e["consulta"], r.ids),
            "similaridade_max": r.similaridade_max,
            "ms_busca": (time.perf_counter() - t0) * 1000,
        }

    def tem_base(e: Estado) -> str:
        if not e["ids"]:
            return "recusar"
        # com embeddings, a similaridade separa bem perguntas do assunto (calibrada em avaliacao/);
        # sem eles, vale a cobertura lexical. Uma segunda trava fica no prompt: o LLM recusa se os trechos não respondem.
        if e["similaridade_max"] is not None:
            return "gerar" if e["similaridade_max"] >= c.similaridade_minima else "recusar"
        return "gerar" if e["cobertura"] >= c.cobertura_minima else "recusar"

    def no_recusar(e: Estado) -> Estado:
        return {"recusou": True, "resposta": RECUSA, "citacoes_validas": True, "numeros_conferem": True, "ms_llm": 0.0}

    def no_gerar(e: Estado) -> Estado:
        if chat is None:
            return {
                "recusou": False,
                "resposta": resposta_extrativa(indice, e["consulta"], e["ids"]),
                "citacoes_validas": True,
                "numeros_conferem": True,
                "ms_llm": 0.0,
            }
        contexto = "\n\n".join(
            f"[{n + 1}] {indice.trechos[i].ref}: {indice.trechos[i].texto}" for n, i in enumerate(e["ids"])
        )
        t0 = time.perf_counter()
        msg = (PROMPT | chat).invoke({"contexto": contexto, "pergunta": e["pergunta"]})
        texto = str(msg.content).strip()
        uso = getattr(msg, "usage_metadata", None) or {}
        citadas = {int(n) for n in re.findall(r"\[(\d+)\]", texto)}
        recusou = RECUSA.lower().rstrip(".") in texto.lower()
        return {
            "recusou": recusou,
            "resposta": texto,
            # monitoramento: toda resposta precisa citar, e só trechos que foram enviados
            "citacoes_validas": recusou or (bool(citadas) and citadas <= set(range(1, len(e["ids"]) + 1))),
            "numeros_conferem": recusou or numeros_conferem(texto, contexto),
            "tokens_entrada": uso.get("input_tokens", 0),
            "tokens_saida": uso.get("output_tokens", 0),
            "ms_llm": (time.perf_counter() - t0) * 1000,
        }

    g = StateGraph(Estado)
    g.add_node("reescrever", no_reescrever)
    g.add_node("recuperar", no_recuperar)
    g.add_node("gerar", no_gerar)
    g.add_node("recusar", no_recusar)
    g.add_edge(START, "reescrever")
    g.add_edge("reescrever", "recuperar")
    g.add_conditional_edges("recuperar", tem_base, {"gerar": "gerar", "recusar": "recusar"})
    g.add_edge("gerar", END)
    g.add_edge("recusar", END)
    return g.compile()
