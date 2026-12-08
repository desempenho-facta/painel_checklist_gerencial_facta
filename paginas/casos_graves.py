import pandas as pd
import streamlit as st

from core import config as C
from core import dados
from core import regras as R
from core import ui

ctx = st.session_state["ctx"]
d = dados.carregar()
h = ctx.hier()
pre = h[h["status"] == "Preencheu"]

ui.faixa("Uma loja entra em caso grave quando o checklist do mês mostra pelo menos um dos problemas abaixo. "
         "O tempo conta os checklists seguidos com algum desses problemas; mês sem checklist não zera a contagem.", pin="Regra")
with st.expander("O que cada problema quer dizer", expanded=True):
    st.markdown("\n".join(f"- **{s}**: {t}" for s, t in C.EXPLICA_SINAIS.items()))

if pre.empty:
    st.info("Nenhum preenchimento neste mês para esta visão.")
    st.stop()

g = R.casos_graves(d["validos"], ctx.comp)
g = g[g["COD_LOJAS"].isin(set(pre["COD_LOJAS"]))]
g = g.merge(pre[["COD_LOJAS", "LOJA", "coordenador_mes", "score", "supervisao_especial"]], on="COD_LOJAS")

n3 = int((g["preenchimentos_seguidos"] >= 3).sum())
ui.cards([
    dict(numero=len(g), rotulo="Lojas em caso grave", sub=ui.pct(len(g) / len(pre), 0) + " das que preencheram",
         cor=ui.VERMELHO_CLARO if len(g) else ui.VERDE_CLARO),
    dict(numero=n3, rotulo="Em caso grave há 3 checklists ou mais", sub="casos que não estão melhorando",
         cor=ui.VERMELHO_CLARO if n3 else ui.VERDE_CLARO),
    dict(numero=int((g["qtd_sinais"] >= 3).sum()), rotulo="Com 3 problemas ou mais", sub="situação mais pesada", cor=C.COR_AMBAR),
    dict(numero=int((g["preenchimentos_seguidos"] == 1).sum()), rotulo="Entraram neste mês",
         sub="primeiro checklist com problema grave", cor=C.COR_AMBAR),
], minimo=180)

st.markdown("**Quantas lojas têm cada problema**")
contagem = {s: int(g["sinais"].map(lambda l, s=s: s in l).sum()) for s in C.SINAIS_GRAVES}
hover = [f"<b>{s}: {n} lojas</b><br><i>{C.EXPLICA_SINAIS[s]}</i><br><br>" + ui.lista_hover(sorted(g.loc[g["sinais"].map(lambda l, s=s: s in l), "LOJA"]))
         for s, n in contagem.items()]
ui.grafico(ui.barras_h(list(contagem.values()), list(contagem), [C.COR_VERMELHO] * len(contagem),
                       altura=60 + 42 * len(contagem), hover=hover))

st.markdown("**Lojas em caso grave** (as que estão há mais tempo primeiro)")
filtro = st.multiselect("Problema", list(C.SINAIS_GRAVES), placeholder="Todos os problemas")
if filtro:
    g = g[g["sinais"].map(lambda l: any(s in l for s in filtro))]


def descreve(por_sinal: dict) -> str:
    return " · ".join(f"{s} ({'primeira vez' if n == 1 else f'{n} checklists seguidos'})" for s, n in por_sinal.items())


tab = pd.DataFrame({
    "Loja": g["LOJA"],
    "Coordenador": g["coordenador_mes"].str.title(),
    "Em caso grave há": g["preenchimentos_seguidos"].map(lambda n: f"{n} {'checklist' if n == 1 else 'checklists seguidos'}"),
    "Desde": g["desde"].map(lambda m: R.rotulo_mes(m)[:3] + "/" + str(m.year)[2:]),
    "Problemas": g["qtd_sinais"].astype(str),
    "Quais problemas e há quanto tempo": g["por_sinal"].map(descreve),
    "Score": g["score"].map(ui.num),
    C.ROTULO_SEM_SUPERVISOR: g["supervisao_especial"].map({True: "Sim", False: ""}),
    "_t": g["preenchimentos_seguidos"], "_s": g["qtd_sinais"],
}).sort_values(["_t", "_s"], ascending=False).drop(columns=["_t", "_s"])

st.dataframe(ui.estilo_tabela(tab, {C.ROTULO_SEM_SUPERVISOR: {"Sim": C.COR_LARANJA}}), hide_index=True,
             use_container_width=True, height=min(38 * (len(tab) + 1), 720),
             column_config={"Loja": st.column_config.TextColumn(width=280),
                            "Coordenador": st.column_config.TextColumn(width=240),
                            "Em caso grave há": st.column_config.TextColumn(
                 help="Checklists seguidos com pelo menos um problema grave, mesmo que o problema tenha mudado no caminho."),
                 "Quais problemas e há quanto tempo": st.column_config.TextColumn(width=380,
                 help="Problemas do checklist do mês e em quantos checklists seguidos cada um aparece.")})
st.caption("Abra o Diagnóstico da loja para ver as respostas que levaram a cada problema.")
