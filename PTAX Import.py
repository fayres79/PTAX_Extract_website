#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import json
import requests
import pandas as pd
from datetime import datetime

PTAX_BASE = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata"

def br_date(d: datetime) -> str:
    # Formato exigido pela API PTAX: 'MM-DD-YYYY'
    return d.strftime("%m-%d-%Y")

def parse_input_date(s: str) -> datetime:
    """
    Aceita 'YYYY-MM-DD', 'DD/MM/YYYY' ou 'YYYY/MM/DD'
    """
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            pass
    raise ValueError(f"Data inválida: {s}. Use YYYY-MM-DD ou DD/MM/YYYY.")

def fetch_ptax_period(moeda: str, dt_ini: datetime, dt_fim: datetime) -> pd.DataFrame:
    """
    Busca PTAX para a 'moeda' (ex.: 'USD', 'CAD') no período.
    Retorna DataFrame com colunas: [cotacaoCompra, cotacaoVenda] indexado por data (UTC-agnostic, só data).
    """
    url = (
        f"{PTAX_BASE}/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        f"?@moeda='{moeda}'&@dataInicial='{br_date(dt_ini)}'&@dataFinalCotacao='{br_date(dt_fim)}'"
        f"&$top=100000&$format=json"
    )
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    data = r.json().get("value", [])

    if not data:
        # Pode acontecer se período não tiver dias úteis ou moeda não existir
        return pd.DataFrame(columns=["cotacaoCompra", "cotacaoVenda"]).astype(float)

    df = pd.DataFrame(data)
    # A API traz 'dataHoraCotacao' (ex.: '2025-08-07 13:05:00.000')
    # Vamos normalizar para apenas a data (date)
    df["data"] = pd.to_datetime(df["dataHoraCotacao"]).dt.date
    df = (
        df.groupby("data", as_index=True)[["cotacaoCompra", "cotacaoVenda"]]
        .last()  # se houver mais de uma fixação no dia, pegamos a última (Ptax 13h/17h etc.)
        .sort_index()
    )
    return df

def forward_fill_calendar(df: pd.DataFrame, dt_ini: datetime, dt_fim: datetime) -> pd.DataFrame:
    """
    Reindexa para calendário diário e faz forward-fill para dias sem cotação.
    """
    full_idx = pd.date_range(start=dt_ini.date(), end=dt_fim.date(), freq="D")
    df = df.reindex(full_idx)
    df.index.name = "data"
    df = df.ffill()
    return df

def main():
    print("=== PTAX BRL/USD & BRL/CAD → USD/CAD (sintético) ===")
    if sys.stdin.isatty():
        ini_str = input("Data inicial (YYYY-MM-DD ou DD/MM/YYYY): ").strip()
        fim_str = input("Data final   (YYYY-MM-DD ou DD/MM/YYYY): ").strip()
    else:
        # Suporte a piped input (opcional)
        payload = json.load(sys.stdin)
        ini_str = payload["data_inicial"]
        fim_str = payload["data_final"]

    try:
        dt_ini = parse_input_date(ini_str)
        dt_fim = parse_input_date(fim_str)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)

    if dt_fim < dt_ini:
        print("Erro: data final é anterior à data inicial.", file=sys.stderr)
        sys.exit(1)

    # 1) e 2) Buscar PTAX USD e CAD
    print("Buscando PTAX BRL/USD...")
    usd_df = fetch_ptax_period("USD", dt_ini, dt_fim)

    print("Buscando PTAX BRL/CAD...")
    cad_df = fetch_ptax_period("CAD", dt_ini, dt_fim)

    if usd_df.empty and cad_df.empty:
        print("Nenhuma cotação retornada para o período informado.", file=sys.stderr)
