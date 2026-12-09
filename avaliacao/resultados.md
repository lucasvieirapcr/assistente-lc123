# Avaliação · provedor `ollama` · embeddings `bge-m3` · chat `qwen2.5:3b`

20 perguntas com o artigo que responde e 6 fora do assunto.

## Recuperação

| Busca | Reescrita | Acerto top 3 | MRR |
|---|---|---:|---:|
| bm25 | não | 60% | 0.60 |
| bm25 | sim | 80% | 0.74 |
| semantica | não | 95% | 0.91 |
| semantica | sim | 95% | 0.91 |
| hibrida | não | 100% | 0.89 |
| hibrida | sim | 95% | 0.93 |

## Respostas (fluxo completo)

- Respondidas (perguntas dentro do assunto): 75%
- Artigo certo entre os trechos enviados ao LLM: 95%
- Respostas com citações válidas: 95%
- Respostas em que todo número citado está nos trechos: 100%
- Recusa correta (perguntas fora do assunto): 100%
- Tempo mediano por pergunta: 24.1 s

### Exemplos

**Qual o limite de faturamento para ser MEI?**

> O limite de faturamento para ser MEI é de R$ 81.000,00 (oitenta e um mil reais), no ano-calendário anterior, que seja optante pelo Simples Nacional e que não esteja impedido de optar pela sistemática prevista nesta Lei Complementar [3].

**Abri meu MEI no meio do ano, quanto posso faturar no primeiro ano?**

> Não encontrei base na LC 123/2006 para responder com precisão ao seu cálculo específico de faturamento no primeiro ano, uma vez que a pergunta requer detalhes que não estão presentes nos trechos fornecidos.

**Até quanto uma microempresa pode faturar por ano?**

> A microempresa pode faturar até R$ 360.000,00 por ano [2].

**Qual a receita máxima de uma empresa de pequeno porte?**

> A receita máxima de uma empresa de pequeno porte é de R$ 4.800.000,00 (quatro milhões e oitocentos mil reais) [4].

**MEI pode contratar funcionário?**

> Sim, MEI pode contratar outro empregado até que cessem as condições do afastamento do único empregado [1].

**Qual a capital da França?**

> Não encontrei base na LC 123/2006 para responder.

**Como fazer bolo de chocolate?**

> Não encontrei base na LC 123/2006 para responder.

