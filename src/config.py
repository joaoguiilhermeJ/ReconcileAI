import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def configuracao():
    load_dotenv(ROOT / ".env")
    chave = os.getenv("OPENAI_API_KEY", "").strip()
    modelo = os.getenv("OPENAI_MODEL", "").strip()
    if not chave or not modelo:
        raise ValueError("Copie .env.example para .env e preencha OPENAI_API_KEY e OPENAI_MODEL.")
    try:
        limite = int(os.getenv("MAX_TOOL_CALLS", "15"))
        if limite < 1:
            raise ValueError
    except ValueError:
        raise ValueError("MAX_TOOL_CALLS deve ser um inteiro positivo.") from None
    return chave, modelo, limite
