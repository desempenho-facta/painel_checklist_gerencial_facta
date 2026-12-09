import html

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
coords = sorted(h["coordenador_mes"].dropna().unique())
rot_v = rot[rot["COORDENADOR"].isin(coords)]

ui.faixa("Mostra <b>quem mandou o roteiro de cada semana e quando mandou</b>. O roteiro não é obrigatório, mas é "
         "indicado para todos os coordenadores.", pin="Para que serve")
ui.como_ler([
    "**Semana esperada:** cada semana do mês até a atual, para cada coordenador da visão. Com 7 coordenadores e "
    "2 semanas, são 14 semanas esperadas.",
    "**Semana que vira o mês:** conta nos dois meses. A semana de 30/11 a 04/12 é esperada em novembro e em dezembro.",
    "**Licença, afastamento e férias:** a semana em que a pessoa fica fora 3 dias úteis ou mais não é cobrada.",
    "**Com antecedência:** o roteiro chegou até o domingo antes da semana começar.",
    "**Alterado depois do envio:** o coordenador mudou o roteiro depois de mandar. Vale sempre a última versão.",
])

semanas = RT.semanas_do_mes(ctx.comp, ctx.hoje)
if not semanas:
    st.info("Ainda não há semanas deste mês para acompanhar.")
    st.stop()

aus = RT.periodos_ausencia(d["lojas"])
ad = RT.adesao(rot_v, coords, ctx.comp, ctx.hoje, aus)
fora_mes = ad[ad["semanas_mes"] == 0]                  # fora o mês inteiro: não são cobrados
cobrados = ad[ad["semanas_mes"] > 0]
env = RT.envios_semana(rot_v)
env = env[env["semana"].isin(semanas)]
fora_semana = {s: {c for c in coords if RT.ausente_na_semana(aus.get(c), s)} for s in semanas}
env_conta = env.loc[pd.Series([c not in fora_semana[s] for c, s in zip(env["COORDENADOR"], env["semana"])],
                                  index=env.index, dtype=bool)]
com = int((cobrados["semanas_com_roteiro"] > 0).sum())
possiveis = int(ad["semanas_mes"].sum())
feitas = int(ad["semanas_com_roteiro"].sum())
antes = int((env_conta["antecedencia"] == "Antes da semana").sum())
reed = int((env_conta["versoes"] > 1).sum())
n_semanas = len(semanas)
_hj = pd.Timestamp(ctx.hoje)
_hj = (_hj.tz_localize(None) if _hj.tzinfo else _hj)
ui.fonte([
    "<b>Fonte:</b> o formulário Roteiro de Visitas (aba Roteiro). Não usa o checklist. Quando a semana foi reenviada, "
    "vale a última versão; a data de envio é a do primeiro envio.",
    f"<b>Período:</b> as semanas de segunda a sexta com algum dia em {RG.MESES_PT[ctx.comp.month]}, até a semana atual: "
    + ", ".join(RT.rotulo_semana(s) for s in semanas) + f". Números de hoje, {_hj:%d/%m} às {_hj:%H:%M}.",
    "<b>Quem entra na conta:</b> os coordenadores desta visão pela hierarquia de hoje. A semana em que a pessoa fica "
    "3 dias úteis ou mais de férias, licença ou afastamento (datas do banco) não é cobrada.",
    "<b>O que não dá para saber aqui:</b> se a visita aconteceu de fato. Isso aparece em Checklist no dia da visita.",
])

