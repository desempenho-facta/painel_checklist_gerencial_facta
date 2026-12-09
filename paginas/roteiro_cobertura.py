import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import config as C
from core import dados
from core import regras as RG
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


MES = RG.MESES_PT[ctx.comp.month]
PERIODO = f"de 01/{ctx.comp:%m} até hoje ({_hoje:%d/%m})" if ctx.eh_mes_corrente else f"de {MES} inteiro"


def _sem_visita_txt(coord):
    d = inicio_coord.get(coord)
    return f"nenhuma desde o 1º roteiro ({RT.data_curta(d)})" if d is not None and pd.notna(d) \
        else "coordenador ainda sem roteiro"
ui.faixa("Mostra <b>se cada loja está recebendo visita do coordenador</b>, pelo roteiro. Use para decidir as "
         "próximas visitas: as lojas há mais tempo sem visita aparecem primeiro na lista do fim.", pin="Para que serve")
ui.fonte([
    "<b>Fonte:</b> o <b>roteiro</b> que o coordenador enviou, e não o checklist nem o GPS. Visita é um dia marcado "
    "como visita ou base na loja.",
    "<b>Atenção:</b> o painel considera feita a visita cujo dia já passou, porque o roteiro não confirma se ela "
    "aconteceu. Para conferir, use a tela Checklist no dia da visita.",
    f"<b>Período:</b> visitas feitas {PERIODO}; os dias seguintes do mês aparecem como marcados. "
    "Os dias sem visita olham todo o roteiro, não só o mês.",
    "<b>Lojas:</b> a carteira de hoje dos coordenadores que mandaram roteiro no mês. A visita conta mesmo que "
    "tenha sido de outro coordenador.",
    "<b>Score e Risco da tabela:</b> vêm do checklist da loja neste mês, os mesmos das telas Lojas e Risco e "
    "estrutura.",
])
ui.como_ler([
    f"**Meta:** pelo menos {RT.META_VISITAS} visita em cada loja no mês.",
    "**Visita:** um dia com duas lojas conta para as duas.",
    "**Score e Risco da tabela:** vêm do checklist da loja neste mês, os mesmos números das telas Lojas e "
    "Risco e estrutura. Ficam em branco se a loja ainda não tem checklist no mês.",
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
    dict(numero=ui.pct(visitadas / n, 0), rotulo="Lojas já visitadas no mês",
         sub=f"{visitadas} de {n} lojas, pelo roteiro {PERIODO}",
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
    ui.secao("Há quanto tempo cada loja não recebe visita", f"pelo roteiro, da última visita até hoje ({_hoje:%d/%m})")
    faixa = base["dias_sem_visita"].map(RT.faixa_sem_visita)
    cont = [int((faixa == f).sum()) for f in RT.ORDEM_SEM_VISITA]
    cores = [ui.VERDE_CLARO, C.COR_AMBAR, "#E07020", ui.VERMELHO_CLARO, "#8B1A1A"]
    hover = [f"<b>{f}: {c} lojas</b><br>" + ui.lista_hover(sorted(base.loc[faixa == f, "LOJA"])) for f, c in
             zip(RT.ORDEM_SEM_VISITA, cont)]
    ui.grafico(ui.barras_h(cont, RT.ORDEM_SEM_VISITA, cores, altura=70 + 44 * 5, hover=hover))
with c2:
    ui.secao(f"Meta de {MES}: pelo menos 1 visita por loja", f"pelo roteiro, {PERIODO}")
    cont = [int((base["situacao_meta"] == s).sum()) for s in RT.ORDEM_META]
    hover = [f"<b>{s}: {c} lojas</b><br>" + ui.lista_hover(sorted(base.loc[base["situacao_meta"] == s, "LOJA"]))
             for s, c in zip(RT.ORDEM_META, cont)]
    ui.grafico(ui.barras_h(cont, RT.ORDEM_META, [ui.VERDE_CLARO, C.COR_AMBAR, ui.VERMELHO_CLARO], altura=70 + 44 * 3,
                           hover=hover))

with st.expander("Ver todas as lojas de cada barra dos dois gráficos"):
    lista = pd.DataFrame({
        "Há quanto tempo sem visita": faixa,
        f"Meta de {MES}": base["situacao_meta"],
        "Loja": base["LOJA"],
        "Coordenador": base["coordenador_mes"].str.title(),
        f"Dias de visita em {MES} que já passaram": base["datas_feitas"],
        "Dias marcados à frente": base["datas_planejadas"],
    })
    lista["_o"] = lista["Há quanto tempo sem visita"].map({f: i for i, f in enumerate(RT.ORDEM_SEM_VISITA)})
    lista = lista.sort_values(["_o", "Loja"]).drop(columns="_o")
    st.dataframe(lista, hide_index=True, use_container_width=True, height=min(38 * (len(lista) + 1), 520))
    st.caption("O gráfico mostra no máximo 18 lojas ao passar o mouse; aqui estão todas. Use a seta no título de cada "
               "coluna para ordenar.")

# Concentração
top = base[base["visitas_mes"] > 0].sort_values(["visitas_mes", "visitas_feitas"], ascending=False).head(10)
if len(top):
    ui.secao(f"Lojas com mais dias no roteiro de {MES}", "o número é a quantidade de dias com a loja no roteiro")
    fig = go.Figure()
    fig.add_bar(y=top["LOJA"], x=top["visitas_feitas"], name="Dias que já passaram", orientation="h",
                marker_color=C.COR_AZUL, customdata=list(zip(top["datas_feitas"], top["dias_base_mes"])),
                hovertemplate="%{y}<br>Dias que já passaram: %{x} (%{customdata[0]})"
                              "<br>Dias de base no mês: %{customdata[1]}<extra></extra>")
    fig.add_bar(y=top["LOJA"], x=top["visitas_planejadas"], name="Dias marcados à frente", orientation="h",
                marker_color="#7FB3DD", customdata=top["datas_planejadas"],
                hovertemplate="%{y}<br>Dias marcados à frente: %{x} (%{customdata})<extra></extra>")
    fig.update_layout(**{**ui.LAYOUT_GRAFICO, "showlegend": True}, barmode="stack", height=110 + 34 * len(top),
                      yaxis=dict(autorange="reversed"), xaxis=dict(title="dias no roteiro", dtick=1),
                      legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"))
    ui.grafico(fig)
    st.caption("Azul escuro: dias do roteiro que já passaram. Azul claro: dias marcados para o resto do mês. "
               "Uma loja com muitos dias costuma ser a base de um coordenador; passe o mouse para ver as datas.")

# Prioridade
ui.secao("Próximas visitas: por onde começar", "as lojas há mais tempo sem visita aparecem primeiro")
f1, f3 = st.columns([1.2, 0.9], vertical_alignment="bottom")
filtro_meta = f1.multiselect("Situação no mês", RT.ORDEM_META, placeholder="Todas")
incluir_fora = f3.toggle("Incluir lojas sem roteiro", value=False,
                         help="Mostra também as lojas de coordenadores que não mandaram roteiro no mês.")
t = cb if incluir_fora else base
if filtro_meta:
    t = t[t["situacao_meta"].isin(filtro_meta)]

COL_SEM = "Sem visita há (roteiro)"
COL_FEITOS = f"Visitas feitas em {MES}"
COL_FRENTE = "Próximas visitas marcadas"
COL_RISCO = "Risco (checklist)"
COL_SCORE = "Score (checklist)"
tab = pd.DataFrame({
    "Loja": t["LOJA"],
    "Coordenador": t["coordenador_mes"].str.title(),
    "Situação no mês": t["situacao_meta"],
    COL_SEM: [_sem_visita_txt(c) if pd.isna(x) else f"{int(x)} dias (última em {RT.data_curta(u)})"
              for x, c, u in zip(t["dias_sem_visita"], t["coordenador_mes"], t["ultima_visita"])],
    COL_FEITOS: t["datas_feitas"],
    COL_FRENTE: [p if p else (f"próxima em {RT.data_curta(n)}" if pd.notna(n) else "")
                 for p, n in zip(t["datas_planejadas"], t["proxima_visita"])],
    COL_RISCO: t["risco"].fillna(""),
    COL_SCORE: t["score"].map(lambda v: "" if pd.isna(v) else ui.num(v)),
    # sem visita no roteiro: conta os dias desde o 1º roteiro do coordenador (meio dia a mais, para vir antes no empate)
    "_o": [x if pd.notna(x) else ((_hoje - inicio_coord[c]).days + 0.5 if c in inicio_coord else 10_000)
           for x, c in zip(t["dias_sem_visita"], t["coordenador_mes"])],
}).sort_values("_o", ascending=False).drop(columns="_o")

st.dataframe(ui.estilo_tabela(tab, {"Situação no mês": {RT.ORDEM_META[0]: C.COR_VERDE, RT.ORDEM_META[1]: C.COR_AMBAR,
                                                        RT.ORDEM_META[2]: C.COR_VERMELHO},
                                    COL_RISCO: ui.CORES_RISCO}),
             hide_index=True, use_container_width=True, height=min(38 * (len(tab) + 1), 720),
             column_config={
                 "Loja": st.column_config.TextColumn(width=220, pinned=True),
                 "Coordenador": st.column_config.TextColumn(width=170),
                 "Situação no mês": st.column_config.TextColumn(width=150,
                     help="Pelo roteiro: Já visitada = teve dia de visita ou base no mês que já passou."),
                 COL_SEM: st.column_config.TextColumn(width=210,
                     help="Conta pelo roteiro, não pelo checklist: dias desde o último dia de visita ou base que já "
                          "passou, de qualquer coordenador, olhando todo o roteiro."),
                 COL_FEITOS: st.column_config.TextColumn(width=150,
                     help="Datas deste mês em que o roteiro tinha a loja e que já passaram. A meta é pelo menos 1."),
                 COL_FRENTE: st.column_config.TextColumn(width=150,
                     help="Datas que ainda vão chegar com a loja no roteiro."),
                 COL_RISCO: st.column_config.TextColumn(width=120,
                     help="Nível de risco do checklist da loja neste mês, o mesmo da tela Risco e estrutura. "
                          "Em branco: a loja ainda não tem checklist no mês."),
                 COL_SCORE: st.column_config.TextColumn(width=90,
                     help="Score do checklist da loja neste mês (0 a 100)."),
             })
st.caption(f"{len(tab)} lojas.")
