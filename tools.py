import os
from langchain.tools import tool

@tool
def verificar_provas(diretorio_base: str) -> dict:
    """
    Percorre a pasta data e verifica se cada subpasta (prova)
    contém algum arquivo .c.
    Retorna um dicionário {nome_pasta: True/False}
    """
    resultado = {}

    for pasta in os.listdir(diretorio_base):
        caminho_pasta = os.path.join(diretorio_base, pasta)

        if os.path.isdir(caminho_pasta):
            encontrou_c = False

            for root, dirs, files in os.walk(caminho_pasta):
                for file in files:
                    if file.endswith(".c"):
                        encontrou_c = True
                        break

                if encontrou_c:
                    break

            resultado[pasta] = encontrou_c

    return resultado

from pipeline import executar_pipeline  # criaremos esse arquivo

@tool
def processar_prova(tipo_prompt: str) -> str:
    """
    Processa a prova usando o tipo de prompt indicado:
    - 'padrao'
    - 'alternativo'
    """

    if tipo_prompt == "alternativo":
        executar_pipeline("alternativo")
    else:
        executar_pipeline("padrao")

    return "Prova processada com sucesso."