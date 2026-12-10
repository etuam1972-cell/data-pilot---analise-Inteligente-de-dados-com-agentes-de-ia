"""Camada 3: Construção dos gráficos interativos com Plotly."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def grafico_receita_mensal(dados_mensais: list[dict]) -> go.Figure:
    """Cria gráfico de linha/barras da receita mensal sobre pedidos concluídos."""
    if not dados_mensais:
        fig = go.Figure()
        fig.update_layout(
            title="Receita por Mês (sem dados para o filtro selecionado)",
            template="plotly_white",
            height=380,
        )
        return fig

    df_mes = pd.DataFrame(dados_mensais)
    fig = px.bar(
        df_mes,
        x="mes_label",
        y="receita",
        text="receita",
        hover_data={"pedidos": True, "mes_label": False},
        labels={"mes_label": "Mês", "receita": "Receita (R$)", "pedidos": "Pedidos concluídos"},
        title="Receita Mensal (Pedidos Concluídos)",
        color_discrete_sequence=["#0F766E"],
    )
    fig.update_traces(
        texttemplate="R$ %{text:,.0f}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        template="plotly_white",
        height=400,
        margin=dict(t=55, b=40, l=20, r=20),
        yaxis_tickprefix="R$ ",
        yaxis_separatethousands=True,
        xaxis_title=None,
    )
    return fig


def grafico_top_cidades(dados_cidades: list[dict]) -> go.Figure:
    """Cria gráfico de barras horizontal das 5 cidades que mais vendem."""
    if not dados_cidades:
        fig = go.Figure()
        fig.update_layout(
            title="Top 5 Cidades por Receita (sem dados para o filtro selecionado)",
            template="plotly_white",
            height=380,
        )
        return fig

    df_cidades = pd.DataFrame(dados_cidades).sort_values("receita", ascending=True)
    fig = px.bar(
        df_cidades,
        x="receita",
        y="cidade",
        orientation="h",
        text="receita",
        hover_data={"pedidos": True, "cidade": False},
        labels={"cidade": "Cidade", "receita": "Receita (R$)", "pedidos": "Pedidos concluídos"},
        title="Top 5 Cidades que Mais Vendem",
        color="receita",
        color_continuous_scale=["#99F6E4", "#0F766E"],
    )
    fig.update_traces(
        texttemplate="R$ %{text:,.2f}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        template="plotly_white",
        height=400,
        margin=dict(t=55, b=40, l=20, r=90),
        coloraxis_showscale=False,
        xaxis_tickprefix="R$ ",
        xaxis_separatethousands=True,
        yaxis_title=None,
    )
    return fig
