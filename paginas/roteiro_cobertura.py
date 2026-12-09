import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import config as C
from core import dados
from core import roteiro as RT
from core import ui

ctx = st.session_state["ctx"]
d = dados.carregar()
h = ctx.hier()
rot = d["roteiro"]

inicio_rot = RT.inicio_do_roteiro(rot)
inicio_txt = RT.data_curta(inicio_rot) if pd.notna(inicio_rot) else "o início"
# Primeiro dia do roteiro de cada coordenador: muitos começaram a usar o roteiro depois de 29/06,
# então "sem visita" se mede a partir do primeiro roteiro de quem cuida da loja hoje.
_v = rot[rot["vigente"]] if len(rot) else rot
inicio_coord = _v.groupby("COORDENADOR")["data"].min().to_dict() if len(_v) else {}
_hoje = pd.Timestamp(ctx.hoje)
_hoje = (_hoje.tz_localize(None) if _hoje.tzinfo else _hoje).normalize()


def _sem_visita_txt(coord):
    d = inicio_coord.get(coord)
    return f"nenhuma desde o 1º roteiro ({RT.data_curta(d)})" if d is not None and pd.notna(d) \
        else "coordenador ainda sem roteiro"
ui.faixa("Mostra <b>se cada loja está recebendo visita do coordenador</b>, pelo roteiro. Use para decidir as "
         "próximas visitas: as lojas há mais tempo sem visita aparecem primeiro na lista do fim.", pin="Para que serve")
ui.como_ler([
    f"**Meta:** pelo menos {RT.META_VISITAS} visita em cada loja no mês.",
    "**Visita:** dia de visita ou de base na loja, no roteiro enviado. Um dia com duas lojas conta para as duas. "
    "O painel considera feito o dia do roteiro que já passou; ainda não confere com o checklist.",
    "**Feita e planejada:** feita é o dia que já passou; planejada é o dia que ainda vai chegar, neste mês.",
    f"**Mês:** cada dia conta no seu mês. A semana de 30/11 a 04/12, por exemplo, tem o dia 30 em novembro e os "
    "dias 01 a 04 em dezembro.",
    "**Dias desde a última visita:** dias desde a última visita feita até hoje, olhando todo o roteiro e não só "
    "o mês. Quando a loja nunca apareceu no roteiro, a tabela mostra desde quando o coordenador atual manda roteiro.",
    "**Licença, afastamento e férias:** as lojas de quem está fora o mês inteiro não entram nos números.",
])

cb = RT.cobertura(h, rot, d["respostas"], ctx.comp, ctx.hoje)
cb = cb.merge(h[["COD_LOJAS", "LOJA", "regional_mes", "score", "risco", "maturidade", "status"]], on="COD_LOJAS", how="left")
com_rot = set(rot.loc[rot["vigente"] & (rot["competencia"] == ctx.comp), "COORDENADOR"])
cb["tem_roteiro"] = cb["coordenador_mes"].isin(com_rot)
# Coordenador fora o mês inteiro (licença, afastamento ou férias): as lojas dele não são cobradas
aus = RT.periodos_ausencia(d["lojas"])
semanas = RT.semanas_do_mes(ctx.comp, ctx.hoje)
fora_mes = {c for c in cb["coordenador_mes"].unique()
            if semanas and all(RT.ausente_na_semana(aus.get(c), s) for s in semanas)}
cb["ausente"] = cb["coordenador_mes"].isin(fora_mes)
base = cb[cb["tem_roteiro"] & ~cb["ausente"]]
fora = cb[~cb["tem_roteiro"] & ~cb["ausente"]]

if base.empty:
    st.info("Nenhum coordenador desta visão mandou roteiro neste mês, então ainda não há visitas para mostrar.")
    st.stop()

n = len(base)
visitadas = int((base["situacao_meta"] == RT.ORDEM_META[0]).sum())
so_plan = int((base["situacao_meta"] == RT.ORDEM_META[1]).sum())
sem = int((base["situacao_meta"] == RT.ORDEM_META[2]).sum())
mais30 = int((base["dias_sem_visita"].isna() | (base["dias_sem_visita"] > 30)).sum())
alerta = base[(base["risco"].isin(["Risco crítico", "Risco alto"]) | (base["maturidade"] == "Reativa"))
              & (base["visitas_mes"] == 0)]

