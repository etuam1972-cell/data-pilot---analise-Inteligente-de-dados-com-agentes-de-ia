# 🧭 Data Pilot — Painel de Vendas e Agente Conversacional em Python

O **Data Pilot** é uma aplicação de análise de vendas construída em Python e Streamlit que une um painel interativo de indicadores com um chat em linguagem natural conectado ao **OpenRouter** (`openrouter/free`), **sem frameworks de agentes**.

> **Regra central da arquitetura:** **o Python calcula, a IA só explica.**
> Todas as métricas são computadas de forma determinística por funções Python. O modelo de linguagem recebe apenas as definições das ferramentas (nome, descrição e parâmetros), decide sozinho qual função chamar para responder à pergunta do usuário e traduz o JSON retornado em uma resposta clara em português — garantindo que os números do chat batam exatamente com os do painel.

---

## 📊 Origem e Preparação dos Dados

- **Base bruta (`data/sales.csv`):** contém 248 registros sintéticos de pedidos de e-commerce simulando vendas entre janeiro e julho de 2026 (gerados de forma reproduzível pelo script `data/generate_raw_data.py`), incluindo propositalmente inconsistências comuns de planilhas reais:
  - Datas mistas (`YYYY-MM-DD` e `DD/MM/YYYY`);
  - Variações de escrita e espaços na coluna `status` (`"Concluído"`, `"concluido "`, `"CONCLUÍDO"`, `"CANCELADO"`, `" pendente"`);
  - 8 linhas duplicadas intencionais.
- **Camada de limpeza (`src/data_prep.py`):**
  1. Lê o `data/sales.csv` com `pandas`;
  2. Converte datas com segurança (preservando formatos ISO e brasileiros sem inversão de dia/mês);
  3. Padroniza a coluna `status` para `concluido`, `cancelado` ou `pendente`;
  4. Remove registros duplicados (resultando em **240 registros únicos**);
  5. Cria a coluna `receita` (`quantidade * preco_unitario`);
  6. Salva o arquivo limpo `data/sales_clean.csv` usando **`;` como separador** e **`,` como separador decimal**, e realiza a leitura da aplicação exatamente no mesmo padrão.

---

## 🏗️ Estrutura do Projeto

```text
.
├── .env.example                 # Modelo de variáveis de ambiente (sem chaves reais)
├── .gitignore                   # Ignora .env, .venv/, caches e arquivos temporários
├── README.md                    # Documentação do projeto
├── requirements.txt             # Dependências Python
├── app.py                       # Interface Streamlit com 2 menus (Painel e Chat)
├── assets/
│   ├── painel_vendas.png        # Print do Painel de Vendas
│   └── chat_dados.png           # Print da tela Conversa com os Dados
├── data/
│   ├── generate_raw_data.py     # Gerador determinístico do sales.csv bruto
│   ├── sales.csv                # Base bruta de vendas
│   └── sales_clean.csv          # Base tratada (sep=';', decimal=',')
├── src/
│   ├── __init__.py
│   ├── data_prep.py             # Camada 1: preparação e leitura dos dados limpos
│   ├── metrics.py               # Camada 2: funções de métricas de negócio em Python
│   ├── charts.py                # Camada 3: gráficos interativos com Plotly
│   └── agent.py                 # Camada 4: tool calling nativo via OpenRouter
└── tests/
    └── test_data_pilot.py       # Testes automatizados (limpeza, métricas, gráficos e agente)
```

---

## 🚀 Como Instalar, Configurar e Rodar

### 1. Criar e ativar o ambiente virtual

No Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Opcional, caso utilize `uv`: `uv venv .venv --python 3.12` e `uv pip install -r requirements.txt`.)*

### 2. Configurar o `.env`

