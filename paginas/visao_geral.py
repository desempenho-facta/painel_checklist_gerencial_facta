import html

import streamlit as st

from core import config as C
from core import dados
from core import regras as R
from core import ui
from core.contexto import rankings

ctx = st.session_state["ctx"]
h_total = ctx.hier_total()
h = ctx.hier()
ind = R.indicadores(h)
rede = R.indicadores(h_total)

rk_coord, rk_reg = rankings(ctx.comp_iso)
texto = f"<b>{R.aviso_mes(rk_coord, ctx.comp, ctx.hoje.date())}</b>"
if ctx.eh_mes_corrente:
    texto += f" · {R.texto_prazo(ctx.hoje.date())}"
ui.faixa(texto, pin=R.rotulo_mes(ctx.comp))
if R.em_transicao(ctx.comp):
    ui.destaque("<b>Escala nova a partir de novembro de 2026.</b> Q1 a Q35 passaram de Sim ou Não para Nunca, Às vezes, "
                "Quase sempre e Sempre, então o score fica mais preciso e tende a cair um pouco. A faixa Madura "
                "passou a valer acima de 80 pontos (antes, 70), em todos os meses, para separar melhor as lojas.")

comp_rede = R.comparacao_rede(ind["score"], rede["score"]) if ctx.nivel != "rede" else ""
ui.cards([
    dict(numero=ind["preenchidas"], rotulo="Lojas preenchidas", sub=f"de {ind['carteira']} na carteira do mês",
         cor=ui.VERDE_CLARO, ajuda=C.AJUDA["carteira"]),
    dict(numero=ui.pct(ind["cobertura"]), rotulo="Cobertura",
         sub=f"{ind['preenchidas']} de {ind['carteira']} lojas da carteira",
         cor=ui.cor_cobertura(ind["cobertura"]), ajuda=C.AJUDA["cobertura"]),
    dict(numero=ind["pendentes"], rotulo="Lojas pendentes", sub=f"{ind['lojas_novas']} lojas novas",
         cor=ui.VERMELHO_CLARO if ind["pendentes"] else ui.VERDE_CLARO, ajuda=C.AJUDA["status"]),
    dict(numero=ui.num(ind["score"]), rotulo="Score médio",
         sub=f"rede em {ui.num(rede['score'])} · {comp_rede}" if comp_rede else "média das lojas que preencheram",
         cor=ui.cor_score(ind["score"]), ajuda=C.AJUDA["score"]),
    dict(numero=ui.pct(ind["pct_maduras"]), rotulo="Lojas maduras", sub=f"{ind['reativas']} reativas",
         cor=ui.VERDE_CLARO, ajuda=C.AJUDA["maturidade"]),
    dict(numero=ind["risco_critico"], rotulo="Risco crítico", sub=f"{ind['sem_chamados']} com demanda sem chamado",
         cor=ui.VERMELHO_CLARO if ind["risco_critico"] else ui.VERDE_CLARO, ajuda=C.AJUDA["risco"]),
], minimo=160)

# Posição no ranking (visão de coordenador ou regional)
if ctx.nivel in ("coordenador", "regional"):
    rk = rk_coord if ctx.nivel == "coordenador" else rk_reg
    linha = rk[rk["nome"] == ctx.nome]
    if len(linha):
        lr = linha.iloc[0]
        ord_ = "º" if ctx.nivel == "coordenador" else "ª"
        ui.cards([
            dict(numero=f"{lr['pos_cobertura']}{ord_} de {len(rk)}", rotulo="Posição em cobertura",
                 sub=f"cobertura ajustada {ui.pct(lr['cobertura_ajustada'])}", ajuda=C.AJUDA["cobertura_ajustada"]),
            dict(numero=f"{lr['pos_score']}{ord_} de {len(rk)}", rotulo="Posição em score",
                 sub=f"score {ui.num(lr['score'])}", ajuda=C.AJUDA["score"]),
        ], minimo=260)
    else:
        st.info("Sem posição no ranking neste mês.")

# Lojas sem supervisor em destaque
esp = h[h["supervisao_especial"]]
if len(esp):
    texto = (f"<b>{len(esp)} {'loja' if len(esp) == 1 else 'lojas'} sem supervisor neste mês.</b> Elas contam na "
             "cobertura e no score, mas as perguntas que dependem do supervisor não valem no score: ele usa só as "
             "demais, na mesma escala de 0 a 100. O nível de risco é avaliado normalmente.")
    if len(esp) <= 12:
        nomes = ", ".join(f"{l.split(' - ')[1].replace('LOJA ', '').title() if ' - ' in l else l} ({s})"
                          for l, s in zip(esp["LOJA"], esp["tipo_especial"]))
        texto += " " + nomes
    else:
        por_tipo = esp["tipo_especial"].value_counts()
        texto += " " + "; ".join(f"{t}: {n}" for t, n in por_tipo.items()) + ". A lista está na tela Lojas."
    ui.destaque(texto)

# Lojas cadastradas ainda sem coordenador ou regional: fora de tudo, só o aviso para a Monitoria
sd = dados.carregar()["lojas_sem_dono"]
if ctx.perfil == "monitoria" and ctx.nivel == "rede" and len(sd):
    nomes = ", ".join(html.escape(l.title()) for l in sd["LOJA"])
    ui.destaque(f"<b>{len(sd)} {'loja cadastrada' if len(sd) == 1 else 'lojas cadastradas'} ainda sem coordenador "
                f"ou regional</b> ficam fora do formulário, da carteira e do ranking até o cadastro definir quem "
                f"cuida delas: {nomes}.")

g1, g2 = st.columns(2)
with g1:
    st.markdown("**Situação das lojas no mês**", help=C.AJUDA["status"])
    ordem = list(ui.CORES_STATUS)
    cont = h["status"].value_counts().reindex(ordem).fillna(0).astype(int)
    hover = [f"<b>{s}: {cont[s]} lojas</b><br>" + ui.lista_hover(sorted(h.loc[h["status"] == s, "LOJA"])) for s in ordem]
    ui.grafico(ui.barras_h(cont.values, ordem, [ui.CORES_STATUS[s] for s in ordem], altura=280, hover=hover))
    st.caption("Passe o mouse nas barras para ver as lojas.")
with g2:
    st.markdown("**Maturidade das lojas que preencheram**", help=C.AJUDA["maturidade"])
    pre = h[(h["status"] == "Preencheu") & h["conta"]]
    ordem = list(ui.CORES_MATURIDADE)
    cont = pre["maturidade"].value_counts().reindex(ordem).fillna(0).astype(int)
    hover = [f"<b>{m}: {cont[m]} lojas</b><br><i>{C.DEFINICAO_MATURIDADE[m]}</i><br><br>"
             + ui.lista_hover(sorted(pre.loc[pre["maturidade"] == m, "LOJA"]), limite=12) for m in ordem]
    ui.grafico(ui.barras_h(cont.values, ordem, list(ui.CORES_MATURIDADE.values()), altura=280, hover=hover))
    st.caption("Passe o mouse nas barras para ver o que cada nível significa e quais lojas estão nele.")
