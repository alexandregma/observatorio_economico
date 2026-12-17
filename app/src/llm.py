"""Escolhe o modelo de linguagem dos agentes a partir de LLM_MODEL.

Funciona com qualquer provedor suportado pelo LangChain:
google_genai, anthropic, openai, ollama...
Sem LLM_MODEL, o projeto roda só a parte de dados.
"""
import os

from langchain.chat_models import init_chat_model

from . import config


def llm_disponivel() -> bool:
    return bool(config.LLM_MODEL)


def obter_llm(temperatura: float = 0.2):
    if not llm_disponivel():
        raise RuntimeError(
            "Nenhum LLM configurado. Defina LLM_MODEL no arquivo .env "
            "(ex.: google_genai:gemini-2.5-flash) e a chave do provedor."
        )
    extras = {}
    if config.LLM_MODEL.startswith("ollama:") and os.getenv("OLLAMA_BASE_URL"):
        extras["base_url"] = os.getenv("OLLAMA_BASE_URL")
    return init_chat_model(config.LLM_MODEL, temperature=temperatura, **extras)


def texto(resposta) -> str:
    """Extrai o texto de uma resposta do modelo (funciona entre versões do LangChain)."""
    t = getattr(resposta, "text", None)
    if isinstance(t, str):  # LangChain 1.x: propriedade
        return str(t)
    if callable(t):  # versões antigas: método
        return t()
    return str(getattr(resposta, "content", resposta))
