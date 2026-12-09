import html

import pandas as pd
import streamlit as st

from core import config as C
from core import dados
from core import regras as R
from core import roteiro as RT
from core import ui

ctx = st.session_state["ctx"]
d = dados.carregar()
h = ctx.hier()
rot = d["roteiro"]
val = d["validos"]
coords = sorted(h["coordenador_mes"].dropna().unique())
rot_v = rot[rot["COORDENADOR"].isin(coords) & rot["vigente"]]

st.markdown(f"""
<style>
.fx-semana {{ display:grid; gap:10px; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); margin:6px 0 14px 0; }}
.fx-dia {{ background:{C.COR_CARD}; border:1px solid {C.COR_BORDA}; border-radius:12px; padding:12px 14px; }}
.fx-dia .cab {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.fx-dia .nome {{ font-weight:700; color:#f0f0f0; font-size:14px; }}
.fx-dia .data {{ color:#9a9a9a; font-size:12px; }}
.fx-dia .tipo {{ display:inline-block; color:#fff; font-size:11px; font-weight:800; letter-spacing:.6px; padding:2px 8px;
                border-radius:4px; margin:8px 0 6px 0; text-transform:uppercase; }}
.fx-dia .loja {{ color:#e8e8e8; font-size:13.5px; font-weight:600; margin:8px 0 4px 0; }}
.fx-dia .mot {{ display:inline-block; background:#2A2828; border:1px solid #4a4545; color:#d6d6d6; font-size:11px;
               border-radius:10px; padding:1px 8px; margin:0 4px 4px 0; }}
.fx-dia .txt {{ color:#bdbdbd; font-size:12.5px; margin-top:6px; white-space:pre-wrap; }}
.fx-dia .txt b {{ color:#9a9a9a; font-weight:600; }}
.fx-dia .chk {{ color:#4CAF50; font-size:12px; font-weight:700; margin-top:6px; }}
</style>""", unsafe_allow_html=True)

mes_txt = R.rotulo_mes(ctx.comp)
aus = RT.periodos_ausencia(d["lojas"])
com_rot_mes = set(rot_v.loc[rot_v["competencia"] == ctx.comp, "COORDENADOR"])

c1, c2 = st.columns([1.4, 1], vertical_alignment="bottom")
with c1:
    if ctx.nivel == "coordenador":
        coord = ctx.nome
        st.text_input("Coordenador", coord.title(), disabled=True)
    else:
        def rotulo(c):
            if c in com_rot_mes:
                return c.title()
            sit = RT.situacao_coordenador(aus.get(c), ctx.hoje)
            return c.title() + (f" · {sit.split(' até ')[0].split(' (')[0].lower()}" if sit != "Ativo"
                                else f" · sem roteiro em {mes_txt.split(' de ')[0]}")
        coord = st.selectbox("Coordenador", coords, format_func=rotulo, key="agenda_coord")

if ctx.nivel != "coordenador":
    sem = [c for c in coords if c not in com_rot_mes and RT.situacao_coordenador(aus.get(c), ctx.hoje) == "Ativo"]
    if sem:
        st.caption(f"{len(sem)} de {len(coords)} coordenadores desta visão ainda sem roteiro em {mes_txt} "
                   "(na lista acima, o nome vem marcado). Quem está de licença, afastado ou de férias não entra nessa conta.")

situacao = RT.situacao_coordenador(aus.get(coord), ctx.hoje)
semanas = sorted(rot_v.loc[rot_v["COORDENADOR"] == coord, "semana"].unique(), reverse=True)
# cada dia conta no seu mês: a semana de 30/11 a 04/12 também é de dezembro
_fim_mes = ctx.comp + pd.offsets.MonthEnd(0)
no_mes = [s for s in semanas if pd.Timestamp(s) <= _fim_mes and pd.Timestamp(s) + pd.Timedelta(days=4) >= ctx.comp]
if not no_mes:
    if situacao != "Ativo":
        ui.destaque(f"<b>{html.escape(coord.title())} está com {html.escape(situacao.lower())}.</b> "
                    "Por isso não há cobrança de roteiro neste período.")
    else:
        ui.destaque(f"<b>Sem roteiro preenchido em {mes_txt}.</b> {html.escape(coord.title())} ainda não mandou "
                    "nenhuma semana deste mês. A agenda serve para acompanhar o roteiro do mês; "
                    + ("as semanas abaixo são de meses anteriores e ficam só como histórico." if semanas
                       else "também não há roteiros anteriores."))
if not semanas:
    st.stop()

