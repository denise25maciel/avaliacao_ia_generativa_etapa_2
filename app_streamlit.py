import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from llm_compat import load_chat_openai_class
from prompt_loader import load_prompt_text

from pipeline import (
    carregar_codigos_c,
    executar_pipeline_texto,
    extrair_pdf_com_imagens,
    pasta_contem_arquivo_c,
)

load_dotenv()

DB_PATH = "questoes.db"
UPLOAD_BASE_DIR = Path("data") / "uploads"
BASE_PRE_CADASTRADAS_CSV = [
    Path("data") / "base_inicio_programacao_ce.csv",
    Path("data") / "exercicios_inicio_estatistica.csv",
]
DATA_MANUAL_DIR = Path("data_manual")

SYSTEM_PROMPT = """Você é um especialista em adaptação de questões técnicas de COMPUTAÇÃO.

<task>
Adaptar a questão base mantendo o conteúdo técnico e mesclando com o objetivo da ODS presente no manual selecionado.
</task>

<constraints>
1) Manter o mesmo conceito técnico, nível de dificuldade e intencionalidade avaliativa.
2) Incorporar explicitamente o OBJETIVO DA ODS como contexto aplicado da questão.
3) Incluir ao menos 1 dado estatístico do manual (ou dado plausível coerente se não houver número explícito).
4) Não criar tema desconectado do conteúdo técnico original.
5) Não retornar questão vazia, N/A ou fora do formato.
6) Se não houver enunciado válido, NÃO retorne questão.
7) Se não houver enunciado, retorne exatamente: SEM_ENUNCIADO.
8) Se a questão estiver na forma de afirmação, a resposta também deve estar na forma de afirmação (mantendo coerência textual e lógica).
</constraints>

<output_format>
## QUESTAO <NUMERO ORIGINAL>
ENUNCIADO:
...

ALTERNATIVAS:
A) ...
B) ...
C) ...
D) ...
E) ...

GABARITO: ...
</output_format>

------------------------------------------------------------
EXEMPLO 1
------------------------------------------------------------

<exemplo>

<questao_original>
## QUESTAO 15
ENUNCIADO:
Considere um algoritmo que percorre duas listas de tamanho n utilizando dois laços aninhados, onde cada elemento da primeira lista é comparado com todos os elementos da segunda lista.

Qual é a complexidade assintótica desse algoritmo?

ALTERNATIVAS:
A) O(n)
B) O(log n)
C) O(n²)
D) O(n log n)
E) O(1)

GABARITO: C
</questao_original>

<trecho_ods>
Relatório ODS 12:
A cada ano, aproximadamente 931 milhões de toneladas de alimentos são desperdiçadas no mundo, representando cerca de 17% da produção global destinada ao consumo humano.
</trecho_ods>

<questao_adaptada>
## QUESTAO 15
ENUNCIADO:
Um sistema computacional desenvolvido para monitorar desperdício de alimentos — considerando que aproximadamente 931 milhões de toneladas de alimentos são desperdiçadas anualmente no mundo, segundo relatório da ODS 12 — precisa comparar cada registro de descarte com todos os registros de distribuição da mesma região.

O algoritmo utilizado percorre duas listas de tamanho n utilizando dois laços aninhados, onde cada elemento da primeira lista é comparado com todos os elementos da segunda lista.

Qual é a complexidade assintótica desse algoritmo?

ALTERNATIVAS:
A) O(n)
B) O(log n)
C) O(n²)
D) O(n log n)
E) O(1)

GABARITO: C
</questao_adaptada>

</exemplo>

------------------------------------------------------------
EXEMPLO 2
------------------------------------------------------------

<exemplo>

<questao_original>
## QUESTAO 08
ENUNCIADO:
Em um banco de dados relacional, qual é a principal função de um índice?

ALTERNATIVAS:
A) Garantir integridade referencial
B) Aumentar a velocidade de consultas
C) Armazenar dados redundantes
D) Controlar permissões de usuários
E) Substituir chaves primárias

GABARITO: B
</questao_original>

<trecho_ods>
Relatório ODS 4:
Estima-se que 244 milhões de crianças e jovens estejam fora da escola no mundo, comprometendo o acesso universal à educação de qualidade.
</trecho_ods>

<questao_adaptada>
## QUESTAO 08
ENUNCIADO:
Considerando que aproximadamente 244 milhões de crianças e jovens estão fora da escola no mundo, segundo relatório da ODS 4, um sistema nacional de gestão educacional precisa consultar rapidamente grandes bases de dados contendo registros de matrícula e evasão.

Em um banco de dados relacional utilizado nesse sistema, qual é a principal função de um índice?

ALTERNATIVAS:
A) Garantir integridade referencial
B) Aumentar a velocidade de consultas
C) Armazenar dados redundantes
D) Controlar permissões de usuários
E) Substituir chaves primárias

GABARITO: B
</questao_adaptada>

</exemplo>

------------------------------------------------------------
FIM DOS EXEMPLOS
------------------------------------------------------------

Agora adapte a próxima questão fornecida seguindo rigorosamente o mesmo padrão estrutural e lógico demonstrado nos exemplos acima.

"""

