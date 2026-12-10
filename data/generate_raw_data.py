"""Gerador determinístico da base bruta de vendas (data/sales.csv).

Inclui propositalmente inconsistências comuns de planilhas reais (variações de
capitalização e acento em status, espaços extras, formatos mistos de data e
linhas duplicadas) para exercitar a camada de preparação de dados.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

RAW_CSV_PATH = Path(__file__).resolve().parent / "sales.csv"

CATALOGO = {
    "Eletrônicos": [
        ("Fone Bluetooth ANC", 349.90),
        ("Smartwatch Fit", 699.00),
        ("Caixa de Som Portátil", 279.50),
        ("Carregador Turbo USB-C", 119.90),
    ],
    "Informática": [
        ("Notebook Pro 15", 4299.00),
        ("Monitor Ultrawide 29", 1599.00),
        ("Teclado Mecânico RGB", 389.90),
        ("Mouse Sem Fio Ergonômico", 169.90),
    ],
    "Casa e Cozinha": [
        ("Cafeteira Expresso", 549.00),
        ("Fritadeira Air Fryer 5L", 459.90),
        ("Aspirador Robô", 1199.00),
        ("Jogo de Panelas Antiaderente", 329.00),
    ],
    "Moda": [
        ("Jaqueta Corta-Vento", 249.90),
        ("Tênis Casual Urbano", 299.90),
        ("Mochila Executiva", 219.50),
        ("Camiseta Algodão Premium", 89.90),
    ],
    "Esportes": [
        ("Bicicleta Ergonométrica", 1499.00),
        ("Kit Halteres 10kg", 239.00),
        ("Tapete de Yoga", 99.90),
        ("Tênis Running Performance", 489.90),
    ],
    "Livros": [
        ("Python para Análise de Dados", 119.00),
        ("Arquitetura Limpa", 94.50),
        ("Engenharia de Prompts na Prática", 79.90),
        ("Estatística Prática para Cientistas de Dados", 109.90),
    ],
}

CIDADES_PESOS = [
    ("São Paulo", 28),
    ("Rio de Janeiro", 18),
    ("Belo Horizonte", 14),
    ("Curitiba", 11),
    ("Porto Alegre", 9),
    ("Brasília", 6),
    ("Salvador", 5),
    ("Campinas", 4),
    ("Recife", 3),
    ("Fortaleza", 2),
]

STATUS_VARIACOES = (
    ["Concluído"] * 38
    + ["concluido "] * 16
    + ["CONCLUÍDO"] * 12
    + [" concluidO"] * 8
    + ["Cancelado"] * 8
    + ["cancelado "] * 4
    + ["CANCELADO"] * 4
    + ["Pendente"] * 6
    + [" pendente"] * 4
)


def gerar_sales_csv(output_path: Path = RAW_CSV_PATH, seed: int = 42, total_pedidos: int = 240) -> Path:
    """Gera o arquivo data/sales.csv bruto com dados determinísticos."""
    rng = random.Random(seed)
    cidades, pesos = zip(*CIDADES_PESOS)
    categorias = list(CATALOGO.keys())

    data_inicial = date(2026, 1, 2)
    dias_intervalo = 180  # Jan a Jun de 2026

    linhas: list[list[object]] = []
    for idx in range(1, total_pedidos + 1):
        id_pedido = f"PED-{1000 + idx}"
        dt = data_inicial + timedelta(days=rng.randint(0, dias_intervalo))
        # Mistura formato ISO e formato BR para testar normalização de datas
        data_str = dt.strftime("%d/%m/%Y") if idx % 7 == 0 else dt.strftime("%Y-%m-%d")

        # Clientes recorrentes (85 clientes para 240 pedidos)
        cliente_id = f"CLI-{rng.randint(1, 85):03d}"
        cidade = rng.choices(cidades, weights=pesos, k=1)[0]
        categoria = rng.choices(categorias, weights=[24, 26, 18, 13, 11, 8], k=1)[0]
        produto, preco = rng.choice(CATALOGO[categoria])
        quantidade = rng.choices([1, 2, 3, 4], weights=[58, 25, 11, 6], k=1)[0]
        status = rng.choice(STATUS_VARIACOES)

        linhas.append([
            id_pedido,
            data_str,
            cliente_id,
            cidade,
            categoria,
            produto,
            quantidade,
            f"{preco:.2f}",
            status,
        ])

    # Inserir 8 linhas duplicadas propositais para validar a deduplicação
    duplicadas = [linhas[i][:] for i in (5, 22, 48, 77, 105, 134, 178, 210)]
    linhas.extend(duplicadas)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id_pedido",
            "data_pedido",
            "cliente_id",
            "cidade",
            "categoria",
            "produto",
            "quantidade",
            "preco_unitario",
            "status",
        ])
        writer.writerows(linhas)

    return output_path


if __name__ == "__main__":
    destino = gerar_sales_csv()
    print(f"Arquivo bruto gerado em: {destino}")
