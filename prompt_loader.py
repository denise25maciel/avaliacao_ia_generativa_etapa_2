from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
PROMPT_DIR = BASE_DIR / "prompt"


def load_prompt_text(file_name: str, fallback_text: str) -> str:
    caminho = PROMPT_DIR / file_name
    if caminho.exists():
        return caminho.read_text(encoding="utf-8")
    return fallback_text