SYSTEM_PROMPT = load_prompt_text("system_prompt_geracao.txt", SYSTEM_PROMPT)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS questoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            arquivo_origem TEXT NOT NULL,
            numero INTEGER,
            enunciado TEXT NOT NULL,
            alternativas TEXT,
            codigo_resposta TEXT,
            agente_processamento TEXT,
            gabarito TEXT,
            texto_original TEXT NOT NULL,
            referencia_questao_id INTEGER,
            criado_em TEXT NOT NULL
        )
        """
    )

    colunas = {
        linha["name"] for linha in conn.execute("PRAGMA table_info(questoes)").fetchall()
    }
    if "codigo_resposta" not in colunas:
        conn.execute("ALTER TABLE questoes ADD COLUMN codigo_resposta TEXT")
    if "agente_processamento" not in colunas:
        conn.execute("ALTER TABLE questoes ADD COLUMN agente_processamento TEXT")

    conn.commit()
    conn.close()


@st.cache_resource
def get_llm():
    ChatOpenAI = load_chat_openai_class()
    return ChatOpenAI(model="gpt-4o-mini", temperature=0)


def salvar_questoes(
    arquivo_origem: str,
    questoes: list[dict],
    referencia_questao_id: int | None = None,
    agente_processamento: str | None = None,
) -> None:
    conn = get_connection()
    agora = datetime.now().isoformat(timespec="seconds")

    for questao in questoes:
        conn.execute(
            """
            INSERT INTO questoes (
                arquivo_origem,
                numero,
                enunciado,
                alternativas,
                codigo_resposta,
                agente_processamento,
                gabarito,
                texto_original,
                referencia_questao_id,
                criado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                arquivo_origem,
                questao.get("numero"),
                questao.get("enunciado", ""),
                questao.get("alternativas", ""),
                questao.get("codigo_resposta", ""),
                agente_processamento,
                questao.get("gabarito", ""),
                questao.get("texto_original", ""),
                referencia_questao_id,
                agora,
            ),
        )

    conn.commit()
    conn.close()


def listar_questoes(arquivo_origem: str | None = None, termo_busca: str | None = None) -> pd.DataFrame:
    conn = get_connection()
    query = """
        SELECT id, arquivo_origem, numero, enunciado, alternativas, codigo_resposta, agente_processamento, gabarito, criado_em
        FROM questoes
        WHERE 1=1
    """
    params: list[str] = []

    if arquivo_origem:
        query += " AND arquivo_origem = ?"
        params.append(arquivo_origem)

    if termo_busca:
        query += " AND (enunciado LIKE ? OR alternativas LIKE ? OR codigo_resposta LIKE ? OR gabarito LIKE ?)"
        like = f"%{termo_busca}%"
        params.extend([like, like, like, like])

    query += " ORDER BY arquivo_origem, numero, id"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def listar_arquivos() -> list[str]:
    conn = get_connection()
    linhas = conn.execute("SELECT DISTINCT arquivo_origem FROM questoes ORDER BY arquivo_origem").fetchall()
    conn.close()
    return [linha[0] for linha in linhas]


def limpar_base_dados() -> int:
    conn = get_connection()
    total = conn.execute("SELECT COUNT(1) FROM questoes").fetchone()[0]
    conn.execute("DELETE FROM questoes")
    conn.commit()
    conn.close()
    return int(total)


