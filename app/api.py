"""API do assistente: POST /perguntar, GET /saude, GET /metricas e o painel em GET /painel."""

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .busca import Indice, carregar_trechos
from .config import config
from .grafo import montar_grafo
from .monitoramento import Monitor
from .provedores import criar_modelos

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("assistente")

estado_app: dict = {}


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    c = config()
    chat, emb, modelo_chat, modelo_emb = criar_modelos(c)
    indice = Indice(carregar_trechos(), emb, modelo_emb)
    estado_app.update(
        indice=indice,
        grafo=montar_grafo(indice, chat, c),
        monitor=Monitor(c.banco_metricas),
        modelo=modelo_chat,
        modelo_embeddings=modelo_emb,
    )
    log.info("pronto: %d trechos, provedor=%s, chat=%s, embeddings=%s", len(indice.trechos), c.provedor, modelo_chat, modelo_emb or "-")
    yield
    estado_app.clear()


app = FastAPI(title="Assistente LC 123/2006", version="1.0.0", lifespan=ciclo_de_vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in config().origens_permitidas.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Limite simples por IP, só em memória (o IP não é gravado em lugar nenhum)
_pedidos: dict[str, deque] = defaultdict(deque)


def checar_limite(ip: str) -> None:
    agora = time.time()
    fila = _pedidos[ip]
    while fila and agora - fila[0] > 60:
        fila.popleft()
    if len(fila) >= config().limite_por_minuto:
        raise HTTPException(status_code=429, detail="Muitas perguntas em pouco tempo. Tente de novo em um minuto.")
    fila.append(agora)


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=3, max_length=300)


class Fonte(BaseModel):
    n: int
    ref: str
    texto: str
    posicao_bm25: int | None
    posicao_semantica: int | None


class Resposta(BaseModel):
    resposta: str
    recusou: bool
    fontes: list[Fonte]
    termos_extras: list[str]
    cobertura: float
    similaridade_max: float | None
    citacoes_validas: bool
    numeros_conferem: bool
    modelo: str
    ms: float


@app.get("/saude")
def saude():
    c = config()
    return {
        "status": "ok",
        "provedor": c.provedor,
        "modelo": estado_app.get("modelo"),
        "embeddings": estado_app.get("modelo_embeddings") or None,
        "trechos": len(estado_app["indice"].trechos),
    }


@app.post("/perguntar", response_model=Resposta)
def perguntar(p: Pergunta, request: Request):
    checar_limite(request.client.host if request.client else "?")
    inicio = time.perf_counter()
    try:
        e = estado_app["grafo"].invoke({"pergunta": p.pergunta.strip()})
    except Exception:
        log.exception("falha ao responder")
        raise HTTPException(status_code=503, detail="O modelo de linguagem não respondeu. Tente de novo.")
    ms = (time.perf_counter() - inicio) * 1000
    indice: Indice = estado_app["indice"]
    fontes = [
        Fonte(
            n=n + 1,
            ref=indice.trechos[i].ref,
            texto=indice.trechos[i].texto,
            posicao_bm25=e["posicoes"][i][0],
            posicao_semantica=e["posicoes"][i][1],
        )
        for n, i in enumerate(e.get("ids", []))
    ]
    estado_app["monitor"].registrar(
        pergunta=p.pergunta, estado=e, ms_total=ms, modelo=estado_app["modelo"], fontes=[f.ref for f in fontes]
    )
    return Resposta(
        resposta=e["resposta"],
        recusou=e["recusou"],
        fontes=fontes,
        termos_extras=e.get("termos_extras", []),
        cobertura=round(e.get("cobertura", 0.0), 3),
        similaridade_max=None if e.get("similaridade_max") is None else round(e["similaridade_max"], 3),
        citacoes_validas=e.get("citacoes_validas", True),
        numeros_conferem=e.get("numeros_conferem", True),
        modelo=estado_app["modelo"],
        ms=round(ms, 1),
    )


@app.get("/metricas")
def metricas():
    return estado_app["monitor"].metricas()


@app.get("/painel", include_in_schema=False)
def painel():
    return FileResponse(Path(__file__).parent / "painel.html")
