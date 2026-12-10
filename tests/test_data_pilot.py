"""Testes automatizados para validar preparação de dados, métricas, gráficos e agente."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go

from src.agent import TOOL_REGISTRY, TOOLS, executar_ferramenta, responder_pergunta
from src.charts import grafico_receita_mensal, grafico_top_cidades
from src.data_prep import CLEAN_DATA_PATH, carregar_dados_limpos, limpar_dados, preparar_e_salvar_dados
from src.metrics import (
    calcular_clientes_unicos,
    calcular_receita_media_por_cliente,
    calcular_receita_por_mes,
    calcular_receita_total,
    calcular_taxa_cancelamento,
    calcular_ticket_medio,
    calcular_top_cidades,
    calcular_total_pedidos,
    consultar_vendas_por_periodo,
)


def test_limpeza_e_formato_csv(tmp_path):
    clean_tmp = tmp_path / "sales_clean.csv"
    df_clean = preparar_e_salvar_dados(clean_path=clean_tmp)

    assert len(df_clean) == 240
    assert set(df_clean["status"].unique()) <= {"concluido", "cancelado", "pendente"}
    assert "receita" in df_clean.columns
    assert pd.api.types.is_datetime64_any_dtype(df_clean["data_pedido"])

    # Verifica fisicamente ';' como separador e ',' como decimal
    conteudo = clean_tmp.read_text(encoding="utf-8").splitlines()
    assert ";" in conteudo[0]
    assert any("," in linha.split(";")[-1] for linha in conteudo[1:])

    df_lido = carregar_dados_limpos(clean_path=clean_tmp)
    assert len(df_lido) == 240
    assert pd.api.types.is_float_dtype(df_lido["receita"])


def test_limpar_dados_remove_duplicados_e_padroniza():
    bruto = pd.DataFrame(
        [
            {
                "id_pedido": "P1",
                "data_pedido": "15/03/2026",
                "cliente_id": "C1",
                "cidade": "São Paulo",
                "categoria": "Eletrônicos",
                "produto": "Fone",
                "quantidade": 2,
                "preco_unitario": 100.5,
                "status": " Concluído ",
            },
            {
                "id_pedido": "P1",
                "data_pedido": "15/03/2026",
                "cliente_id": "C1",
                "cidade": "São Paulo",
                "categoria": "Eletrônicos",
                "produto": "Fone",
                "quantidade": 2,
                "preco_unitario": 100.5,
                "status": " Concluído ",
            },
            {
                "id_pedido": "P2",
                "data_pedido": "2026-03-16",
                "cliente_id": "C2",
                "cidade": "Curitiba",
                "categoria": "Eletrônicos",
                "produto": "Cabo",
                "quantidade": 1,
                "preco_unitario": 50.0,
                "status": "CANCELADO",
            },
        ]
    )
    limpo = limpar_dados(bruto)
    assert len(limpo) == 2
    assert list(limpo["status"]) == ["concluido", "cancelado"]
    assert list(limpo["receita"]) == [201.0, 50.0]


def test_limpar_dados_nao_inverte_mes_dia_iso():
    bruto = pd.DataFrame(
        [
            {
                "id_pedido": "P10",
                "data_pedido": "2026-06-12",
                "cliente_id": "C1",
                "cidade": "São Paulo",
                "categoria": "Livros",
                "produto": "Livro A",
                "quantidade": 1,
                "preco_unitario": 80.0,
                "status": "Concluído",
            },
            {
                "id_pedido": "P11",
                "data_pedido": "11/06/2026",
                "cliente_id": "C2",
                "cidade": "Curitiba",
                "categoria": "Livros",
                "produto": "Livro B",
                "quantidade": 1,
                "preco_unitario": 90.0,
                "status": "Concluído",
            },
        ]
    )
    limpo = limpar_dados(bruto).sort_values("id_pedido").reset_index(drop=True)
    assert limpo.loc[0, "data_pedido"].strftime("%Y-%m-%d") == "2026-06-12"
    assert limpo.loc[1, "data_pedido"].strftime("%Y-%m-%d") == "2026-06-11"


def test_metricas_e_consistencia():
    df = carregar_dados_limpos(clean_path=CLEAN_DATA_PATH)

    receita = calcular_receita_total(df)
    pedidos = calcular_total_pedidos(df)
    ticket = calcular_ticket_medio(df)
    clientes = calcular_clientes_unicos(df)
    media_cli = calcular_receita_media_por_cliente(df)
    cancelamento = calcular_taxa_cancelamento(df)
    mensal = calcular_receita_por_mes(df)
    cidades = calcular_top_cidades(df, top_n=5)

    assert receita["receita_total"] > 0
    assert pedidos["total_pedidos_concluidos"] > 0
    assert ticket["ticket_medio"] == round(receita["receita_total"] / pedidos["total_pedidos_concluidos"], 2)
    assert media_cli["receita_media_por_cliente"] == round(
        receita["receita_total"] / clientes["clientes_unicos"], 2
    )
    assert 0 <= cancelamento["taxa_cancelamento_pct"] <= 100

    soma_mensal = round(sum(item["receita"] for item in mensal["receita_por_mes"]), 2)
    assert soma_mensal == receita["receita_total"]
    assert len(cidades["top_cidades"]) == 5
    assert cidades["top_cidades"][0]["receita"] >= cidades["top_cidades"][1]["receita"]


def test_filtro_categoria_sem_acento_e_periodo():
    df = carregar_dados_limpos(clean_path=CLEAN_DATA_PATH)

    cat_com_acento = calcular_receita_total(df, categoria="Eletrônicos")
    cat_sem_acento = calcular_receita_total(df, categoria="eletronicos")
    assert cat_com_acento["receita_total"] == cat_sem_acento["receita_total"]
    assert cat_com_acento["receita_total"] > 0

    resumo_q1 = consultar_vendas_por_periodo(df, data_inicio="2026-01-01", data_fim="2026-03-31")
    receita_q1 = calcular_receita_total(df, data_inicio="2026-01-01", data_fim="2026-03-31")
    assert resumo_q1["receita_total"] == receita_q1["receita_total"]


def test_graficos_plotly():
    df = carregar_dados_limpos(clean_path=CLEAN_DATA_PATH)
    mensal = calcular_receita_por_mes(df)["receita_por_mes"]
    cidades = calcular_top_cidades(df)["top_cidades"]

    fig_mes = grafico_receita_mensal(mensal)
    fig_cid = grafico_top_cidades(cidades)
    assert isinstance(fig_mes, go.Figure)
    assert isinstance(fig_cid, go.Figure)
    assert isinstance(grafico_receita_mensal([]), go.Figure)
    assert isinstance(grafico_top_cidades([]), go.Figure)


def test_registro_ferramentas_e_fluxo_agente():
    nomes_schema = {t["function"]["name"] for t in TOOLS}
    assert nomes_schema == set(TOOL_REGISTRY.keys())

    df = carregar_dados_limpos(clean_path=CLEAN_DATA_PATH)
    resultado_direto = executar_ferramenta(df, "calcular_ticket_medio", "{}")
    assert resultado_direto["ticket_medio"] == calcular_ticket_medio(df)["ticket_medio"]

    # Simula OpenRouter retornando tool_call e depois resposta explicativa final
    class FakeCompletions:
        def __init__(self):
            self.chamadas = 0

        def create(self, **kwargs):
            self.chamadas += 1
            if self.chamadas == 1:
                tc = SimpleNamespace(
                    id="call_1",
                    function=SimpleNamespace(
                        name="calcular_receita_total",
                        arguments='{"categoria": "Informática"}',
                    ),
                )
                msg = SimpleNamespace(content="", tool_calls=[tc])
            else:
                # Garante que o resultado calculado pelo Python foi enviado ao modelo
                tool_msgs = [m for m in kwargs["messages"] if m["role"] == "tool"]
                assert len(tool_msgs) == 1
                msg = SimpleNamespace(content="A receita de Informática foi calculada via ferramenta.", tool_calls=None)
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)], model="openrouter/free")

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    resp = responder_pergunta(
        "Quanto vendemos em Informática?",
        df,
        client_override=fake_client,
        model_override="openrouter/free",
    )
    assert resp.error is None
    assert len(resp.tool_calls_log) == 1
    assert resp.tool_calls_log[0]["ferramenta"] == "calcular_receita_total"
    assert (
        resp.tool_calls_log[0]["resultado"]["receita_total"]
        == calcular_receita_total(df, categoria="Informática")["receita_total"]
    )