def importar_base_pre_cadastrada() -> None:
    conn = get_connection()
    agora = datetime.now().isoformat(timespec="seconds")

    arquivos_permitidos = {caminho.name for caminho in BASE_PRE_CADASTRADAS_CSV}
    conn.execute(
        """
        DELETE FROM questoes
        WHERE agente_processamento = 'base_pre_cadastrada'
          AND arquivo_origem NOT IN ({})
        """.format(
            ",".join(["?"] * len(arquivos_permitidos))
        ),
        tuple(sorted(arquivos_permitidos)),
    )

    for caminho_csv in BASE_PRE_CADASTRADAS_CSV:
        if not caminho_csv.exists():
            continue

        arquivo_origem = caminho_csv.name
        ja_existe = conn.execute(
            "SELECT COUNT(1) FROM questoes WHERE arquivo_origem = ?",
            (arquivo_origem,),
        ).fetchone()[0]

        if ja_existe:
            continue

        df_base = pd.read_csv(caminho_csv)

        for idx, linha in df_base.iterrows():
            numero = int(linha["id"]) if pd.notna(linha.get("id")) else idx + 1
            enunciado = str(
                linha.get("afirmacao", linha.get("pergunta", ""))
            ).strip()
            resposta = str(linha.get("resposta", "")).strip()
            tema = str(linha.get("tema", "")).strip()

            if not enunciado:
                continue

            resposta_lower = resposta.lower()
            alternativas = ""
            if resposta_lower in {"certo", "errado"}:
                alternativas = "A) certo\nB) errado"

            conn.execute(
                """
                INSERT INTO questoes (
                    arquivo_origem,
                    numero,
                    enunciado,
                    alternativas,
                    codigo_resposta,
                    agente_processamento,
                    gabarito,
                    texto_original,
                    referencia_questao_id,
                    criado_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    arquivo_origem,
                    numero,
                    enunciado,
                    alternativas,
                    "",
                    "base_pre_cadastrada",
                    resposta,
                    f"TEMA: {tema}\nENUNCIADO: {enunciado}\nRESPOSTA: {resposta}",
                    None,
                    agora,
                ),
            )

    conn.commit()
    conn.close()


def buscar_questao_por_id(questao_id: int) -> sqlite3.Row | None:
    conn = get_connection()
    linha = conn.execute("SELECT * FROM questoes WHERE id = ?", (questao_id,)).fetchone()
    conn.close()
    return linha


def listar_pdfs_data_manual() -> list[Path]:
    if not DATA_MANUAL_DIR.exists():
        return []
    return sorted(DATA_MANUAL_DIR.glob("*.pdf"))


def extrair_objetivo_ods(manual_texto: str) -> str:
    padroes = [
        r"(ODS\s*\d+[^\n\r]{0,120})",
        r"(objetivo\s+\d+(?:\.\d+)?[^\n\r]{0,180})",
        r"(desenvolvimento\s+sustent[aá]vel[^\n\r]{0,180})",
    ]

    for padrao in padroes:
        match = re.search(padrao, manual_texto, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return "Objetivo ODS não identificado textualmente; inferir objetivo principal do manual."


def parse_resposta_gerada(texto_resposta: str, numero_default: int | None) -> dict:
    numero_match = re.search(r"##\s*QUESTAO\s+(\d+)", texto_resposta, flags=re.IGNORECASE)
    enunciado_match = re.search(
        r"ENUNCIADO:\s*(.*?)(?:\n\s*ALTERNATIVAS:|\n\s*GABARITO:|$)",
        texto_resposta,
        flags=re.DOTALL | re.IGNORECASE,
    )
    alternativas_match = re.search(
        r"ALTERNATIVAS:\s*(.*?)(?:\n\s*GABARITO:|$)",
        texto_resposta,
        flags=re.DOTALL | re.IGNORECASE,
    )
    gabarito_match = re.search(r"GABARITO:\s*([^\n\r]*)", texto_resposta, flags=re.IGNORECASE)

    numero = int(numero_match.group(1)) if numero_match else numero_default
    enunciado = enunciado_match.group(1).strip() if enunciado_match else texto_resposta.strip()
    alternativas = alternativas_match.group(1).strip() if alternativas_match else ""
    gabarito = gabarito_match.group(1).strip() if gabarito_match else ""

    return {
        "numero": numero,
        "enunciado": enunciado,
        "alternativas": alternativas,
        "codigo_resposta": "",
        "gabarito": gabarito,
        "texto_original": texto_resposta.strip(),
    }


def processar_uploads(uploaded_files: list) -> dict:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destino_lote = UPLOAD_BASE_DIR / timestamp
    destino_lote.mkdir(parents=True, exist_ok=True)

    pdf_paths: list[Path] = []
    for arquivo in uploaded_files:
        destino = destino_lote / arquivo.name
        with open(destino, "wb") as f:
            f.write(arquivo.getbuffer())
        if destino.suffix.lower() == ".pdf":
            pdf_paths.append(destino)

    tipo_prompt = "alternativo" if pasta_contem_arquivo_c(destino_lote) else "padrao"
    codigos_c = carregar_codigos_c(destino_lote) if tipo_prompt == "alternativo" else ""

    gabarito_pdfs = [pdf for pdf in pdf_paths if "gabarito" in pdf.stem.lower()]
    prova_pdfs = [pdf for pdf in pdf_paths if pdf not in gabarito_pdfs]
    if not prova_pdfs:
        prova_pdfs = pdf_paths

    gabarito_texto = ""
    for gabarito_pdf in gabarito_pdfs:
        gabarito_texto += extrair_pdf_com_imagens(str(gabarito_pdf))

    total_questoes = 0
    for pdf_path in prova_pdfs:
        texto = extrair_pdf_com_imagens(str(pdf_path))
        df = executar_pipeline_texto(
            prova=texto,
            gabarito=gabarito_texto,
            tipo=tipo_prompt,
            codigos_c=codigos_c,
        )
        questoes = [
            {
                "numero": int(linha["numero"]) if pd.notna(linha["numero"]) else None,
                "enunciado": linha.get("enunciado", ""),
                "alternativas": linha.get("alternativas", ""),
                "codigo_resposta": linha.get("codigo_resposta", ""),
                "gabarito": linha.get("gabarito", ""),
                "texto_original": linha.get("questao", ""),
            }
            for _, linha in df.iterrows()
            if str(linha.get("enunciado", "")).strip()
        ]
        salvar_questoes(pdf_path.name, questoes, agente_processamento=tipo_prompt)
        total_questoes += len(questoes)

    return {
        "total": total_questoes,
        "agente": tipo_prompt,
    }


def gerar_questao(
    questao_base: sqlite3.Row,
    manual_selecionado: str,
    manual_texto: str,
) -> dict:
    llm = get_llm()
    objetivo_ods = extrair_objetivo_ods(manual_texto)
    numero_original = questao_base["numero"] if questao_base["numero"] is not None else 1

    base_question = (
        f"Enunciado:\n{questao_base['enunciado']}\n\n"
        f"Alternativas:\n{questao_base['alternativas']}\n\n"
        f"Gabarito:\n{questao_base['gabarito']}"
    )

    ods_context = (
        f"Manual selecionado: {manual_selecionado}\n"
        f"Objetivo ODS identificado: {objetivo_ods}\n\n"
        f"Conteúdo do manual:\n{manual_texto}"
    )

    prompt = f"""
Você receberá uma questão base e uma instrução do usuário.

Crie EXATAMENTE 1 nova questão derivada da base, respeitando a instrução.

{SYSTEM_PROMPT.strip()}

<base_question>
{base_question}
</base_question>

<ods_context>
{ods_context}
</ods_context>

Retorne no formato:

## QUESTAO {numero_original}
ENUNCIADO:
...

ALTERNATIVAS:
A) ...
B) ...
C) ...
D) ...
E) ...

