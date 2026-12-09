"""Cria o modelo de chat e o de embeddings conforme o provedor configurado (Ollama local ou Azure OpenAI)."""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from .config import Config


def criar_modelos(c: Config) -> tuple[BaseChatModel | None, Embeddings | None, str, str]:
    """Devolve (chat, embeddings, nome do modelo de chat, nome do modelo de embeddings)."""
    if c.provedor == "ollama":
        from langchain_ollama import ChatOllama, OllamaEmbeddings

        # num_ctx: o padrão do Ollama é curto e cortaria os trechos da lei enviados no prompt
        chat = ChatOllama(model=c.ollama_modelo_chat, base_url=c.ollama_url, temperature=0, num_ctx=8192)
        emb = OllamaEmbeddings(model=c.ollama_modelo_embeddings, base_url=c.ollama_url)
        return chat, emb, c.ollama_modelo_chat, c.ollama_modelo_embeddings

    if c.provedor == "azure":
        from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings

        comum = dict(
            azure_endpoint=c.azure_openai_endpoint,
            api_key=c.azure_openai_api_key,
            api_version=c.azure_openai_api_version,
        )
        chat = AzureChatOpenAI(azure_deployment=c.azure_deployment_chat, temperature=0, **comum)
        emb = AzureOpenAIEmbeddings(azure_deployment=c.azure_deployment_embeddings, **comum)
        return chat, emb, c.azure_deployment_chat, c.azure_deployment_embeddings

    return None, None, "extrativo", ""
