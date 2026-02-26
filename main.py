import importlib

from dotenv import load_dotenv
from langchain.agents import create_tool_calling_agent, AgentExecutor
from llm_compat import load_chat_openai_class


def _load_chat_prompt_template():
    try:
        return importlib.import_module("langchain.prompts").ChatPromptTemplate
    except ModuleNotFoundError:
        return importlib.import_module("langchain_core.prompts").ChatPromptTemplate


ChatPromptTemplate = _load_chat_prompt_template()
ChatOpenAI = load_chat_openai_class()

from tools import verificar_provas, processar_prova

load_dotenv()

llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0
)

tools = [verificar_provas, processar_prova]

prompt = ChatPromptTemplate.from_messages(
    [
        ("system",
         "Você é um agente orquestrador.\n"
         "1. Primeiro use verificar_provas para verificar se há arquivo .c.\n"
         "2. Se houver .c, use processar_prova com argumento 'alternativo'.\n"
         "3. Caso contrário, use processar_prova com argumento 'padrao'."),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}")
    ]
)

agent = create_tool_calling_agent(
    llm=llm,
    tools=tools,
    prompt=prompt
)

agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True
)

if __name__ == "__main__":

    # PASSO 1 — chamar explicitamente verificar_provas
    resultado_verificacao = agent_executor.invoke(
        {"input": "Use verificar_provas na pasta data"}
    )

    print("\nResultado verificação:")
    print(resultado_verificacao["output"])

    # PASSO 2 — forçar chamada da tool processar_prova
    if "True" in resultado_verificacao["output"]:
        print("\nProcessando com prompt alternativo...")
        resultado_final = agent_executor.invoke(
            {"input": "Use processar_prova com argumento alternativo"}
        )
    else:
        print("\nProcessando com prompt padrão...")
        resultado_final = agent_executor.invoke(
            {"input": "Use processar_prova com argumento padrao"}
        )

    print("\nResultado final:")
    print(resultado_final["output"])