hoje = pd.Timestamp(ctx.hoje).tz_localize(None).normalize()
segunda_atual = hoje - pd.Timedelta(days=hoje.weekday())
padrao = next((s for s in semanas if s <= segunda_atual and s in no_mes), no_mes[0] if no_mes else semanas[0])
with c2:
    semana = st.selectbox("Semana", semanas, index=semanas.index(padrao),
                          format_func=lambda s: RT.rotulo_semana(s) + ("" if s in no_mes else " · histórico"),
                          key=f"agenda_semana_{coord}")
if semana not in no_mes and no_mes:
    st.caption(f"Semana de outro mês, só para histórico. As semanas de {mes_txt} estão no início da lista.")

ui.fonte([
    "<b>Fonte:</b> o roteiro que o coordenador enviou para a semana escolhida (vale a última versão). É o plano, "
    "não a confirmação de que a visita aconteceu.",
    "<b>Checklist enviado neste dia</b> (em verde no cartão): vem do checklist, quando a loja teve checklist na "
    "mesma data do roteiro.",
    f"<b>Resumo do fim da tela:</b> conta os dias de {mes_txt} no roteiro dessa pessoa, os que já passaram e os "
    "marcados à frente.",
])
dias = rot_v[(rot_v["COORDENADOR"] == coord) & (rot_v["semana"] == semana)].sort_values("data")
todas = rot[(rot["COORDENADOR"] == coord) & (rot["semana"] == semana)]
versoes = todas["ts"].nunique()
envio = todas["ts"].min()
info = f"Enviado em {envio:%d/%m/%Y às %H:%M} ({RT.antecedencia(envio, pd.Timestamp(semana)).lower()})"
if versoes > 1:
    info += f" · reeditado {versoes - 1} {'vez' if versoes == 2 else 'vezes'}, última em {dias['ts'].max():%d/%m às %H:%M}"
st.caption(info)
just = dias["JUSTIFICATIVA"].replace("", pd.NA).dropna()
if versoes > 1 and len(just):
    ui.destaque(f"<b>Motivo da reedição:</b> {html.escape(just.iloc[0].capitalize())}")

chk_dia = set(zip(val["COD_LOJAS"], val["timestamp"].dt.normalize()))
cartoes = []
for data, do_dia in dias.groupby("data", sort=True):           # um cartão por dia, com todas as lojas dele
    tipo = do_dia["TIPO"].iloc[0]
    cor = RT.COR_TIPO.get(tipo, C.COR_CINZA)
    partes = [f'<div class="cab"><span class="nome">{RT.DIAS[data.weekday()] if data.weekday() < 5 else ""}</span>'
              f'<span class="data">{data:%d/%m}</span></div>',
              f'<span class="tipo" style="background:{cor}">{html.escape(RT.NOME_TIPO.get(tipo, tipo.title()))}</span>']
    for _, r in do_dia.iterrows():
        if r["LOJA"]:
            partes.append(f'<div class="loja">{html.escape(r["LOJA"])}</div>')
        for m in RT.motivos(r["MOTIVOS"]):
            partes.append(f'<span class="mot">{html.escape(m.capitalize())}</span>')
        if r["OBJETIVO"]:
            partes.append(f'<div class="txt"><b>Detalhes:</b> {html.escape(r["OBJETIVO"].capitalize())}</div>')
        if r["OBS"]:
            partes.append(f'<div class="txt"><b>Obs.:</b> {html.escape(r["OBS"].capitalize())}</div>')
        if r["TIPO"] in RT.TIPOS_PRESENCA and (r["COD_LOJA"], r["data"]) in chk_dia:
            partes.append('<div class="chk">Checklist enviado neste dia</div>')
    cartoes.append(f'<div class="fx-dia">{"".join(partes)}</div>')
st.markdown(f'<div class="fx-semana">{"".join(cartoes)}</div>', unsafe_allow_html=True)

# Resumo do coordenador no mês
mes = rot_v[(rot_v["COORDENADOR"] == coord) & (rot_v["competencia"] == ctx.comp)]
if len(mes):
    vis = RT.presencas(mes)
    ui.cards([
        dict(numero=mes.loc[mes["TIPO"] == "VISITA", "data"].nunique(), rotulo=f"Dias de visita em {mes_txt.split(' de ')[0]}",
             sub="no roteiro, já feitos e marcados à frente", cor=ui.VERDE_CLARO),
        dict(numero=mes.loc[mes["TIPO"] == "BASE", "data"].nunique(), rotulo=f"Dias na base em {mes_txt.split(' de ')[0]}",
             sub="no roteiro, já feitos e marcados à frente",
             cor=C.COR_AZUL),
        dict(numero=vis["COD_LOJA"].nunique(), rotulo=f"Lojas diferentes no roteiro de {mes_txt.split(' de ')[0]}", 
             sub=f"de {int((h['coordenador_mes'] == coord).sum())} na carteira", cor="#ffffff"),
    ], minimo=180)
