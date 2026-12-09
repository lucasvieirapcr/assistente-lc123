# Assistente LC 123

API que responde dúvidas sobre a Lei Complementar 123/2006 (MEI e Simples Nacional) usando o texto da lei. Toda resposta cita o artigo; quando a lei não responde, a API recusa.

Python, FastAPI, LangGraph, BM25 + embeddings, Ollama ou Azure OpenAI, Docker.

## Como funciona

1. A pergunta é reescrita com um glossário (linguagem do dia a dia para termos da lei).
2. A busca junta BM25 e embeddings (RRF) sobre 127 trechos da lei.
3. Se a similaridade fica abaixo de 0,48, a pergunta é recusada.
4. O LLM responde só com os trechos encontrados e cita cada um.

## Resultados

20 perguntas da lei e 6 fora do assunto ([detalhes](avaliacao/resultados.md)), com `qwen2.5:3b` e `bge-m3` rodando local.

| Busca | Artigo certo no top 3 |
|---|---:|
| BM25 | 60% |
| Semântica | 95% |
| Híbrida | 100% |

Citações válidas: 95%. Perguntas fora do assunto recusadas: 100%. Tempo mediano: 24 s sem GPU.

## Rodar

```bash
ollama pull qwen2.5:3b && ollama pull bge-m3
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.api:app --reload
```

API em http://localhost:8000/docs e painel em http://localhost:8000/painel. Também roda com `docker compose up --build`.

```bash
pytest -q
python -m avaliacao.avaliar --llm
```

Não substitui a orientação de um contador.
