# Painel Checklist Gerencial Facta

Painel em Streamlit que substitui os três arquivos do Power BI (Coordenador, Regional e Monitoria & Desempenho).
Fica separado do app do formulário: lê a planilha CheckListAcompanhamento e só escreve na aba Atuacoes_Chamados
(atuação da monitoria nos chamados da Q36, apenas pelo app da monitoria).

## Três apps, um código

| Arquivo | Para quem | O que mostra |
|---|---|---|
| `app_monitoria.py` | Monitoria & Desempenho | Rede, regional ou coordenador, todas as telas |
| `app_regional.py` | Regionais | Só visão de regional, ranking de coordenadores e de regionais, férias |
| `app_coordenador.py` | Coordenadores | Só visão de coordenador, ranking de coordenadores, sem férias |

Cada app é publicado separado, com a própria lista de acesso. As regras ficam num lugar só (`core/`),
então os três sempre mostram os mesmos números.

## Telas

Painel: Visão geral, Lojas, Diagnóstico da loja, Mês a mês.
Leituras: Pontos de atenção, O treino está funcionando?, Risco e estrutura, Casos graves.
Roteiro: Roteiros enviados, Visitas às lojas, Agenda da semana e Checklist no dia da visita.
Rede: Ranking, Controle de férias (só Monitoria e Regionais).

O menu das telas fica no topo. Logo abaixo do cabeçalho ficam os filtros (desde 17/12/2026): Período e as caixas
Regional, Coordenador e Loja, em cascata e com busca (é só digitar parte do nome ou o código da loja).
Escolher a regional filtra os coordenadores; escolher o coordenador filtra as lojas; escolher uma loja preenche
a regional e o coordenador dela e abre o Diagnóstico da loja. A visão sai das caixas: com coordenador escolhido,
visão do coordenador; só com regional, visão da regional; sem nada, a rede. No app das Regionais a caixa
Regional é a da própria regional; no dos Coordenadores só aparecem Coordenador e Loja.
Também dá para abrir direto por link: `?visao=coordenador&nome=NOME%20DO%20COORDENADOR&mes=2026-09` ou `?loja=18900`

## Regras

Todas as regras de negócio estão em `core/regras.py` e os parâmetros (pesos, limiares, K do ranking,
textos de ajuda) em `core/config.py`. O que tem nome real (apelidos de coordenador e casos antigos de
loja sem supervisor) fica nos secrets, porque o repositório é público.
A documentação completa das regras está no arquivo BASE_REGRAS_PAINEL_CHECKLIST.md.

Principais pontos:
1. Vale o último preenchimento de cada loja no mês.
2. Loja sem supervisor (no código, supervisao_especial): LOJA SEM SUPERVISOR, SUPERVISOR EM LICENÇA,
   SUPERVISOR DE FÉRIAS, ou o próprio coordenador como supervisor (primeiro nome e pelo menos um sobrenome
   iguais; só o primeiro nome não basta). Desde 07/12/2026 a loja segue no score, na cobertura e no ranking,
   mas as 10 perguntas do supervisor (PERGUNTAS_DO_SUPERVISOR: Q8, Q18, Q24, Q26, Q29 a Q34) não valem. Cada
   bloco é calculado só com as perguntas que valem, com o mesmo peso, então o score continua de 0 a 100 e a
   loja não ganha ponto pelas anuladas. O risco fica "Não avaliado" (as três perguntas de risco são do supervisor).
3. Coordenador e regional do mês: o do preenchimento do mês. Sem preenchimento, o do preenchimento anterior,
   desde que essa pessoa tenha preenchido alguma loja naquele mês. Senão, o atual do cadastro.
4. Ranking por cobertura ajustada: (preenchidas + 3 x média da rede) / (carteira + 3).
5. Caso grave: preenchimento com Risco crítico, Reativa, Sem treino e sem domínio (antes Quadrante crítico),
   Treino ineficaz ou Ciclo frágil. A explicação de cada sinal fica em EXPLICA_SINAIS.
   O tempo conta os preenchimentos seguidos com sinal; mês sem preenchimento não zera.
