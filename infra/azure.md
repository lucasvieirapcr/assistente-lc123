# Publicar no Azure (Azure OpenAI + Azure Container Apps)

Roteiro para colocar a API no ar. Os comandos usam a [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli).
Troque os valores em `MAIÚSCULAS`. Preços e regras da conta gratuita mudam: confira no portal antes de criar recursos.

## 1. Azure OpenAI: o modelo de linguagem e o de embeddings

1. No portal do Azure, crie um recurso **Azure OpenAI** numa região que ofereça os modelos (por exemplo, `eastus2`).
2. No Azure AI Foundry, faça o deploy de dois modelos:
   - chat: `gpt-4o-mini` (nome do deployment: `gpt-4o-mini`)
   - embeddings: `text-embedding-3-small` (nome do deployment: `text-embedding-3-small`)
3. Anote o **endpoint** e a **chave** do recurso. A chave nunca vai para o GitHub.

Teste local com o Azure antes de publicar: preencha o `.env` com `PROVEDOR=azure` e os dados acima, e rode
`python -m avaliacao.avaliar --llm` para comparar com o resultado do modelo local.

## 2. Imagem Docker no Azure Container Registry

```bash
az login
az group create -n rg-assistente-lc123 -l eastus2
az acr create -g rg-assistente-lc123 -n NOMEDOREGISTRO --sku Basic
az acr build -r NOMEDOREGISTRO -t assistente-lc123:1.0 .
```

`az acr build` constrói a imagem na nuvem a partir do `Dockerfile`, sem precisar enviar nada pelo Docker local.

## 3. API no Azure Container Apps

```bash
az containerapp env create -n env-assistente -g rg-assistente-lc123 -l eastus2

az containerapp create -n assistente-lc123 -g rg-assistente-lc123 \
  --environment env-assistente \
  --image NOMEDOREGISTRO.azurecr.io/assistente-lc123:1.0 \
  --registry-server NOMEDOREGISTRO.azurecr.io --registry-identity system \
  --target-port 8000 --ingress external \
  --min-replicas 0 --max-replicas 1 \
  --secrets openai-key=CHAVE_DO_AZURE_OPENAI \
  --env-vars PROVEDOR=azure \
             AZURE_OPENAI_ENDPOINT=https://SEU-RECURSO.openai.azure.com \
             AZURE_OPENAI_API_KEY=secretref:openai-key \
             AZURE_DEPLOYMENT_CHAT=gpt-4o-mini \
             AZURE_DEPLOYMENT_EMBEDDINGS=text-embedding-3-small \
             ORIGENS_PERMITIDAS=https://lvportfolio.lovable.app
```

- `--min-replicas 0` desliga o container quando ninguém usa, o que mantém o custo perto de zero. A primeira pergunta depois
  de um tempo parado demora alguns segundos a mais.
- A chave fica como **secret** do Container App, nunca como texto nas variáveis.
- O endereço público aparece em `az containerapp show -n assistente-lc123 -g rg-assistente-lc123 --query properties.configuration.ingress.fqdn`.

## 4. Conferir

```bash
curl https://ENDERECO/saude
curl -X POST https://ENDERECO/perguntar -H "Content-Type: application/json" -d '{"pergunta":"MEI pode contratar funcionário?"}'
```

E abra `https://ENDERECO/painel` para ver o monitoramento.

## Limitações conhecidas

- O banco de métricas é um SQLite dentro do container: ele zera quando o container é recriado. Para guardar o histórico,
  o próximo passo é montar um Azure Files em `/dados` ou trocar por um banco gerenciado.
- O limite de perguntas por minuto fica em memória, por réplica.
