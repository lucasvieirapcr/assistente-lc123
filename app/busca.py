"""Índice de busca híbrida: BM25 (lexical) + embeddings (semântica), fundidos por Reciprocal Rank Fusion."""

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from langchain_core.embeddings import Embeddings
from rank_bm25 import BM25Okapi

from .nlp import tokens

log = logging.getLogger(__name__)

DADOS = Path(__file__).parent / "dados" / "lc123_trechos.json"
CACHE = Path(__file__).parent.parent / ".cache"


@dataclass
class Trecho:
    ref: str
    art: str
    texto: str


def carregar_trechos() -> list[Trecho]:
    return [Trecho(**t) for t in json.loads(DADOS.read_text(encoding="utf-8"))]


def com_cabecalho(trechos: list[Trecho]) -> list[str]:
    """Cabeçalho contextual: cada parágrafo é indexado junto com o início do caput do seu artigo."""
    caput: dict[str, str] = {}
    for t in trechos:
        caput.setdefault(t.art, " ".join(t.texto.split()[:25]))
    vistos: set[str] = set()
    saida = []
    for t in trechos:
        cab = "" if t.art not in vistos else caput[t.art]
        vistos.add(t.art)
        saida.append(f"{cab} {t.texto}".strip())
    return saida


def rrf(*rankings: list[int], k: int = 60) -> list[int]:
    pontos: dict[int, float] = {}
    for ranking in rankings:
        for pos, i in enumerate(ranking[:50]):
            pontos[i] = pontos.get(i, 0.0) + 1 / (k + pos + 1)
    return sorted(pontos, key=pontos.__getitem__, reverse=True)


@dataclass
class Recuperacao:
    ids: list[int]
    posicao_bm25: dict[int, int]
    posicao_semantica: dict[int, int]
    similaridade_max: float | None


class Indice:
    def __init__(self, trechos: list[Trecho], embeddings: Embeddings | None = None, nome_modelo: str = ""):
        self.trechos = trechos
        textos = com_cabecalho(trechos)
        self.docs = [tokens(t) for t in textos]
        self.bm25 = BM25Okapi(self.docs)
        self.embeddings = embeddings
        self.matriz: np.ndarray | None = None
        if embeddings is not None:
            self.matriz = self._vetores(textos, nome_modelo)

    def _vetores(self, textos: list[str], nome_modelo: str) -> np.ndarray:
        """Calcula os embeddings dos trechos uma vez e guarda em cache (muda se o texto ou o modelo mudar)."""
        chave = hashlib.sha256((nome_modelo + "\n".join(textos)).encode()).hexdigest()[:16]
        arquivo = CACHE / f"emb_{chave}.npy"
        if arquivo.exists():
            return np.load(arquivo)
        log.info("calculando embeddings de %d trechos com %s", len(textos), nome_modelo)
        m = np.array(self.embeddings.embed_documents(textos), dtype=np.float32)
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        CACHE.mkdir(exist_ok=True)
        np.save(arquivo, m)
        return m

    def lexical(self, consulta: str) -> list[int]:
        pontos = self.bm25.get_scores(tokens(consulta))
        return [int(i) for i in np.argsort(-pontos) if pontos[i] > 0]

    def semantica(self, consulta: str) -> tuple[list[int], np.ndarray]:
        q = np.array(self.embeddings.embed_query(consulta), dtype=np.float32)
        sims = self.matriz @ (q / np.linalg.norm(q))
        return [int(i) for i in np.argsort(-sims)], sims

    def buscar(self, consulta: str, metodo: str = "hibrida", pergunta_original: str | None = None) -> Recuperacao:
        lex = self.lexical(consulta)
        sem: list[int] = []
        sim_max = None
        if self.matriz is not None and metodo != "bm25":
            # a semântica usa a pergunta como o usuário escreveu: o modelo de embeddings entende sinônimos sozinho
            sem, sims = self.semantica(pergunta_original or consulta)
            sim_max = float(sims.max())
        if metodo == "bm25" or not sem:
            ids = lex
        elif metodo == "semantica":
            ids = sem
        else:
            ids = rrf(lex, sem)
        return Recuperacao(
            ids=ids,
            posicao_bm25={i: p + 1 for p, i in enumerate(lex)},
            posicao_semantica={i: p + 1 for p, i in enumerate(sem)},
            similaridade_max=sim_max,
        )

    def cobertura(self, consulta: str, ids: list[int], n: int = 3) -> float:
        """Parte dos termos da consulta presentes nos n primeiros trechos (0 a 1)."""
        q = set(tokens(consulta))
        if not q:
            return 0.0
        presentes = {t for i in ids[:n] for t in self.docs[i]}
        return len(q & presentes) / len(q)