Copie o arquivo `.env.example` para `.env` e preencha sua chave gratuita obtida em [openrouter.ai/keys](https://openrouter.ai/keys):

```powershell
Copy-Item .env.example .env
```

Conteúdo esperado no `.env`:

```env
OPENROUTER_API_KEY=sk-or-v1-sua_chave_aqui
OPENROUTER_MODEL=openrouter/free
```

> ⚠️ **Segurança:** o arquivo `.env` está listado no `.gitignore` e nunca deve ser versionado.

### 3. Preparar a base limpa (opcional — o app também gera automaticamente se faltar)

```powershell
python -m src.data_prep
```

### 4. Executar o painel Streamlit

```powershell
streamlit run app.py
```

Acesse no navegador o endereço exibido pelo Streamlit (em geral `http://localhost:8501`).

### 5. Executar os testes automatizados

```powershell
pytest -v
```

---

## 🛠️ Ferramentas Disponíveis para o Modelo (`src/agent.py`)

O agente utiliza a API OpenAI-compatible do OpenRouter (`https://openrouter.ai/api/v1`) passando a lista `TOOLS` e executando localmente a função escolhida via `TOOL_REGISTRY`. Todas as métricas de venda consideram exclusivamente pedidos **`concluido`** (exceto a taxa de cancelamento, que compara cancelados sobre o total de pedidos).

| Ferramenta | O que calcula | Parâmetros opcionais / obrigatórios |
| --- | --- | --- |
| `calcular_receita_total` | Receita total (R$) de pedidos concluídos | `categoria`, `data_inicio`, `data_fim` |
| `calcular_total_pedidos` | Quantidade de pedidos concluídos | `categoria`, `data_inicio`, `data_fim` |
| `calcular_ticket_medio` | Ticket médio (`receita_total / pedidos_concluidos`) | `categoria`, `data_inicio`, `data_fim` |
| `calcular_clientes_unicos` | Quantidade de clientes distintos com pedidos concluídos | `categoria`, `data_inicio`, `data_fim` |
| `calcular_taxa_cancelamento` | Percentual de pedidos cancelados sobre o total | `categoria`, `data_inicio`, `data_fim` |
| `calcular_receita_media_por_cliente` | **Métrica nova:** receita média gerada por cliente único | `categoria`, `data_inicio`, `data_fim` |
| `calcular_receita_por_mes` | Série mensal de receita e pedidos concluídos | `categoria`, `data_inicio`, `data_fim` |
| `calcular_top_cidades` | **Gráfico/Ranking novo:** cidades que mais vendem por receita | `top_n` (padrão `5`), `categoria`, `data_inicio`, `data_fim` |
| `consultar_vendas_por_periodo` | **Intenção nova:** resumo completo para um intervalo de datas | `data_inicio` *(obrig.)*, `data_fim` *(obrig.)*, `categoria` |
| `listar_categorias` | Lista todas as categorias disponíveis na base | — |

---

## ✨ Melhorias Implementadas

Além de reproduzir as 4 camadas do desafio base, o projeto implementa **as quatro frentes de evolução**:

1. **Métrica nova:** `Receita Média por Cliente` (`calcular_receita_media_por_cliente`), exibida em card dedicado no painel e disponível como ferramenta no chat.
2. **Gráfico novo:** `Top 5 Cidades que Mais Vendem` (`calcular_top_cidades` + gráfico de barras horizontal em Plotly no painel e ranking consultável via chat).
3. **Intenção nova com parâmetros:** `consultar_vendas_por_periodo(data_inicio, data_fim, categoria)` somada ao suporte de filtros por `categoria`, `data_inicio` e `data_fim` nas ferramentas de métricas e no painel.
4. **Portfólio completo e testes:** `README.md` detalhado, suíte `tests/test_data_pilot.py` cobrindo limpeza, métricas, gráficos e fluxo de tool calling, além dos prints em `assets/`.

---

## 📸 Prints da Aplicação

### Menu 1 — Painel de Vendas
![Painel de Vendas do Data Pilot](assets/painel_vendas.png)

### Menu 2 — Conversa com os Dados
![Tela de Conversa com os Dados do Data Pilot](assets/chat_dados.png)

> Dica: após configurar sua `OPENROUTER_API_KEY` no arquivo `.env`, faça uma pergunta no chat e capture também o bloco expansível **"🔍 Ferramentas executadas pelo Python"** para registrar uma conversa respondida ao vivo no seu portfólio.
