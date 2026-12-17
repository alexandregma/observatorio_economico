"""Configurações lidas de variáveis de ambiente (arquivo .env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://obs_admin:obs_admin_123@localhost:5432/observatorio"
)
DATABASE_URL_LEITOR = os.getenv(
    "DATABASE_URL_LEITOR", "postgresql://agente_leitor:leitor_123@localhost:5432/observatorio"
)

ANOS_HISTORICO = int(os.getenv("ANOS_HISTORICO", "5"))
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()

SQL_DIR = Path(os.getenv("SQL_DIR", Path(__file__).resolve().parents[2] / "sql"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", Path(__file__).resolve().parents[2] / "output"))
