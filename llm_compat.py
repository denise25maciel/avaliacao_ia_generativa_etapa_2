import importlib


def load_chat_openai_class():
    tentativas = [
        ("langchain_openai", "ChatOpenAI"),
        ("langchain.chat_models", "ChatOpenAI"),
        ("langchain_community.chat_models", "ChatOpenAI"),
    ]

    for modulo, simbolo in tentativas:
        try:
            return getattr(importlib.import_module(modulo), simbolo)
        except ModuleNotFoundError:
            continue
        except AttributeError:
            continue

    raise ModuleNotFoundError(
        "Não foi possível localizar ChatOpenAI nas bibliotecas instaladas. "
        "Instale uma das opções compatíveis: langchain-openai, langchain (legado) "
        "ou langchain-community."
    )