ui.cards([
    dict(numero=f"{com} de {len(cobrados)}", rotulo="Coordenadores que mandaram roteiro",
         sub="mandaram pelo menos uma semana deste mês", cor=ui.cor_cobertura(com / len(cobrados) if len(cobrados) else None),
         ajuda="Não entram os coordenadores de licença, afastados ou de férias o mês inteiro."),
    dict(numero=ui.pct(feitas / possiveis if possiveis else None, 0), rotulo="Semanas com roteiro enviado",
         sub=f"{feitas} de {possiveis} semanas esperadas: {n_semanas} {'semana' if n_semanas == 1 else 'semanas'} "
             f"({', '.join(RT.rotulo_semana(s) for s in semanas)}) para {len(cobrados)} coordenadores"
             + (f", menos {len(cobrados) * n_semanas - possiveis} de férias, licença ou afastamento"
                if len(cobrados) * n_semanas > possiveis else ""), cor=ui.cor_cobertura(feitas / possiveis if possiveis else None),
         ajuda=f"Semanas esperadas: as {n_semanas} {'semana' if n_semanas == 1 else 'semanas'} do mês até agora, para "
               "cada coordenador da visão, sem as semanas de licença, afastamento ou férias. Exemplo: 10 coordenadores "
               "e 2 semanas dão 20 semanas esperadas; se 15 tiverem roteiro, a adesão é de 75%."),
    dict(numero=ui.pct(antes / feitas if feitas else None, 0), rotulo="Roteiros com antecedência",
         sub=f"{antes} de {feitas} chegaram antes da semana começar", cor=ui.cor_cobertura(antes / feitas if feitas else None)),
    dict(numero=reed, rotulo="Roteiros alterados depois de enviados",
         sub=ui.pct(reed / feitas if feitas else None, 0) + " dos roteiros do mês",
         cor=C.COR_AMBAR if reed else ui.VERDE_CLARO),
], minimo=190)
if len(fora_mes):
    nomes = ", ".join(f"{c.title()} ({sit.lower()})" for c, sit in zip(fora_mes["COORDENADOR"], fora_mes["situacao"]))
    ui.destaque(f"<b>Fora da cobrança neste mês:</b> {html.escape(nomes)}.")

c1, c2 = st.columns(2)
with c1:
    ui.secao("Quantos coordenadores mandaram roteiro em cada semana", "sem contar quem estava de férias ou licença; passe o mouse para ver quem faltou")
    por_sem = [int((env_conta["semana"] == s).sum()) for s in semanas]
    faltam = [sorted(set(coords) - fora_semana[s] - set(env.loc[env["semana"] == s, "COORDENADOR"])) for s in semanas]
    hover = [f"<b>Semana de {RT.rotulo_semana(s)}</b><br>Mandaram: {n} de {len(coords) - len(fora_semana[s])}"
             + (f" ({len(fora_semana[s])} de licença, afastado ou de férias)" if fora_semana[s] else "")
             + f"<br><br>Sem roteiro ({len(f)}):<br>" + ui.lista_hover([x.title() for x in f])
             for s, f, n in zip(semanas, faltam, por_sem)]
    ui.grafico(ui.barras_h(por_sem, [RT.rotulo_semana(s) for s in semanas], [C.COR_AZUL] * len(semanas),
                           altura=70 + 46 * len(semanas), hover=hover))
with c2:
    ui.secao("Quando o roteiro chegou", "comparado com a segunda-feira da semana; conta o primeiro envio")
    env = env_conta
    cont = [int((env["antecedencia"] == a).sum()) for a in RT.ORDEM_ANTECEDENCIA]
    cores = [ui.VERDE_CLARO, C.COR_AMBAR, "#E07020", ui.VERMELHO_CLARO]
    hover = []
    for a, n in zip(RT.ORDEM_ANTECEDENCIA, cont):
        e = env[env["antecedencia"] == a]
        nomes = sorted(f"{c.title()} ({s:%d/%m})" for c, s in zip(e["COORDENADOR"], e["semana"]))
        hover.append(f"<b>{a}: {n}</b><br>" + ui.lista_hover(nomes))
    ui.grafico(ui.barras_h(cont, RT.ORDEM_ANTECEDENCIA, cores, altura=70 + 46 * 4, hover=hover))

# Uso do tempo
rot_mes = rot_v[rot_v["competencia"] == ctx.comp]
R_mes = RG.MESES_PT[ctx.comp.month]
uso = RT.uso_do_tempo(rot_mes)
ui.secao(f"Dias de {R_mes} no roteiro de cada coordenador",
         f"todos os dias de {R_mes} já enviados, inclusive os que ainda vão chegar; cada dia conta no seu mês")
if uso.empty:
    st.caption("Nenhum roteiro neste mês.")
