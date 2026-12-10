"""Camada 2: Cálculo de métricas de negócio sobre os dados limpos.

Regra central do Data Pilot: o Python calcula todas as métricas, enquanto a IA
apenas interpreta os resultados retornados pelas ferramentas. Todas as métricas
de venda consideram exclusivamente pedidos com status == 'concluido' (exceto
a taxa de cancelamento, que compara cancelados contra o total de pedidos).
"""

from __future__ import annotations

import unicodedata
from typing import Any

import pandas as pd


MESES_PT = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}


def _normalizar_chave(texto: str) -> str:
    """Normaliza string removendo acentos, espaços extras e maiúsculas."""
    limpo = str(texto).strip().lower()
    norm = unicodedata.normalize("NFKD", limpo)
    return "".join(c for c in norm if not unicodedata.combining(c))


def _filtrar_dataframe(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    apenas_concluidos: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Aplica filtros padronizados de status, categoria e intervalo de datas."""
    filtrado = df.copy()
    filtros_aplicados: dict[str, Any] = {
        "apenas_concluidos": apenas_concluidos,
        "categoria": None,
        "data_inicio": None,
        "data_fim": None,
    }

    if apenas_concluidos:
        filtrado = filtrado[filtrado["status"] == "concluido"]

    if categoria and _normalizar_chave(categoria) not in {"todas", "todos", "all", ""}:
        alvo = _normalizar_chave(categoria)
        mascara_cat = filtrado["categoria"].map(_normalizar_chave) == alvo
        filtrado = filtrado[mascara_cat]
        # Preserva o nome oficial da categoria quando encontrado
        categorias_encontradas = df.loc[
            df["categoria"].map(_normalizar_chave) == alvo, "categoria"
        ].unique()
        filtros_aplicados["categoria"] = (
            str(categorias_encontradas[0]) if len(categorias_encontradas) > 0 else categoria
        )

    if data_inicio:
        dt_ini = pd.to_datetime(data_inicio, errors="coerce")
        if pd.isna(dt_ini):
            raise ValueError(f"Data inicial inválida: '{data_inicio}'. Use o formato YYYY-MM-DD.")
        filtrado = filtrado[filtrado["data_pedido"] >= dt_ini]
        filtros_aplicados["data_inicio"] = dt_ini.strftime("%Y-%m-%d")

    if data_fim:
        dt_fim = pd.to_datetime(data_fim, errors="coerce")
        if pd.isna(dt_fim):
            raise ValueError(f"Data final inválida: '{data_fim}'. Use o formato YYYY-MM-DD.")
        filtrado = filtrado[filtrado["data_pedido"] <= dt_fim]
        filtros_aplicados["data_fim"] = dt_fim.strftime("%Y-%m-%d")

    return filtrado, filtros_aplicados


def listar_categorias(df: pd.DataFrame) -> dict[str, Any]:
    """Lista todas as categorias disponíveis na base de vendas."""
    categorias = sorted(df["categoria"].dropna().unique().tolist())
    return {"categorias": categorias, "total_categorias": len(categorias)}


def calcular_receita_total(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula a receita total de pedidos concluídos."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    receita = round(float(filtrado["receita"].sum()), 2)
    return {
        "receita_total": receita,
        "moeda": "BRL",
        "filtros": filtros,
    }


def calcular_total_pedidos(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula a quantidade total de pedidos concluídos."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    total = int(len(filtrado))
    return {
        "total_pedidos_concluidos": total,
        "filtros": filtros,
    }


def calcular_ticket_medio(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula o ticket médio (receita total / pedidos concluídos)."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    total_pedidos = int(len(filtrado))
    receita = float(filtrado["receita"].sum())
    ticket = round(receita / total_pedidos, 2) if total_pedidos > 0 else 0.0
    return {
        "ticket_medio": ticket,
        "receita_total": round(receita, 2),
        "total_pedidos_concluidos": total_pedidos,
        "moeda": "BRL",
        "filtros": filtros,
    }


def calcular_clientes_unicos(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula o número de clientes únicos com pedidos concluídos."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    clientes = int(filtrado["cliente_id"].nunique())
    return {
        "clientes_unicos": clientes,
        "filtros": filtros,
    }


def calcular_taxa_cancelamento(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula a taxa de cancelamento (%) considerando todos os pedidos do recorte."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=False)
    total = int(len(filtrado))
    cancelados = int((filtrado["status"] == "cancelado").sum())
    taxa = round((cancelados / total) * 100, 2) if total > 0 else 0.0
    return {
        "taxa_cancelamento_pct": taxa,
        "pedidos_cancelados": cancelados,
        "total_pedidos_registrados": total,
        "filtros": filtros,
    }


def calcular_receita_media_por_cliente(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Métrica extra: calcula a receita média gerada por cliente único (pedidos concluídos)."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    receita = float(filtrado["receita"].sum())
    clientes = int(filtrado["cliente_id"].nunique())
    media_cliente = round(receita / clientes, 2) if clientes > 0 else 0.0
    return {
        "receita_media_por_cliente": media_cliente,
        "receita_total": round(receita, 2),
        "clientes_unicos": clientes,
        "moeda": "BRL",
        "filtros": filtros,
    }


def calcular_receita_por_mes(
    df: pd.DataFrame,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Calcula a receita mensal e quantidade de pedidos concluídos por mês."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    if filtrado.empty:
        return {"receita_por_mes": [], "filtros": filtros}

    temp = filtrado.copy()
    temp["mes"] = temp["data_pedido"].dt.to_period("M").astype(str)
    agrupado = (
        temp.groupby("mes", as_index=False)
        .agg(receita=("receita", "sum"), pedidos=("id_pedido", "count"))
        .sort_values("mes")
    )

    registros = []
    for row in agrupado.itertuples(index=False):
        ano, mes_num = str(row.mes).split("-")
        mes_label = f"{MESES_PT.get(int(mes_num), mes_num)}/{ano}"
        registros.append(
            {
                "mes": str(row.mes),
                "mes_label": mes_label,
                "receita": round(float(row.receita), 2),
                "pedidos": int(row.pedidos),
            }
        )

    return {"receita_por_mes": registros, "filtros": filtros}


def calcular_top_cidades(
    df: pd.DataFrame,
    top_n: int = 5,
    categoria: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict[str, Any]:
    """Gráfico/Métrica extra: retorna as N cidades com maior receita (pedidos concluídos)."""
    filtrado, filtros = _filtrar_dataframe(df, categoria, data_inicio, data_fim, apenas_concluidos=True)
    if filtrado.empty:
        return {"top_cidades": [], "top_n": top_n, "filtros": filtros}

    limite = max(1, min(int(top_n), 20))
    agrupado = (
        filtrado.groupby("cidade", as_index=False)
        .agg(receita=("receita", "sum"), pedidos=("id_pedido", "count"))
        .sort_values(["receita", "pedidos"], ascending=[False, False])
        .head(limite)
    )

    cidades = [
        {
            "cidade": str(row.cidade),
            "receita": round(float(row.receita), 2),
            "pedidos": int(row.pedidos),
        }
        for row in agrupado.itertuples(index=False)
    ]
    return {"top_cidades": cidades, "top_n": limite, "filtros": filtros}


def consultar_vendas_por_periodo(
    df: pd.DataFrame,
    data_inicio: str,
    data_fim: str,
    categoria: str | None = None,
) -> dict[str, Any]:
    """Intenção extra com parâmetros: resumo completo de vendas em um intervalo de datas."""
    receita = calcular_receita_total(df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim)
    pedidos = calcular_total_pedidos(df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim)
    ticket = calcular_ticket_medio(df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim)
    clientes = calcular_clientes_unicos(df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim)
    media_cliente = calcular_receita_media_por_cliente(
        df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim
    )
    cancelamento = calcular_taxa_cancelamento(
        df, categoria=categoria, data_inicio=data_inicio, data_fim=data_fim
    )

    return {
        "periodo": {"data_inicio": data_inicio, "data_fim": data_fim},
        "categoria": receita["filtros"]["categoria"],
        "receita_total": receita["receita_total"],
        "total_pedidos_concluidos": pedidos["total_pedidos_concluidos"],
        "ticket_medio": ticket["ticket_medio"],
        "clientes_unicos": clientes["clientes_unicos"],
        "receita_media_por_cliente": media_cliente["receita_media_por_cliente"],
        "taxa_cancelamento_pct": cancelamento["taxa_cancelamento_pct"],
        "pedidos_cancelados": cancelamento["pedidos_cancelados"],
        "moeda": "BRL",
    }
