import os
import re
import importlib
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv

from llm_compat import load_chat_openai_class
from prompt_loader import load_prompt_text

load_dotenv()

PASTAS_BASE = ["data"]
PASTA_IMAGENS = "imagens_extraidas"

llm = None


def get_llm():
    global llm
    if llm is None:
        ChatOpenAI = load_chat_openai_class()
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0
        )
    return llm

os.makedirs(PASTA_IMAGENS, exist_ok=True)


# ==============================
# EXTRAÇÃO PDF
# ==============================

def extrair_pdf_com_imagens(caminho_pdf):
    try:
        fitz_module = importlib.import_module("fitz")
    except ModuleNotFoundError:
        try:
            fitz_module = importlib.import_module("pymupdf")
        except ModuleNotFoundError:
            fitz_module = None

    if fitz_module is not None:
        doc = fitz_module.open(caminho_pdf)
        texto_completo = ""

        for num_pagina in range(len(doc)):
            pagina = doc[num_pagina]
            texto_completo += f"\n\n[PAGINA_{num_pagina+1}]\n"
            texto_completo += pagina.get_text()

        return texto_completo

    try:
        pypdf_module = importlib.import_module("pypdf")
        leitor = pypdf_module.PdfReader(caminho_pdf)
        texto_completo = ""
        for indice, pagina in enumerate(leitor.pages, start=1):
            texto_completo += f"\n\n[PAGINA_{indice}]\n"
            texto_completo += pagina.extract_text() or ""
        return texto_completo
    except ModuleNotFoundError:
        raise ModuleNotFoundError(
            "Biblioteca de PDF não encontrada. Instale 'PyMuPDF' ou 'pypdf' no ambiente Python ativo."
        )


def carregar_documentos(pastas_base=None):
    documentos = []

    if pastas_base is None:
        pastas_base = PASTAS_BASE

    for pasta in pastas_base:
        caminho_pasta = Path(pasta)
        if not caminho_pasta.exists():
            continue

        pdfs = list(caminho_pasta.rglob("*.pdf"))

        for pdf_path in pdfs:
            texto_completo = extrair_pdf_com_imagens(str(pdf_path))
            documentos.append({
                "fonte": pdf_path.name,
                "conteudo": texto_completo
            })

    return documentos


def separar_prova_gabarito(documentos):
    prova = ""
    gabarito = ""

    for doc in documentos:
        nome = doc["fonte"].lower()

        if "gabarito" in nome or "_gb" in nome or nome.startswith("gb") or " gb" in nome:
            gabarito += doc["conteudo"]
        else:
            prova += doc["conteudo"]

    return prova, gabarito


def dividir_em_blocos(texto, tamanho_bloco=10000):
    blocos = []
    inicio = 0

    while inicio < len(texto):
        fim = inicio + tamanho_bloco
        blocos.append(texto[inicio:fim])
        inicio = fim

    return blocos


def pasta_contem_arquivo_c(caminho_pasta):
    caminho = Path(caminho_pasta)
    if not caminho.exists():
        return False

    return any(arquivo.suffix.lower() == ".c" for arquivo in caminho.rglob("*.c"))


def carregar_codigos_c(caminho_pasta):
    caminho = Path(caminho_pasta)
    if not caminho.exists():
        return ""

    trechos = []
    for arquivo_c in sorted(caminho.rglob("*.c")):
        try:
            conteudo = arquivo_c.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            conteudo = ""

        trechos.append(
            f"\n[ARQUIVO_C: {arquivo_c.name}]\n"
            f"```c\n{conteudo}\n```"
        )

    return "\n".join(trechos)


# ==============================
# PROMPTS
# ==============================

PROMPT_PADRAO = """
Você receberá:

1) Um TRECHO da prova.
2) O TEXTO COMPLETO do gabarito oficial.

Sua tarefa é extrair TODAS as questões COMPLETAS contidas no trecho da prova.

REGRAS OBRIGATÓRIAS:
- Mantenha EXATAMENTE o número original.
- NÃO renumere.
- NÃO invente questões.
- Se a questão estiver incompleta no trecho recebido, NÃO retorne.
- Preserve marcações de imagem como [IMAGEM: caminho] no enunciado.
- Não altere caminhos de imagem.
- Se o arquivo de origem tiver "GB" no nome, trate esse conteúdo como gabarito e NÃO extraia questões dele

TRATAMENTO DO GABARITO:
- Localize no texto completo do gabarito o número da questão.
- Retorne exatamente um dos formatos:
    - GABARITO: A / B / C / D / E
    - GABARITO: ANULADA
    - GABARITO: DISCURSIVA
    - GABARITO: (vazio) se não encontrado

FORMATO DE SAÍDA (OBRIGATÓRIO):
## QUESTAO <NUMERO ORIGINAL>
ENUNCIADO:
texto

ALTERNATIVAS:
A) ...
B) ...
C) ...
D) ...
E) ...

GABARITO: ...

Trecho da prova:
{bloco}

Texto completo do gabarito:
{gabarito}
"""
PROMPT_ALTERNATIVO= """Você receberá:

1) Um trecho de uma prova.
2) Uma lista de códigos C da mesma pasta.
3) Opcionalmente um texto de gabarito.

Seu objetivo é estruturar as questões e, quando possível, aproveitar os códigos C relacionados.

Para cada questão extraída, retorne no formato:

## QUESTAO <NUMERO ORIGINAL>
ENUNCIADO:
texto completo

ALTERNATIVAS:
Código-fonte completo de cada alternativa, se disponível. Caso contrário, deixe em branco.

CODIGO_RESPOSTA:
conteúdo do .c correspondente, quando existir

GABARITO: A

REGRAS IMPORTANTES:
- Mantenha EXATAMENTE o número original da questão.
- NÃO renumere.
- NÃO crie questões fictícias.
- Se a questão estiver incompleta, NÃO retorne.
- Se não houver alternativas objetivas, deixe ALTERNATIVAS vazio.
- Se não houver gabarito explícito, deixe GABARITO vazio.
- Use CODIGO_RESPOSTA apenas quando houver correspondência plausível com a questão.

Convenção dos arquivos C:
   - O nome do arquivo ".c" corresponde a união da palavra "exercicioL" seguido pelo número da questão.
   - Exemplo: Questão 3 → arquivo "exercicioL3.c"

Trecho da prova:
{bloco}

Texto completo do gabarito:
{gabarito}

Lista de arquivos C disponíveis:
{codigos_c}
"""