ui.cards([
    dict(numero=ui.pct(visitadas / n, 0), rotulo="Lojas já visitadas no mês", sub=f"{visitadas} de {n} lojas cumpriram a meta",
         cor=ui.cor_cobertura(visitadas / n),
         ajuda=f"Lojas com pelo menos {RT.META_VISITAS} dia de visita ou base no roteiro deste mês que já passou."),
    dict(numero=so_plan, rotulo="Lojas com visita só planejada", sub="ainda não visitadas, mas com dia marcado no mês",
         cor=C.COR_AMBAR if so_plan else ui.VERDE_CLARO),
    dict(numero=sem, rotulo="Lojas sem visita no mês", sub="nem feita nem planejada até o fim do mês",
         cor=ui.VERMELHO_CLARO if sem else ui.VERDE_CLARO),
    dict(numero=mais30, rotulo="Lojas há mais de 30 dias sem visita", sub="ou sem visita desde o 1º roteiro do coordenador",
         cor=ui.VERMELHO_CLARO if mais30 else ui.VERDE_CLARO),
    dict(numero=len(alerta), rotulo="Lojas com problema e sem visita no mês", sub="risco alto ou crítico, ou maturidade Reativa",
         cor=ui.VERMELHO_CLARO if len(alerta) else ui.VERDE_CLARO,
         ajuda="Lojas com risco alto ou crítico, ou maturidade Reativa no checklist do mês, sem nenhum dia no roteiro do mês."),
], minimo=170)
if len(fora):
    st.caption(f"Os números acima contam só as {n} lojas dos coordenadores que mandaram roteiro neste mês. "
               f"As outras {len(fora)} lojas são de coordenadores sem roteiro e aparecem na lista do fim, se você "
               "ligar a opção Incluir lojas sem roteiro.")
if fora_mes:
    nomes = ", ".join(sorted(c.title() for c in fora_mes))
    st.caption(f"Fora da conta por licença, afastamento ou férias no mês inteiro: {nomes}.")

c1, c2 = st.columns(2)
with c1:
    ui.secao("Há quanto tempo cada loja não recebe visita", "última visita feita, olhando todo o roteiro")
    faixa = base["dias_sem_visita"].map(RT.faixa_sem_visita)
    cont = [int((faixa == f).sum()) for f in RT.ORDEM_SEM_VISITA]
    cores = [ui.VERDE_CLARO, C.COR_AMBAR, "#E07020", ui.VERMELHO_CLARO, "#8B1A1A"]
    hover = [f"<b>{f}: {c} lojas</b><br>" + ui.lista_hover(sorted(base.loc[faixa == f, "LOJA"])) for f, c in
             zip(RT.ORDEM_SEM_VISITA, cont)]
    ui.grafico(ui.barras_h(cont, RT.ORDEM_SEM_VISITA, cores, altura=70 + 44 * 5, hover=hover))
with c2:
    ui.secao("Meta do mês: pelo menos 1 visita por loja", "passe o mouse para ver as lojas")
    cont = [int((base["situacao_meta"] == s).sum()) for s in RT.ORDEM_META]
    hover = [f"<b>{s}: {c} lojas</b><br>" + ui.lista_hover(sorted(base.loc[base["situacao_meta"] == s, "LOJA"]))
             for s, c in zip(RT.ORDEM_META, cont)]
    ui.grafico(ui.barras_h(cont, RT.ORDEM_META, [ui.VERDE_CLARO, C.COR_AMBAR, ui.VERMELHO_CLARO], altura=70 + 44 * 3,
                           hover=hover))

