"""Testes que rodam sem LLM e sem internet (provedor = nenhum): busca BM25, trava de recusa e a API."""

import os

os.environ["PROVEDOR"] = "nenhum"
os.environ["BANCO_METRICAS"] = ":memory:"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api import app  # noqa: E402
from app.busca import Indice, carregar_trechos, rrf  # noqa: E402
from app.nlp import radical, reescrever, tokens  # noqa: E402


@pytest.fixture(scope="module")
def indice():
    return Indice(carregar_trechos())


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_tokens_normaliza_e_reduz():
    assert tokens("Contratação de FUNCIONÁRIOS") == ["contrat", "funcionari"]
    assert radical("empresas") == "empres"


def test_reescrita_traduz_linguagem_do_dia_a_dia():
    consulta, extras = reescrever("Quanto posso faturar como MEI?")
    assert "receita bruta" in consulta
    assert "microempreendedor individual" in extras


def test_rrf_premia_quem_aparece_bem_nas_duas_listas():
    assert rrf([1, 2, 3], [3, 1, 2])[0] == 1


def test_bm25_acha_o_artigo_do_empregado_do_mei(indice):
    consulta, _ = reescrever("MEI pode contratar funcionário?")
    ids = indice.buscar(consulta, metodo="bm25").ids
    assert indice.trechos[ids[0]].art == "18-C"


def test_corpus_tem_o_custo_zero_para_abrir_mei(indice):
    assert any("reduzidos a 0 (zero) todos os custos" in t.texto for t in indice.trechos)


def test_saude(cliente):
    r = cliente.get("/saude")
    assert r.status_code == 200
    assert r.json()["trechos"] == 127


def test_pergunta_da_lei_vem_com_fonte(cliente):
    r = cliente.post("/perguntar", json={"pergunta": "O fiscal pode me multar na primeira visita?"})
    corpo = r.json()
    assert r.status_code == 200
    assert not corpo["recusou"]
    assert corpo["fontes"][0]["ref"].startswith("Art. 55")
    assert "[1]" in corpo["resposta"]


def test_pergunta_fora_do_assunto_e_recusada(cliente):
    corpo = cliente.post("/perguntar", json={"pergunta": "Como fazer bolo de chocolate?"}).json()
    assert corpo["recusou"]


def test_pergunta_vazia_e_rejeitada(cliente):
    assert cliente.post("/perguntar", json={"pergunta": ""}).status_code == 422


def test_metricas_registram_as_perguntas(cliente):
    m = cliente.get("/metricas").json()
    assert m["total"] >= 2
    assert 0 < m["taxa_recusa"] < 1


def test_checagem_de_numeros_pega_valor_inventado():
    from app.grafo import numeros_conferem

    contexto = "receita bruta de até R$ 81.000,00 (oitenta e um mil reais)"
    assert numeros_conferem("O limite é R$ 81.000,00 [1].", contexto)
    assert not numeros_conferem("O limite é R$ 130.000,00 [1].", contexto)
