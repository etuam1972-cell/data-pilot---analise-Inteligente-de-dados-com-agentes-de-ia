"""Data Pilot — Painel de vendas e assistente conversacional em Python.

Execute com:
    streamlit run app.py
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from src.agent import AgentResponse, obter_config_openrouter, responder_pergunta
from src.charts import grafico_receita_mensal, grafico_top_cidades
from src.data_prep import carregar_dados_limpos
from src.metrics import (
    calcular_clientes_unicos,
    calcular_receita_media_por_cliente,
    calcular_receita_por_mes,
    calcular_receita_total,
    calcular_taxa_cancelamento,
    calcular_ticket_medio,
    calcular_top_cidades,
    calcular_total_pedidos,
    listar_categorias,
)

st.set_page_config(
    page_title="Data Pilot | Painel & Chat de Vendas",
    page_icon="🧭",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 14px 16px;
    }
    div[data-testid="stMetricLabel"] p { font-size: 0.9rem; }
    div[data-testid="stMetricValue"] { font-size: 1.55rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _formatar_brl(valor: float) -> str:
    """Formata número float no padrão monetário brasileiro."""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


@st.cache_data
def _carregar_base():
    return carregar_dados_limpos()


def renderizar_painel(df) -> None:
    """Menu 1: Painel de métricas, filtros e gráficos Plotly."""
    st.title("📊 Painel de Vendas")
    st.caption(
        "Métricas calculadas exclusivamente em Python sobre pedidos **concluídos** "
        "(exceto a taxa de cancelamento, que considera todos os pedidos registrados)."
    )

    categorias = ["Todas"] + listar_categorias(df)["categorias"]
    data_min: date = df["data_pedido"].min().date()
    data_max: date = df["data_pedido"].max().date()

    col_f1, col_f2 = st.columns([1.2, 1.8])
    with col_f1:
        categoria_sel = st.selectbox("Filtrar por categoria", options=categorias, index=0)
    with col_f2:
        periodo_sel = st.date_input(
            "Filtrar por período",
            value=(data_min, data_max),
            min_value=data_min,
            max_value=data_max,
            format="DD/MM/YYYY",
        )

    if isinstance(periodo_sel, tuple) and len(periodo_sel) == 2:
        dt_ini_str = periodo_sel[0].strftime("%Y-%m-%d")
        dt_fim_str = periodo_sel[1].strftime("%Y-%m-%d")
    else:
        dt_ini_str = data_min.strftime("%Y-%m-%d")
        dt_fim_str = data_max.strftime("%Y-%m-%d")

    cat_arg = None if categoria_sel == "Todas" else categoria_sel

    receita = calcular_receita_total(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    pedidos = calcular_total_pedidos(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    ticket = calcular_ticket_medio(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    clientes = calcular_clientes_unicos(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    cancelamento = calcular_taxa_cancelamento(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    media_cliente = calcular_receita_media_por_cliente(
        df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Receita Total", _formatar_brl(receita["receita_total"]))
    c2.metric("Pedidos Concluídos", f"{pedidos['total_pedidos_concluidos']:,}".replace(",", "."))
    c3.metric("Ticket Médio", _formatar_brl(ticket["ticket_medio"]))

    c4, c5, c6 = st.columns(3)
    c4.metric("Clientes Únicos", f"{clientes['clientes_unicos']:,}".replace(",", "."))
    c5.metric(
        "Taxa de Cancelamento",
        f"{cancelamento['taxa_cancelamento_pct']:.2f}%".replace(".", ","),
        help=f"{cancelamento['pedidos_cancelados']} cancelados de {cancelamento['total_pedidos_registrados']} pedidos",
    )
    c6.metric("Receita Média por Cliente", _formatar_brl(media_cliente["receita_media_por_cliente"]))

    st.divider()

    mensal = calcular_receita_por_mes(df, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str)
    top_cidades = calcular_top_cidades(
        df, top_n=5, categoria=cat_arg, data_inicio=dt_ini_str, data_fim=dt_fim_str
    )

    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(
            grafico_receita_mensal(mensal["receita_por_mes"]),
            use_container_width=True,
        )
    with g2:
        st.plotly_chart(
            grafico_top_cidades(top_cidades["top_cidades"]),
            use_container_width=True,
        )

    with st.expander("📄 Visualizar amostra da base limpa (sales_clean.csv)"):
        st.dataframe(df.head(20), use_container_width=True)


def renderizar_chat(df) -> None:
    """Menu 2: Conversa em português com escolha autônoma de ferramentas via OpenRouter."""
    st.title("💬 Conversa com os Dados")
    st.caption(
        "Faça perguntas em português. O modelo decide qual função Python chamar via OpenRouter "
        "— **o Python calcula, a IA só explica**."
    )

    api_key, model_name = obter_config_openrouter()
    if not api_key:
        st.warning(
            "Chave `OPENROUTER_API_KEY` não detectada. Copie `.env.example` para `.env`, "
            "adicione sua chave gratuita da OpenRouter e recarregue o aplicativo para ativar o chat."
        )

    if "mensagens_chat" not in st.session_state:
        st.session_state.mensagens_chat = [
            {
                "role": "assistant",
                "content": (
                    "Olá! Sou o **Data Pilot**. Pergunte sobre receita, pedidos concluídos, ticket médio, "
                    "clientes únicos, taxa de cancelamento, receita média por cliente, evolução mensal, "
                    "top 5 cidades ou resultados de um período específico."
                ),
                "tool_calls_log": [],
            }
        ]

    sugestoes = [
        "Qual foi a receita total e o ticket médio?",
        "Quais são as 5 cidades que mais vendem?",
        "Qual a receita média por cliente?",
        "Vendas entre 2026-01-01 e 2026-03-31?",
    ]
    st.markdown("**Exemplos de perguntas:**")
    pergunta_clicada = None
    for linha in range(0, len(sugestoes), 2):
        cols_sug = st.columns(2)
        for offset in range(2):
            idx = linha + offset
            if idx < len(sugestoes):
                if cols_sug[offset].button(sugestoes[idx], key=f"sug_{idx}", use_container_width=True):
                    pergunta_clicada = sugestoes[idx]

    for msg in st.session_state.mensagens_chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("tool_calls_log"):
                with st.expander("🔍 Ferramentas executadas pelo Python"):
                    st.json(msg["tool_calls_log"])

    prompt_usuario = st.chat_input("Pergunte algo sobre as vendas em português...")
    pergunta_ativa = pergunta_clicada or prompt_usuario

    if pergunta_ativa:
        st.session_state.mensagens_chat.append({"role": "user", "content": pergunta_ativa})
        with st.chat_message("user"):
            st.markdown(pergunta_ativa)

        historico_llm = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.mensagens_chat[:-1]
        ]

        with st.chat_message("assistant"):
            with st.spinner(f"Consultando dados via `{model_name}`..."):
                resp: AgentResponse = responder_pergunta(
                    pergunta=pergunta_ativa,
                    df=df,
                    historico=historico_llm,
                )
            st.markdown(resp.answer)
            if resp.tool_calls_log:
                with st.expander("🔍 Ferramentas executadas pelo Python"):
                    st.json(resp.tool_calls_log)

        st.session_state.mensagens_chat.append(
            {
                "role": "assistant",
                "content": resp.answer,
                "tool_calls_log": resp.tool_calls_log,
            }
        )


def main() -> None:
    df = _carregar_base()

    with st.sidebar:
        st.header("🧭 Data Pilot")
        menu = st.radio(
            "Navegação",
            options=["📊 Painel de Vendas", "💬 Conversa com os Dados"],
            index=0,
        )
        st.divider()
        st.markdown("**Resumo da Base Limpa**")
        st.write(f"Registros únicos: **{len(df)}**")
        st.write(
            f"Período: **{df['data_pedido'].min().strftime('%d/%m/%Y')}** a "
            f"**{df['data_pedido'].max().strftime('%d/%m/%Y')}**"
        )
        api_key, model_name = obter_config_openrouter()
        status_llm = "Conectado" if api_key else "Pendente (.env)"
        st.write(f"Modelo: `{model_name}`")
        st.write(f"OpenRouter: **{status_llm}**")

    if menu == "📊 Painel de Vendas":
        renderizar_painel(df)
    else:
        renderizar_chat(df)


if __name__ == "__main__":
    main()
