# Publicar no Azure

Antes, crie um recurso Azure OpenAI com os deployments `gpt-4o-mini` e `text-embedding-3-small`.

```bash
az login
az group create -n rg-assistente-lc123 -l eastus2
az acr create -g rg-assistente-lc123 -n NOMEDOREGISTRO --sku Basic
az acr build -r NOMEDOREGISTRO -t assistente-lc123:1.0 .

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

O SQLite de métricas zera quando o container é recriado.