# Concentração
top = base[base["visitas_mes"] > 0].sort_values(["visitas_mes", "visitas_feitas"], ascending=False).head(10)
if len(top):
    ui.secao("Lojas com mais dias no roteiro do mês", "feitos e planejados; dias de base entram aqui")
    fig = go.Figure()
    fig.add_bar(y=top["LOJA"], x=top["visitas_feitas"], name="Já feitos", orientation="h", marker_color=C.COR_AZUL,
                customdata=top["dias_base_mes"],
                hovertemplate="%{y}<br>Já feitos: %{x}<br>Dias de base no mês: %{customdata}<extra></extra>")
    fig.add_bar(y=top["LOJA"], x=top["visitas_planejadas"], name="Planejados", orientation="h",
                marker_color="#7FB3DD", hovertemplate="%{y}<br>Planejados: %{x}<extra></extra>")
    fig.update_layout(**{**ui.LAYOUT_GRAFICO, "showlegend": True}, barmode="stack", height=90 + 34 * len(top),
                      yaxis=dict(autorange="reversed"),
                      legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"))
    ui.grafico(fig)
    st.caption("Uma loja com muitos dias costuma ser a base de um coordenador. Passe o mouse para ver quantos dias são de base.")

# Prioridade
ui.secao("Próximas visitas: por onde começar", "as lojas há mais tempo sem visita aparecem primeiro")
f1, f3 = st.columns([1.2, 0.9], vertical_alignment="bottom")
filtro_meta = f1.multiselect("Situação no mês", RT.ORDEM_META, placeholder="Todas")
incluir_fora = f3.toggle("Incluir lojas sem roteiro", value=False,
                         help="Mostra também as lojas de coordenadores que não mandaram roteiro no mês.")
t = cb if incluir_fora else base
if filtro_meta:
    t = t[t["situacao_meta"].isin(filtro_meta)]

tab = pd.DataFrame({
    "Loja": t["LOJA"],
    "Coordenador": t["coordenador_mes"].str.title(),
    "Dias desde a última visita": [_sem_visita_txt(c) if pd.isna(x) else str(int(x))
                                   for x, c in zip(t["dias_sem_visita"], t["coordenador_mes"])],
    "Última visita": t["ultima_visita"].map(RT.data_curta),
    "Próxima visita marcada": t["proxima_visita"].map(RT.data_curta),
    "Visitas feitas no mês": t["visitas_feitas"],
    "Visitas planejadas no mês": t["visitas_planejadas"],
    "Situação no mês": t["situacao_meta"],
    "Score": t["score"].map(lambda v: "" if pd.isna(v) else ui.num(v)),
    "Risco": t["risco"].fillna(""),
    # sem visita no roteiro: conta os dias desde o 1º roteiro do coordenador (meio dia a mais, para vir antes no empate)
    "_o": [x if pd.notna(x) else ((_hoje - inicio_coord[c]).days + 0.5 if c in inicio_coord else 10_000)
           for x, c in zip(t["dias_sem_visita"], t["coordenador_mes"])],
}).sort_values("_o", ascending=False).drop(columns="_o")

st.dataframe(ui.estilo_tabela(tab, {"Situação no mês": {RT.ORDEM_META[0]: C.COR_VERDE, RT.ORDEM_META[1]: C.COR_AMBAR,
                                                        RT.ORDEM_META[2]: C.COR_VERMELHO},
                                    "Risco": ui.CORES_RISCO}),
             hide_index=True, use_container_width=True, height=min(38 * (len(tab) + 1), 720),
             column_config={
                 "Loja": st.column_config.TextColumn(width=280, pinned=True),
                 "Coordenador": st.column_config.TextColumn(width=240),
                 "Dias desde a última visita": st.column_config.TextColumn(width=260,
                     help="Dias desde o último dia de visita ou base que já passou, em todo o roteiro, "
                          "de qualquer coordenador."),
                 "Visitas feitas no mês": st.column_config.NumberColumn(
                     help="Dias de visita ou base na loja neste mês que já passaram. A meta é pelo menos 1."),
                 "Visitas planejadas no mês": st.column_config.NumberColumn(
                     help="Dias de visita ou base na loja ainda à frente, neste mês."),
             })
st.caption(f"{len(tab)} lojas.")
