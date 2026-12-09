# Avaliação

Ollama com `bge-m3` e `qwen2.5:3b`. 20 perguntas da lei e 6 fora do assunto.

| Busca | Reescrita | Top 3 | MRR |
|---|---|---:|---:|
| bm25 | não | 60% | 0.60 |
| bm25 | sim | 80% | 0.74 |
| semantica | não | 95% | 0.91 |
| hibrida | não | 100% | 0.89 |
| hibrida | sim | 95% | 0.93 |

| Respostas | |
|---|---:|
| Respondidas | 75% |
| Citações válidas | 95% |
| Números conferem com os trechos | 100% |
| Fora do assunto recusadas | 100% |
| Tempo mediano | 24.1 s |

Exemplos:

- **Qual o limite de faturamento para ser MEI?** R$ 81.000,00 no ano-calendário anterior [3].
- **MEI pode contratar funcionário?** Sim, outro empregado até que cessem as condições do afastamento do único empregado [1].
- **Qual a capital da França?** Não encontrei base na LC 123/2006 para responder.
