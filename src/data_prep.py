"""Camada 1: Preparação e limpeza dos dados de vendas.

Lê o CSV bruto (data/sales.csv), converte datas, padroniza o status, remove
registros duplicados, cria a coluna de receita e salva o arquivo limpo usando
';' como separador e ',' como separador decimal.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = PROJECT_ROOT / "data" / "sales.csv"
CLEAN_DATA_PATH = PROJECT_ROOT / "data" / "sales_clean.csv"


def _normalizar_texto(valor: str) -> str:
    """Remove espaços extras, acentos e converte texto para minúsculas."""
    texto = str(valor).strip().lower()
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def _padronizar_status(serie: pd.Series) -> pd.Series:
    """Padroniza variações de status para: concluido, cancelado ou pendente."""
    mapa = {
        "concluido": "concluido",
        "concluida": "concluido",
        "finalizado": "concluido",
        "cancelado": "cancelado",
        "cancelada": "cancelado",
        "pendente": "pendente",
        "em aberto": "pendente",
    }
    return serie.fillna("pendente").map(lambda v: mapa.get(_normalizar_texto(v), _normalizar_texto(v)))


def _converter_datas(serie: pd.Series) -> pd.Series:
    """Converte datas suportando ISO (YYYY-MM-DD) sem inverter dia/mês e BR (DD/MM/YYYY)."""
    texto = serie.astype(str).str.strip()
    iso_mask = texto.str.match(r"^\d{4}-\d{2}-\d{2}$")
    br_mask = texto.str.match(r"^\d{2}/\d{2}/\d{4}$")

    resultado = pd.Series(pd.NaT, index=serie.index, dtype="datetime64[ns]")
    if iso_mask.any():
        resultado.loc[iso_mask] = pd.to_datetime(texto.loc[iso_mask], format="%Y-%m-%d", errors="coerce")
    if br_mask.any():
        resultado.loc[br_mask] = pd.to_datetime(texto.loc[br_mask], format="%d/%m/%Y", errors="coerce")

    restante = ~(iso_mask | br_mask)
    if restante.any():
        resultado.loc[restante] = pd.to_datetime(
            texto.loc[restante], format="mixed", dayfirst=True, errors="coerce"
        )
    return resultado


def limpar_dados(df_bruto: pd.DataFrame) -> pd.DataFrame:
    """Aplica todas as regras de limpeza e cria a coluna de receita."""
    df = df_bruto.copy()

    # Remover espaços extras em colunas textuais
    for col in ["id_pedido", "cliente_id", "cidade", "categoria", "produto", "status"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # Converter datas (suporta YYYY-MM-DD e DD/MM/YYYY sem inversão de mês/dia)
    df["data_pedido"] = _converter_datas(df["data_pedido"])
    df = df.dropna(subset=["data_pedido"])

    # Padronizar status
    df["status"] = _padronizar_status(df["status"])

    # Garantir tipos numéricos
    df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce").fillna(0).astype(int)
    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"], errors="coerce").fillna(0.0).astype(float)

    # Remover duplicados (linha idêntica ou mesmo id_pedido)
    df = df.drop_duplicates()
    if "id_pedido" in df.columns:
        df = df.drop_duplicates(subset=["id_pedido"], keep="first")

    # Criar coluna de receita
    df["receita"] = (df["quantidade"] * df["preco_unitario"]).round(2)

    # Ordenar cronologicamente para manter o arquivo limpo organizado
    df = df.sort_values(["data_pedido", "id_pedido"]).reset_index(drop=True)
    return df


def preparar_e_salvar_dados(
    raw_path: Path = RAW_DATA_PATH,
    clean_path: Path = CLEAN_DATA_PATH,
) -> pd.DataFrame:
    """Lê o CSV bruto, limpa os dados e salva com ';' e vírgula decimal."""
    df_bruto = pd.read_csv(raw_path, encoding="utf-8")
    df_limpo = limpar_dados(df_bruto)

    clean_path.parent.mkdir(parents=True, exist_ok=True)
    df_limpo.to_csv(
        clean_path,
        sep=";",
        decimal=",",
        index=False,
        date_format="%Y-%m-%d",
        encoding="utf-8",
    )
    return df_limpo


def carregar_dados_limpos(
    clean_path: Path = CLEAN_DATA_PATH,
    raw_path: Path = RAW_DATA_PATH,
) -> pd.DataFrame:
    """Lê o arquivo limpo usando ';' como separador e ',' como decimal.

    Se o arquivo limpo ainda não existir, executa a preparação a partir do bruto.
    """
    if not clean_path.exists():
        if not raw_path.exists():
            raise FileNotFoundError(
                f"Arquivo bruto não encontrado em {raw_path}. Gere ou adicione o sales.csv primeiro."
            )
        preparar_e_salvar_dados(raw_path=raw_path, clean_path=clean_path)

    df = pd.read_csv(
        clean_path,
        sep=";",
        decimal=",",
        parse_dates=["data_pedido"],
        encoding="utf-8",
    )
    return df


if __name__ == "__main__":
    resultado = preparar_e_salvar_dados()
    print(f"Dados limpos salvos em {CLEAN_DATA_PATH} ({len(resultado)} registros).")
