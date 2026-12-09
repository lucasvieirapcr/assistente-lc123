# Assistente LC 123: RAG sobre a lei das micro e pequenas empresas

API que responde dúvidas de pequenos empresários (MEI, Simples Nacional, licitações, fiscalização) com base no texto real
da **Lei Complementar nº 123/2006**, sempre citando o artigo usado e recusando quando a lei não traz a resposta.

**Stack:** Python · FastAPI · LangChain · LangGraph · busca híbrida (BM25 + embeddings) · Ollama (local) ou Azure OpenAI
(produção) · Docker · SQLite para monitoramento · pytest · GitHub Actions.

> Demonstração técnica. As respostas não substituem a orientação de um contador ou advogado.

## Como funciona

```mermaid
flowchart LR
    P[Pergunta] --> R[Reescrever<br/>glossário: linguagem do dia a dia → termos da lei]
    R --> B[Recuperar<br/>BM25 + embeddings, fundidos por RRF]
    B --> D{Tem base na lei?<br/>similaridade ≥ 0,48}
    D -- sim --> G[Gerar<br/>LLM responde só com os trechos e cita cada um]
    D -- não --> X[Recusar]
    G --> M[(Monitoramento<br/>tempo, tokens, citações, recusas)]
    X --> M
```

- **Dados:** 127 trechos da LC 123/2006 (texto atualizado publicado pela Câmara dos Deputados, consultado em 08/12/2026),
  divididos por artigo e parágrafo. Cada parágrafo é indexado com o início do caput do seu artigo (cabeçalho contextual).
- **NLP em português:** normalização, remoção de acentos e palavras vazias e stemming simplificado para o BM25.
- **Busca híbrida:** BM25 acha termos exatos ("art. 18-C", "R$ 81.000"); embeddings acham o sentido ("contratar
  funcionário" ≈ "possua um único empregado"). As duas listas são combinadas por Reciprocal Rank Fusion.
- **Duas travas contra respostas inventadas:** a similaridade semântica recusa perguntas fora do assunto antes de chamar o
  LLM, e o prompt obriga o modelo a usar só os trechos e a recusar quando eles não respondem.
- **Monitoramento:** cada resposta registra tempo, tokens, recusa, fontes e se as citações são válidas (o LLM só pode
  citar trechos que recebeu). O painel em `/painel` mostra tudo isso. Não guardamos IP nem dados de quem pergunta.

## Resultados da avaliação

`avaliacao/perguntas.json` tem 20 perguntas escritas como um empresário perguntaria, cada uma com o artigo que responde,
e 6 perguntas fora do assunto. Resultado completo em [`avaliacao/resultados.md`](avaliacao/resultados.md).

Medido em 08/12/2026, com tudo rodando localmente: embeddings `bge-m3` e LLM `qwen2.5:3b` (3 bilhões de parâmetros,
no processador, via Ollama).

**Busca** (o artigo certo aparece entre os 3 primeiros trechos?)

| Busca | Acerto top 3 | MRR |
|---|---:|---:|
| BM25 (só palavras) | 60% | 0,60 |
| BM25 + reescrita com glossário | 80% | 0,74 |
| Semântica (embeddings) | 95% | 0,91 |
| **Híbrida (BM25 + semântica, RRF)** | **100%** | 0,89 |

**Fluxo completo com o LLM**

| Métrica | Resultado |
|---|---:|
| Artigo certo entre os trechos enviados ao LLM | 95% |
| Perguntas da lei respondidas | 75% |
| Respostas com citação válida | 95% |
| Respostas em que todo número citado existe nos trechos | 100% |
| Perguntas fora do assunto recusadas | 100% |
| Tempo mediano por pergunta (processador, sem GPU) | 24 s |

O que a avaliação ensinou:

- A busca híbrida resolve as perguntas em linguagem do dia a dia ("contratar funcionário") que o BM25 sozinho erra.
- Um modelo pequeno prefere recusar a arriscar: das 5 perguntas recusadas, 4 tinham o artigo certo no contexto. É o erro
  mais seguro para um assunto jurídico. Na primeira versão do prompt ele chegou a inventar passos (procurar órgãos que a
  lei não cita); a regra "não acrescente informação de fora", um exemplo resolvido e a checagem de números eliminaram isso.
- Trocar para um modelo maior no Azure OpenAI (`PROVEDOR=azure`) é só configuração; o mesmo script mede a diferença.

## Rodar localmente

Pré-requisitos: Python 3.12 e [Ollama](https://ollama.com) com os modelos `qwen2.5:3b` e `bge-m3`
(`ollama pull qwen2.5:3b` e `ollama pull bge-m3`).

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env          # Linux/Mac: cp .env.example .env
uvicorn app.api:app --reload
```

- Documentação interativa da API: http://localhost:8000/docs
- Painel de monitoramento: http://localhost:8000/painel

```bash
curl -X POST http://localhost:8000/perguntar -H "Content-Type: application/json" \
     -d "{\"pergunta\": \"MEI pode contratar funcionário?\"}"
```

### Com Docker

```bash
docker compose up --build
```

O container usa o Ollama do seu computador (`host.docker.internal`). Para usar o Azure OpenAI, preencha o `.env` com
`PROVEDOR=azure`.

### Testes e avaliação

```bash
pytest -q                          # roda sem LLM e sem internet (também no GitHub Actions)
python -m avaliacao.avaliar        # métricas de recuperação
python -m avaliacao.avaliar --llm  # fluxo completo: respostas, citações e recusas
```

## Publicar no Azure

Passo a passo em [`infra/azure.md`](infra/azure.md): Azure OpenAI para o modelo, Azure Container Registry para a imagem e
Azure Container Apps para a API, com a chave guardada como secret e o container desligando quando ninguém usa.

## Estrutura

```
app/
  api.py            FastAPI: /perguntar, /saude, /metricas, /painel
  grafo.py          fluxo com LangGraph e o prompt
  busca.py          BM25 + embeddings + RRF e a trava de recusa
  nlp.py            pré-processamento em português e glossário de reescrita
  provedores.py     Ollama ou Azure OpenAI, escolhido por variável de ambiente
  monitoramento.py  registro em SQLite e métricas do painel
  dados/            trechos da LC 123/2006
avaliacao/          perguntas de teste e script de avaliação
tests/              testes automatizados
infra/azure.md      publicação no Azure
```
