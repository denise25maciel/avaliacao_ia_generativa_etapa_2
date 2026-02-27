
---
# Avaliação IA Generativa - Etapa II 
## 🧠 Etapas Detalhadas

### Passo 1 — Upload
O usuário envia:
- PDF da prova
- (Opcional) arquivos `.c`

Se já estiver na base, o upload não é necessário.

---

### Passo 2 — Agente Orquestrador

Implementado com LangChain.

O agente:

1. Verifica se há arquivos `.c`.
2. Decide qual tipo de prompt utilizar:
   - `padrao` → múltipla escolha/descritiva
   - `alternativo` → questões com código C

Essa decisão é feita por meio de ferramentas (tools), permitindo separação clara de responsabilidades.

---

### Passo 3 — Pipeline de Extração

O pipeline:

- Extrai texto de PDF
- Separa prova e gabarito
- Divide em blocos
- Chama o LLM
- Estrutura saída em Markdown
- Converte para DataFrame
- Armazena em SQLite

---

### Passo 4 — Geração Interdisciplinar com ODS

Usuário seleciona:
- Uma questão base
- Um manual ODS (PDF)

O sistema:

- Extrai automaticamente o objetivo da ODS
- Constrói prompt estruturado com exemplos
- Gera nova questão mantendo:
  - Conceito técnico
  - Nível de dificuldade
  - Estrutura original

---

### Passo 5 — Salvamento

A nova questão é salva na base com:

- Referência da questão original
- Identificação do agente
- Timestamp

---

# 3️⃣ Decisões de Arquitetura

## 🔹 Modelo Utilizado

**GPT-5.2**

### Por que esse modelo?

- Maior confiabilidade na leitura de PDFs
- Melhor interpretação de questões em múltiplos formatos
- Melhor integração entre conteúdo técnico e ODS
- Menor viés
- Projeto não envolve dados confidenciais

---

## 🔹 Parâmetros

- `temperature = 0`

Motivo:
- Prioriza consistência estrutural
- Reduz alucinações
- Garante estabilidade na extração

---

## 🔹 Framework

**LangChain**

Motivos:

- Implementação de agentes
- Uso de tools
- Orquestração condicional
- Escalabilidade futura (ex: RAG)

---

## 🔹 Ferramentas (Tools)

| Tool | Finalidade |
|------|------------|
| `verificar_provas` | Detectar presença de arquivos `.c` |
| `processar_prova` | Executar pipeline com prompt adequado |

Motivo da criação das tools:

O LLM não conseguiu extrair corretamente questões apenas com um único prompt.  
Foi necessário dividir responsabilidades e estruturar o fluxo com agentes.

---

# 4️⃣ Técnicas de Prompting Utilizadas

- Few-Shot Prompting
- Chain-of-Thought (interno)
- Delimitadores estruturados (`<task>`, `<constraints>`, etc.)
- Role Prompting
- Output Structuring (formato forçado)

Essas técnicas aumentaram significativamente a confiabilidade do sistema.

---

# 5️⃣ O que funcionou

- Uso de tags estruturadas
- Exemplos explícitos no system prompt
- Separação clara entre agentes
- Separação do conteúdo da ODS por tema
- Temperature baixa
- Divisão do texto em blocos menores

---

# 6️⃣ O que não funcionou

- Extração direta de PDF sem pré-processamento
- Prompt único para múltiplos formatos
- Prompts longos sem delimitação
- Envio completo do manual ODS
- Questões com formatação inconsistente

### Ajustes realizados

- Criação de dois tipos de prompt
- Separação entre agente orquestrador e pipeline técnico
- Redução do tamanho dos prompts
- Estrutura rígida de saída

---

# 7️⃣ Limitações

- O LLM não garante 100% de precisão.
- Pode haver:
  - Erros de parsing
  - Interpretação incorreta de gabarito
  - Integração fraca entre ODS e conteúdo técnico

O sistema **não dispensa validação humana**.

---

# 8️⃣ Modelo Pago vs Modelo Local

## Modelo Pago (GPT-5.2)

Vantagens:
- Melhor raciocínio
- Melhor integração interdisciplinar
- Maior estabilidade estrutural

## Modelo Local (possibilidade futura)

Seria possível, porém com risco de:

- Perda de qualidade textual
- Menor coerência
- Maior erro estrutural
- Integração ODS menos robusta

---

# 9️⃣ Possível Evolução

Implementação futura de **RAG (Retrieval-Augmented Generation)** para:

- Trabalhar com grande volume de manuais
- Integrar dados de alunos
- Exigir processamento local por privacidade

---

# 🔟 Estrutura do Projeto
app_streamlit.py → Interface principal
main.py → Agente orquestrador
pipeline.py → Extração e estruturação
tools.py → Tools do agente
llm_compat.py → Compatibilidade LangChain
prompt_loader.py → Carregamento de prompts
data/ → PDFs de prova
data_manual/ → Manuais ODS
questoes.db → Banco SQLite


---

# Tecnologias Utilizadas

- Python
- Streamlit
- LangChain
- OpenAI API
- SQLite
- PyMuPDF / pypdf
- Pandas

---

# Conclusão

O sistema demonstra:

- Uso estruturado de LLM
- Separação clara de responsabilidades
- Engenharia de prompt avançada
- Integração interdisciplinar aplicada
- Aplicação educacional prática

Ele combina confiabilidade técnica com capacidade criativa controlada para gerar questões contextualizadas com ODS.