else:
    uso = uso.assign(_t=uso[RT.TIPOS].sum(axis=1)).sort_values("VISITA", ascending=True)
    fig = go.Figure()
    for t in RT.TIPOS:
        fig.add_bar(y=uso["COORDENADOR"].str.title(), x=uso[t], name=RT.NOME_TIPO[t], orientation="h",
                    marker_color=RT.COR_TIPO[t], hovertemplate=f"%{{y}}<br>{RT.NOME_TIPO[t]}: %{{x}} dias<extra></extra>")
    fig.update_layout(**{**ui.LAYOUT_GRAFICO, "showlegend": True}, barmode="stack", height=90 + 28 * len(uso),
                      legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom", traceorder="normal"), xaxis=dict(gridcolor="#3a3838"))
    ui.grafico(fig)

# Tabela por coordenador
regional = h.groupby("coordenador_mes")["regional_mes"].agg(lambda s: s.value_counts().index[0])
dias = uso.set_index("COORDENADOR")[RT.TIPOS] if not uso.empty else pd.DataFrame(columns=RT.TIPOS)
enviadas = set(zip(env_conta["COORDENADOR"], env_conta["semana"]))


def _semanas_txt(c):
    partes = []
    for s in semanas:
        if c in fora_semana[s]:
            marca = "fora (ausente)"
        else:
            marca = "enviado" if (c, s) in enviadas else "não enviado"
        partes.append(f"{s:%d/%m}: {marca}")
    return " · ".join(partes)


tab = pd.DataFrame({
    "Coordenador": ad["COORDENADOR"].str.title(),
    "Regional": ad["COORDENADOR"].map(regional.to_dict()).fillna("").str.title(),
    "Situação hoje": ad["situacao"],
    "Semanas enviadas": [("não cobrado no mês" if e == 0 else f"{f} de {e}")
                         for f, e in zip(ad["semanas_com_roteiro"], ad["semanas_mes"])],
    "Cada semana": ad["COORDENADOR"].map(_semanas_txt),
    "Enviadas antes da semana": ad["antes_da_semana"],
    "Alteradas depois do envio": ad["reeditadas"],
    f"Dias de visita em {R_mes}": ad["COORDENADOR"].map(dias["VISITA"].to_dict() if "VISITA" in dias else {}).fillna(0).astype(int),
    f"Dias de base em {R_mes}": ad["COORDENADOR"].map(dias["BASE"].to_dict() if "BASE" in dias else {}).fillna(0).astype(int),
    "Último envio": ad["ultimo_envio"].map(lambda x: "nunca enviou" if pd.isna(x) else f"{x:%d/%m/%Y}"),
    "_o": ad["adesao"].fillna(9),
}).sort_values(["_o", "Coordenador"]).drop(columns="_o")
ui.secao("Roteiros por coordenador", "quem está sem roteiro aparece primeiro; quem está de licença ou afastado, no fim")
st.dataframe(ui.estilo_tabela(tab, {"Situação hoje": {v: C.COR_AZUL for v in tab["Situação hoje"].unique() if v != "Ativo"}}),
             hide_index=True, use_container_width=True, height=min(38 * (len(tab) + 1), 720),
             column_config={"Coordenador": st.column_config.TextColumn(width=260, pinned=True),
                            "Regional": st.column_config.TextColumn(width=220),
                            "Situação hoje": st.column_config.TextColumn(width=200, help="Se a pessoa está ativa, de "
                                "férias, afastada ou de licença hoje, pelas datas do banco, atualizadas todo dia às 7h."),
                            "Semanas enviadas": st.column_config.TextColumn(width=150, help="Semanas do mês com "
                                "roteiro enviado, das semanas esperadas. Semanas de licença, afastamento ou férias ficam fora."),
                            "Cada semana": st.column_config.TextColumn(width=300, help="Cada semana do mês pela "
                                "segunda-feira em que começa."),
                            "Enviadas antes da semana": st.column_config.NumberColumn(
                                help="Roteiros que chegaram até o domingo antes da semana começar."),
                            "Alteradas depois do envio": st.column_config.NumberColumn(
                                help="Semanas em que o roteiro foi mudado depois de enviado. Vale a última versão."),
                            f"Dias de base em {R_mes}": st.column_config.NumberColumn(
                                help="Dias marcados como BASE: trabalho na loja que serve de base do coordenador.")})