6. Roteiro de visitas (core/roteiro.py, aba Roteiro): vale a versão mais recente de cada semana. Meta de pelo
   menos 1 dia na loja por mês (desde 08/12/2026), contando só os dias que já passaram; os dias à frente aparecem
   como planejados. Cada dia conta no seu mês (a semana de 30/11 a 04/12 é esperada nos dois meses). Dia de BASE
   na loja conta como presença. O roteiro é indicado, não obrigatório.
   Semana em que o coordenador fica 3 dias úteis ou mais de licença maternidade, afastado ou de férias
   (datas da aba de lojas, que vêm do banco pela Hierarquia diária) não é cobrada na adesão.
7. Maturidade pelo score: Reativa até 40, Em desenvolvimento acima de 40 até 80 e Madura acima de 80 (era acima de 70 até 01/12/2026).
   Os cortes são MATURIDADE_REATIVA_ATE e MATURIDADE_DESENV_ATE em `core/config.py` e valem para todos os meses.
8. SLA dos chamados da Q36: os prazos da tabela SLA_FACILITIES seguem o PDF "Ordem de Atendimentos e SLA" do Facilities.
   Como a data da análise não existe em nenhum registro, o prazo conta 2 dias depois da abertura (DIAS_ESPERA_ANALISE): o chamado
   fica fora do prazo quando os dias em aberto passam do prazo da tabela mais 2.

## Rodar no computador

```
pip install -r requirements.txt
```

Com a planilha (produção): copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml`, preencha
com os dados da conta de serviço e rode:

```
streamlit run app_monitoria.py
streamlit run app_regional.py
streamlit run app_coordenador.py
```

Com arquivos locais (teste): coloque `Respostas.csv`, `Lojas.csv` e `Roteiro.csv` (opcional) numa pasta e aponte a variável
`CHECKLIST_DADOS_DIR` para ela antes de rodar. No Windows (PowerShell):

```
$env:CHECKLIST_DADOS_DIR="C:\caminho\da\pasta"
streamlit run app_monitoria.py
```

## Testes

```
pytest
```

São 64 testes cobrindo pesos, score, maturidade (cortes 40 e 80), SLA dos chamados, risco, estrutura, último preenchimento, loja sem supervisor
(inclusive coordenador como supervisor e as perguntas anuladas), coordenador e regional do mês, ranking, casos graves, ausências e as regras do roteiro de visitas (inclusive licenças e afastamentos).

## Publicar

1. Repositório público no GitHub: desempenho-facta/painel_checklist_gerencial_facta (sem dados nem nomes reais; o que é sensível fica nos secrets).
2. No Streamlit Community Cloud, cada app é um deploy do mesmo repositório apontando para o seu arquivo
   (`app_monitoria.py`, `app_regional.py`, `app_coordenador.py`), com o mesmo conteúdo de secrets.
3. Limite do plano gratuito: cada workspace só pode ter um app privado por vez. Para os três ficarem
   privados ao mesmo tempo há dois caminhos:
   a. três workspaces (um por conta ou organização do GitHub), um app privado em cada;
   b. login com a conta Microsoft (`st.login` com Entra ID): o app pode ficar público, mas só abre para
      quem entrar com o e-mail da Facta. Precisa do registro do app pela TI.
4. A conta de serviço precisa ser editora da planilha (o app da monitoria grava a aba Atuacoes_Chamados).
5. Q36 desde novembro de 2026: Sem pendências, Demanda com chamado (protocolo, data, motivo e detalhe de cada chamado)
   ou Demanda sem chamado (motivo e descrição; não conformidade, vale zero). Meses antigos: Sim conta como com chamado
   e Não como sem chamado. O detalhe de cada chamado é comparado com palavras do motivo (`PALAVRAS_MOTIVO`) e a
   tela Risco e estrutura sinaliza quando cita outro motivo ou não cita o motivo.

Quando o login entrar, ligar `TRAVAR_POR_EMAIL = true` nos secrets dos apps de regional e coordenador:
a pessoa deixa de escolher o nome e passa a ver só o seu, pelo e-mail da aba de lojas.

Nunca subir o `secrets.toml` nem os CSVs de teste (o `.gitignore` já bloqueia).

## Pendências

1. Login com conta Microsoft (Entra ID) aplicando a regra da Carteira, depois da migração.
2. Foto mensal da hierarquia (coordenador e regional de cada loja no mês).
