"""
Leitura dos dados do checklist.

Produção: Google Sheets pela conta de serviço (gspread), lendo as colunas
pelo nome do cabeçalho. Desenvolvimento: CSVs locais apontados pela
variável de ambiente CHECKLIST_DADOS_DIR (Respostas.csv, Lojas.csv e Roteiro.csv).
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from . import regras, roteiro


def _ler_planilha() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    import gspread
    from google.oauth2.service_account import Credentials

    escopos = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    cred = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=escopos)
    planilha = gspread.authorize(cred).open_by_key(st.secrets["SHEET_ID"])

    def aba(nome: str) -> pd.DataFrame:
        valores = planilha.worksheet(nome).get_all_values()
        cab, linhas = valores[0], valores[1:]
        return pd.DataFrame(linhas, columns=cab)

    # Aceita o mesmo bloco de secrets do app do formulário (SHEET_ID, gcp_service_account, NOME_ABA).
    aba_resp = st.secrets.get("ABA_RESPOSTAS") or st.secrets.get("NOME_ABA") or "Respostas"
    aba_lojas = st.secrets.get("ABA_LOJAS") or "Hierarquia"
    aba_rot = st.secrets.get("ROTEIRO_ABA") or "Roteiro"
    try:
        rot = aba(aba_rot)
    except Exception:            # sem a aba do roteiro, as telas dele ficam vazias e o resto segue
        rot = pd.DataFrame()
    return aba(aba_resp), aba(aba_lojas), rot


def _ler_csv(pasta: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ler = lambda n: pd.read_csv(pasta / n, dtype=str, keep_default_na=False)
    rot = ler("Roteiro.csv") if (pasta / "Roteiro.csv").exists() else pd.DataFrame()
    return ler("Respostas.csv"), ler("Lojas.csv"), rot


def aplicar_secrets() -> None:
    """Lê dos secrets os ajustes que têm nomes reais e por isso não ficam no código público."""
    from . import config as C
    try:
        alias = st.secrets.get("ALIAS_COORDENADOR", {})
        casos = st.secrets.get("SUPERVISAO_ESPECIAL_CASOS", [])
    except Exception:          # sem secrets (testes ou arquivos locais)
        return
    C.ALIAS_COORDENADOR.update({str(k).upper(): str(v).upper() for k, v in dict(alias).items()})
    C.SUPERVISAO_ESPECIAL_CASOS.update((str(c), str(d)) for c, d in casos)


@st.cache_data(ttl=600, show_spinner="Carregando os preenchimentos...")
def carregar() -> dict:
    aplicar_secrets()
    pasta = os.environ.get("CHECKLIST_DADOS_DIR")
    if pasta:
        resp, lojas, rot = _ler_csv(Path(pasta))
        origem = f"arquivos locais ({pasta})"
    else:
        resp, lojas, rot = _ler_planilha()
        origem = "Google Sheets"
    respostas = regras.preparar_respostas(resp)
    sem_dono = regras.preparar_lojas(lojas, sem_dono_fora=False)
    sem_dono = sem_dono[regras.sem_dono(sem_dono)]
    lojas = regras.preparar_lojas(lojas)
    return {
        "lojas_sem_dono": sem_dono,
        "respostas": respostas,
        "validos": regras.validos(respostas),
        "lojas": lojas,
        "roteiro": roteiro.preparar_roteiro(rot),
        "origem": origem,
        "carregado_em": pd.Timestamp.now(tz="America/Sao_Paulo"),
    }
