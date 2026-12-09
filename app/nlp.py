"""Pré-processamento de texto em português: normalização, stopwords, stemming simplificado e reescrita da pergunta."""

import re
import unicodedata

def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


STOPWORDS = {
    sem_acento(p)
    for p in (
        "a o e é de do da dos das em no na nos nas um uma uns umas por para com sem sob que se ao aos à às ou os as "
        "como mais menos já foi ser são ter tem há seu sua seus suas este esta estes estas esse essa isso isto aquele "
        "deste desta destes destas neste nesta pelo pela pelos pelas qual quais quando onde quanto quanta quantos "
        "meu minha meus minhas eu voce você posso pode podem preciso precisa sobre entre até também art lei complementar "
        "caput inciso artigo forma termos disposto hipótese hipotese caso cada nº i ii iii iv v vi vii viii ix x"
    ).split()
}

SUFIXOS = [
    "amentos", "amento", "imentos", "imento", "acoes", "icoes", "acao", "icao", "mente", "idades", "idade",
    "istas", "ista", "aveis", "ivel", "avel", "ados", "adas", "ado", "ada", "ando", "endo",
    "ar", "er", "ir", "os", "as", "es", "is", "s", "o", "a", "e",
]


def radical(p: str) -> str:
    """Stemming simplificado (inspirado no RSLP): corta um sufixo comum mantendo ao menos 4 letras."""
    for s in SUFIXOS:
        if len(p) - len(s) >= 4 and p.endswith(s):
            return p[: -len(s)]
    return p


def tokens(texto: str) -> list[str]:
    t = sem_acento(texto.lower())
    t = re.sub(r"r\$\s?", " ", t)
    return [
        radical(w)
        for w in re.split(r"[^a-z0-9]+", t)
        if len(w) > 1 and w not in STOPWORDS and not re.fullmatch(r"\d{1,2}", w)
    ]


# Linguagem do dia a dia -> termos da lei. Barato e previsível; roda antes da busca.
GLOSSARIO: list[tuple[str, str]] = [
    (r"\bmei\b", "microempreendedor individual"),
    (r"fatur\w*|ganh\w*|receb\w*", "receita bruta"),
    (r"entrar no simples|optar pelo simples", "optar recolher na forma do Simples Nacional"),
    (r"impost\w*", "tributos impostos contribuições"),
    (r"funcion[aá]ri\w*|contrat\w*", "empregado contratação"),
    (r"abri\w*|abertura", "abertura registro inscrição"),
    (r"fech\w*|encerr\w*", "baixa encerramento"),
    (r"cust\w*|taxa\w*|pag(o|ar) para", "custos taxas emolumentos"),
    (r"mult\w*", "auto de infração fiscalização"),
    (r"venc\w*|dia de pagar", "pagos último dia útil mês subsequente"),
    (r"certid\w*|d[ií]vida\w*", "regularidade fiscal"),
    (r"empr[eé]stim\w*|financiament\w*", "crédito"),
    (r"sair|deixar o simples", "exclusão comunicação"),
    (r"meu nome|golpe", "fraude terceiros registro"),
    (r"pequena empresa|pequenos neg[oó]cios|pequeno neg[oó]cio", "microempresas empresas de pequeno porte"),
    (r"expuls\w*|exclu[ií]d\w*", "exclusão de ofício"),
    (r"briga|conflito|disputa", "conciliação mediação arbitragem"),
]


def reescrever(pergunta: str) -> tuple[str, list[str]]:
    p = pergunta.lower()
    extras = [termos for padrao, termos in GLOSSARIO if re.search(padrao, p)]
    return (f"{pergunta} {' '.join(extras)}" if extras else pergunta), extras