PROMPT_PADRAO = load_prompt_text("prompt_padrao_extracao.txt", PROMPT_PADRAO)
PROMPT_ALTERNATIVO = load_prompt_text("prompt_alternativo_extracao_c.txt", PROMPT_ALTERNATIVO)



def estruturar_com_llm_em_lotes(prova, gabarito, template_prompt, codigos_c=""):

    llm_model = get_llm()
    blocos_prova = dividir_em_blocos(prova)
    respostas = []

    for bloco in blocos_prova:

        prompt = template_prompt.format(
            bloco=bloco,
            gabarito=gabarito,
            codigos_c=codigos_c
        )

        resposta = llm_model.invoke(prompt)
        respostas.append(resposta.content)

    return "\n".join(respostas)


def parse_markdown(markdown_text):

    questoes = []

    padrao_titulo = r"##\s*QUEST(?:AO|ÃO)\s+(\d+)"
    blocos = re.split(padrao_titulo, markdown_text, flags=re.IGNORECASE)

    if len(blocos) < 3:
        return pd.DataFrame(questoes)

    pares = zip(blocos[1::2], blocos[2::2])

    for numero, bloco in pares:

        enunciado_match = re.search(
            r"ENUNCIADO:\s*(.*?)(?:\n\s*ALTERNATIVAS:|\n\s*CODIGO_RESPOSTA:|\n\s*GABARITO:|$)",
            bloco,
            flags=re.DOTALL | re.IGNORECASE,
        )
        alternativas_match = re.search(
            r"ALTERNATIVAS:\s*(.*?)(?:\n\s*CODIGO_RESPOSTA:|\n\s*GABARITO:|$)",
            bloco,
            flags=re.DOTALL | re.IGNORECASE,
        )
        codigo_match = re.search(
            r"CODIGO_RESPOSTA:\s*(.*?)(?:\n\s*GABARITO:|$)",
            bloco,
            flags=re.DOTALL | re.IGNORECASE,
        )
        gabarito_match = re.search(r"GABARITO:\s*([^\n]*)", bloco, flags=re.IGNORECASE)

        enunciado = enunciado_match.group(1).strip() if enunciado_match else ""
        if not enunciado:
            continue

        questoes.append({
            "numero": int(numero),
            "enunciado": enunciado,
            "alternativas": alternativas_match.group(1).strip() if alternativas_match else "",
            "codigo_resposta": codigo_match.group(1).strip() if codigo_match else "",
            "gabarito": gabarito_match.group(1).strip() if gabarito_match else "",
            "questao": bloco.strip()
        })

    return pd.DataFrame(questoes)


def executar_pipeline_texto(prova, gabarito="", tipo="padrao", codigos_c=""):
    if tipo == "alternativo":
        prompt = PROMPT_ALTERNATIVO
    else:
        prompt = PROMPT_PADRAO

    markdown = estruturar_com_llm_em_lotes(prova, gabarito, prompt, codigos_c=codigos_c)
    return parse_markdown(markdown)


def executar_pipeline_em_pasta(caminho_pasta, tipo=None, salvar_excel=False, caminho_excel="prova_estruturada.xlsx"):
    documentos = carregar_documentos([caminho_pasta])
    prova, gabarito = separar_prova_gabarito(documentos)

    tipo_escolhido = tipo or ("alternativo" if pasta_contem_arquivo_c(caminho_pasta) else "padrao")
    codigos_c = carregar_codigos_c(caminho_pasta) if tipo_escolhido == "alternativo" else ""

    df = executar_pipeline_texto(prova, gabarito=gabarito, tipo=tipo_escolhido, codigos_c=codigos_c)

    if salvar_excel:
        df.to_excel(caminho_excel, index=False)

    return {
        "tipo": tipo_escolhido,
        "dataframe": df
    }


# ==============================
# FUNÇÃO PRINCIPAL DO PIPELINE
# ==============================

def executar_pipeline(tipo):
    resultado = executar_pipeline_em_pasta(
        caminho_pasta="data",
        tipo=tipo,
        salvar_excel=True,
        caminho_excel="prova_estruturada.xlsx"
    )
    df = resultado["dataframe"]
    print("Quantidade de questões extraídas:", len(df))

    return "Arquivo prova_estruturada.xlsx gerado."