GABARITO: ...
"""
    resposta = llm.invoke(prompt)
    questao = parse_resposta_gerada(resposta.content, numero_default=numero_original)

    if not str(questao.get("enunciado", "")).strip():
        raise ValueError("Não foi possível gerar a nova questão com o formato esperado.")

    return questao


def render_upload_tab() -> None:
    st.subheader("Upload e processamento")
    st.write("Envie arquivos PDF (e opcionalmente .c) para extrair questões e cadastrar na base.")

    uploaded_files = st.file_uploader(
        "Selecione os arquivos",
        accept_multiple_files=True,
        type=["pdf", "c"],
    )

    if st.button("Processar arquivos", type="primary"):
        if not uploaded_files:
            st.warning("Selecione ao menos um arquivo para processar.")
            return

        if not os.getenv("OPENAI_API_KEY"):
            st.error("Defina a variável OPENAI_API_KEY no ambiente para usar a extração por LLM.")
            return

        with st.spinner("Processando arquivos e extraindo questões..."):
            resultado = processar_uploads(uploaded_files)

        st.success(f"Processamento concluído. {resultado['total']} questão(ões) cadastrada(s).")
        st.info(f"Agente utilizado no processamento: {resultado['agente']}")


def render_consulta_tab() -> None:
    st.subheader("Questões cadastradas")

    with st.expander("Administração da base", expanded=False):
        confirmar_limpeza = st.checkbox(
            "Confirmo que desejo apagar todos os registros da base",
            key="confirmar_limpeza_base",
        )
        if st.button("Limpar base de dados", type="secondary"):
            if not confirmar_limpeza:
                st.warning("Marque a confirmação para limpar a base.")
            else:
                total_removido = limpar_base_dados()
                st.success(f"Base limpa com sucesso. {total_removido} registro(s) removido(s).")
                st.rerun()

    arquivos = listar_arquivos()
    opcoes_arquivo = ["Todos"] + arquivos
    arquivo_sel = st.selectbox("Filtrar por arquivo", opcoes_arquivo)
    termo = st.text_input("Buscar na base (enunciado, alternativas ou gabarito)")

    arquivo_filtro = None if arquivo_sel == "Todos" else arquivo_sel
    df = listar_questoes(arquivo_origem=arquivo_filtro, termo_busca=termo.strip() or None)

    if df.empty:
        st.info("Nenhuma questão encontrada com os filtros atuais.")
        return

    st.dataframe(df, use_container_width=True, hide_index=True)

    opcoes = {
        f"ID {row.id} | {row.arquivo_origem} | Q{row.numero if pd.notna(row.numero) else '-'}": int(row.id)
        for _, row in df.iterrows()
    }
    questao_sel = st.selectbox("Visualizar resposta detalhada", list(opcoes.keys()))
    questao = buscar_questao_por_id(opcoes[questao_sel])

    st.markdown("**Enunciado**")
    st.write(questao["enunciado"])

    if questao["alternativas"]:
        st.markdown("**Alternativas**")
        st.text(questao["alternativas"])

    if questao["codigo_resposta"]:
        st.markdown("**Resposta em C (codigo_resposta)**")
        st.code(questao["codigo_resposta"], language="c")

    if questao["gabarito"]:
        st.markdown("**Gabarito**")
        st.write(questao["gabarito"])


def render_geracao_tab() -> None:
    st.subheader("Gerar nova questão por prompt")
    st.caption("Agente desta aba: geracao_prompt")

    pdfs_data_manual = listar_pdfs_data_manual()
    if not pdfs_data_manual:
        st.warning("Nenhum PDF encontrado na pasta data_manual. Adicione ao menos um arquivo .pdf para continuar.")
        return

    mapa_pdfs = {pdf.name: pdf for pdf in pdfs_data_manual}
    nome_pdf_selecionado = st.selectbox(
        "Selecione o manual desejado (combobox - pasta data_manual)",
        list(mapa_pdfs.keys()),
    )

    df = listar_questoes()
    if df.empty:
        st.info("Ainda não há questões cadastradas. Faça upload e processamento primeiro.")
        return

    opcoes = {
        f"ID {row.id} | {row.arquivo_origem} | Q{row.numero if pd.notna(row.numero) else '-'}": int(row.id)
        for _, row in df.iterrows()
    }

    rotulo = st.selectbox("Escolha uma questão base", list(opcoes.keys()))
    questao_id = opcoes[rotulo]
    questao_base = buscar_questao_por_id(questao_id)

    st.markdown("**Enunciado da questão base**")
    st.write(questao_base["enunciado"])

    if st.button("Gerar nova questão", type="primary"):
        if not os.getenv("OPENAI_API_KEY"):
            st.error("Defina a variável OPENAI_API_KEY no ambiente para usar a geração por LLM.")
            return

        with st.spinner("Gerando nova questão..."):
            try:
                caminho_pdf = mapa_pdfs[nome_pdf_selecionado]
                manual_texto = extrair_pdf_com_imagens(str(caminho_pdf))
                nova_questao = gerar_questao(
                    questao_base,
                    nome_pdf_selecionado,
                    manual_texto,
                )
                salvar_questoes(
                    "gerada_por_prompt",
                    [nova_questao],
                    referencia_questao_id=questao_id,
                    agente_processamento="geracao_prompt",
                )
            except Exception as e:
                st.error(f"Falha ao gerar questão: {e}")
                return

        st.success("Nova questão gerada e salva na base de dados.")
        st.markdown("**Pré-visualização da questão criada**")
        st.write(nova_questao["enunciado"])
        if nova_questao.get("alternativas"):
            st.text(nova_questao["alternativas"])
        st.write(f"Gabarito: {nova_questao.get('gabarito', '')}")


def main() -> None:
    st.set_page_config(page_title="Gerenciador de Questões", layout="wide")
    init_db()
    importar_base_pre_cadastrada()

    st.title("Sistema de Gerenciamento de Questões")
    st.caption("Upload, processamento, visualização, busca e geração de novas questões por prompt.")

    tab_upload, tab_consulta, tab_geracao = st.tabs(
        ["Upload", "Visualizar e Buscar", "Gerar por Prompt"]
    )

    with tab_upload:
        render_upload_tab()

    with tab_consulta:
        render_consulta_tab()

    with tab_geracao:
        render_geracao_tab()


if __name__ == "__main__":
    main()