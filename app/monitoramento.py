"""Registro de cada resposta em SQLite e cálculo das métricas do painel.

Por privacidade, não guardamos IP nem identificação do usuário: só a pergunta (cortada), as fontes e as medidas.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS respostas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando REAL NOT NULL,
    pergunta TEXT NOT NULL,
    recusou INTEGER NOT NULL,
    citacoes_validas INTEGER NOT NULL,
    numeros_conferem INTEGER NOT NULL,
    cobertura REAL,
    similaridade_max REAL,
    ms_total REAL,
    ms_busca REAL,
    ms_llm REAL,
    tokens_entrada INTEGER,
    tokens_saida INTEGER,
    modelo TEXT,
    fontes TEXT
)
"""


class Monitor:
    def __init__(self, caminho: str):
        self._trava = threading.Lock()
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(caminho, check_same_thread=False)
        self._db.execute(ESQUEMA)
        self._db.commit()

    def registrar(self, *, pergunta: str, estado: dict, ms_total: float, modelo: str, fontes: list[str]) -> None:
        with self._trava:
            self._db.execute(
                "INSERT INTO respostas (quando, pergunta, recusou, citacoes_validas, numeros_conferem, cobertura, similaridade_max,"
                " ms_total, ms_busca, ms_llm, tokens_entrada, tokens_saida, modelo, fontes)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    time.time(),
                    pergunta[:200],
                    int(estado.get("recusou", False)),
                    int(estado.get("citacoes_validas", True)),
                    int(estado.get("numeros_conferem", True)),
                    estado.get("cobertura"),
                    estado.get("similaridade_max"),
                    ms_total,
                    estado.get("ms_busca"),
                    estado.get("ms_llm"),
                    estado.get("tokens_entrada", 0),
                    estado.get("tokens_saida", 0),
                    modelo,
                    json.dumps(fontes, ensure_ascii=False),
                ),
            )
            self._db.commit()

    def metricas(self, ultimas: int = 20) -> dict:
        with self._trava:
            linhas = self._db.execute(
                "SELECT quando, pergunta, recusou, citacoes_validas, ms_total, ms_llm, tokens_entrada, tokens_saida,"
                " modelo, fontes, numeros_conferem FROM respostas ORDER BY id DESC"
            ).fetchall()
        n = len(linhas)
        if not n:
            return {"total": 0, "ultimas": []}
        tempos = sorted(r[4] for r in linhas)
        percentil = lambda p: tempos[min(n - 1, int(p * n))]  # noqa: E731
        fontes: dict[str, int] = {}
        for r in linhas:
            for f in json.loads(r[9]):
                fontes[f] = fontes.get(f, 0) + 1
        return {
            "total": n,
            "taxa_recusa": sum(r[2] for r in linhas) / n,
            "taxa_citacao_valida": sum(r[3] for r in linhas) / n,
            "taxa_numeros_conferem": sum(r[10] for r in linhas) / n,
            "ms_p50": percentil(0.5),
            "ms_p95": percentil(0.95),
            "tokens_medios": sum((r[6] or 0) + (r[7] or 0) for r in linhas) / n,
            "fontes_mais_usadas": sorted(fontes.items(), key=lambda x: -x[1])[:8],
            "ultimas": [
                {
                    "quando": r[0],
                    "pergunta": r[1],
                    "recusou": bool(r[2]),
                    "citacoes_validas": bool(r[3]),
                    "numeros_conferem": bool(r[10]),
                    "ms_total": round(r[4]),
                    "modelo": r[8],
                }
                for r in linhas[:ultimas]
            ],
        }
