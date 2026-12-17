"""
Estado compartilhado entre as telas: mês selecionado, visão (rede, regional ou coordenador) e loja.

Cada app tem um perfil:
    monitoria    visão da rede, com troca livre entre rede, regional e coordenador;
    regional     só a visão de regional;
    coordenador  só a visão de coordenador.

Enquanto o login com a conta Microsoft não existe, a pessoa escolhe o nome nos
filtros do cabeçalho (acesso amplo, decisão de 27/10/2026). Quando o login entrar,
basta ligar TRAVAR_POR_EMAIL nos secrets: o nome passa a vir do e-mail de quem
abriu o app, pela aba de lojas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd
import streamlit as st

from . import config as C
from . import dados, regras

PERFIS = {
    "monitoria": {"titulo": "Monitoria & Desempenho", "niveis": ["Rede", "Regional", "Coordenador"]},
    "regional": {"titulo": "Regionais", "niveis": ["Regional"]},
    "coordenador": {"titulo": "Coordenadores", "niveis": ["Coordenador"]},
}


@st.cache_data(ttl=600, show_spinner=False)
def hierarquia(comp_iso: str) -> pd.DataFrame:
    d = dados.carregar()
    return regras.hierarquia_do_mes(d["validos"], d["lojas"], pd.Timestamp(comp_iso))


@st.cache_data(ttl=600, show_spinner=False)
def rankings(comp_iso: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = dados.carregar()
    h = hierarquia(comp_iso)
    return regras.ranking(h, "coordenador", d["lojas"]), regras.ranking(h, "regional", d["lojas"])


@dataclass
class Contexto:
    comp: pd.Timestamp
    nivel: str            # 'rede', 'regional' ou 'coordenador'
    nome: str | None
    hoje: datetime
    perfil: str = "monitoria"
    loja: object = None         # código da loja escolhida na caixa Loja (abre o Diagnóstico)
    loja_rotulo: str | None = None

    @property
    def comp_iso(self) -> str:
        return self.comp.strftime("%Y-%m-%d")

    @property
    def rotulo_visao(self) -> str:
        if self.nivel == "rede":
            return "Rede própria"
        return f"{'Regional' if self.nivel == 'regional' else 'Coordenador'}: {self.nome.title()}"

    @property
    def eh_mes_corrente(self) -> bool:
        return regras.inicio_do_mes(self.hoje) == self.comp

    def hier_total(self) -> pd.DataFrame:
        return hierarquia(self.comp_iso)

    def hier(self) -> pd.DataFrame:
        return regras.filtrar_visao(self.hier_total(), self.nivel, self.nome)


def email_do_visitante() -> str | None:
    """E-mail de quem abriu o app, quando o login estiver ligado. Sem login, None."""
    try:
        u = st.user
        if getattr(u, "is_logged_in", False) or u.get("email"):
            return (u.get("email") or "").strip().lower() or None
    except Exception:
        return None
    return None


def _nome_pelo_email(lojas: pd.DataFrame, nivel: str, email: str | None) -> str | None:
    if not email:
        return None
    col_nome, col_email = ("REGIONAL", "EMAIL_REGIONAL") if nivel == "regional" else ("COORDENADOR", "EMAIL_COORDENADOR")
    achou = lojas.loc[lojas[col_email] == email, col_nome]
    return achou.iloc[0] if len(achou) else None


def _travar_por_email() -> bool:
    try:
        return bool(st.secrets.get("TRAVAR_POR_EMAIL", False))
    except Exception:
        return False


TODOS = "__todos__"


def _rotulo_todos(texto: str):
    return lambda v: texto if v == TODOS else str(v).title()


# O valor escolhido fica guardado em fx_reg, fx_coord e fx_loja. As chaves ctx_* são só das caixas:
# o Streamlit pode limpar o estado de uma caixa ao trocar de tela, e assim a escolha não se perde.
_GUARDA = {"ctx_reg": "fx_reg", "ctx_coord": "fx_coord", "ctx_loja": "fx_loja"}


def _guardar(chave_caixa: str):
    st.session_state[_GUARDA[chave_caixa]] = st.session_state.get(chave_caixa)


def _ao_mudar_regional():
    # Trocou a regional: o coordenador e a loja só ficam se ainda forem dessa regional (conferido em filtros).
    _guardar("ctx_reg")
    st.session_state["fx_reg_mudou"] = True


def _ao_mudar_coordenador():
    _guardar("ctx_coord")
    st.session_state["fx_coord_mudou"] = True


def _ao_mudar_loja():
    # Escolheu uma loja: o painel abre o Diagnóstico dela (ver app_base.rodar).
    _guardar("ctx_loja")
    if st.session_state.get("fx_loja") not in (None, TODOS):
        st.session_state["fx_ir_diagnostico"] = True
        st.session_state["fx_loja_mudou"] = True


def _valor_valido(chave_caixa: str, opcoes: list, padrao):
    """Confere o valor guardado contra as opções do momento e prepara a caixa com ele."""
    guarda = _GUARDA[chave_caixa]
    if st.session_state.get(guarda) not in opcoes:
        st.session_state[guarda] = padrao
    st.session_state[chave_caixa] = st.session_state[guarda]


def filtros(perfil: str = "monitoria") -> Contexto:
    """
    Filtros no cabeçalho de todas as telas: período e as caixas Regional, Coordenador e Loja em cascata.

    Monitoria:    Regional (Todas ou uma), Coordenador (Todos ou um) e Loja (Todas ou uma).
    Regionais:    Regional (a própria), Coordenador (Todos ou um da regional) e Loja.
    Coordenadores: Coordenador (o próprio) e Loja.

    A visão sai das caixas: com coordenador escolhido, visão do coordenador; só com regional, visão da
    regional; sem nada, a rede. Escolher a regional filtra os coordenadores, escolher o coordenador
    filtra as lojas, e escolher uma loja preenche a regional e o coordenador dela e abre o Diagnóstico.
    Todas as caixas aceitam busca: é só digitar parte do nome ou o código da loja.
    """
    d = dados.carregar()
    hoje = datetime.now(C.FUSO)
    meses = sorted(d["validos"]["competencia"].unique(), reverse=True)
    atual = regras.inicio_do_mes(hoje)
    if atual not in meses:
        meses = [atual] + meses
    meses = [pd.Timestamp(m) for m in meses]

    # Atalho por link: ?visao=coordenador&nome=NOME%20DO%20COORDENADOR&mes=2026-08 ou ?loja=18900
    qp = st.query_params
    if "ctx_iniciado" not in st.session_state:
        st.session_state["ctx_iniciado"] = True
        if qp.get("mes"):
            alvo = pd.Timestamp(qp["mes"] + "-01")
            if alvo in meses:
                st.session_state["ctx_comp"] = alvo
        if qp.get("visao") in ("regional", "coordenador") and qp.get("nome"):
            st.session_state["fx_reg" if qp["visao"] == "regional" else "fx_coord"] = qp["nome"].upper()
        if qp.get("loja"):
            st.session_state["fx_loja_link"] = str(qp["loja"]).strip()

    mostra_regional = perfil in ("monitoria", "regional")
    larguras = [1.1, 1.6, 1.8, 2.4, 1.2] if mostra_regional else [1.1, 1.8, 2.4, 1.2]
    cols = st.container(key="fx_filtros").columns(larguras, vertical_alignment="bottom")
    with cols[0]:
        comp = st.selectbox("Período", meses, format_func=regras.rotulo_mes, key="ctx_comp")
    h = hierarquia(pd.Timestamp(comp).strftime("%Y-%m-%d"))
    trava = _travar_por_email()

    # Loja vinda do link: preenche a regional e o coordenador dela
    link = st.session_state.pop("fx_loja_link", None)
    if link:
        achou = h[h["COD_LOJAS"].astype(str) == link]
        if len(achou):
            st.session_state["fx_loja"] = achou["COD_LOJAS"].iloc[0]
            st.session_state["fx_loja_mudou"] = True
            st.session_state["fx_ir_diagnostico"] = True

    # Escolheu uma loja: a regional e o coordenador passam a ser os dela
    if st.session_state.pop("fx_loja_mudou", False):
        linha = h[h["COD_LOJAS"] == st.session_state.get("fx_loja")]
        if len(linha):
            if perfil == "monitoria":
                st.session_state["fx_reg"] = linha["regional_mes"].iloc[0]
            if perfil in ("monitoria", "regional"):
                st.session_state["fx_coord"] = linha["coordenador_mes"].iloc[0]
    reg_mudou = st.session_state.pop("fx_reg_mudou", False)
    coord_mudou = st.session_state.pop("fx_coord_mudou", False)

    i = 1
    # Regional
    if mostra_regional:
        regionais = sorted(h["regional_mes"].dropna().unique())
        with cols[i]:
            if perfil == "regional" and trava:
                reg = _nome_pelo_email(d["lojas"], "regional", email_do_visitante())
                if reg is None:
                    st.error("Seu e-mail não está na aba de lojas como regional. Fale com a Monitoria.")
                    st.stop()
                st.text_input("Regional", reg.title(), disabled=True)
            else:
                opcoes = regionais if perfil == "regional" else [TODOS] + regionais
                _valor_valido("ctx_reg", opcoes, opcoes[0])
                reg = st.selectbox("Regional", opcoes, key="ctx_reg", on_change=_ao_mudar_regional,
                                   format_func=_rotulo_todos("Todas as regionais"),
                                   help="Digite para buscar. Escolher a regional filtra os coordenadores e as lojas.")
        i += 1
    else:
        reg = TODOS
    h_reg = h if reg == TODOS else h[h["regional_mes"] == reg]

    # Coordenador
    coordenadores = sorted(h_reg["coordenador_mes"].dropna().unique())
    with cols[i]:
        if perfil == "coordenador":
            if trava:
                coord = _nome_pelo_email(d["lojas"], "coordenador", email_do_visitante())
                if coord is None:
                    st.error("Seu e-mail não está na aba de lojas como coordenador. Fale com a Monitoria.")
                    st.stop()
                st.text_input("Coordenador", coord.title(), disabled=True)
            else:
                _valor_valido("ctx_coord", coordenadores, coordenadores[0] if coordenadores else None)
                coord = st.selectbox("Coordenador", coordenadores, key="ctx_coord", on_change=_ao_mudar_coordenador,
                                     format_func=str.title, help="Digite para buscar.")
        else:
            opcoes = [TODOS] + coordenadores
            if reg_mudou and st.session_state.get("fx_coord") not in opcoes:
                st.session_state["fx_coord"] = TODOS
            _valor_valido("ctx_coord", opcoes, TODOS)
            coord = st.selectbox("Coordenador", opcoes, key="ctx_coord", on_change=_ao_mudar_coordenador,
                                 format_func=_rotulo_todos("Todos os coordenadores"),
                                 help="Digite para buscar. Mostra só os coordenadores da regional escolhida.")
    i += 1
    h_coord = h_reg if coord in (TODOS, None) else h_reg[h_reg["coordenador_mes"] == coord]

    # Loja
    lojas_op = h_coord.sort_values("LOJA")[["COD_LOJAS", "LOJA"]].drop_duplicates("COD_LOJAS")
    rotulos = dict(zip(lojas_op["COD_LOJAS"], lojas_op["LOJA"].astype(str)))
    opcoes = [TODOS] + list(rotulos)
    if (reg_mudou or coord_mudou) and st.session_state.get("fx_loja") not in opcoes:
        st.session_state["fx_loja"] = TODOS
    _valor_valido("ctx_loja", opcoes, TODOS)
    with cols[i]:
        loja = st.selectbox("Loja", opcoes, key="ctx_loja", on_change=_ao_mudar_loja,
                            format_func=lambda v: "Todas as lojas" if v == TODOS else _rotulo_loja(v, rotulos),
                            help="Digite o nome ou o código da loja. Ao escolher, o painel abre o Diagnóstico dela.")
    with cols[-1]:
        if st.button("Recarregar dados", use_container_width=True,
                     help=f"Dados: {d['origem']}. Atualizado em {d['carregado_em']:%d/%m/%Y às %H:%M}. "
                          "Os dados se renovam sozinhos a cada 10 minutos."):
            st.cache_data.clear()
            st.rerun()

    if coord not in (TODOS, None):
        nivel, nome = "coordenador", coord
    elif reg != TODOS:
        nivel, nome = "regional", reg
    else:
        nivel, nome = "rede", None
    return Contexto(comp=pd.Timestamp(comp), nivel=nivel, nome=nome, hoje=hoje, perfil=perfil,
                    loja=None if loja == TODOS else loja,
                    loja_rotulo=None if loja == TODOS else rotulos.get(loja))


def _rotulo_loja(cod, rotulos: dict) -> str:
    texto = rotulos.get(cod, str(cod))
    return texto if texto.split(" ")[0] == str(cod) else f"{cod} - {texto}"


# Compatibilidade com o nome antigo
barra_lateral = filtros
