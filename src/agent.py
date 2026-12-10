"""Camada 4: Agente conversacional sem framework usando OpenRouter + Tool Calling.

O modelo recebe apenas as definições das ferramentas (nome, descrição e
parâmetros) e decide sozinho qual função Python executar para responder à
pergunta do usuário. O Python calcula os números; a IA apenas interpreta.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd
from dotenv import load_dotenv
from openai import APIError, APITimeoutError, OpenAI, RateLimitError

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
    listar_categorias,
)

DEFAULT_MODEL = "openrouter/free"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


@dataclass
class AgentResponse:
    """Resposta estruturada do agente para exibição na interface."""

    answer: str
    tool_calls_log: list[dict[str, Any]] = field(default_factory=list)
    model_used: str = DEFAULT_MODEL
    error: str | None = None


_FILTRO_OPCIONAL_PROPS: dict[str, Any] = {
    "categoria": {
        "type": "string",
        "description": "Nome opcional da categoria para filtrar (ex.: 'Eletrônicos', 'Informática'). Omita para todas.",
    },
    "data_inicio": {
        "type": "string",
        "description": "Data inicial opcional no formato YYYY-MM-DD (ex.: '2026-01-01').",
    },
    "data_fim": {
        "type": "string",
        "description": "Data final opcional no formato YYYY-MM-DD (ex.: '2026-03-31').",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "calcular_receita_total",
            "description": (
                "Calcula a receita total em reais (R$) considerando apenas pedidos concluídos. "
                "Use para perguntas sobre faturamento, receita total ou quanto foi vendido, "
                "com filtros opcionais de categoria ou intervalo de datas."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_total_pedidos",
            "description": (
                "Conta a quantidade total de pedidos concluídos. "
                "Use quando o usuário perguntar quantos pedidos ou vendas concluídas foram feitas."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_ticket_medio",
            "description": (
                "Calcula o ticket médio (receita total dividida pelo número de pedidos concluídos). "
                "Use quando o usuário perguntar qual é o valor médio por pedido ou ticket médio."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_clientes_unicos",
            "description": (
                "Conta quantos clientes únicos distintos realizaram pedidos concluídos. "
                "Use quando o usuário perguntar quantos clientes compraram ou a quantidade de clientes únicos."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_taxa_cancelamento",
            "description": (
                "Calcula a taxa de cancelamento (%) considerando pedidos cancelados sobre o total de pedidos registrados. "
                "Use quando o usuário perguntar sobre cancelamentos ou percentual de pedidos cancelados."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_receita_media_por_cliente",
            "description": (
                "Calcula a receita média gerada por cliente único (receita total / clientes únicos) em pedidos concluídos. "
                "Use quando o usuário perguntar quanto cada cliente gera de receita ou gasta em média no total."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_receita_por_mes",
            "description": (
                "Retorna a receita e a quantidade de pedidos concluídos agrupados mês a mês. "
                "Use para perguntas sobre evolução mensal, faturamento por mês, melhor mês ou pior mês."
            ),
            "parameters": {
                "type": "object",
                "properties": _FILTRO_OPCIONAL_PROPS,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_top_cidades",
            "description": (
                "Retorna o ranking das cidades que mais vendem por receita em pedidos concluídos (padrão: top 5). "
                "Use quando o usuário perguntar quais cidades vendem mais, top cidades ou desempenho por cidade."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "top_n": {
                        "type": "integer",
                        "description": "Quantidade de cidades no ranking (padrão: 5).",
                    },
                    **_FILTRO_OPCIONAL_PROPS,
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_vendas_por_periodo",
            "description": (
                "Retorna um resumo completo (receita total, pedidos concluídos, ticket médio, clientes únicos, "
                "receita média por cliente e taxa de cancelamento) para um período específico de datas. "
                "Use quando o usuário pedir um resumo ou múltiplos indicadores em um intervalo entre data_inicio e data_fim."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "data_inicio": {
                        "type": "string",
                        "description": "Data inicial obrigatória no formato YYYY-MM-DD (ex.: '2026-01-01').",
                    },
                    "data_fim": {
                        "type": "string",
                        "description": "Data final obrigatória no formato YYYY-MM-DD (ex.: '2026-03-31').",
                    },
                    "categoria": {
                        "type": "string",
                        "description": "Nome opcional da categoria para filtrar.",
                    },
                },
                "required": ["data_inicio", "data_fim"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "listar_categorias",
            "description": (
                "Lista todas as categorias disponíveis na base de vendas. "
                "Use quando o usuário perguntar quais categorias existem ou quando precisar conferir o nome exato."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
]

TOOL_REGISTRY: dict[str, Callable[..., dict[str, Any]]] = {
    "calcular_receita_total": calcular_receita_total,
    "calcular_total_pedidos": calcular_total_pedidos,
    "calcular_ticket_medio": calcular_ticket_medio,
    "calcular_clientes_unicos": calcular_clientes_unicos,
    "calcular_taxa_cancelamento": calcular_taxa_cancelamento,
    "calcular_receita_media_por_cliente": calcular_receita_media_por_cliente,
    "calcular_receita_por_mes": calcular_receita_por_mes,
    "calcular_top_cidades": calcular_top_cidades,
    "consultar_vendas_por_periodo": consultar_vendas_por_periodo,
    "listar_categorias": listar_categorias,
}


def executar_ferramenta(df: pd.DataFrame, nome: str, argumentos_json: str | dict[str, Any]) -> dict[str, Any]:
    """Executa localmente a função solicitada pelo modelo e devolve o resultado."""
    funcao = TOOL_REGISTRY.get(nome)
    if funcao is None:
        return {"erro": f"Ferramenta desconhecida: '{nome}'."}

    if isinstance(argumentos_json, str):
        try:
            args = json.loads(argumentos_json) if argumentos_json.strip() else {}
        except json.JSONDecodeError as exc:
            return {"erro": f"Argumentos JSON inválidos para '{nome}': {exc}"}
    else:
        args = dict(argumentos_json or {})

    try:
        return funcao(df, **args)
    except (TypeError, ValueError) as exc:
        return {"erro": f"Erro ao executar '{nome}': {exc}"}


def _construir_system_prompt(df: pd.DataFrame) -> str:
    """Cria o prompt do sistema com metadados mínimos (sem vazar métricas calculadas)."""
    data_min = df["data_pedido"].min().strftime("%Y-%m-%d")
    data_max = df["data_pedido"].max().strftime("%Y-%m-%d")
    categorias = ", ".join(sorted(df["categoria"].dropna().unique().tolist()))

    return (
        "Você é o Data Pilot, um assistente analítico de vendas em português.\n"
        "Regras obrigatórias:\n"
        "1. O Python calcula, você apenas explica: NUNCA invente, estime ou chute números.\n"
        "2. Sempre chame as ferramentas disponíveis para responder perguntas sobre métricas, "
        "vendas, pedidos, clientes, cancelamentos, meses, cidades ou períodos.\n"
        "3. Baseie sua explicação exclusivamente nos valores retornados pelas ferramentas.\n"
        "4. Formate valores monetários no padrão brasileiro (ex.: R$ 12.345,67) e percentuais como 12,34%.\n"
        "5. Se o usuário mencionar um mês ou intervalo de datas, converta para YYYY-MM-DD nos parâmetros.\n"
        f"Metadados da base (apenas para montar filtros): período de {data_min} a {data_max}; "
        f"categorias disponíveis: {categorias}."
    )


def obter_config_openrouter() -> tuple[str | None, str]:
    """Carrega a chave e o modelo configurados no .env ou variáveis de ambiente."""
    load_dotenv(override=False)
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if not api_key or api_key == "sua_chave_openrouter_aqui":
        return None, model
    return api_key, model


def _chamar_com_retentativa(client: OpenAI, max_tentativas: int = 2, **kwargs: Any) -> Any:
    """Executa chamada ao OpenRouter com retentativa simples para instabilidades da camada gratuita."""
    ultimo_erro: Exception | None = None
    for tentativa in range(max_tentativas + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except (RateLimitError, APITimeoutError, APIError) as exc:
            ultimo_erro = exc
            if tentativa < max_tentativas:
                time.sleep(1.5 * (tentativa + 1))
    assert ultimo_erro is not None
    raise ultimo_erro


def responder_pergunta(
    pergunta: str,
    df: pd.DataFrame,
    historico: list[dict[str, str]] | None = None,
    client_override: Any | None = None,
    model_override: str | None = None,
) -> AgentResponse:
    """Executa o ciclo completo de pergunta -> seleção de ferramenta -> cálculo Python -> resposta."""
    if client_override is None:
        api_key, model = obter_config_openrouter()
        if not api_key:
            return AgentResponse(
                answer=(
                    "A chave `OPENROUTER_API_KEY` não está configurada. "
                    "Copie `.env.example` para `.env`, insira sua chave do OpenRouter e reinicie o app."
                ),
                model_used=model,
                error="OPENROUTER_API_KEY ausente",
            )
        client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=api_key,
            default_headers={
                "HTTP-Referer": "https://github.com/data-pilot",
                "X-Title": "Data Pilot",
            },
        )
    else:
        client = client_override
        model = model_override or DEFAULT_MODEL

    mensagens: list[dict[str, Any]] = [{"role": "system", "content": _construir_system_prompt(df)}]
    if historico:
        for item in historico[-6:]:
            if item.get("role") in {"user", "assistant"} and item.get("content"):
                mensagens.append({"role": item["role"], "content": item["content"]})
    mensagens.append({"role": "user", "content": pergunta})

    tool_calls_log: list[dict[str, Any]] = []

    try:
        for _ in range(4):
            resposta = _chamar_com_retentativa(
                client,
                model=model,
                messages=mensagens,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.1,
            )

            escolha = resposta.choices[0].message
            model_usado = getattr(resposta, "model", None) or model
            chamadas = getattr(escolha, "tool_calls", None) or []

            if not chamadas:
                conteudo = (escolha.content or "").strip()
                if not conteudo:
                    conteudo = "Não recebi uma resposta textual do modelo. Tente reformular a pergunta."
                return AgentResponse(
                    answer=conteudo,
                    tool_calls_log=tool_calls_log,
                    model_used=model_usado,
                )

            mensagens.append(
                {
                    "role": "assistant",
                    "content": escolha.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments or "{}",
                            },
                        }
                        for tc in chamadas
                    ],
                }
            )

            for tc in chamadas:
                nome_fn = tc.function.name
                args_raw = tc.function.arguments or "{}"
                resultado = executar_ferramenta(df, nome_fn, args_raw)
                tool_calls_log.append(
                    {
                        "ferramenta": nome_fn,
                        "argumentos": args_raw,
                        "resultado": resultado,
                    }
                )
                mensagens.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": nome_fn,
                        "content": json.dumps(resultado, ensure_ascii=False),
                    }
                )

        return AgentResponse(
            answer="O modelo atingiu o limite de chamadas de ferramentas para esta pergunta. Tente simplificar a consulta.",
            tool_calls_log=tool_calls_log,
            model_used=model,
            error="Limite de iterações atingido",
        )
    except Exception as exc:  # noqa: BLE001 - exibe falha amigável do tier gratuito na UI
        return AgentResponse(
            answer=(
                "Não foi possível obter uma resposta do OpenRouter neste momento "
                "(o modelo gratuito `openrouter/free` pode estar temporariamente sobrecarregado ou sem suporte a ferramentas na rota atual). "
                "Tente novamente em alguns segundos.\n\n"
                f"Detalhe técnico: `{exc}`"
            ),
            tool_calls_log=tool_calls_log,
            model_used=model,
            error=str(exc),
        )
