# Script SEI - Utilização Indevida (v2)

Automação Selenium no SEI-MG (IPSEMG) que prepara a apuração de utilização
indevida da assistência à saúde:

- separa os processos VELHOS (não processados; fluxo a definir);
- lê o último memorando da APIS destinado à GEACS;
- confere as matrículas na base APIS e compara o uso da rede própria na
  base DISA e no MANTIS (e, no MANTIS, o da rede credenciada);
- anexa os relatórios do MANTIS em PDF (rede própria e credenciada, de quem
  usou) e gera **um** memorando: à DISA (um por caso da comparação), à
  DEPROC ou, sem uso em nenhuma base, à APIS.

A pesquisa da utilização indevida em si **ainda não foi implementada**.

O fluxo está descrito na seção [Fluxo do processo](#fluxo-do-processo) e
desenhado em [`docs/fluxo.drawio`](docs/fluxo.drawio) (uma aba por fluxo:
`geacs_inicial`, `geacs_resp_*`, `geacs_adc_pdf_ant_aut`,
`geacs_adc_pdf_ant_man`, `geacs_canc_memo_deproc_ant`,
`geacs_corrige_envio_disa`, `geacs_verificar_marcadores`, `geacs_todas_infos`, `deproc_calcula_copa` e `deproc_excluir_docs`; gerado por [`docs/gerar_fluxo.py`](docs/gerar_fluxo.py)). O
`docs/fluxo_com_comments.drawio` é da versão anterior do fluxo.

## Glossário

- **APIS-Utilização**: unidade que envia as instruções. O memorando traz
  titular, dependentes e períodos. A APIS pede sempre para refazer
  (atualizar) a consulta, mesmo em processo que já tem documento da GEACS.
- **GEACS-Utilização**: nossa unidade. Emite os memorandos.
- **DISA**: valida os atendimentos na rede própria e levanta os dela.
- **DEPROC**: levanta a coparticipação. Recebe todos os beneficiários e os
  relatórios do MANTIS de quem usou (rede credenciada e/ou rede própria),
  **só** quando ninguém tem uso na base DISA e alguém usou o MANTIS. Processo
  enviado à DISA não vai para a DEPROC.
- **Base APIS**: listagem de todos os beneficiários da demanda. É nela que
  se confere se as matrículas existem. (Antes chamada de "base geral"; as
  colunas da planilha de controle mantêm o nome antigo.)
- **Base DISA**: planilha, feita a partir da base APIS, que diz apenas se o
  beneficiário teve atendimento na rede própria (sem os atendimentos).
- **MANTIS**: atendimentos detalhados (rede própria e rede credenciada).
- **RP / RC**: rede própria / rede credenciada.
- **Processo VELHO**: processo enviado à DISA e/ou à DEPROC **antes** da
  avaliação da rede própria. Identificado pelo marcador `00 - Processo
  VELHO` ou pelos memos da GEACS ([regra](#processo-velho)). **Não é processado**
  (TODO: fluxo próprio). Todos os outros são tratados como NOVOS, inclusive
  os que já têm documento da GEACS.
- **Rodada**: documentos depois do último memorando da APIS destinado à
  GEACS (`registro.docs_rodada`). Memos e relatórios já criados só são
  procurados nela, para não confundir com os de pedidos anteriores.
- **Marcador (tag)**: marcador do SEI. É a memória do sistema entre
  execuções: registra o que foi feito e permite retomar o trabalho.

## Mapa de arquivos

| Arquivo | Responsabilidade |
|---|---|
| `main_geacs_inicial.py` | Script principal, fluxo inicial (normal) da GEACS (`poetry run task run_geacs_inicial`, sem argumentos): separação do VELHO (`_separar_velho`) e roteamento pelos marcadores (`_tratar`) |
| `processar_novo.py` | Fluxo dos processos não VELHOS (com retomada pelo marcador de estado); `obter_dados_ui()` lê o último memo da APIS destinado à GEACS; `_avaliar_mantis_e_criar_docs()` compara base DISA × MANTIS e escolhe o memo |
| `relatorios_mantis.py` | `incluir_relatorios()`: gera os PDFs do MANTIS (titular e dependentes) e os anexa como documento externo, com retomada pelo nome na árvore |
| `transformar_xls_em_pdf.py` | Monta o PDF do relatório de utilização (ReportLab) |
| `memos_sei.py` | `incluir_memo()` (procura o memo pelo assunto na rodada, ou cria e insere no bloco) e `registrar_numeros_memos()` (número SEI dos memos criados) |
| `sessao_sei.py` | `abrir_sei(unidade)`: navegador, login (credenciais do `.env`) e `alterar_unidade_sei()` (`trocar_unidade` da `sei_automacao.unidade`); `restaurar_navegador()`: recarrega a página depois de erro inesperado; `sessao_encerrada()`: navegador fechado |
| `processo_fechado.py` | `tem_incluir_documento()` e `reabrir_processo_fechado()` (fluxo normal e ADC PDF ANT AUT): processo fechado no setor (`ProcessoFechadoNoSetor`) |
| `rede_propria.py` | Carga da base DISA e da base APIS, normalização de matrícula, `verificar_base_apis()` (existência), `avaliar_uso_rede_propria_disa()` (uso), `ErroAvaliacao` |
| `mantis.py` | Carga das bases do MANTIS (rede própria e credenciada, com os atendimentos, e os arquivos dos dependentes não encontrados na base APIS), interpretação do período de apuração, `avaliar_uso_rede_propria_mantis()` e `usos_mantis_alem_disa()` |
| `docs_processo.py` | Filtros da árvore, memos da APIS destinados à GEACS, busca de memos da GEACS pelo assunto e de documentos pelo nome, `encontrar_memos_velho()` (memos DISA → DEPROC antigos); `listar_documentos_arvore()` (a árvore **sem os cancelados**; todos os fluxos a usam, não a da `sei_automacao`), `selecionar_doc()` (`DocCancelado`: documento cancelado, não clicável), `ler_texto_doc()` / `ler_texto_se_existe()` e `descartar_doc()` |
| `extrator_dados_ui.py` | Extrai as instruções do texto do memo da APIS: o modelo com período por dependente (procurado primeiro, pela linha do período do dependente; duplas matrícula + período) e o "novo_novo"; os outros são formato inválido |
| `matriculas_nao_encontradas.py` | Memo à APIS de matrículas não encontradas na base APIS (`incluir_memo_apis_mat_nao_encontradas`) |
| `tags.py` | Todos os marcadores e grupos de estado, `registrar_tags()`, `adicionar_tag()` (troca o estado), `adicionar_tag_se_ausente()`, `remover_tag()`, `tem_tag()`, `estado_atual()`, `eh_velho_pelos_marcadores()` e `conferir_marcadores()`; `descrever_estado()` (colunas `estado_atual` e `estado_atual_deproc`) e `eh_coluna_tag()` (colunas de cada marcador da planilha de controle até 27/11/2026, que saem na leitura) |
| `marcadores_disponiveis.py` | `garantir_marcadores_no_sei()`: confere, antes de criar memos, se os marcadores existem no SEI |
| `constantes.py` | Unidades, blocos, signatária, caminhos fixos, data de corte do VELHO, `BaseDeproc` (arquivo da base DEPROC pelo ano e pela data de geração) e `bases_deproc_na_pasta()` |
| `log_config.py` | Logging: processo atual em cada linha e resumo final |
| `Registro.py` | `PROX_ACAO_POR_NO_BLOCO` e `PROX_ACAO_POR_CONCLUSAO` (prox_acao de cada estado em que o fluxo inicial para). Uma passagem de um processo (`RegistroBase`, `RegistroMain`, `RegistroAdcPdfAnt`, `RegistroDeproc`, `RegistroCancMemoDeprocAnt`, `RegistroResposta`, `RegistroDeprocExcluirDocs`, `RegistroVerificarMarcadores`): árvore, rodada, marcadores e resultado; colunas dos marcadores antes e depois da passagem (`colunas_marcadores_geacs()`, `colunas_marcadores_deproc()`); `ProxAcao`, `PREFIXO_VERIFICAR_MARCADORES`, `PROX_ACOES_AGUARDANDO` e `registrar_erro()` |
| `planilha_controle.py` | `PlanilhaControleGeral`: atualiza e formata a planilha de controle geral a cada processo (gravação atômica), com backup; `linha_processo()` (linha atual do processo, para a conferência da `prox_acao`); `COLUNAS_FORA_DA_ABA_PROCESSOS` (colunas que ficam só no histórico) e `migrar_colunas()` (migração das colunas na leitura); `HistoricoCsv` (histórico das passagens em CSV) e a migração da aba `historico` antiga |
| `memorandos/` | `DadosUI`, `DocArvore` (item da árvore: memo da APIS), `UsoRede` (`UsoRedeBeneficiarios`), `MemoDisa` (`MemoDisaValidarConsta`, `MemoDisaValidarNaoConsta`, `MemoDisaSemMantisSolicitaRelatorio`), `MemoDeproc`, `MemoApisSemUso`, `MemoApisMatNaoEncontradas`, `MemoApisSemMemo`, `MemoApisFormatoInvalido`, `MemoApisPeriodoDependentes` (ver `TextoPendente`), `MemoApisComTodasAsInformacoes` (retorno final à APIS, com tabelas; [fluxo GEACS TODAS INFOS](#fluxo-geacs-todas-infos)), `MemoGeacsCalculoCopa` (fluxo DEPROC: da DEPROC à GEACS) |
| `main_geacs_adc_pdf_ant_aut.py` | Fluxo alternativo ADC PDF ANT AUT (`poetry run task run_geacs_adc_pdf_ant_aut`): loop dos processos e registro na planilha de controle ([seção](#fluxo-alternativo-adc-pdf-ant-aut)) |
| `planilhas_adc_pdf_ant_aut.py` | ADC PDF ANT AUT: encontra as planilhas na árvore, baixa, lê (`ler_planilha`), gera o PDF e o insere (`inserir_pdfs_das_planilhas`; `inserir_pdfs` e `deixar_aguardando_fluxo_normal` são usados também pelo fluxo ADC PDF ANT MAN) |
| `main_geacs_adc_pdf_ant_man.py` | Fluxo ADC PDF ANT MAN (`poetry run task run_geacs_adc_pdf_ant_man`): usa o loop `executar` do `main_geacs_adc_pdf_ant_aut.py` ([seção](#fluxo-adc-pdf-ant-man)) |
| `planilhas_adc_pdf_ant_man.py` | Fluxo ADC PDF ANT MAN: acha os arquivos do processo em `dados/geacs_adc_pdf_ant_man/planilhas`, o documento na árvore e insere os PDFs (`inserir_pdfs_da_pasta`) |
| `main_geacs_canc_memo_deproc_ant.py` | Fluxo GEACS CANC MEMO DEPROC ANT (`poetry run task run_geacs_canc_memo_deproc_ant`): cancela o memo DEPROC antigo da GEACS, sem alterar a `prox_acao` ([seção](#fluxo-geacs-canc-memo-deproc-ant)) |
| `main_geacs_corrige_envio_disa.py` | Fluxo GEACS CORRIGE ENVIO DISA (`poetry run task run_geacs_corrige_envio_disa`), na unidade da GEACS: troca o memo à DISA "Validar (N Consta)" pelo memo DEPROC (exclui o memo à DISA ou, sem conseguir, cancela; cria o DEPROC e deixa o `01.10.B - No Bloco DEPROC`) ([seção](#fluxo-geacs-corrige-envio-disa)) |
| `main_geacs_verificar_marcadores.py` | Fluxo GEACS VERIFICAR MARCADORES (`poetry run task run_geacs_verificar_marcadores`): na GEACS, lê os marcadores (`marcadores_pre_fluxo`, `marcadores_pos_fluxo`, `estado_atual`), troca o `No Bloco` cujo memo já está assinado pelo `Aguarda` / `Encaminhado` (`trocar_no_bloco_assinado`, única ação no SEI), atualiza a `prox_acao` pelo memo do `Aguarda` assinado (`conferir_memos_aguarda`) e confere a `prox_acao` da planilha; depois, na DEPROC, lê os marcadores dos processos que já deveriam estar ou ter passado por ela (`verificar_na_deproc`). O que fazer vai para a `prox_acao`, e os problemas, para `tipo_erro` e `erro`, com o prefixo `VERIFICAR MARCADORES: ` ([seção](#fluxo-geacs-verificar-marcadores)) |
| `conferencia_prox_acao.py` | Fluxo GEACS VERIFICAR MARCADORES: `conferir_processo()` confere a `prox_acao` da planilha com os marcadores (`conferir_prox_acao`), o caso base DISA × MANTIS, os memos e relatórios dos marcadores na árvore (`conferir_memo_do_marcador`) e a retomada (`conferir_retomada`); `passa_pela_deproc()` e `conferir_deproc()`: os marcadores da DEPROC com o estado da GEACS; `AcaoSugerida` (o que fazer, na `prox_acao`) |
| `main_geacs_todas_infos.py` | Fluxo GEACS TODAS INFOS (`poetry run task run_geacs_todas_infos`), na unidade da GEACS: depois do retorno da DEPROC (`01.10.1`), cria o memo à APIS com todas as informações e adiciona o `01.12` ([seção](#fluxo-geacs-todas-infos)) |
| `todas_infos.py` | Fluxo GEACS TODAS INFOS: caminho (direto à DEPROC ou pela DISA), leitura do memo de resultado da DEPROC e dos PDFs do MANTIS (download e pypdf), recálculo nas bases DEPROC e MANTIS, conferência e linhas das tabelas do memo |
| `fluxo_resposta.py` | Base dos fluxos de resposta (**TODO**: não montados): `conferir_marcador_aguarda()`, `processar_linha()`, `executar()`, `FluxoNaoMontado` ([seção](#fluxos-de-resposta-todo)) |
| `main_geacs_resp_apis.py`, `main_geacs_resp_disa.py`, `main_geacs_resp_deproc.py` | Fluxos de resposta da APIS, da DISA e da DEPROC (`poetry run task run_geacs_resp_apis`, `..._disa`, `..._deproc`): modelos com TODO em `tratar_resposta` |
| `main_deproc_calcula_copa.py` | Fluxo DEPROC (`poetry run task run_deproc_calcula_copa`, sem argumentos; base de cada processo pela planilha de controle ou, sem ela, pela pesquisa nas bases da pasta, `pesquisar_base`), na unidade da DEPROC: memo DEPROC assinado, coparticipação, relatório e memo de resultado ([seção](#fluxo-deproc)) |
| `main_deproc_excluir_docs.py` | Fluxo DEPROC EXCLUIR DOCS (`poetry run task run_deproc_excluir_docs`), na unidade da DEPROC: exclui os documentos da DEPROC gerados pelo `deproc_calcula_copa` (PDF pelo nome, memo pelo assunto) e remove os marcadores da DEPROC, sem alterar a `prox_acao` ([seção](#fluxo-deproc-excluir-docs)) |
| `coparticipacao_deproc.py` | Fluxo DEPROC: carga da base DEPROC (aba `Resultado`; `BasesDeprocPorAno`: a de cada ano e data de geração, carregada na primeira vez que um processo precisa dela, também no GEACS TODAS INFOS), conferência das matrículas, só as linhas com `VALOR_BASE_COPA` diferente de 0, filtro pelo período, colunas do relatório e totais (aba `DE-PARA`) |
| `relatorio_deproc.py` | Fluxo DEPROC: PDF da coparticipação e inclusão no processo, com retomada pelo nome |
| `processos_a_processar.py` | `ler_processos_a_processar(aba)`: lista de processos de cada fluxo ([Entrada](#entrada)) |
| `main_pdf_unico.py` | Utilitário avulso: gera um PDF a partir de um Excel |
| `docs/gerar_fluxo.py` | Gera o `docs/fluxo.drawio`, uma aba por fluxo (`python docs/gerar_fluxo.py docs/fluxo.drawio`). O conteúdo do diagrama fica no script (`pagina()` monta cada aba) |
| `tests/` | Testes (`poetry run task test`). `sei_falso.py` simula o SEI em memória (árvore, textos, marcadores e PDFs); `test_fluxo_novo.py` roda o `main_geacs_inicial.py` em várias passagens |

A biblioteca `sei_automacao` é externa (login, árvore, marcadores,
memorandos, documento externo, blocos). Não altere a biblioteca; use apenas
a API dela.

## Convenções

- Python 3.10+ (`str | None`, `zip(strict=True)`).
- Código, nomes e mensagens em português.
- Aspas simples.
- Lint com **ruff** (preview ativo, ex.: PLR6301).
- Testes com **pytest** (`poetry run task test`). **Atenção:** com
  `SEI_TESTE_REAL` e `SEI_TESTE_REAL_<MEMO>` em `'1'` no `.env`, a suíte cria
  memos no SEI real (`tests/test_memos_sei_real.py`). O main_geacs_inicial não tem efeito
  colateral ao importar (logging e pastas são configurados em `main()`).
  Ao mudar o fluxo, ajuste ou acrescente o cenário em
  `tests/test_fluxo_novo.py`.
- Caminhos de arquivos de entrada são **fixos**, com data no nome. Não
  parametrize.
- Grafias de unidade são **diferentes de propósito**. Use as constantes:
  - `'IPSEMG/GEACS - Utilização'` (com espaços);
  - `'IPSEMG/APIS-Utilização'` (sem espaços).
- Estilos de import existentes: `from Registro import ...` e
  `from script_sei_utilizacao_indevida_v2.memorandos... import ...`.
  Siga o padrão do arquivo que estiver editando.
- Tratamento de erros:
  - erro esperado nos dados: levante `ErroAvaliacao` ou
    `FormatoMemorandoInvalido`; é logado sem traceback (`TextoMemoPendente`
    também);
  - falha inesperada: logada com `logger.exception`.
- Um erro em um processo **nunca** interrompe os demais. Exceção: navegador
  fechado (`sessao_sei.sessao_encerrada`: `InvalidSessionIdException`,
  `NoSuchWindowException` ou `MaxRetryError`, o chromedriver que não responde
  mais, ex.: depois de um Ctrl+C). O erro é registrado no processo em
  andamento e o loop para com um aviso, sem gravar os restantes; resumo e
  `driver.quit()` continuam.
- Todo motivo de falha no processamento é registrado como erro
  (`registrar_erro`: colunas `tipo_erro` e `erro`), sem coluna própria.
- **Documento cancelado na árvore** (`title` "Documento Cancelado: <motivo>"
  no link, que não é clicável): em **todos** os fluxos, é tratado como se
  **não existisse**. Duas camadas:
  1. **Na listagem** (desde 27/11/2026): a `listar_documentos_arvore` da
     `sei_automacao` devolve `cancelado` (`True` / `False`) em cada documento,
     e `docs_processo.listar_documentos_arvore` tira os cancelados. **Todos os
     módulos importam a listagem de `docs_processo`**, nunca direto da
     `sei_automacao` (não importe a da biblioteca em código novo). Assim, a
     rodada, as buscas pelo assunto e **pelo nome** (retomada dos relatórios
     do MANTIS e da DEPROC, PDFs do ADC, relatórios do CORRIGE ENVIO DISA e do
     TODAS INFOS), a identificação do VELHO, o memo da APIS e as conferências
     do verificar marcadores já não veem o cancelado. Nos testes, o
     `SEIFalso` (e as árvores falsas) substituem `docs_processo.listar_arvore_sei`
     (a da biblioteca), para passar pelo filtro; `SEIFalso.cancelar(numero)`
     marca um documento como cancelado.
  2. **No clique** (documento cancelado depois da listagem): o
     `selecionar_doc_arvore` levanta `DocumentoCancelado` antes de clicar.
     `docs_processo.selecionar_doc` o converte
  em `DocCancelado` (com o item da árvore, `doc`; subclasse do
  `DocumentoCancelado`, sem nova tentativa); `ler_texto_doc` devolve texto
  vazio (não casa com nenhum assunto ou trecho) e `ler_texto_se_existe`,
  `None`; `descartar_doc` o tira da árvore do registro. Cada fluxo que
  seleciona um documento para agir nele trata o `DocCancelado` (ver as seções
  do DEPROC EXCLUIR DOCS, CANC MEMO DEPROC ANT, CORRIGE ENVIO DISA, ADC PDF ANT
  AUT e TODAS INFOS).
- Unidade sem acesso ao processo (`UnidadeSemAcessoException` da
  `sei_automacao`, levantada por `acessar_processo`): em **todos** os fluxos,
  o `_processar_linha` captura e chama `Registro.registrar_sem_acesso`
  (`tipo_erro`, `erro` e `prox_acao` = Verificar acesso da unidade ao
  processo), sem nenhuma ação no SEI, e o loop segue para o próximo
  processo. Há teste em `tests/test_unidade_sem_acesso.py`.
- Logs:
  - use `logging.getLogger(__name__)`;
  - não prefixe o número do processo na mensagem, pois
    `contexto_processo` já o injeta;
  - toda ação no SEI (memo criado, relatório anexado, bloco, marcador)
    gera um `logger.info`.
- O registro é o contexto do processo: guarda a árvore (`tds_docs`,
  `docs_geacs`, `memos_geacs`, via `registro.registrar_arvore`), a rodada
  (`docs_rodada`, definida em `obter_dados_ui`) e os marcadores
  (`marcadores_sei`, lidos no início, e `marcadores_atuais`). As funções
  recebem `(driver, registro)` e, quando precisam, as bases. Campos de
  trabalho ficam em `_CAMPOS_INTERNOS` e não vão para a planilha.
- Marcadores: adicione **sempre** com `tags.adicionar_tag(driver, registro,
  tag)` (ou `adicionar_tag_se_ausente`, na retomada), que também preenche
  `marcadores_adicionados` e, se o marcador for de estado, remove o anterior
  do grupo (`marcadores_removidos`).
  Consulte com `tem_tag`/`estado_atual` (marcadores atuais). Não chame
  `adicionar_marcador`/`remover_marcador` direto.
- **Antes de criar qualquer memo ou relatório**, chame
  `garantir_marcadores_no_sei(driver, [marcadores que serão adicionados])`.
  Se um nome não existir no SEI, o processo para antes (senão o memo fica
  no bloco sem marcador). A lista é lida na tela "Gerenciar Marcador", sem
  salvar, uma vez por execução; se faltar um nome, é relida uma vez.
- `prox_acao`: use os valores de `Registro.ProxAcao`. Não escreva textos
  soltos; detalhes vão para as demais colunas e para o log. Toda
  `prox_acao` de fluxo (parada, conclusão, VELHO) tem um marcador; as de
  erro (`Verificar erro`, `Verificar marcadores inconsistentes`) ficam só na
  planilha.
- Erros: registre com `Registro.registrar_erro(registro, e)` (preenche
  `tipo_erro`, `erro` e, se preciso, `prox_acao = Verificar erro`). A
  coluna `erro` recebe só uma frase; erros do Selenium sem mensagem viram
  "Tempo esgotado esperando elemento do SEI em <função>". O traceback
  completo fica no log. Depois de erro inesperado, a página é recarregada
  (`sessao_sei.restaurar_navegador`, também no fluxo DEPROC), para uma tela presa não derrubar os
  processos seguintes.
- Ao mudar um fluxo (pergunta, ação, marcador ou `prox_acao`), atualize a
  seção dele neste arquivo **e** a aba dele em `docs/gerar_fluxo.py` (fluxo
  novo: nova aba, com `pagina()`), e regere o `docs/fluxo.drawio` (não edite o
  `.drawio` à mão: a próxima geração sobrescreve). No diagrama, os nomes
  dos marcadores vão sempre inteiros (sem o prefixo `v2: `).

## Regras de negócio

### Processo VELHO

- É VELHO o processo com o marcador `00 - Processo VELHO`, ou que tenha
  **algum** memorando da GEACS (toda a árvore, não só a rodada) com "Para:
  IPSEMG/DISA" **e/ou** "Para: IPSEMG/DEPROC" (qualquer grafia depois da
  sigla: `IPSEMG/DISA-UTI-INDEV`, `IPSEMG/DEPROC`, `IPSEMG/DEPROC-Utilização`)
  **datado antes de 15/10/2026** (`DATA_CORTE_PROCESSO_VELHO`). A data é a
  linha "Belo Horizonte, 18 de setembro de 2026." no texto (espaços e
  maiúsculas são ignorados).
- A análise dos memos **não é feita** em processo que já tem o `01 - Tratado
  pelo Script`, exceto com o `01.00 - Aguarda Script: Fluxo Normal` (o ADC PDF
  ANT AUT/MAN põe o `01` sem fazer a análise).
- Nenhum memo antes da data, mas algum à DISA ou à DEPROC sem data legível:
  `ErroAvaliacao`, sem ação no SEI (não dá para saber se é VELHO).
- Os marcadores `v2v: 01.03 - Memos DISA e DEPROC no Bloco` e `v2v: 01.03 -
  Memo DEPROC no Bloco` (versão anterior) **não são mais lidos**: o processo
  com eles segue o fluxo inicial como os outros (com a análise dos memos, se
  não tiver o `01`).
- O VELHO recebe `00 - Processo VELHO` e **não é processado**
  (`prox_acao` = VELHO: não processado). Com `MANUAL`: fora do escopo, sem
  marcador (o `ASSINADO` não interfere).
- **TODO**: definir o fluxo do VELHO. Todos os processos com `00` e os
  identificados pelos memos devem passar por ele
  (`main_geacs_inicial._separar_velho`).
- A busca nos memos é feita antes de qualquer ação, nos processos sem o `01`
  (ou com o `01.00`) que vão para `processar_novo`.

### Memo da APIS

- Vale o **último** memorando da APIS-Utilização destinado à GEACS (na
  ordem da árvore); os anteriores são ignorados.
- Destinado à GEACS: o texto contém algum dos trechos de
  `TRECHOS_DESTINO_GEACS` ("Solicita-se à Gerência de Auditoria e Contas da
  Saúde - GEACS", "Para: Bruna Miller Lavarini" ou "Para: Bruna Miiller
  Lavarini"; espaços e maiúsculas são ignorados).
- Além do modelo com período por dependente (abaixo), só o modelo
  **novo_novo** é válido (exemplo: Memorando
  IPSEMG/APIS-UTILIZAÇÃO nº 2627/2026). Ele tem os campos `Nome completo`,
  `Matrícula`, `Período de apuração do titular` e `Matrícula dos
  dependentes` **e** o pedido de "atualização do levantamento de
  utilização". Sem esse pedido é o modelo novo_velho; com "Segurado(a)", o
  velho. Os dois são formato inválido.
- **Modelo com período por dependente** (`periodo_por_dependente`): cada
  dependente tem o seu período de apuração. Os campos do titular são os do
  novo_novo e cada dependente tem uma dupla de linhas, nesta ordem:

  ```
  Matrícula do dependente: XXXXXXX
  Período de apuração do dependente: DD/MM/AAAA a DD/MM/AAAA.
  ```

  É procurado **antes** do novo_novo: o memo é deste modelo se tiver alguma
  linha `Período de apuração do dependente:`. Um resumo (`Matrículas dos
  dependentes: 555; 666`) é opcional e só conferido com as duplas (DV
  opcional): os dependentes são os das duplas. O
  pedido de "atualização do levantamento" não é exigido. São formato
  inválido: faltar campo do titular; linha de matrícula ou de período fora
  de dupla; dependente no resumo sem a dupla (o que está só na dupla é
  aceito); mais de uma matrícula na linha; período sem número par de datas
  `DD/MM/AAAA` (não vazio) ou que `interpretar_periodo` recuse; e dependente
  com dois períodos. Vários intervalos são aceitos na mesma linha. Os
  períodos ficam em `DadosUI.periodos_por_dependente` (matrícula normalizada →
  período), os dependentes vão para as bases APIS, DISA e MANTIS como nos
  outros modelos, e o MANTIS usa o período de cada um. O fluxo **não** para
  pelo período variável (sem `01.01` e `01.07`). É por este modelo que passa o
  memorando corrigido pedido no `MemoApisPeriodoDependentes`, que traz um
  exemplo dos campos (`EXEMPLO_CAMPOS`; há teste de que o extrator o aceita).
- Nas matrículas do memo, titular e dependentes, o DV é opcional: junto ou
  separado (`1289612 / 8`, `1289612-8`) são aceitos. Também são aceitos os pontos de
  milhar (`1.289.612-8`): na lista dos dependentes, ponto sem espaço seguido de
  exatamente três dígitos é de milhar; senão, separa matrículas.
- O último memo da APIS destinado à GEACS fica em `registro.memo_apis`
  (`DocArvore`: `numero_sei`, `nome_arvore` e `unidade`, como na árvore) e
  é passado a **todos** os memorandos (`memo_apis=`), exceto o
  `MemoApisSemMemo` (não há memo da APIS).
- Nos memorandos, o titular aparece só pelas **iniciais**
  (`DadosUI.nome_titular_iniciais`: `José da Silva` → `J.S.`, sem "de",
  "da", "do", "das", "dos", "e"). O nome completo fica nos PDFs do MANTIS
  e na planilha de controle.
- Período: `(01/05/2019 a 31/12/2019) e (01/02/2020 a 12/06/2024)` e os
  formatos de [MANTIS](#bases-de-matrículas).

### Bases de matrículas

- **Base APIS** (listagem de todos os beneficiários):
  `planilha_da_galantini_com_listagem_de_todos_beneficiarios.xlsx`, abas
  `UI 2025 EX-TITULARES` (coluna `MATRICULAS TITULARES`, cabeçalho com
  espaço sobrando) e `UI 2025 EX-DEPENDENTES` (coluna
  `MATRICULAS DEPENDENTES`). **Todas as matrículas têm DV.** A existência
  das matrículas é conferida **só nela**. Faltou o **titular**: o processo
  para com `01.02.1` e memo à APIS, **só com o titular** (os dependentes que
  faltam não entram). Faltou **só dependente**: `01.02.1` e o fluxo segue,
  sem memo à APIS de matrículas:
  - está nos arquivos do MANTIS dos dependentes não encontrados
    ([MANTIS](#bases-de-matrículas)): a utilização dele é procurada neles; na
    base DISA, conta como não usou;
  - não está neles: **ignorado**. Sai dos dados do memo da APIS usados no
    resto do fluxo (base DISA, MANTIS, relatórios, períodos e o texto dos
    memos; `processar_novo._sem_dependentes`) e vai para a coluna
    `deps_nao_encontrados_ignorados`. A coluna `matriculas_dependentes`
    continua como no memo.
- **Base DISA (rede própria)**, feita a partir da base APIS:
  `beneficiarios_atendidos_rede_propria-2026_09_23.xlsx`, abas
  `UI 2025 EX-TITULARES` (coluna `MATRICULAS TITULARES`) e
  `UI 2025 EX-DEPENDENTES` (coluna `MATRICULAS DEPENDENTES - SEM DV`), com
  a resposta em `UTILIZOU A REDE PRÓPRIA?`. Diz só se houve atendimento.
  Matrícula fora dela conta como **não usou** (sem marcador; o `01.02.2` é da
  versão anterior).
- **DV** (último dígito): base APIS com DV; MANTIS sem DV (conferido nas
  planilhas: todas as matrículas batem sem o DV); memorandos com ou sem,
  tanto titular quanto dependentes. O tamanho não diz qual é o caso, pois há
  matrículas com menos dígitos. Por isso `verificar_base_apis` procura a
  matrícula do memo na base APIS com e sem DV:
  - achou uma: dali em diante o titular fica **com DV** (base DISA) e o
    dependente **sem DV** (base DISA e MANTIS);
  - não achou: matrícula não encontrada, inclusive com DV errado (`01.02.1`);
    o dependente fica como veio no memo (normalizado);
  - achou mais de uma: `ErroAvaliacao`, sem ação no SEI (hoje não acontece
    na base APIS).
  Os períodos por dependente passam pela mesma conversão
  (`periodos_dos_dependentes`).
- Matrícula normalizada: sem hífen, ponto, barra ou espaço e sem zeros à
  esquerda.
- Matrícula repetida na base DISA: um SIM prevalece. Resposta inválida
  prevalece sobre NÃO; resposta inválida de matrícula consultada é
  `ErroAvaliacao`.
- Os períodos **não** são usados na consulta da base DISA, só na do
  MANTIS.
- **Bases do MANTIS**: `utilizacao_MANTIS-rede_propria.xlsx` e
  `utilizacao_MANTIS-rede_credenciada.xlsx`, uma linha por item atendido:
  - aba `TITULARES`, matrícula em `MATRICULA_TITULAR`;
  - aba `DEPENDENTES`, matrícula em `MATRICULA_DEPENDENTE` (e
    `NOME_DEPENDENTE`);
  - nas duas: `DATA_DO_ATENDIMENTO` (data ou número de série do Excel),
    `VALOR_A_PAGAR`, `NOME_PRESTADOR` e `PROCEDIMENTO`.
  - Conta como uso o atendimento com data dentro do **período de apuração
    do titular** (vale para os dependentes, pois o processo com período
    variável para antes do MANTIS). Exceção: no modelo com período por
    dependente, cada dependente usa o seu (`periodos_por_dependente`; quem
    não está nele usa o do titular). Titular e dependentes são avaliados.
  - Formatos de período aceitos: `01/08/2023 a 12/06/2024`,
    `09/2023 a 06/2024` e `02 a 06/2024`, com vários intervalos (entre
    parênteses ou não). O `a` pode ser maiúsculo e sem espaço em volta
    (`01/05/2019 A 12/06/2024`, `01/04/2019 a12/06/2024`). Qualquer outro
    número no texto (ex.: `01/112019`, `20219`), data inválida ou início
    depois do fim: `ErroAvaliacao`. O período do titular é conferido já na
    leitura do memo da APIS: inválido é formato inválido (memo à APIS).
  - Atendimento sem data válida de uma matrícula consultada:
    `ErroAvaliacao`. Sem valor: conta como 0.
- **Dependentes não encontrados na base APIS**:
  `utilizacao_MANTIS-rede_propria-dependentes_nao_encontrados.xlsx` e
  `utilizacao_MANTIS-rede_credenciada-dependentes_nao_encontrados.xlsx`
  (`ARQ_MANTIS_REDE_*_DEPS_NAO_ENCONTRADOS`), carregados junto com as bases do
  MANTIS (`BaseMantis.dependentes_nao_encontrados`). Só a aba `DEPENDENTES`,
  com as colunas antigas do MANTIS: matrícula em `MATRICULA_DEPENDENTE`,
  `NOME_DEPENDENTE`, `DAT_ATENDIMENTO` (número de série do Excel),
  `VAL_PAGAR`, `NOME_PRESTADOR` e `PROCEDIMENTO`. O dependente fora da base
  APIS é procurado **só** nesses arquivos (não nas bases principais; se a
  matrícula não aparece em nenhum dos dois, em qualquer data, o dependente é
  ignorado), pela
  matrícula **como veio no memo** (normalizada; conferido em 12/11/2026: as
  matrículas dos memos batem assim, sem tirar o DV). Mesmo período, mesmas
  regras de data e valor, e os atendimentos entram nos relatórios em PDF e na
  comparação base DISA × MANTIS como os dos outros dependentes.

### Decisão base DISA × MANTIS

Pelo **processo inteiro**: DISA = alguém tem SIM na base DISA; MANTIS RP /
RC = alguém tem atendimento na rede própria / credenciada do MANTIS no
período. O resultado vai para a planilha de controle (`caso_disa_mantis`); não
há mais marcador de uso (os `01.06.2`, `01.08.2` e `01.08.3`, "Usou" / "Não
Usou", da versão anterior, não são mais adicionados).

| Base DISA | MANTIS RP | MANTIS RC | Ação | Memo (bloco) | Marcador |
|---|---|---|---|---|---|
| sim | sim | qualquer | Memo à DISA para **validar e complementar** com os dados dela | `MemoDisaValidarConsta` (`BLOCO_MEMO_DISA_VALIDAR_CONSTA`) | `01.09.B - No Bloco DISA: Validar (Consta)` |
| não | sim | qualquer | **Direto à DEPROC** (sem DISA): memo DEPROC das redes própria e, se houver, credenciada, citando os relatórios RP e RC do MANTIS | `MemoDeproc` (`7697744`) | `01.10.B - No Bloco DEPROC: Coparticipação` |
| sim | não | qualquer | Sem MANTIS: memo à DISA **solicitando o relatório** com os dados dela | `MemoDisaSemMantisSolicitaRelatorio` (`BLOCO_MEMO_DISA_SEM_MANTIS_RELATORIO`) | `01.09.A - No Bloco DISA: Relat. s/ MANTIS` |
| não | não | sim | Memo DEPROC | `MemoDeproc` (`7697744`) | `01.10.B - No Bloco DEPROC: Coparticipação` |
| não | não | não | **Nenhum uso**: memo à APIS (sem DEPROC) | `MemoApisSemUso` (`BLOCO_MEMO_APIS_SEM_USO`) | `01.10.A - No Bloco APIS: Sem Uso` |

- Só vai à DISA quem tem uso na **base DISA**. Sem uso nela (fora da base ou
  com NÃO), o uso da rede própria só no MANTIS vai **direto à DEPROC**, como o
  da rede credenciada (até 17/11/2026 ia à DISA com o memo `MemoDisaValidarNaoConsta`,
  marcador `01.09.C - No Bloco DISA: Validar (N Consta)`; os processos já
  enviados são corrigidos pelo [fluxo GEACS CORRIGE ENVIO
  DISA](#fluxo-geacs-corrige-envio-disa)). O `MemoDisaValidarNaoConsta`, o
  `BLOCO_MEMO_DISA_VALIDAR_NAO_CONSTA` e os marcadores N Consta continuam no
  código só para os processos antigos.
- `MemoDeproc` (`montar_memo_deproc`): só RC, assunto "na rede credenciada";
  com uso da rede própria no MANTIS (`docs_relatorio_rp`), assunto "nas redes
  credenciada e própria" (o mesmo do caso com a resposta da DISA, TODO), com
  um parágrafo da rede própria citando os relatórios RP e dizendo que os
  atendimentos não constam da Planilha BENEFICIÁRIOS ATENDIDOS NA REDE
  PRÓPRIA (149768791). Só RP: "na rede própria". **TODO**: validar o texto.
- Em **todos** os casos, os relatórios RP e RC em PDF de quem usou são
  anexados antes do memo (sem atendimento, nada é anexado).
- Processo enviado à DISA **não** vai para a DEPROC (nem memo DEPROC). O
  memo à DISA, o memo DEPROC e o memo à APIS (nenhum uso) ficam **no bloco**
  (aguardam a assinatura); depois de assinar, o marcador manual `Aguarda`
  (`.1`) indica que aguardam o retorno.
- Os memos à DISA (destinatário Felippe Gonçalves Declie Fagioli, Diretor
  de Saúde) citam o memo da APIS pela árvore, sem o ano (`identificar_doc`:
  "Memorando IPSEMG/APIS-UTILIZAÇÃO nº 2627 (150644870)"). O de validação
  cita também os relatórios RP pelo número SEI ("no documento
  X" / "nos documentos X e Y"); o memo é montado antes dos relatórios só
  para conferência (`_RELATORIOS_A_ANEXAR`) e de novo depois, com os
  números (`_escolher_memo`).
- A coluna `mats_uso_mantis_alem_disa` lista quem usou no MANTIS e não
  consta na base DISA; `caso_disa_mantis` diz o caso
  ("DISA sim, MANTIS RP não, MANTIS RC sim").

### Relatórios em PDF (`relatorios_mantis.py`)

- Um PDF para o titular (prestador, data, procedimento, valor) e um para os
  dependentes (prestador, matrícula e nome do dependente, data, valor), só
  de quem tem atendimento. Todos os PDFs de `transformar_xls_em_pdf`,
  inclusive os do ADC PDF ANT AUT e do fluxo ADC PDF ANT MAN, terminam com a linha `TOTAL`, a soma
  de `VALOR PAGO`.
- Documento externo: tipo `PDF`, número `Utilização <Tit.|Dep.> <RP|RC> -
  <matrícula do titular> - <AAAAMMDD_HHMMSS>`, Nato-digital, data de hoje,
  Restrito, Informação Pessoal. O SEI limita o nome a 50 caracteres (há
  teste).
- Arquivos em `dados/utilizacoes/mantis/pdf/` (sobrescritos a cada
  geração).
- Retomada: se a rodada já tem um documento que começa com
  `PDF Utilização <Tit.|Dep.> <RP|RC> - <matrícula>`, ele não é anexado de
  novo.
- `incluir_relatorios` devolve o número SEI dos PDFs (o anexado agora é
  procurado pelo nome, relendo a árvore; não achou: `ErroAvaliacao`, e a
  próxima execução o encontra pela retomada).

### Marcadores (`tags.py`)

Prefixo de todos os nomes: `v2: ` (`tags.PREFIXO`). Exceção: os marcadores
velhos `01.02`, `01.02.2`, `01.03` e `01.04` usam `v2v: `
(`tags.PREFIXO_VELHO`), de propósito, para sinalizar que são velhos. Os da
unidade da DEPROC usam o mesmo `v2: `: os marcadores do SEI são de cada
unidade (os da DEPROC só existem lá, e os demais, só na GEACS), por isso
`v2: 01 - Tratado pelo Script` existe nas duas. Os da DEPROC têm numeração,
grupo de estados (`TAGS_ESTADO_DEPROC`) e conferência
(`conferir_marcadores_deproc`: no máximo um estado, e estado só com o `01`)
próprios. `TAGS_DEPROC` são os que o script adiciona (conferidos no SEI); o
`01.02.1` é manual.

Os dois primeiros números têm dois dígitos (`00`, `01.08.3`), para a lista
do SEI ficar em ordem.

**Marcadores válidos na GEACS** (`tags.TAGS_VALIDOS_GEACS`, 32: os 30 da lista do SEI
de 11/11/2026 e os dois do fluxo GEACS TODAS INFOS, há teste com a lista): os `v2: `
de `00` a `01.12.1` da tabela abaixo, sem os
`01.06.2`, `01.08.2` e `01.08.3`. Na planilha de controle, os marcadores do
processo (válidos ou não) ficam em `marcadores_pre_fluxo` (lidos no início da
passagem) e `marcadores_pos_fluxo` (no fim), e os da DEPROC, em
`marcadores_deproc_pre_fluxo` e `marcadores_deproc_pos_fluxo`, separados por
`; `; o estado, em `estado_atual` e `estado_atual_deproc`. Até 27/11/2026 havia
uma coluna por marcador válido (o nome inteiro; os da DEPROC com o prefixo
`DEPROC | `; até 18/11/2026, `tag_*`) e a `demais_marcadores` com os outros
(versão anterior `v2v: `, `01.06.2`/`01.08.2`/`01.08.3`, manuais como
`PLANILHADO` e `MANUAL`, antigos `v2: 02 ...`): saem da aba `processos` na
leitura ([Saídas](#planilha-de-controle-geral)). **Atenção**: o script ainda lê
alguns marcadores fora dos válidos (ver
[Pontos a validar](#pontos-a-validar-no-ambiente-real)).

| Marcador | Significado |
|---|---|
| `00 - Processo VELHO` | Processo VELHO, não processado (TODO: fluxo próprio). Sem o `01` |
| `01 - Tratado pelo Script` | Processo tratado pelo script (todos, exceto o VELHO). Adicionado se faltar, e o fluxo começa do início |
| `01.00 - Aguarda Script: Fluxo Normal` | Estado (entrada): PDFs inseridos pelo [fluxo ADC PDF ANT AUT](#fluxo-alternativo-adc-pdf-ant-aut). O fluxo normal trata o processo do início e o próximo estado o substitui. Sai também se o processo for VELHO |
| `01.01 - Período Variável p/ Dependentes` | Memo da APIS tem período específico para dependentes |
| `01.02.1 - Mat. N Encontradas Base APIS` | Matrícula não encontrada na base APIS (renomeado de `... Base Geral`). Titular: o processo para (`01.06.1`). Só dependente: o fluxo segue até o estado final |
| `01.05.B - No Bloco APIS: Sem Memo p/ GEACS` | Estado (no bloco): memo à APIS (sem memorando para a GEACS) no bloco |
| `01.05.B.1 - Aguarda APIS: Sem Memo p/ GEACS` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.05` |
| `01.05.A - No Bloco APIS: Formato Inválido` | Estado (no bloco): memo à APIS (formato inválido) no bloco |
| `01.05.A.1 - Aguarda APIS: Formato Inválido` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.05` |
| `01.06 - Avaliado Uso Rede Própria DISA` | Estado: base APIS e base DISA consultadas |
| `01.06.1 - No Bloco APIS: Matrículas` | Estado (no bloco): memo à APIS (matrículas não encontradas) no bloco, depois do `01.02.1` |
| `01.06.1.1 - Aguarda APIS: Matrículas` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.06.1` |
| `01.07 - No Bloco APIS: Período Deps` | Estado (no bloco): memo à APIS (período dos dependentes) no bloco, depois do `01.01` |
| `01.07.1 - Aguarda APIS: Período Deps` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.07` |
| `01.08 - Avaliado Uso Rede Própria MANTIS` | Estado: MANTIS consultado |
| `01.09.B - No Bloco DISA: Validar (Consta)` | Estado (no bloco): relatórios e memo à DISA (validar e complementar) no bloco |
| `01.09.B.1 - Aguarda DISA: Validar (Consta)` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.09` |
| `01.09.C - No Bloco DISA: Validar (N Consta)` | Estado (no bloco): relatórios e memo à DISA (validar, não consta) no bloco |
| `01.09.C.1 - Aguarda DISA: Validar (N Consta)` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.09` |
| `01.09.A - No Bloco DISA: Relat. s/ MANTIS` | Estado (no bloco): memo à DISA (sem MANTIS, solicita relatório) no bloco |
| `01.09.A.1 - Aguarda DISA: Relat. s/ MANTIS` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.09` |
| `01.10.B - No Bloco DEPROC: Coparticipação` | Estado (no bloco): relatórios RC e memo DEPROC no bloco |
| `01.10.B.1 - Aguarda DEPROC: Coparticipação` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.10` |
| `01.10.A - No Bloco APIS: Sem Uso` | Estado (no bloco): memo à APIS (nenhum uso em nenhuma base) no bloco |
| `01.10.A.1 - Aguarda APIS: Sem Uso` | Estado (parada), **manual**: memo assinado e encaminhado; aguarda a resposta. Quem coloca remove o `01.10` |
| `01.12 - No Bloco APIS: Todas as Infos` | Estado (no bloco): retorno final à APIS (`MemoApisComTodasAsInformacoes`, [fluxo GEACS TODAS INFOS](#fluxo-geacs-todas-infos)) no bloco, depois do retorno da DEPROC (substitui o `01.10.B.1 - Aguarda DEPROC`). Não tem `Aguarda` (`AGUARDA_POR_NO_BLOCO`): depois da assinatura vem a conclusão. O `01.11` não é usado: já foi o do VELHO da versão anterior |
| `01.12.1 - Encaminhado APIS: Todas as Infos` | Estado (conclusão), **manual**: memo assinado e encaminhado à APIS. Quem coloca remove o `01.12` |
| `01.06.2 - Base DISA: Usou RP` / `Não Usou RP`, `01.08.2 - MANTIS: Usou RP` / `Não Usou RP`, `01.08.3 - MANTIS: Usou RC` / `Não Usou RC` | Versão anterior (pares de uso da RP / RC). Não são mais adicionados nem conferidos; fora dos válidos |
| `01.02 - Avaliado Se Usou Rede Própria`, `01.04 - Memo Não Usou Rede no Bloco` | Versão anterior / correção. Não são mais adicionados nem consultados |
| `01.02.2 - Mat. N Encontradas Base DISA` | Versão anterior. Não é mais adicionado nem conferido |
| `01.03 - Memos DISA e DEPROC no Bloco`, `01.03 - Memo DEPROC no Bloco` | Versão anterior. **Não são mais lidos** (o VELHO é identificado pelo `00` ou pelos memos) |
| `01.08.1 - Memo DISA Validar Usos MANTIS`, `01.09 - Memo DISA Uso Rede Própria` | Versão anterior: tratados como parada. Não são mais adicionados |
| `01.10 - Concluído: Memos DISA e DEPROC` | Versão anterior: concluído. Não é mais adicionado |
| `01.11 - VELHO Concluído: Memo DISA`, `01.11 - VELHO Concluído: Memo DEPROC` | Versão anterior (VELHO). Não são mais adicionados |
| `02 - Processo VELHO` e `02.x` (antigos) | Ignorados: o processo sem `01` recebe `01` e segue o fluxo do início |
| `v2: 01 - Tratado pelo Script` | **Unidade da DEPROC** ([fluxo DEPROC](#fluxo-deproc)): processo tratado pelo script na DEPROC. Adicionado antes do relatório. |
| `v2: 01.01 - Relatório Copart. Anexado` | DEPROC. Estado (retomada): relatório de coparticipação anexado; falta o memo. |
| `v2: 01.02 - No Bloco GEACS: Memo Cálculo COPA` | DEPROC. Estado (no bloco): memo da DEPROC à GEACS com o cálculo da coparticipação no bloco (`BLOCO_MEMO_GEACS_CALCULO_COPA`) |
| `v2: 01.02.1 - Encaminhado GEACS: Memo Cálculo COPA` | DEPROC. Estado (conclusão), **manual**: memo assinado e encaminhado à GEACS. Quem coloca remove o `01.02` |
| `PLANILHADO`, `UTILIZAÇÃO INSERIDA` (sem prefixo) | Manuais; não interferem |
| `MANUAL` (sem prefixo) | Manual; tira o processo VELHO do escopo, e o processo fechado no setor com ele não é reaberto (`TAGS_TRATAMENTO_MANUAL`) |
| `ASSINADO` (sem prefixo) | Manual; não interfere |

- Numeração: o número após `01.` é a ordem de inserção. **Mesmo número com
  letra = alternativas** (o processo recebe um ou outro): `01.05.A` / `B`,
  `01.09.A` / `B` / `C` e `01.10.A` / `B`, com as letras em ordem alfabética
  do motivo. Até 17/11/2026 as alternativas tinham o mesmo nome de número
  (`01.09 - No Bloco DISA: ...`); os marcadores foram **renomeados no SEI**
  (editados, não recriados). Os da versão anterior (`01.09 - Memo DISA Uso
  Rede Própria`, `01.10 - Concluído`, os `01.11` VELHO) não mudaram. O `.1` no
  fim de um `No Bloco` é o seu `Aguarda` (`01.09.A` → `01.09.A.1`;
  `tags.AGUARDA_POR_NO_BLOCO`).
- **Marcadores de estado** (`TAGS_ESTADO_NOVO`: entrada, no bloco
  (`TAGS_NO_BLOCO_NOVO`), parada (`TAGS_PARADA_NOVO`), retomada e conclusão):
  o processo tem no máximo um. Ao adicionar um estado,
  `adicionar_tag` remove o anterior (primeiro adiciona, depois remove).
  Mais de um estado no processo é erro (a remoção falhou): remova
  manualmente o(s) anterior(es).
- Nomes: no bloco = `No Bloco <unidade>: <motivo>` (o script coloca depois
  de inserir o memo no bloco); parada = `Aguarda <unidade>: <motivo>`
  (manual, depois da assinatura); conclusão (só versão anterior) =
  `Concluído: <memos no bloco>`; retomada = `Avaliado ...`; entrada =
  `Aguarda Script: <motivo>`.
- **Conferência** (`conferir_marcadores`): no início e no fim de **toda**
  passagem, o script confere se a combinação de marcadores é possível no
  fluxo. Se não for, levanta `MarcadoresInconsistentes` (nenhuma ação no
  SEI quando é no início), `prox_acao` = Verificar marcadores
  inconsistentes, e a coluna `erro` lista todos os problemas. Regras:
  - no máximo um marcador de estado;
  - estado ou informativo (`01.01`, `01.02.1`) exige o `01`;
  - informativo só com os estados que vêm depois dele (sem estado ou com
    `01.00`, não há regra): `01.02.1` com `01.06`, `01.08` (falhou antes do
    memo), `01.06.1` (titular fora da base APIS) ou, só dependente fora dela,
    `01.07`, `01.09`, `01.10` (e os `Aguarda` deles), `01.12` e `01.12.1`; `01.01` com `01.06` ou
    `01.07`;
  - `01.06.1` exige `01.02.1`; `01.07` exige `01.01`;
  - os marcadores de uso da RP / RC (`01.06.2`, `01.08.2`, `01.08.3`, versão
    anterior) não são conferidos;
  - cada `Aguarda` manual (`.1`) segue as mesmas regras do seu `No Bloco`
    (`_com_aguarda`); `No Bloco` e `Aguarda` juntos são dois estados (quem
    colocou o `Aguarda` não removeu o `No Bloco`);
  - VELHO (`00`) não tem `01.09`, os `01.10` (nem os `Aguarda` deles) e os `01.12`.

  Ao mudar o fluxo, ajuste as regras em `tags.py` (há testes em
  `tests/test_tags.py`).
- Os demais se acumulam: `00`, `01`, informativos (`01.01`, `01.02.1`), versão
  anterior (`01.02`, `01.02.2`, `01.03`, `01.04`, não adicionados) e manuais. Exceção: o `01.02.1` é
  removido quando as matrículas passam a constar na base APIS.
- A remoção usa `remover_marcador(driver, [marcador])` da `sei_automacao`
  (`sei_automacao.processo`; recebe uma lista). Se o marcador não estiver
  no processo, a biblioteca não faz nada.
- O SEI limita o nome do marcador a **50 caracteres** (há teste).
- Marcador que falta no SEI: `garantir_marcadores_no_sei` para o processo
  antes do memo (pendências em [Pontos a validar](#pontos-a-validar-no-ambiente-real)).
- Os nomes em `tags.py` precisam ser **idênticos** aos cadastrados no SEI.
  Para renomear, edite o marcador existente no SEI (não crie outro) e
  atualize `tags.py` antes da próxima execução; senão os processos já
  marcados deixam de ser reconhecidos.

### Invariantes (não quebrar)

- O marcador de cada memo é adicionado **somente depois** que o memo está
  no bloco. Os relatórios em PDF entram antes do memo que os cita. Na
  retomada, as etapas até o estado atual (`01.06`, `01.08`) são puladas.
  Os marcadores que registram uma pesquisa (`01.02.1`, `01.06`, `01.08`,
  `01.01`) entram antes dos memos.
- Memos com texto pendente (`TEXTO_DEFINIDO = False`) levantam
  `TextoMemoPendente` antes de qualquer ação no SEI: os memos são montados
  antes de anexar relatórios, e nenhum memo com placeholder é criado. O
  mesmo vale para bloco não configurado (`None`): `ErroAvaliacao` antes de
  qualquer documento.
- O VELHO é separado **antes de qualquer memo**: nenhum memo do fluxo atual
  é criado em processo VELHO.
- Quem vai para a DISA **não** vai para a DEPROC. Cada memo à DISA valida a
  sua combinação base DISA × MANTIS (`ValueError` se não bater).
- Os relatórios RP e RC de quem usou entram em **todos** os casos, antes do
  memo. O memo à APIS (nenhum uso) só existe sem uso na base DISA, no MANTIS
  RP e no MANTIS RC.
- O memo à APIS de matrículas só existe se o **titular não foi encontrado
  na base APIS**, e cita só o titular. Dependente fora dela não para o
  processo (e, fora também do MANTIS dos não encontrados, é ignorado).
- Todos os memos são identificados **pelo assunto** (`PADRAO_ASSUNTO_*` em
  cada memorando; **não altere os assuntos** depois de criar memos), só na
  rodada. `incluir_memo(..., padrao_assunto=)` procura o memo antes de
  criar: se já existir sem o marcador, é **retomada**: o memo não é
  recriado e só o marcador é adicionado (coluna `<memo>_na_arvore`).
- Os três assuntos dos memos à DISA são diferentes entre si (nenhum contém
  outro) e do memo DISA da versão anterior ("Levantamento de atendimentos
  da rede própria..."), que está nos processos VELHOS.
- Blocos de assinatura:
  - `7697744` (`BLOCO_MEMO_DEPROC`): memo DEPROC;
  - `BLOCO_MEMO_DISA_VALIDAR_CONSTA`, `BLOCO_MEMO_DISA_VALIDAR_NAO_CONSTA`,
    `BLOCO_MEMO_DISA_SEM_MANTIS_RELATORIO`: memos à DISA, e
    `BLOCO_MEMO_APIS_SEM_USO`: memo à APIS (nenhum uso) (**TODO**: hoje
    `None`; o processo para com erro antes de criar documentos);
  - `7730344`: memo à APIS (sem memorando);
  - `7730341`: memo à APIS (formato inválido);
  - `7730905`: memo à APIS (período dos dependentes);
  - `7711907` (`BLOCO_MEMO_APIS_MAT_NAO_ENCONTRADAS`): memo à APIS
    (matrículas). Se a constante for `None`, o processo para com erro
    antes de criar o memo;
  - `7768786` (`BLOCO_MEMO_APIS_TODAS_INFOS`, "Script v2 - Memo à APIS: Todas
    As Informações"): retorno final à APIS (fluxo GEACS TODAS INFOS).
- Signatário dos memos da GEACS (`NOME_SIGNATARIO`, `CARGO_SIGNATARIO`):
  Gustavo Amaral Bernardino, Assessor da Gerência de Auditoria e Contas da
  Saúde. Exceção: o retorno final à APIS (`MemoApisComTodasAsInformacoes`)
  é da Bruna Miiller Lavarini, Gerência de Auditoria e Contas da Saúde
  (`NOME_SIGNATARIO_GERENCIA`, `CARGO_SIGNATARIO_GERENCIA`). **Temporário**
  (férias da gerente, desde 17/11/2026): assina a Danúbia Lacerda Gomes de
  Oliveira, chefe da DEPROC, no lugar da Bruna (o cargo diz isso); os valores
  originais estão comentados em `constantes.py`, para restaurar. O
  `MemoGeacsCalculoCopa` (da DEPROC) usa `NOME_SIGNATARIO_DEPROC`.

---

## Fluxo do processo

### Como ler

- No diagrama (aba `geacs_inicial`), cada coluna é uma **função**, lidas da esquerda para a
  direita (1 `main`, 2 `_tratar`, 3 `processar_novo`, 4
  `_avaliar_mantis_e_criar_docs`). Em cada coluna o caminho principal
  desce reto e os desvios saem para a direita e terminam ali. Caixas azuis
  são funções chamadas (o que fazem e o que chamam); caixas laranja (▶)
  levam a outra coluna. Caixas azul-escuras são as **variações do fluxo**
  (os quatro casos base DISA × MANTIS). A coluna da direita detalha as
  funções usadas em vários pontos (`_separar_velho`, `adicionar_tag`,
  `incluir_memo`, `incluir_relatorios` etc.). Verde: marcador adicionado;
  laranja tracejado: marcador removido; roxo: memo ou PDF; vermelho: erro.
- Um processo avança **ao longo de várias execuções**. Os marcadores do SEI
  guardam o estado: cada execução lê os marcadores, decide o que falta e
  continua dali.
- As perguntas de cada seção estão **na ordem em que o código as avalia**;
  vale a primeira que for verdadeira.
- **➕ `X`** indica o ponto exato em que o marcador `X` é adicionado
  (sempre via `tags.adicionar_tag`). Cada ➕ de estado remove o
  anterior do grupo (↻).
- Todo processo termina com uma `prox_acao` (valor de `ProxAcao`) ou com
  erro (`registrar_erro`). Em ambos os casos o registro vira uma linha da
  planilha de controle e o loop segue para o próximo processo.

### Ciclo de vida dos marcadores

`→` troca o estado e `+` acumula. Entre colchetes, opcional.

| Caminho | Sequência de marcadores | No SEI ao final |
|---|---|---|
| DISA sim, RP sim | `01` + `01.06` → `01.08` → `01.09 No Bloco DISA: Validar (Consta)` | `01`, `01.09 No Bloco DISA: Validar (Consta)` |
| DISA não, RP sim | `01` + `01.06` → `01.08` → `01.10 No Bloco DEPROC: Coparticipação` | `01`, `01.10 No Bloco DEPROC: Coparticipação` |
| DISA sim, RP não | `01` + `01.06` → `01.08` → `01.09 No Bloco DISA: Relat. s/ MANTIS` | `01`, `01.09 No Bloco DISA: Relat. s/ MANTIS` |
| DISA não, RP não, RC sim | `01` + `01.06` → `01.08` → `01.10 No Bloco DEPROC: Coparticipação` | `01`, `01.10 No Bloco DEPROC: Coparticipação` |
| DISA não, RP não, RC não | `01` + `01.06` → `01.08` → `01.10 No Bloco APIS: Sem Uso` | `01`, `01.10 No Bloco APIS: Sem Uso` |
| Vindo do fluxo ADC PDF ANT AUT | `01` + `01.00` → (um dos caminhos acima ou abaixo, do início) | como no caminho seguido |
| Parado pelo memo da APIS | `01` + `01.05` (um dos dois) | `01`, `01.05` |
| Parado pela base APIS (titular) | `01` + `01.02.1` + `01.06.1` | `01`, `01.02.1`, `01.06.1` |
| Dependente fora da base APIS | `01` + `01.02.1` + (um dos caminhos DISA × MANTIS ou o do período) | `01`, `01.02.1` e o estado final do caminho |
| Parado pelo período dos dependentes | `01` + `01.06` + `01.01` → `01.07` | `01`, `01.01`, `01.07` |
| Retorno da DEPROC ([GEACS TODAS INFOS](#fluxo-geacs-todas-infos)) | `01.10` → `01.10.1` (manual) → `01.12 No Bloco APIS: Todas as Infos` → `01.12.1` (manual) | `01`, `01.12` e, depois da assinatura, `01`, `01.12.1` |
| VELHO | `00` (+ o que já tinha; o `01.00` sai) | `00`, … |
| Depois da assinatura (manual) | `No Bloco` → `Aguarda` do mesmo número + `.1` (ex.: `01.09.B` → `01.09.B.1`) | o `Aguarda` no lugar do `No Bloco` |

### 1. Script principal (`main_geacs_inicial.py`)

`poetry run task run_geacs_inicial` (sem argumentos). Na planilha de
controle, `script` = `geacs_inicial` (as passagens antigas têm `geacs`).

O `geacs_inicial` não usa a base DEPROC nem a pasta `dados/fluxo_deproc`, e não
grava as colunas `ano_processo` e `data_geracao_base_processo` (até 26/11/2026,
vinham dos argumentos obrigatórios `-a` e `-d`; os valores já gravados ficam na
planilha e o [fluxo DEPROC](#fluxo-deproc) continua usando-os).

**Início**

1. Lê a aba `geacs_inicial` de `dados/inputs/processos_a_processar.xlsx` (coluna
   `num_sei`; ver [Entrada](#entrada)).
2. Carrega a base DISA, a base APIS e as bases do MANTIS.
3. Faz login no SEI e troca para a unidade da GEACS (`alterar_unidade_sei`,
   que chama `trocar_unidade` da `sei_automacao.unidade`; os outros fluxos da
   GEACS também trocam para a GEACS, e o fluxo DEPROC, para a DEPROC).

**Para cada processo**

1. Abre o processo e lê os marcadores **do SEI**. Unidade sem acesso
   (`UnidadeSemAcessoException`): erro, `prox_acao` = Verificar acesso da
   unidade ao processo, sem nenhuma ação no SEI.
2. Confere o botão `Incluir Documento` (`tem_incluir_documento`, antes da
   árvore). Sem ele, o processo está **fechado no setor**
   (`registro.processo_fechado`, interno). Quem decide reabrir é o
   roteamento (perguntas 2, 6 e 7): só é reaberto o processo que vai
   receber documentos do fluxo (ex.: um concluído conforme uma Informação
   não tem memo da APIS para a GEACS e não é reaberto).
3. Lista a árvore (fica no registro).
4. Roteamento (`_tratar`). **Nenhum marcador é adicionado aqui**, exceto o
   `01` e o `00` (em `_separar_velho`):

| # | Pergunta | Se sim |
|---|---|---|
| 1 | Marcadores inconsistentes (`conferir_marcadores`, [regras](#marcadores-tagspy))? | Erro, antes de qualquer ação. `prox_acao` = Verificar marcadores inconsistentes (corrigir no SEI) |
| 2 | VELHO pelo marcador (`00`)? | `_separar_velho`: fechado no setor, `ProcessoFechadoNoSetor` sem ação (não reabre); com `MANUAL`, `prox_acao` = Fora do escopo; senão **➕ `00`** (se faltar), `prox_acao` = VELHO: não processado. Nos dois casos, **➖ `01.00`** (se tiver). **TODO**: fluxo do VELHO |
| 3 | Memo no bloco (`TAGS_NO_BLOCO_NOVO`: `01.05.A` / `B`, `01.06.1`, `01.07`, `01.09.A` / `B` / `C - No Bloco DISA`, `01.10.B - No Bloco DEPROC`, `01.10.A - No Bloco APIS: Sem Uso`, `01.12 - No Bloco APIS: Todas as Infos`)? | Aguarda assinatura, sem erro. `prox_acao` = Assinar o memo correspondente e encaminhar (`_PROX_ACAO_POR_NO_BLOCO`, a mesma da passagem que criou o memo). Quem assina coloca o `Aguarda` e remove o `No Bloco` |
| 4 | Estado de parada (`Aguarda` manuais: `01.05.1`, `01.06.1.1`, `01.07.1`, `01.09.1`, `01.10.1`; versão anterior: `01.08.1`, `01.09 Memo DISA`)? | Processo parado, **sem erro** (`tipo_erro` e `erro` vazios; até 27/11/2026 era registrado como erro). `prox_acao` = Aguardar resposta ao memo enviado. A resposta é tratada nos [fluxos de resposta](#fluxos-de-resposta-todo) (**TODO**) |
| 5 | Estado de conclusão (`01.12.1 - Encaminhado APIS: Todas as Infos`; versão anterior: `01.10 - Concluído: Memos DISA e DEPROC`)? | Concluído. `prox_acao` = Memo à APIS (todas as informações) encaminhado (concluído); na versão anterior, Assinar memos DISA e DEPROC e encaminhar |
| 6 | Sem o `01` (ou com o `01.00`) e VELHO pelos memos da GEACS (`encontrar_memos_velho`: algum à DISA e/ou à DEPROC antes de 15/10/2026, [regra](#processo-velho))? | `_separar_velho` (como no 2). Memo sem data legível (e nenhum antes da data): erro, sem ação |
| 7 | Processo fechado no setor (`_reabrir_se_fechado`)? | Com `MANUAL` ou sem memo da APIS destinado à GEACS (lido sem reabrir): `ProcessoFechadoNoSetor`, **não reabre**, sem ação no SEI, `prox_acao` = Verificar erro. Senão, reabre (`reabrir_processo_fechado`: `reabrir_processo` da `sei_automacao`, coluna `processo_reaberto`; o processo **continua aberto**), relê a árvore e segue. Não reabriu: `ProcessoFechadoNoSetor` |
| 8 | **Não** tem `01`? | **➕ `01`** e [seção 2](#2-fluxo-processar_novo) do início (inclusive com documento da GEACS ou com o antigo `02`) |
| — | (nenhuma das anteriores) | [Seção 2](#2-fluxo-processar_novo), do início (sem estado ou com `01.00`, vindo do ADC PDF ANT AUT) ou retomando (`01.06`, `01.08`) |

Depois do roteamento (sem erro), os marcadores são conferidos de novo
(`conferir_marcadores`); se a passagem deixou uma combinação impossível,
o processo termina com o mesmo erro.

**Fim**: atualiza a planilha de controle geral e grava o resumo no log
([Saídas](#saídas)).

### 2. Fluxo (`processar_novo`)

Na retomada, as etapas até o estado atual são puladas (`_etapa_feita`): o
estado não é adicionado de novo. As pesquisas (base APIS, base DISA,
MANTIS) são refeitas a cada passagem; os informativos (`01.01`, `01.02.1`)
usam `adicionar_tag_se_ausente`. O resultado das bases DISA e MANTIS não gera
marcador (só as colunas da planilha de controle).

Cada memo é criado, inserido no bloco e só então recebe o seu marcador.
Antes de criar, `incluir_memo` procura o memo pelo assunto entre os memos
da GEACS da rodada: se já existe, não recria e só adiciona o marcador.
Antes de cada grupo de marcadores, `garantir_marcadores_no_sei`.

1. `obter_dados_ui` lê **todos os memorandos da APIS-Utilização**, mantém
   os destinados à GEACS (coluna `memos_apis_geacs_sei`) e usa o
   **último**. Os documentos depois dele são a rodada.
   - **Nenhum?** Cria `MemoApisSemMemo` (bloco `7730344`), **➕ `01.05.B -
     No Bloco APIS: Sem Memo p/ GEACS`**, `prox_acao` = Assinar memo à APIS (sem
     memorando para a GEACS) e encaminhar. Fim.
2. `validar_template` e `extrair_dados_ui`: nome e matrícula do titular,
   período do titular, matrículas dos dependentes e se há período variável
   para dependentes. Primeiro procura o modelo com período por dependente
   (linha `Período de apuração do dependente:`): se for ele, os períodos
   de cada dependente são extraídos e não há período variável. Senão,
   analisa como novo_novo.
   - **Formato inválido** (modelo com período por dependente incompleto,
     qualquer outro modelo diferente do novo_novo, ou período do titular que
     `interpretar_periodo` recusa, ex.: erro de digitação `01/112019`)? Cria
     `MemoApisFormatoInvalido` (bloco `7730341`), **➕ `01.05.A - No Bloco APIS:
     Formato Inválido`**, `prox_acao` = Assinar memo à APIS (formato do
     memorando inválido) e encaminhar. Motivo na coluna
     `motivo_formato_invalido`. Fim.
3. `verificar_base_apis`: procura titular e dependentes **só na base
   APIS**, com ou sem DV (matrícula em formato inválido ou ambígua: erro).
   - **Faltou o titular?** **➕ `01.02.1 - Mat. N Encontradas Base APIS`**,
     memo à APIS (`incluir_memo_apis_mat_nao_encontradas`; bloco
     `7711907`; só com o titular), **➕ `01.06.1 - No
     Bloco APIS: Matrículas`**, `prox_acao` = Assinar memo à APIS (matrículas
     não encontradas) e encaminhar. Fim.
   - **Faltou só dependente?** **➕ `01.02.1`** (se faltar) e o fluxo segue,
     sem memo à APIS de matrículas. O dependente que está nos arquivos do
     MANTIS dos dependentes não encontrados é procurado neles no passo 6; o
     que não está é ignorado no restante do fluxo
     (`deps_nao_encontrados_ignorados`).
   - **Encontrou todas, mas o processo tem `01.02.1`** (base corrigida)?
     **➖ `01.02.1`** (`remover_tag`) e o fluxo segue.
4. `avaliar_uso_rede_propria_disa`: uso da rede própria na base DISA (fora
   dela = não usou).
   - **➕ `01.06 - Avaliado Uso Rede Própria DISA`** (se o estado ainda não
     passou dele).
5. **Há período variável para dependentes?** (nunca no modelo com período
   por dependente) Sim: **➕ `01.01`**,
   `MemoApisPeriodoDependentes` (bloco `7730905`), **➕ `01.07 - No Bloco APIS:
   Período Deps`**, `prox_acao` = Assinar memo à APIS (período dos
   dependentes) e encaminhar. Fim.
6. `avaliar_uso_rede_propria_mantis` (período do titular ou, no modelo com
   período por dependente, o de cada dependente; dependente fora da base
   APIS, nos arquivos dos dependentes não encontrados; rede própria e
   rede credenciada, registradas na planilha de controle; colunas
   `caso_disa_mantis` e `mats_uso_mantis_alem_disa`). O memo do caso
   ([tabela](#decisão-base-disa--mantis)) é montado (texto pendente ou
   bloco `None` param aqui).
   - **➕ `01.08 - Avaliado Uso Rede Própria MANTIS`** (se o estado ainda não
     passou dele).
7. Relatórios RP e RC em PDF de quem usou (em todos os casos; sem
   atendimento, nada é anexado). O número SEI dos RP vai para o memo à DISA
   de validação ou, sem uso na base DISA, para o memo DEPROC; o dos RC, para
   o memo DEPROC.
8. **Base DISA × MANTIS** (processo inteiro):
   - **DISA sim, MANTIS RP sim**: `MemoDisaValidarConsta`, **➕ `01.09.B -
     No Bloco DISA: Validar (Consta)`**; `prox_acao` = Assinar memo à DISA
     (validar e complementar) e encaminhar. Fim;
   - **DISA sim, MANTIS RP não**: `MemoDisaSemMantisSolicitaRelatorio`,
     **➕ `01.09.A - No Bloco DISA: Relat. s/ MANTIS`**; `prox_acao` = Assinar
     memo à DISA (sem MANTIS: solicita relatório) e encaminhar. Fim;
   - **DISA não, MANTIS RP e/ou RC sim**: `MemoDeproc` (todos os
     beneficiários; cita os relatórios RP e RC de quem usou; bloco
     `7697744`), **➕ `01.10.B - No Bloco DEPROC: Coparticipação`**;
     `prox_acao` = Assinar memo DEPROC e encaminhar. Fim;
   - **DISA não, MANTIS RP não, MANTIS RC não** (nenhum uso):
     `MemoApisSemUso` (bloco `BLOCO_MEMO_APIS_SEM_USO`), **➕ `01.10.A - No Bloco
     APIS: Sem Uso`**; `prox_acao` = Assinar memo à APIS (nenhum uso nas
     bases) e encaminhar. Fim.

Depois de assinar o memo no bloco, coloque à mão o `Aguarda` do mesmo
número + `.1` e remova o `No Bloco` (os dois juntos são erro da
conferência). Na próxima execução, o processo com `No Bloco` só recebe a
`prox_acao` de assinar; com `Aguarda`, fica parado aguardando a resposta.

Em todos os finais com memo, o script relê a árvore para obter o número
SEI dos memos criados (colunas `<memo>_sei`; falha só gera log). Os três
memos à DISA usam as mesmas colunas `memo_disa_*`.

Se o script falhar entre criar um relatório ou memo e adicionar o
marcador, a próxima execução retoma do estado: o relatório (pelo nome) e
o memo (pelo assunto) já na rodada não são recriados. Se falhar entre
adicionar o estado novo e remover o anterior, a próxima execução encontra
dois estados (erro da conferência, pergunta 1 da seção 1).

---

## Fluxo alternativo ADC PDF ANT AUT

Adiciona o PDF da planilha antiga, **automático** (baixa a planilha do SEI).

`poetry run task run_geacs_adc_pdf_ant_aut` (`main_geacs_adc_pdf_ant_aut.py`). Insere nos processos o PDF
das planilhas de utilização e os deixa aguardando o fluxo normal: não avalia
bases e não cria memos. Lê a aba `geacs_adc_pdf_ant_aut` de
`dados/inputs/processos_a_processar.xlsx`.

Para cada processo:

1. Lê os marcadores, confere se o `01` e o `01.00` existem no SEI
   (`garantir_marcadores_no_sei`; faltando, nada é inserido) e lista a
   árvore.
2. Procura as planilhas pelas três primeiras palavras do nome na árvore:
   `Planilha Utilização Titular`, `Planilha Utilização Dependentes` e
   `Anexo RELAÇÃO ATENDIMENTO`. Os nomes são digitados à mão: acentos,
   maiúsculas e preposições são ignorados, `Tit.` e `Dep.` valem como
   `Titular` e `Dependentes`, e cada palavra é comparada com
   similaridade de 80% (`Anexo RELACAO ANTENDIMENTOS` é aceito; `Anexo RELAÇÃO
   PAGAMENTO`, não).
   - **Nenhuma?** `prox_acao` = ADC PDF ANT AUT: nenhuma planilha no processo
     (verificar), sem marcador. Fim.
3. Se falta algum PDF e o processo não tem o ícone `Incluir Documento` (ex.:
   concluído na unidade), reabre com `reabrir_processo` da `sei_automacao`
   (`reabrir_processo_fechado`, o mesmo do fluxo normal; coluna
   `processo_reaberto`), antes de baixar. O processo **continua aberto**
   depois de receber os PDFs. Sem como reabrir: `ProcessoFechadoNoSetor`, sem baixar
   nada. Processo sem PDF faltando não é reaberto.
   Para cada planilha cujo PDF ainda não está na árvore:
   - abre o documento, o que inicia o download, para
     `dados/geacs_adc_pdf_ant_aut/planilhas_baixadas/<nº SEI>_<nome original>`. Passou de
     `TIMEOUT_DOWNLOAD` (60s): `ErroAvaliacao`, sem marcador, e a execução
     segue para o próximo processo. Planilha **cancelada** na árvore: fica
     fora já na listagem (e também os PDFs cancelados, que não contam na
     retomada); cancelada depois dela (`DocCancelado`, no clique): tratada como inexistente, sem esperar o
     download e sem PDF (sai de `planilhas_sei`); todas canceladas: como
     processo sem planilha (`prox_acao` = ADC PDF ANT AUT: nenhuma planilha no
     processo, sem marcador). O temporário (`.crdownload`, `.tmp`) é
     descartado, para não ser confundido com a próxima planilha. Antes de baixar, espera sumir um temporário que ainda exista
     (no máximo o mesmo prazo; depois, descarta);
   - lê a planilha, que precisa ter **uma aba só**, contando as ocultas: já
     houve arquivo com a base geral na primeira aba (542 mil linhas, 4.869
     beneficiários) e o processo na segunda. Com mais de uma: `ErroAvaliacao`,
     sem PDF, para conferir manualmente. O Anexo aceita até
     `_MAX_BENEFICIARIOS_ANEXO` (20) beneficiários, pelo mesmo motivo. Titular em
     `NOME_BENEFICIARIO` e `MATRICULA_BENEFICIARIO` (matrícula única; o nome
     pode variar, e vale o que aparece em mais linhas, na forma mais
     completa, com aviso no log). A linha `TOTAL` é removida; também a última
     linha sem matrícula e sem data cujo valor é a soma das demais (tolerância
     de 0,01). `DAT_ATENDIMENTO` é data do Excel ou texto `DD/MM/AAAA`; sem
     data válida, com coluna faltando ou sem atendimentos: `ErroAvaliacao`.
     Sem valor: conta como 0. Só `.xlsx`;
   - gera o PDF (`transformar_xls_em_pdf`), em
     `dados/geacs_adc_pdf_ant_aut/pdfs/<nº SEI da planilha>/`, no layout dos relatórios do
     MANTIS (o de dependentes não tem `PROCEDIMENTO`). O Anexo tem modelo
     próprio, baseado no de dependentes: título `Relatório de Utilização Por
     Beneficiário(s)`, sem a linha do titular no cabeçalho, com as colunas
     `MATRICULA BENEFICIARIO` e `NOME BENEFICIARIO`, e aceita vários
     beneficiários;
   - insere o documento externo (`anexar_pdf`): tipo `PDF`, número
     `Utilização <Tit.|Dep.> - <matrícula do titular> - SEI <nº SEI da
     planilha>`, Nato-digital, Restrito, Informação Pessoal.
4. **Já tem estado** (exceto o `01.00`) ou é VELHO pelo marcador (`00`)?
   Continua onde estava, sem marcador novo (adicionar o `01.00`
   apagaria o estado). `prox_acao` = ADC PDF ANT AUT: PDFs inseridos; processo mantido
   no estado atual.
5. Senão: **➕ `01`** (se faltar), **➕ `01.00 - Aguarda Script: Fluxo Normal`**
   (se faltar), `prox_acao` = ADC PDF ANT AUT: PDFs inseridos; aguarda o fluxo normal.

Depois, na execução do `main_geacs_inicial.py`, o processo com `01.00` segue a [seção
2](#2-fluxo-processar_novo) do início, e o próximo estado substitui o `01.00`.
A separação do VELHO vem antes: se os memos da GEACS identificarem o VELHO,
ele recebe o `00`, perde o `01.00` e não é processado. Os PDFs do ADC PDF ANT AUT ficam no
processo como histórico: o fluxo normal anexa os relatórios do MANTIS e os
memos citam só estes.

- Anexo: o PDF se chama `Utilização Ben. - <matrícula>` ou, com vários
  beneficiários, `Utilização Ben. - <primeira matrícula da planilha> e mais
  <quantidade das outras>`, sem o número SEI. Se cada Anexo tem um PDF `Utilização
  Ben.` depois dele na árvore, nada é baixado. Senão (o nome não diz de qual
  Anexo é o PDF), todos os Anexos são baixados e o PDF é procurado na árvore
  pelo nome exato. Os Anexos vêm depois das planilhas de titular e dependentes. Dois Anexos do
  processo com o mesmo nome de PDF: `ErroAvaliacao`, antes de inserir qualquer
  Anexo. PDF de Anexo no modelo antigo (`Utilização Tit. - ... - SEI <nº do
  Anexo>`) não conta como pronto: o novo é inserido e o antigo vai para a
  coluna `pdfs_antigos_a_excluir` (o script não exclui; excluir no SEI).
- Retomada (titular e dependentes): o número SEI da planilha está no nome do PDF. Procura em toda a
  árvore (não há rodada); PDF já presente não é baixado nem inserido de novo.
  Um erro para o processo, com o que já foi inserido mantido; a próxima
  execução continua da planilha que falhou. Processo com só parte dos PDFs é
  completado assim: só as planilhas sem PDF são baixadas. Ele fica sem o `01.00`
  e com `prox_acao` = Verificar erro até ter todos.
- Antes de cada inclusão, a página é recarregada (`_recarregar_processo`): sem
  isso, o 2º PDF do processo falhava quase sempre na 1ª tentativa. Tempo
  esgotado ou elemento obsoleto ao anexar: até 3 tentativas
  (`_anexar_pdf_com_novas_tentativas`, usado também pelo fluxo ADC PDF ANT MAN), com o
  traceback em DEBUG. Antes de repetir, relê a árvore: se o PDF entrou, não
  anexa de novo.
- Planilha de controle: `script` = `geacs_adc_pdf_ant_aut`, `fluxo` = `ADC PDF ANT AUT - PLANILHA
  ANTIGA BAIXADA DO SEI`; as colunas `planilhas_sei`, `pdfs_incluidos`, `pdfs_na_arvore`, `pdfs_antigos_a_excluir` e `processo_reaberto` ficam só no histórico.
  Na aba `processos`, a linha do processo fica com a última passagem
  (`fluxo` e `prox_acao` do ADC PDF ANT AUT), mas as colunas de resultado do fluxo
  principal não são gravadas (`_CAMPOS_SO_FLUXO_PRINCIPAL`) e continuam lá.
- Log: `logs/<data>_execucao_geacs_adc_pdf_ant_aut.log`.

---

## Fluxo ADC PDF ANT MAN

Adiciona o PDF da planilha antiga, **manual** (planilhas baixadas à mão).

`poetry run task run_geacs_adc_pdf_ant_man` (`main_geacs_adc_pdf_ant_man.py`). É o [ADC PDF ANT AUT](#fluxo-alternativo-adc-pdf-ant-aut)
sem o download, para as planilhas que o Chrome não baixa: elas são colocadas à
mão em `dados/geacs_adc_pdf_ant_man/planilhas`. Lê a aba `geacs_adc_pdf_ant_man` de
`dados/inputs/processos_a_processar.xlsx`.

- Nome do arquivo: número do processo com `_` no lugar da barra, `-` (com ou
  sem espaços em volta) e o nome do documento na árvore
  (`2010.01.0082953_2024-75-Anexo RELAÇÃO ATENDIMENTOS.xlsx`). O número do
  processo sai do início do nome; o que vem depois do hífen é o nome na árvore.
  Os `:Zone.Identifier` são ignorados.
- Para cada processo: lê os marcadores, confere se o `01` e o `01.00` existem no
  SEI e lista a árvore, como no ADC PDF ANT AUT. Depois:
  1. **Nenhum arquivo do processo na pasta?** `prox_acao` = ADC PDF ANT MAN: nenhuma
     planilha na pasta (verificar), sem marcador. Fim.
  2. Confere todos os arquivos antes de inserir qualquer PDF. O nome precisa
     ser dos três padrões do ADC PDF ANT AUT (`Planilha Utilização Titular`, `Planilha
     Utilização Dependentes`, `Anexo RELAÇÃO ATENDIMENTO`, sem aceitar a
     falta do `Anexo`) e do documento na árvore (nome inteiro; acento, maiúsculas e
     espaços são ignorados, e `_` vale como `/`, que não existe em nome de
     arquivo). Fora do padrão, sem documento ou com dois
     documentos do mesmo nome: `ErroAvaliacao`, sem inserir nada.
  3. Insere os PDFs como no ADC PDF ANT AUT: mesmo layout, mesmo nome (com o número SEI
     do documento da árvore), mesma retomada. Um PDF que o ADC PDF ANT AUT já inseriu não
     é duplicado. Arquivos em `dados/geacs_adc_pdf_ant_man/pdf/<nº SEI da planilha>/`.
  4. Marcadores como nos passos 4 e 5 do ADC PDF ANT AUT, com as `prox_acao` `ADC PDF ANT MAN:
     PDFs inseridos; ...`.
- Planilha de controle: `script` = `geacs_adc_pdf_ant_man`, `fluxo` = `ADC PDF ANT MAN -
  PLANILHAS DA PASTA`, mesmas colunas e regras do ADC PDF ANT AUT. Processo sem arquivo
  na pasta também atualiza `fluxo` e `prox_acao` da linha na aba `processos`.
- Log: `logs/<data>_execucao_geacs_adc_pdf_ant_man.log`.

---

## Fluxo GEACS CANC MEMO DEPROC ANT

Cancela **todos os memorandos DEPROC antigos** da GEACS - Utilização, que serão
ou já foram substituídos por uma nova versão. `poetry run task run_geacs_canc_memo_deproc_ant`
(`main_geacs_canc_memo_deproc_ant.py`), na unidade da GEACS, com os processos
da aba `geacs_canc_memo_deproc_ant` de `dados/inputs/processos_a_processar.xlsx`.

Para cada processo:

1. Abre o processo. Sem `Incluir Documento` (fechado no setor):
   `ProcessoFechadoNoSetor`, **não reabre**, nada é cancelado.
2. Lista a árvore e lê **todos os memorandos da GEACS - Utilização** (toda a
   árvore, não só a rodada; outros tipos de documento e outras unidades não
   são lidos). É memo DEPROC antigo o que tem **os três** trechos de
   `TRECHOS_MEMO_DEPROC_ANTIGO` (espaços, quebras de linha e maiúsculas são
   ignorados):
   - `Para: IPSEMG/DEPROC` (vale também `IPSEMG/DEPROC-Utilização`);
   - `Assunto: Levantamento de coparticipação - utilização indevida da
     assistência à saúde` (hífen `-` ou `–`);
   - `levantamento dos valores de coparticipação referentes aos atendimentos
     efetivamente realizados`;

   **e** é datado **antes de 15/10/2026** (`DATA_CORTE_MEMO_DEPROC_ANTIGO`; a
   data é a linha "Belo Horizonte, 18 de setembro de 2026.", lida por
   `docs_processo.data_memo`). Com os três trechos e sem data legível: não é
   cancelado (não dá para saber se é antigo). Nenhum memo antigo: não é erro.
3. Cancela **cada um** com `cancelar_doc` da `sei_automacao` (depois de
   `selecionar_doc`), motivo "Documento será ou já foi substituído por uma
   nova versão". Sem a opção "Cancelar Documento" (já cancelado, assinado ou
   sem permissão): esse não é cancelado e os outros seguem. O memo cancelado fica
   fora já na listagem; cancelado no meio da passagem (`DocCancelado`, no
   clique): tratado como inexistente, sem erro.
4. Algum memo antigo não cancelado (sem a opção ou sem data): `ErroAvaliacao`,
   com os cancelados registrados.

Não lê nem adiciona marcadores. Na planilha de controle, **não altera a
`prox_acao`** (nem `fluxo`, marcadores e o erro dos outros fluxos): na aba
`processos`, só `script`, `ultima_passagem` e `data_execucao`. As colunas
próprias ficam só no histórico (desde 27/11/2026, fora da aba `processos`):

- `canc_memo_deproc_ant_em`: sinalizador de que o processo passou pelo fluxo
  (data e hora da passagem);
- `canc_memo_deproc_ant_cancelado` (algum foi cancelado),
  `canc_memo_deproc_ant_sei` e `canc_memo_deproc_ant_nome`: os memos
  cancelados (separados por `;`);
- `canc_memo_deproc_ant_nao_cancelados`: os memos antigos não cancelados
  (sem a opção de cancelar ou sem data legível);
- `canc_memo_deproc_ant_tipo_erro` e `canc_memo_deproc_ant_erro`: o erro desta
  passagem (as colunas `tipo_erro` e `erro` ficam com as dos outros fluxos).

Log: `logs/<data>_execucao_geacs_canc_memo_deproc_ant.log` (o resumo conta os
processos com "N memo(s) DEPROC antigo(s) cancelado(s)" ou "Nenhum memo DEPROC
antigo cancelado").

---

## Fluxo GEACS CORRIGE ENVIO DISA

Corrige os processos enviados à DISA com o memo "Validar (N Consta)" (uso da
rede própria só no MANTIS, sem constar na base DISA) antes da regra atual, em
que eles vão direto à DEPROC ([decisão](#decisão-base-disa--mantis)).
`poetry run task run_geacs_corrige_envio_disa`
(`main_geacs_corrige_envio_disa.py`), na unidade da GEACS, com os processos da
aba `geacs_corrige_envio_disa` de `dados/inputs/processos_a_processar.xlsx`.
Carrega as bases APIS, DISA e MANTIS.

Para cada processo:

1. Abre o processo (unidade sem acesso: como nos outros fluxos), lê os
   marcadores e confere a combinação (`conferir_marcadores`, no início e no
   fim). O estado precisa ser um **marcador de memo à DISA** (`TAGS_MEMO_DISA`:
   os três `01.09.A` / `B` / `C - No Bloco DISA` e os três `01.09.A.1` / `B.1` / `C.1 - Aguarda DISA`); senão,
   `SemMarcadorDisa`, sem ação.
2. Sem `Incluir Documento`: `ProcessoFechadoNoSetor`, **não reabre**. Confere
   se o `01.10.B - No Bloco DEPROC: Coparticipação` está cadastrado.
3. Lista a árvore e lê o último memo da APIS destinado à GEACS (`obter_dados_ui`;
   define a rodada). Procura nos memos da GEACS da rodada o memo à DISA com o
   trecho `TRECHO_MEMO_DISA_N_CONSTA` ("Embora a Planilha BENEFICIÁRIOS
   ATENDIDOS NA REDE PRÓPRIA (149768791) não indique atendimento para as
   matrículas relacionadas"; espaços, quebras de linha e maiúsculas são
   ignorados; coluna `memos_disa_n_consta_sei`).
   - **Nenhum**, com outro estado da DISA: nada a corrigir, sem ação; `prox_acao`
     = a do estado (assinar o memo à DISA ou aguardar a resposta).
   - **Nenhum**, com o estado N Consta (`No Bloco` ou `Aguarda`): **retomada**
     (uma passagem anterior excluiu o memo e falhou antes do memo DEPROC);
     segue.
4. Recalcula o caso base DISA × MANTIS como no `geacs_inicial`
   (`recalcular_mantis` e `avaliar_uso_rede_propria_disa`; coluna
   `caso_disa_mantis`) e procura os relatórios RP e RC do MANTIS na rodada
   (`relatorios_da_rede`; colunas `relatorios_rp_sei` e `relatorios_rc_sei`).
   Com uso na base DISA, sem nenhum uso no MANTIS, ou com relatório faltando
   ou sobrando: `CasoNaoCorrigivel`, sem ação. O memo DEPROC
   (`montar_memo_deproc`, o mesmo do `geacs_inicial`) é montado **antes de
   qualquer ação no SEI**.
5. **Exclui** o(s) memo(s) à DISA (`selecionar_doc` e `excluir_doc` da
   `sei_automacao`, do último para o primeiro) e relê a árvore até sumirem
   (`TEMPO_CONFERENCIA`, 15 s; o excluído que continua na árvore conta como não
   excluído). O memo **não excluído** (ex.: assinado, que o SEI só deixa
   cancelar) é **cancelado** (`cancelar_doc`, `_cancelar_memo_disa`) com o
   motivo `MOTIVO_CANCELAMENTO`: "O fluxo de apuração da utilização foi
   alterado, de forma que os processos cujos beneficiários não tiveram
   utilização na Rede Própria - isto é, não estão contidos na Planilha
   BENEFICIÁRIOS ATENDIDOS NA REDE PRÓPRIA (149768791) - não deverão passar pela
   DISA". O cancelado continua na árvore e o fluxo segue, sem lê-lo de novo
   (sai da rodada antes da busca do memo DEPROC). Memos e relatórios cancelados ficam fora
   já na listagem (relatório RP / RC cancelado conta como faltando); memo
   cancelado depois dela (`DocCancelado`, no clique): tratado como
   inexistente, nem excluído nem cancelado de novo. Algum **nem excluído
   nem cancelado**: `MemoDisaNaoExcluido`, **nada é criado**, e `prox_acao` =
   Verificar o que fazer: memo à DISA (não consta) não excluído (colunas
   `memos_disa_excluidos_sei`, `memos_disa_cancelados_sei` e
   `memos_disa_nao_excluidos_sei`).
6. Cria o memo DEPROC (bloco `7697744`; retomada: o memo já na rodada, pelo
   assunto, não é recriado; colunas `memo_deproc_*`) e **➕ `01.10.B - No Bloco
   DEPROC: Coparticipação`** (↻ remove o marcador da DISA). O `01` e os
   informativos (`01.02.1`) ficam. `prox_acao` = Assinar memo DEPROC e
   encaminhar.

Planilha de controle: `script` = `geacs_corrige_envio_disa`, `fluxo` = `CORRIGE
ENVIO DISA - ...` (com o caso) e `caso_disa_mantis`; as colunas acima e
`corrige_envio_disa` (o resultado em uma frase: data e hora, memos excluídos e
cancelados e memo DEPROC, "nada a corrigir" ou `ERRO (<tipo>): <mensagem>`)
ficam só no histórico; os resultados do fluxo inicial (base DISA e base APIS)
e `processo_reaberto` não são gravados (`RegistroCorrigeEnvioDisa`). Log: `logs/<data>_execucao_geacs_corrige_envio_disa.log`. Há testes
em `tests/test_fluxo_geacs_corrige_envio_disa.py`.

---

## Fluxo GEACS VERIFICAR MARCADORES

Lê os marcadores dos processos (na GEACS e, para os que já deveriam estar ou
ter passado pela DEPROC, na DEPROC), atualiza as colunas de marcadores da
planilha de controle e **confere se a `prox_acao` registrada na planilha faz
sentido** com os marcadores e com os memorandos do processo.
`poetry run task run_geacs_verificar_marcadores`
(`main_geacs_verificar_marcadores.py` e `conferencia_prox_acao.py`), com os
processos da aba `geacs_verificar_marcadores` de
`dados/inputs/processos_a_processar.xlsx`. **Aba vazia: todos os processos da
planilha de controle geral** (`PlanilhaControleGeral.processos_da_planilha`,
na ordem da aba `processos`); planilha também vazia (ou não lida): nenhum
processo, sem abrir o SEI.

**Resultado na planilha** (`RegistroVerificarMarcadores`; desde 27/11/2026, sem
as colunas `verificar_marcadores_acao_sugerida`, `_inconsistencia` e `_erro`):

- **`prox_acao`** (`prox_acao_final`): o que fazer com o processo, com o
  prefixo `VERIFICAR MARCADORES: ` (`Registro.PREFIXO_VERIFICAR_MARCADORES`) e
  as ações (`AcaoSugerida`) separadas por ` | `, ex.: `VERIFICAR MARCADORES:
  Rodar geacs_todas_infos`. Sem ação a fazer, a da situação do processo (troca
  do `No Bloco`, memo do `Aguarda` assinado, marcadores e árvore, abaixo) ou,
  no lugar da `VERIFICAR MARCADORES: ...` de uma passagem anterior, a que o
  `geacs_inicial` daria aos marcadores (`prox_acao_esperada`). Na conclusão
  (`01.12.1`; versão anterior `01.10 - Concluído`), **sempre** a de concluído,
  mesmo com ação (o problema fica no erro). Sem nenhuma delas, a da planilha
  fica. Filtrando por ela saem as listas das abas de `processos_a_processar.xlsx`;
- **`tipo_erro` e `erro`**: as inconsistências (`tipo_erro` `Inconsistencia`,
  uma frase cada) e os erros da passagem (na GEACS e na DEPROC; os da DEPROC
  com `DEPROC: ` na mensagem), com o mesmo prefixo: `tipo_erro` =
  `VERIFICAR MARCADORES: <tipos>` (separados por `, `), `erro` =
  `VERIFICAR MARCADORES: <mensagens>` (separadas por ` | `). Sem problemas na
  passagem, `tipo_erro` e `erro` ficam **vazios** no processo **aguardando
  resposta** (`Registro.PROX_ACOES_AGUARDANDO`: Aguardar resposta / retorno
  da APIS / DISA / DEPROC, agora ou na planilha) ou concluído, no erro de uma
  passagem anterior do verificar e no erro resolvido (`prox_acao` de erro
  trocada pela da situação); senão, o erro de outro fluxo fica. O erro de uma
  exceção dá a ação `Verificar erro` (sem acesso: `Verificar acesso da GEACS /
  DEPROC ao processo`);
- as três, com o prefixo, em **amarelo**;
- marcadores: `marcadores_pre_fluxo`, `marcadores_pos_fluxo` e `estado_atual`
  (sem conseguir ler os marcadores, ficam como estavam; com erro depois da
  leitura, são gravados) e, na DEPROC, `marcadores_deproc_pre_fluxo`,
  `marcadores_deproc_pos_fluxo` (iguais: o verificar não mexe nos marcadores da
  DEPROC) e `estado_atual_deproc`;
- `verificar_marcadores_em`: data e hora da passagem.

**`script`, `ultima_passagem` e `data_execucao` não são gravados na aba
`processos`** (`RegistroVerificarMarcadores.COLUNAS_SO_HISTORICO`, passado à
`PlanilhaControleGeral` como `colunas_so_historico`): continuam os do último
fluxo que agiu no processo. Não grava `fluxo`. Os detalhes (memo do `Aguarda`
assinado, troca do `No Bloco`, `marcadores_adicionados` / `_removidos`, se o
processo está aberto na GEACS) vão só para o histórico em CSV
(`planilha_controle.COLUNAS_FORA_DA_ABA_PROCESSOS`). Até 18/11/2026, `script` e
`ultima_passagem` eram gravados; na migração da aba `historico` para o CSV, os
730 processos com `script` = `geacs_verificar_marcadores` voltaram aos do
último outro fluxo do histórico (`planilha_controle.restaurar_ultimo_fluxo`).

### Na GEACS

Para cada processo: abre o processo (unidade sem acesso: erro, ação
`Verificar acesso da GEACS ao processo`), lê os marcadores
(`listar_marcadores`) e, só quando alguma conferência precisa, a árvore e o
texto dos memos. A **única ação no SEI** é a troca do `No Bloco` assinado
(abaixo), com a reabertura e a conclusão do processo fechado.

**Logo no começo**, antes das conferências (depois de ler os marcadores):

1. **Troca do `No Bloco` assinado** (`trocar_no_bloco_assinado`): se o estado é
   um `No Bloco` (o `prox_acao` é de "Assinar ...") e o memo dele na **rodada**
   já está **assinado por Gustavo, Bruna ou Danúbia**, o script troca o
   marcador pelo de assinado: o `Aguarda` (`.1`) ou, no `01.12`, o `01.12.1 -
   Encaminhado` (**➕** com `tags.adicionar_tag`, que remove o `No Bloco`). A
   `prox_acao` passa a ser a do novo estado (Aguardar retorno da APIS / DISA /
   DEPROC ao memo enviado; no `01.12.1`, Memo à APIS (todas as informações)
   encaminhado), exceto se
   começar com `DEPROC:` e o novo estado for o `01.10.B.1 - Aguarda DEPROC`. Só com os marcadores consistentes e o marcador novo
   cadastrado (`garantir_marcadores_no_sei`; faltando, inconsistência e nada
   muda). Só aqui o script confere se o processo está aberto (volta à tela do
   processo e chama `tem_incluir_documento`). **Processo fechado na GEACS** (sem
   `Incluir Documento`): é reaberto
   (`reabrir_processo_fechado`), o marcador é trocado e o processo é
   **concluído de novo** (`_concluir_de_novo`: `concluir_processo` da
   `sei_automacao`), mesmo se a troca falhar (ex.: marcador não cadastrado).
   Não reabriu: inconsistência, sem troca. Não concluiu de novo: erro
   (concluir à mão), com a troca registrada. Com o
   `MANUAL`, o fechado não é reaberto nem trocado. Histórico:
   `verificar_marcadores_marcador_trocado` (`<No Bloco> -> <novo>: <nº
   SEI> (<signatário>)`, com reabertura terminando com `(processo reaberto
   e concluído de novo)`), `marcadores_adicionados` e `marcadores_removidos`.
   Memo assinado por outra pessoa ou de pedido
   anterior: não troca (a conferência 4 sugere trocar à mão).
2. **Memo do `Aguarda` / `Encaminhado`** (`conferir_memos_aguarda`): para
   cada marcador `Aguarda` (`AGUARDA_POR_NO_BLOCO`) e o `01.12.1 - Encaminhado
   APIS` do processo, procura o memo do marcador (o mais recente da GEACS com o
   assunto do memo) e confere se está **assinado** ("assinado eletronicamente
   por", qualquer signatário).
   - **Assinado**: no histórico, `verificar_marcadores_memo_aguarda_assinado`
     (`<marcador>: <nº SEI> (<signatário>)`) e, se o marcador é o único estado
     e os marcadores estão consistentes, a `prox_acao` = Aguardar retorno da
     APIS / DISA / DEPROC ao memo enviado (`PROX_ACAO_POR_AGUARDA`, pelos
     `TAGS_AGUARDA_RESPOSTA_*`), exceto se já for ela ou começar com `DEPROC:`
     (no `01.10.B.1 - Aguarda DEPROC`). O `geacs_inicial` continua dando
     Aguardar resposta ao memo enviado; a conferência 2 aceita as duas.
   - **Sem o memo** ou **não assinado**: só o log; a conferência 4 registra a
     inconsistência, com a ação Criar o memo / Assinar o memo do marcador (até
     27/11/2026, as `prox_acao` Verificar: criar / assinar o memo do marcador,
     que continuam em `PROX_ACOES_A_VERIFICAR` para as linhas antigas).
3. **prox_acao pela situação** (`atualizar_prox_acao_pela_situacao`): **o
   próprio verificar corrige a `prox_acao`** sempre que a situação do processo
   é conhecida pelos marcadores e pela árvore, em vez de sugerir rodar o
   `geacs_inicial` (`_prox_acao_pela_situacao`; só com os marcadores
   consistentes e a planilha lida):
   - conclusão (`01.12.1`; versão anterior `01.10 - Concluído`): a de concluído
     (`PROX_ACAO_POR_CONCLUSAO`), **sobre qualquer outra** (inclusive Verificar
     erro e `DEPROC: ...`);
   - `No Bloco` com o memo da **rodada** **não assinado**: a de assinar o memo
     (`PROX_ACAO_POR_NO_BLOCO`). Sem o memo na rodada ou com ele assinado (por
     outra pessoa, sem a troca), nada muda (a conferência 4 aponta);
   - VELHO (`00`): VELHO: não processado (com `MANUAL`: Fora do escopo);
   - parada da versão anterior (`01.08.1`, `01.09 Memo DISA`): Aguardar
     resposta ao memo enviado.

   Fora da conclusão, a `prox_acao` de erro de outro fluxo **fica** (Verificar
   erro, Verificar formato, ...: o erro está em `tipo_erro` e `erro`), exceto
   Verificar marcadores inconsistentes, as do memo do marcador (Verificar:
   criar / assinar), Verificar acesso de uma passagem da GEACS (acesso
   resolvido) e a `VERIFICAR MARCADORES: ...` de uma passagem anterior; a
   `DEPROC: ...` fica com o `01.10.B` / `01.10.B.1`. Os `Aguarda`
   são tratados no item 2; `01.00`, retomada e `01` sem estado não têm
   `prox_acao` definida pela árvore.

   Erro depois disso não desfaz a atualização (mas a `prox_acao` gravada passa
   a ser `VERIFICAR MARCADORES: Verificar erro`). A conferência 2 usa a
   `prox_acao` atualizada.

Fora a troca do `No Bloco` (e a reabertura e conclusão do fechado para ela),
**nenhuma ação no SEI** e **não reabre processos**: o fechado no
setor é lido como está (há teste). Fora da troca, **não confere** se o
processo está aberto (o `Incluir Documento` espera até 15 s no fechado; há
teste). A linha do processo vem da planilha lida
no início (`PlanilhaControleGeral.linha_processo`); se a planilha não pôde ser
lida, a `prox_acao` não é conferida (só os memorandos).

Conferências (`conferir_processo`), cada problema numa frase (no `erro`) e com
uma **ação sugerida** (`AcaoSugerida`, na `prox_acao`: Rodar geacs_inicial,
Corrigir marcadores no SEI, Trocar o No Bloco pelo marcador de assinado, Criar /
Assinar o memo do marcador, Verificar manualmente):

1. **Combinação de marcadores** (`conferir_marcadores`, as regras do fluxo
   inicial). Impossível: os problemas e, se a `prox_acao` não é Verificar
   marcadores inconsistentes (nem a de uma passagem anterior do verificar), ela
   como esperada. As conferências 2 a 4 não são feitas com mais de um estado.
2. **`prox_acao` × estado** (`conferir_prox_acao`): a que o `geacs_inicial`
   daria hoje.
   - `No Bloco`: a de assinar do memo (`PROX_ACAO_POR_NO_BLOCO`); `Aguarda`
     (e os de parada da versão anterior): Aguardar resposta ao memo enviado;
     `01.10 - Concluído`: Assinar memos DISA e DEPROC; `00`: VELHO: não
     processado (com `MANUAL`: Fora do escopo). Nesses, a mensagem lembra que
     rodar o `geacs_inicial` atualiza a `prox_acao` (ex.: `Aguarda` colocado à
     mão depois da última passagem);
   - `01.00`: ADC PDF ANT AUT/MAN: PDFs inseridos; aguarda o fluxo normal;
   - `01.06`, `01.08` (retomada) e `01` sem estado: só as de erro (a última
     passagem não terminou);
   - sem marcadores do script: vazia;
   - aceitas com qualquer marcador: as de erro, `Registro.PROX_ACOES_A_VERIFICAR`
     (Verificar erro, Verificar acesso da unidade, Verificar formato do memo,
     Verificar o que fazer: memo à DISA não excluído, ADC sem planilhas; toda
     `prox_acao` nova de erro entra nela, e há teste com todas as "Verificar
     ..."), e a `VERIFICAR MARCADORES: ...` de uma passagem anterior
     (recalculada nesta). ADC "processo mantido no estado atual" vale com
     qualquer estado e com o `00`;
   - Verificar acesso da unidade de uma passagem da **GEACS** (coluna `fluxo`
     preenchida e que não começa com `DEPROC`): inconsistência, pois a GEACS
     acabou de abrir o processo (o acesso foi resolvido; rodar o
     `geacs_inicial`). A da DEPROC ou sem `fluxo` continua aceita;
   - as que começam com `DEPROC:` (a última passagem foi na DEPROC): só com o
     `01.10.B - No Bloco DEPROC` ou o `01.10.B.1 - Aguarda DEPROC`; com outro estado
     (ex.: `01.12`), estão desatualizadas;
   - Verificar marcadores inconsistentes com os marcadores já consistentes:
     inconsistência (rodar o `geacs_inicial`).
3. **Caso base DISA × MANTIS** (`conferir_caso_disa_mantis`): com `01.09`,
   `01.10` (ou o `Aguarda` deles) e `caso_disa_mantis` preenchida, o caso é o
   do memo ([tabela](#decisão-base-disa--mantis)).
4. **Memo do marcador** (`conferir_memo_do_marcador`), para cada `No Bloco` e
   o seu `Aguarda` (e o `01.12.1 - Encaminhado APIS`, que é o "assinado" do
   `01.12`):
   - **assinatura** ("assinado eletronicamente por" no texto): `No Bloco` com o
     memo assinado é marcador não trocado depois da assinatura (ação: trocar
     pelo `Aguarda` / `Encaminhado`); `Aguarda` / `Encaminhado` com o memo não
     assinado: assinar o memo do marcador;
   - o memo está na árvore (memo da GEACS, pelo assunto `PADRAO_ASSUNTO_*`); no
     `Aguarda` / `Encaminhado` sem ele: criar o memo do marcador;
   - no `No Bloco`, ele é da rodada (depois do último memo da APIS destinado à
     GEACS); senão o marcador é de um pedido anterior. No `Aguarda` pode ser de
     antes (a resposta da APIS é um novo memo);
   - os relatórios do MANTIS que ele cita estão antes dele, desde o memo da
     APIS anterior: RP para os dois memos à DISA de validação; para o memo
     DEPROC, os das redes com uso no `caso_disa_mantis` (RP e/ou RC; sem o
     caso, algum dos dois). O caso do memo DEPROC é "DISA não" com uso no
     MANTIS (RP sim, ou RP não e RC sim);
   - `01.05.B - No Bloco APIS: Sem Memo p/ GEACS` com memo da APIS destinado à
     GEACS na árvore: o memo à APIS não é mais necessário.

   (Até 27/11/2026, conferia também o número SEI das colunas `memo_*_sei` da
   planilha, que saíram da aba `processos`.)
5. **Retomada** (`conferir_retomada`): com `01.06` ou `01.08`, nenhum memo do
   fluxo na rodada (havendo, a passagem falhou entre o memo e o marcador; o
   `geacs_inicial` o reaproveita).
6. **Próximo fluxo** (`sugestoes_de_fluxo`; não é inconsistência, só a ação):
   - estado N Consta (`01.09` / `01.09.1` Validar (N Consta)): Rodar
     geacs_corrige_envio_disa;
   - `01.10.B.1 - Aguarda DEPROC` com o memo de resultado da DEPROC
     (`MemoGeacsCalculoCopa`) assinado na rodada: Rodar geacs_todas_infos (se
     ele está assinado fica registrado, `memo_resultado_deproc_assinado`, para
     a verificação na DEPROC);
   - `01.09.A.1` / `B.1` / `C.1 - Aguarda DISA` com documento de uma unidade `IPSEMG/DISA` depois
     do memo à DISA: Tratar a resposta da DISA (geacs_resp_disa, TODO).

### Na DEPROC

**Depois de todos os processos na GEACS** (se o navegador não foi fechado),
`_verificar_deproc` seleciona os processos que **já deveriam estar ou ter
passado pela DEPROC** (`passa_pela_deproc`): estado da GEACS
`01.10.B.1 - Aguarda DEPROC`, `01.12 - No Bloco APIS: Todas as Infos` ou
`01.12.1 - Encaminhado APIS: Todas as Infos` (`ESTADOS_GEACS_COM_A_DEPROC`;
os marcadores lidos nesta passagem ou, sem eles, o `estado_atual` da planilha),
ou com marcadores da DEPROC na planilha (`estado_atual_deproc` ou
`marcadores_deproc_pos_fluxo`: uma passagem anterior pela DEPROC). Nenhum: não
troca de unidade. Senão, troca para a unidade da DEPROC
(`alterar_unidade_sei(UNIDADE_DEPROC)`, uma vez) e, para cada um
(`verificar_na_deproc`), abre o processo, lê os marcadores da DEPROC e grava a
linha de novo (e uma segunda linha no histórico), agora com as colunas da
DEPROC. **Nenhuma ação no SEI** (os marcadores da DEPROC não são trocados).
Erro: em `erros_deproc` (vai para `tipo_erro` e `erro`, com `DEPROC: ` na
mensagem), sem desfazer a passagem na GEACS; sem acesso: ação `Verificar acesso
da DEPROC ao processo`; inesperado: `Verificar erro`, e a página é recarregada.
Navegador fechado: para o loop.

Conferência (`conferir_deproc`), com os problemas prefixados por `DEPROC: `:

- combinação dos marcadores da DEPROC (`tags.conferir_marcadores_deproc`):
  impossível, ação Corrigir marcadores da DEPROC no SEI;
- GEACS em `01.12` / `01.12.1` (o memo de resultado da DEPROC já foi
  assinado): a DEPROC deveria estar no `01.02.1 - Encaminhado GEACS: Memo
  Cálculo COPA`. No `01.02 - No Bloco GEACS`: trocar na DEPROC o No Bloco pelo
  Encaminhado; sem estado ou no `01.01`: verificar manualmente;
- GEACS em `01.10.B.1 - Aguarda DEPROC`:
  - DEPROC sem estado ou no `01.01` (retomada): ação Rodar deproc_calcula_copa
    (não é inconsistência);
  - no `01.02` com o memo de resultado **não** assinado na rodada:
    `prox_acao` = DEPROC: assinar memo de resultado da coparticipação e
    encaminhar à GEACS; **assinado**: trocar na DEPROC o No Bloco pelo
    Encaminhado;
  - no `01.02.1` sem o memo de resultado assinado na rodada da GEACS:
    verificar manualmente (com ele, a GEACS já tem a ação Rodar
    geacs_todas_infos).

(Até 27/11/2026, a conferência usava a coluna `DEPROC | v2: 01.02 - No Bloco
GEACS: Memo Cálculo COPA` da planilha, gravada pela última passagem do
`deproc_calcula_copa`.)

Log: `logs/<data>_execucao_geacs_verificar_marcadores.log` (cada
inconsistência em WARNING). Há testes em
`tests/test_fluxo_geacs_verificar_marcadores.py`.

---

## Fluxo GEACS TODAS INFOS

Retorno final à APIS (`MemoApisComTodasAsInformacoes`), depois do retorno da
DEPROC. `poetry run task run_geacs_todas_infos` (`main_geacs_todas_infos.py` e
`todas_infos.py`), com os processos da aba `geacs_todas_infos` de
`dados/inputs/processos_a_processar.xlsx`. Carrega as bases APIS, DISA e
MANTIS, faz login e troca para a unidade da GEACS (`abrir_sei(UNIDADE_GEACS)`).
A base DEPROC é a **usada no `deproc_calcula_copa`** de cada processo (ano e
data de geração; `BasesDeprocPorAno`: carregada na primeira vez que um processo
precisa dela).

Dois caminhos (a ordem das perguntas é a do código):

- **direto à DEPROC** (sem uso da rede própria): completo;
- **pela DISA antes**: memo da GEACS à DISA (um dos três assuntos dos memos à
  DISA) na rodada. A DISA responde, e o processo segue depois à DEPROC. Os
  valores da rede própria viriam da resposta da DISA, cuja leitura **ainda não
  foi implementada** (**TODO**: falta um exemplo da resposta): o processo para
  com `RespostaDisaPendente` (sem documento de uma unidade `IPSEMG/DISA`,
  `PREFIXO_UNIDADE_DISA`, depois do memo) ou `LeituraDisaNaoImplementada`
  (com resposta, coluna `resposta_disa_sei`), sem ação no SEI.

Para cada processo:

1. Abre o processo (unidade sem acesso: como nos outros fluxos), lê os
   marcadores e confere a combinação (`conferir_marcadores`, no início e no
   fim). Com o `01.12` (no bloco): `prox_acao` = Assinar memo à APIS (todas as
   informações) e encaminhar; com o `01.12.1`: `prox_acao` = Memo à APIS (todas
   as informações) encaminhado (concluído). Nos dois, sem ler mais nada.
   **Sem o `01.10.B.1 - Aguarda DEPROC: Coparticipação`**: `SemAguardaDeproc`,
   sem ação.
   **Base DEPROC** (`base_deproc_da_planilha`): o ano e a data das colunas
   `ano_processo` e `data_geracao_base_processo` da linha do processo na
   planilha de controle, gravadas pelo `deproc_calcula_copa` (`BaseDeproc`, o
   arquivo com os dois no nome; a base em que ele achou o processo e que usou
   na apuração). Até 27/11/2026 eram lidas antes `ano_base_deproc` e
   `data_geracao_base_deproc`, levadas a `ano_processo` e
   `data_geracao_base_processo` na leitura da planilha. **Não procura nas bases da
   pasta** (até 26/11/2026, só com o ano ou só a data, usava a única base da
   pasta com esse valor; em 26/11/2026, 120 processos só com um dos dois e sem
   o par do processo: rodar o `deproc_calcula_copa` neles grava a base). Sem um
   par completo, sem o arquivo na pasta ou planilha de controle não lida:
   `SemAnoBaseDeproc`, sem ação.
2. Sem `Incluir Documento`: `ProcessoFechadoNoSetor`, **não reabre**. Confere
   se o `01.12` está cadastrado (`garantir_marcadores_no_sei`).
3. Lista a árvore e lê o último memo da APIS destinado à GEACS
   (`obter_dados_ui`; define a rodada).
4. **Memo de resultado da DEPROC** (`MemoGeacsCalculoCopa`) na rodada, pelo
   assunto, entre os memos da DEPROC, com "assinado eletronicamente por" no
   texto (`memo_calculo_copa`). Sem ele ou sem assinatura: erro (colunas
   `memo_calculo_copa_sei` e `memo_calculo_copa_assinado`).
5. Caminho (`identificar_caminho`, coluna `caminho_todas_infos`); pela DISA,
   para (acima).
6. **Valores** (`apurar_todas_infos`): cada um é lido do SEI **e** recalculado
   das bases. Qualquer diferença (tolerância de meio centavo) para o processo
   com `ValoresDivergentes`, coluna `divergencias_todas_infos`, sem criar nada:
   - coparticipação por matrícula e total consolidado: lidos da tabela do memo
     da DEPROC (`ler_coparticipacao_do_memo`; sem coparticipação, o memo diz
     "Não foram identificados atendimentos com coparticipação") e recalculados
     na base DEPROC (`apurar_coparticipacao`, como no fluxo DEPROC);
   - **valor total em aberto**: a linha "Valor total em aberto" da tabela de
     totais do memo da DEPROC (que às vezes traz também "Valor efetivamente
     descontado"), conferida com o em aberto recalculado (`calcular_totais`).
     Memo sem essa linha: em aberto = total apurado (nenhum desconto
     informado); se o recálculo tiver desconto, é divergência;
   - rede credenciada e rede própria: recalculadas nas bases do MANTIS, no
     período do memo da APIS (`recalcular_mantis`; dependente fora da base
     APIS e do MANTIS dos não encontrados é ignorado, como no `geacs_inicial`),
     e comparadas com a linha `TOTAL` de cada PDF do MANTIS da rodada
     (`PDF Utilização <Tit.|Dep.> <RC|RP> - <matrícula>`, o mais recente), de
     titular e de dependentes. O PDF é baixado do visualizador do SEI
     (`baixar_pdf`: URL do anexo, `acao=documento_download_anexo`, do iframe
     `ifrArvoreHtml`, dentro de `ifrVisualizacao`, inserida pelo JavaScript do
     SEI; buscada na sessão do navegador, pois o Chrome não baixa PDF; espera a
     URL mudar em relação ao PDF anterior) e lido com **pypdf** (`total_do_pdf`).
     PDF **cancelado** na árvore: fora já na listagem (vale o anterior com o
     mesmo nome); cancelado depois dela (`DocCancelado`, no clique): sai da rodada e os PDFs são procurados de novo
     (`_relatorios_conferidos`: vale o anterior com o mesmo nome; sem ele,
     atendimento sem PDF). Atendimento sem PDF, ou PDF sem atendimento:
     divergência;
   - no caminho direto, uso na **base DISA** é divergência (o processo
     deveria ter ido à DISA). Uso da rede própria só no MANTIS é o caminho
     normal (o processo foi direto à DEPROC): os valores RP vêm dos PDFs RP do
     MANTIS, como os RC, e o memo diz que a rede própria considera os
     atendimentos da base de faturamento do SADS, que não constam da Planilha
     BENEFICIÁRIOS ATENDIDOS NA REDE PRÓPRIA (149768791).
7. Monta o memo antes de qualquer ação no SEI (`montar_beneficiarios`): uma
   linha por beneficiário do memo da APIS (titular e dependentes, sem os
   ignorados), `<iniciais> / <matrícula>` (titular com DV; dependente com DV
   da base DEPROC, senão como no MANTIS), valores RC, RP, total dos serviços,
   coparticipação **em aberto** (coluna "Coparticipação em aberto";
   `BeneficiarioDeproc.em_aberto`: o já descontado em folha não é somado à
   utilização) e total geral (serviços + coparticipação em aberto), e
   o PDF do MANTIS de cada rede (o de titular ou o de dependentes) de quem
   usou. Detalhamento da coparticipação (`doc_coparticipacao`): o relatório
   `PDF Coparticipação - ...` da DEPROC na rodada ou, sem coparticipação, o
   próprio memo da DEPROC. Sem `doc_levantamento_disa` (caminho direto), o memo
   informa que não houve atendimento na rede própria.
8. `incluir_memo` (bloco `7768786`, `BLOCO_MEMO_APIS_TODAS_INFOS`; retomada pelo
   assunto `PADRAO_ASSUNTO_MEMO_APIS_COM_TODAS_AS_INFORMACOES` na rodada) e
   **➕ `01.12 - No Bloco APIS: Todas as Infos`** (↻ remove o `01.10.1`).
   `prox_acao` = Assinar memo à APIS (todas as informações) e encaminhar.

Depois da assinatura, quem encaminha coloca à mão o `01.12.1 - Encaminhado
APIS: Todas as Infos` e remove o `01.12`.

Planilha de controle: `script` = `geacs_todas_infos`, `fluxo` = `TODAS INFOS -
RETORNO FINAL À APIS` (com o caminho), colunas `relatorios_rp_sei`,
`valor_total_rc_todas_infos`, `valor_total_rp_todas_infos`,
`valor_total_copart_todas_infos`, `valores_todas_infos` (por beneficiário) e
`divergencias_todas_infos` (só no histórico: `caminho_todas_infos`,
`memo_disa_geacs_sei`, `resposta_disa_sei`, `memo_calculo_copa_*`,
`doc_coparticipacao_sei`, `relatorios_rc_sei` e `memo_apis_todas_infos_*`;
`ano_base_deproc_todas_infos` não existe mais); os resultados do fluxo
inicial (base DISA e base APIS) e `processo_reaberto` não são gravados
(`RegistroTodasInfos`). Log: `logs/<data>_execucao_geacs_todas_infos.log`. Há
testes em `tests/test_fluxo_geacs_todas_infos.py`.

---

## Fluxos de resposta (TODO)

**TODO**: ainda não montados. `poetry run task run_geacs_resp_apis`,
`run_geacs_resp_disa` e `run_geacs_resp_deproc` (`main_geacs_resp_*.py`, com a
base em `fluxo_resposta.py`), na unidade da GEACS, com os processos das abas
`geacs_resp_apis`, `geacs_resp_disa` e `geacs_resp_deproc`. Tratam o processo
parado com um `Aguarda` manual (memo assinado e encaminhado) depois da resposta
da unidade:

| Fluxo | Marcadores `Aguarda` (`tags.py`) |
|---|---|
| `geacs_resp_apis` | `TAGS_AGUARDA_RESPOSTA_APIS`: `01.05.1` (os dois), `01.06.1.1`, `01.07.1` e `01.10.1 Sem Uso` |
| `geacs_resp_disa` | `TAGS_AGUARDA_RESPOSTA_DISA`: os três `01.09.1` |
| `geacs_resp_deproc` | `TAGS_AGUARDA_RESPOSTA_DEPROC`: `01.10.1 Aguarda DEPROC: Coparticipação` |

Para cada processo:

1. Abre o processo (unidade sem acesso: como nos outros fluxos) e lê os
   marcadores.
2. `conferir_marcador_aguarda`: o estado atual precisa ser um dos `Aguarda`
   do fluxo. Sem ele (ou com outro estado): `SemMarcadorAguarda`, `prox_acao` =
   Verificar erro. Mais de um estado: erro.
3. `tratar_resposta` (em cada `main_geacs_resp_*.py`, com o TODO do que fazer
   em cada caso): hoje levanta `FluxoNaoMontado` ("Fluxo ... ainda não
   montado"), sem nenhuma ação no SEI. A `prox_acao` continua Aguardar resposta
   ao memo enviado.

Planilha de controle: `script` = nome da aba, `fluxo` = `RESP <unidade> -
RESPOSTA DA <unidade>`, coluna `marcador_aguarda`; os resultados do fluxo
inicial não são gravados (`RegistroResposta`). Há testes em
`tests/test_fluxos_resposta.py`.

---

## Fluxo DEPROC

`poetry run task run_deproc_calcula_copa` (`main_deproc_calcula_copa.py`,
**sem argumentos**; até 26/11/2026 havia o `-a` e o `-d`). A **base DEPROC de
cada processo** é a do ano e da **data de geração** da planilha (retorno do
MANTIS ou data da planilha), que estão no nome do arquivo, em
`dados/fluxo_deproc/` (`constantes.BaseDeproc`): ano 2019 e data 06/11/2026 →
`copa-MANTIS11281-base_2019-06_11_2026.xlsx`. A data é citada no memo de
resultado. Na pasta (26/11/2026; nenhum processo está em mais de uma base):

| Ano | Data de geração | Planilha |
|---|---|---|
| `2019` | `06/11/2026` | `copa-MANTIS11281-base_2019-06_11_2026.xlsx` (antes `copa-MANTIS11281-base_2019.xlsx` e `Relatório Base 2 - MANTIS # 11281 - BASE 2019.xlsx`) |
| `2019` | `24/11/2026` | `copa-MANTIS11281-base_2019-24_11_2026.xlsx` |
| `2020` | `16/11/2026` | `copa-MANTIS11281-base_2020-16_11_2026.xlsx` |
| `2020` | `24/11/2026` | `copa-MANTIS11281-base_2020-24_11_2026.xlsx` |
| `2021` | `23/11/2026` | `copa-MANTIS11281-base_2021-23_11_2026.xlsx` |

Para uma base nova (outro ano ou nova geração), basta colocar a planilha na
pasta com o ano e a data no nome; não há cadastro no código (até 25/11/2026,
`BASES_DEPROC`).

Para cada processo, antes de abri-lo (`_processar_com_base`):

1. **Base na planilha de controle** (`base_na_planilha`): colunas
   `ano_processo` e `data_geracao_base_processo`, a **única coluna de ano** da
   base DEPROC (até 27/11/2026 havia também `ano_base_deproc` e
   `data_geracao_base_deproc`, da apuração, sempre a mesma base; na leitura da
   planilha, vão para `ano_processo` e `data_geracao_base_processo` quando elas
   estão vazias). Só com o ano ou só com a data (ou planilha não lida) conta
   como sem base.
2. **Sem a base**: o processo é procurado (coluna `SEI`) em **todas as bases da
   pasta**, da mais nova do ano mais novo para a mais velha
   (`bases_em_ordem_de_pesquisa`, `pesquisar_base`; cada base é carregada uma
   vez só na execução). A primeira que o tem é a base do processo e vai para as
   colunas `ano_processo` e `data_geracao_base_processo` (`RegistroDeproc`; os
   que já têm a base não as regravam), em toda passagem, inclusive a de memo no
   bloco ou encaminhado. **Em nenhuma**: erro `BaseDeprocNaoEncontrada`
   (`prox_acao` = Verificar erro), sem abrir o processo e sem ação no SEI; os
   outros processos seguem.

Processo cuja base da planilha não está na pasta: erro (`ErroAvaliacao`, depois de ler os marcadores
e antes de qualquer ação no SEI; os de memo no bloco ou encaminhado seguem como
sempre). A base de cada processo vai para o log, e o ano e a data, para as colunas
`ano_processo` e `data_geracao_base_processo` também na passagem que usa a
base (apuração da coparticipação): a que para antes (memo no bloco,
encaminhado, erro antes da apuração) não as apaga. O fluxo GEACS TODAS
INFOS confere a coparticipação na base dessas colunas. Roda **na unidade da
DEPROC** (`alterar_unidade_sei(UNIDADE_DEPROC)`) e lê a aba
`deproc_calcula_copa` de `dados/inputs/processos_a_processar.xlsx`. Carrega
cada base uma vez, quando o primeiro processo dela precisa
(`BasesDeprocPorAno`), aba `Resultado` (uma linha por item atendido, matrículas
**com DV**).

Usa os marcadores da unidade da DEPROC, como os da GEACS
([marcadores](#marcadores-tagspy)), com o mesmo prefixo `v2: ` (os
marcadores são de cada unidade): `v2: 01 - Tratado pelo Script`, `01.01 -
Relatório Copart. Anexado` (estado de retomada), `01.02 - No Bloco GEACS:
Memo Cálculo COPA` (memo no bloco; o `01.02` remove o `01.01`) e `01.02.1 -
Encaminhado GEACS: Memo Cálculo COPA` (conclusão, **manual**: quem assina e
encaminha o memo coloca o `01.02.1` e remove o `01.02`).
Dentro de cada etapa, a retomada também é pelo nome do PDF e pelo assunto do
memo, na rodada.

Sequência: `01` + `01.01` → `01.02` (sem coparticipação no período, sem relatório:
`01` + `01.02`). No SEI ao final: `01`, `01.02`; depois da assinatura
(manual), `01`, `01.02.1`.

Para cada processo (erro: `prox_acao` = Verificar erro, sem ação no SEI):

1. Lê os marcadores da DEPROC e confere (`conferir_marcadores_deproc`, no
   início e no fim da passagem). Inconsistentes: `prox_acao` = Verificar
   marcadores inconsistentes. Com o `01.02` (no bloco): `prox_acao` = DEPROC:
   assinar memo de resultado; com o `01.02.1`: `prox_acao` = DEPROC: memo de
   resultado da coparticipação encaminhado à GEACS (concluído). Nos dois,
   sem ler mais nada.
2. Sem `Incluir Documento`: o processo não está aberto na DEPROC.
   `ProcessoFechadoNoSetor`, **não reabre**. Confere se os três marcadores da
   DEPROC estão cadastrados na unidade (`garantir_marcadores_no_sei`; faltando,
   nada é feito).
3. Lista a árvore e lê o último memo da APIS destinado à GEACS
   (`obter_dados_ui`, como no fluxo normal; define a rodada). Sem memo ou
   formato inválido: erro.
4. Procura o **memo DEPROC da GEACS** na rodada (`PADRAO_ASSUNTO_MEMO_DEPROC`)
   e confere a assinatura no texto (`PADRAO_ASSINATURA_MEMO_DEPROC`:
   "assinado eletronicamente por Gustavo Amaral Bernardino" ou, nos memos
   anteriores, "... por Bruna Miiller Lavarini", com ou sem o "i" a mais). Sem o memo ou sem a assinatura: erro (colunas
   `memo_deproc_geacs_sei` e `memo_deproc_assinado`).
5. `apurar_coparticipacao`:
   - linhas com `SEI` = número do processo; nenhuma: erro (a base pode não
     cobrir o processo);
   - **confere as matrículas** com o memo da APIS: `MATRICULA_TITULAR` e o
     beneficiário das linhas `TITULAR` devem ser o titular do memo; o de cada
     linha `DEPENDENTE`, um dependente do memo (o memo pode ter ou não o DV).
     Divergência: `MatriculasDivergentes`, coluna
     `matriculas_divergentes_deproc`. Dependente do memo sem linha na base não
     é divergência (só não tem atendimento);
   - **mantém só as linhas com `VALOR_BASE_COPA` diferente de 0** (vazio ou
     não numérico conta como 0), depois da conferência das matrículas: as
     outras não entram no relatório, no memo de resultado nem nos totais
     (coluna `linhas_base_copa_zero_deproc`). Na base de 2019 (13/11/2026),
     2.345 linhas têm base 0, todas `ISENTO NO SADS` (as 1.968 com
     `MOTIVO_ISENCAO` e as 377 `SEM VALOR`) e sem valor de coparticipação;
   - filtra pelo período de apuração do memo da APIS (`DATA_ATENDIMENTO`):
     o do titular para todos ou, no modelo com período por dependente, o de
     cada dependente. Período variável sem período por dependente: erro;
   - as demais linhas do período entram na apuração (colunas
     `atendimentos_deproc` e totais), inclusive as de cálculo impedido
     (valor 0); no relatório em PDF, as de valor 0 não aparecem (abaixo).
6. Antes de qualquer documento, confere bloco (`BLOCO_MEMO_GEACS_CALCULO_COPA`,
   `7765003`), signatário (`NOME_SIGNATARIO_DEPROC`: Danúbia Lacerda Gomes de
   Oliveira) e texto do memo (`MemoGeacsCalculoCopa.TEXTO_DEFINIDO`). Faltando
   algum: erro. A data de geração citada no memo é a da base do processo.
7. **➕ `01`** e relatório em PDF (`relatorio_deproc.py`), só se houver
   coparticipação no período (`ResultadoDeproc.tem_coparticipacao`: algum
   atendimento e total apurado diferente de 0): documento externo `Coparticipação - <matrícula do titular> -
   <AAAAMMDD_HHMMSS>` (mesmas opções dos relatórios do MANTIS), arquivo em
   `dados/fluxo_deproc/pdf/`. Retomada: o PDF que começa com `PDF
   Coparticipação - <matrícula>` na rodada não é anexado de novo. Depois do
   relatório, **➕ `01.01`**.
8. `MemoGeacsCalculoCopa` (da DEPROC à GEACS; assunto `Retorno do
   levantamento de coparticipação – utilização indevida da assistência à
   saúde`), no modelo enviado pela GEACS em 12/11/2026: cita o memo DEPROC da
   GEACS (sem o ano), as bases (Mantis nº 0011281, Memorandos ASGE nº
   535/2026 e DIPS nº 452/2026, fixos no texto) e a data de geração da base, com
   duas tabelas (`tabela_html`, no formato do editor do SEI):
   - colunas Beneficiário (só as iniciais), Matrícula (da base, com DV:
     `1234567-8`), Vínculo (`Titular` ou `Dependente`) e valor apurado no
     período, e o total consolidado. Entram o titular (sem linha na base:
     matrícula e nome do memo da APIS) e os dependentes com linhas do processo
     na base (`ResultadoDeproc.beneficiarios`; nome da base,
     `NOME_BENEFICIARIO`, o mais frequente). Dependente sem linha fica de
     fora, e **beneficiário com valor apurado 0 no período não entra** na
     tabela (titular inclusive);
   - total apurado, valor efetivamente descontado e valor em aberto.

   Sem coparticipação no período (nenhum atendimento, ou só atendimentos de
   valor 0, ex.: isentos), redação fora do modelo: informa que não há
   atendimentos com coparticipação, sem tabelas e sem relatório. O relatório não é citado pelo
   número SEI. O padrão do assunto do memo DEPROC da GEACS não casa com este
   (`(?<!retorno do )`). Retomada pelo
   assunto entre os memos da DEPROC na rodada. Depois do memo no bloco,
   **➕ `01.02 - No Bloco GEACS: Memo Cálculo COPA`** (↻ remove o `01.01`).
   `prox_acao` = DEPROC: assinar memo de resultado da coparticipação e
   encaminhar à GEACS.

Colunas do relatório (aba `DE-PARA`, fixadas em `coparticipacao_deproc.py`;
a aba não é lida):

| Coluna | Base (aba `Resultado`) |
|---|---|
| MATRÍCULA | `MATRICULA_BENEFICIARIO` (E) |
| NOME BENEFICIÁRIO | `NOME_BENEFICIARIO` (F) |
| CATEGORIA | `TITULAR_DEPENDENTE` (G) |
| DATA ATENDIMENTO | `DATA_ATENDIMENTO` (I) |
| PRESTADOR | `COD_PRESTADOR - NOME_PRESTADOR` (J e K) |
| PROCEDIMENTO | `GRUPO_COPARTICIPACAO` (P) |
| QTDE | `QUANTIDADE` (O) |
| VALOR DA COPARTICIPAÇÃO | `VALOR_APURADO_SISTEMA + CALCULO_COPARTICIPACAO` (U + AI) |

O PDF segue o **extrato de utilização do IPSEMG** (título "Extrato de
Utilização da Assistência à Saúde IPSEMG", número do processo e "PERÍODO
REFERÊNCIA" com o período do titular), no estilo dos outros relatórios (logo,
azul-escuro, linhas alternadas): um bloco por beneficiário (titular primeiro),
com a faixa MATRÍCULA (com DV, `3398372-1`), NOME BENEFICIÁRIO e CATEGORIA
(e PERÍODO DE APURAÇÃO, no modelo com período por dependente), e a tabela DATA
ATENDIMENTO, PRESTADOR, PROCEDIMENTO, QTDE e VALOR DA COPARTICIPAÇÃO. Os
atendimentos com a mesma data, prestador e procedimento viram uma linha, com
QTDE e valor somados (`resumir_atendimentos`). **Linha cuja soma do valor da
coparticipação é 0 não entra no relatório**, e o beneficiário sem nenhuma
outra linha não aparece (nem faixa nem `SUBTOTAL`). Depois de cada beneficiário vem
`SUBTOTAL :`; no fim, os totais:

- VALOR TOTAL DA COPARTICIPAÇÃO: soma de U + AI;
- VALOR TOTAL DESCONTADO: soma de U, **exceto** nas linhas com `SALDO NAO
  QUITADO`, + soma de W (`VALOR_DESCONTADO_FOLHA`) das linhas `APURADO,
  DESCONTADO PARCIALMENTE (RATEIO), SALDO NAO QUITADO`;
- VALOR TOTAL EM ABERTO: soma de AI + soma de Y (`SALDO_APOS_COMPETENCIA`)
  das linhas com `SALDO NAO QUITADO` (rateio ou não descontado em folha).

Nas linhas com saldo não quitado, U = W + Y: só a parte descontada (W) entra
no descontado, e o saldo (Y), no em aberto. Assim, descontado + em aberto =
total da coparticipação. (A fórmula escrita na DE-PARA soma todo o U e
contaria o saldo duas vezes: no processo 2010.01.0051486/2025-58, daria
R$ 94,32 em vez de R$ 30,32.)

- Planilha de controle: `script` = `deproc_calcula_copa` (as passagens antigas têm `deproc`), `fluxo` = `DEPROC -
  COPARTICIPAÇÃO`. Os marcadores da DEPROC vão para colunas próprias,
  `marcadores_deproc_pre_fluxo`, `marcadores_deproc_pos_fluxo` e
  `estado_atual_deproc` (até 27/11/2026: `marcadores_deproc_sei`,
  `marcadores_deproc_finais` e uma coluna por marcador, `DEPROC | <marcador>`;
  até 18/11/2026, `tag_deproc_*`); as colunas de marcadores da GEACS
  (`marcadores_pre_fluxo`, `marcadores_pos_fluxo` e `estado_atual`),
  `processo_reaberto` e os resultados só do fluxo principal não são gravadas e
  continuam como estão. Outras colunas: `ano_processo`,
  `data_geracao_base_processo`, `matriculas_divergentes_deproc`,
  `valor_total_coparticipacao`, `valor_total_descontado` e
  `valor_total_em_aberto` (só no histórico: `marcadores_deproc_adicionados` /
  `_removidos`, `memo_deproc_geacs_sei`, `memo_deproc_assinado`,
  `linhas_base_deproc`, `linhas_fora_periodo_deproc`,
  `linhas_base_copa_zero_deproc`, `atendimentos_deproc`, `relatorio_deproc_*`
  e `memo_deproc_resultado_*`).
- Log: `logs/<data>_execucao_deproc_calcula_copa.log`.

---

## Fluxo DEPROC EXCLUIR DOCS

Exclui os documentos da DEPROC (`UNIDADE_DEPROC`,
`IPSEMG/DEPROC-Utilização`) **gerados pelo [fluxo DEPROC](#fluxo-deproc)**
(`deproc_calcula_copa`); os outros documentos da DEPROC são mantidos. `poetry run task
run_deproc_excluir_docs` (`main_deproc_excluir_docs.py`), **na unidade da
DEPROC**, com os processos da aba `deproc_excluir_docs` de
`dados/inputs/processos_a_processar.xlsx`.

Para cada processo:

1. Abre o processo (unidade sem acesso: como nos outros fluxos). Sem
   `Incluir Documento` (fechado no setor): `ProcessoFechadoNoSetor`, **não
   reabre**, nada é excluído.
2. Lista a árvore e separa os documentos da DEPROC (`filtrar_docs_deproc`:
   todos os tipos, não só memorandos). Nenhum: nada a fazer.
3. Separa os gerados pelo script (`_separar_docs_gerados`), na ordem da árvore:
   - **relatório de coparticipação**: pelo nome na árvore, `PDF Coparticipação
     - <matrícula> - <AAAAMMDD_HHMMSS>` (`_PADRAO_NOME_RELATORIO`);
   - **memo de resultado à GEACS** (`MemoGeacsCalculoCopa`): memorando da
     DEPROC cujo texto (`ler_texto_doc`) tem o assunto atual
     (`PADRAO_ASSUNTO_MEMO_GEACS_CALCULO_COPA`, "Retorno do levantamento de
     coparticipação – ...") ou o da versão anterior
     (`PADRAO_ASSUNTO_MEMO_GEACS_CALCULO_COPA_ANTERIOR`, "Coparticipação
     apurada – ...");
   - os outros vão para os mantidos (não são tocados). Memorando que não pôde
     ser lido não é excluído (vai para os não excluídos). Nenhum gerado: nada
     a excluir.
   - documento **cancelado** na árvore: fora já na listagem (não entra em
     `docs_deproc`); cancelado depois dela (`DocCancelado`, no clique; o memo ao
     ler o texto, o PDF ao selecionar para excluir): tratado como inexistente,
     nem excluído, nem mantido, nem não excluído (sai de `docs_deproc` e
     `docs_gerados`; na coluna, `cancelado(s) na árvore, tratado(s) como
     inexistente(s): <nºs SEI>`). Não impede a remoção dos marcadores.
4. Do **último para o primeiro** (um documento posterior pode citar o
   anterior), seleciona cada documento gerado (`selecionar_doc`) e o exclui
   (`excluir_doc` da `sei_automacao.documento`). Documento que não pode ser
   excluído (ex.: assinado ou já enviado: o SEI só permite cancelar) vai para
   a lista dos não excluídos, a página é recarregada e os demais seguem.
   Navegador fechado: para o processo (e o loop).
5. Confere (`_docs_gerados_restantes`): logo depois da exclusão a árvore ainda
   mostra o documento, por isso reabre o processo (`acessar_processo`) e relê
   a árvore até os excluídos sumirem, por até `TEMPO_CONFERENCIA` (15 s).
   Documento gerado que continua lá conta como não excluído (e sai dos
   excluídos). Algum não excluído (ou memo não lido): `ErroAvaliacao`, e os
   **marcadores ficam** (o processo ainda tem documento do script).
6. Todos os gerados excluídos (ou nenhum): lê os marcadores e **remove os da
   DEPROC** que o processo tiver (`TAGS_DEPROC_REMOVIDOS_AO_EXCLUIR`, com
   `tags.remover_tag`): `01.02.1`, `01.02`, `01.01` e, por último, o `01`
   (se falhar no meio, não sobra estado sem o `01`). Os outros marcadores
   (ex.: manuais) ficam. Assim, o `deproc_calcula_copa` trata o processo do
   início.

Não adiciona marcadores. Na planilha de controle, **não altera a
`prox_acao`** (nem `fluxo`, `tipo_erro` e `erro` dos outros fluxos): na aba
`processos`, só `script`, `ultima_passagem`, `data_execucao` e as colunas dos
marcadores da DEPROC (`marcadores_deproc_pre_fluxo`,
`marcadores_deproc_pos_fluxo` e `estado_atual_deproc`, só quando os marcadores
foram lidos; senão ficam como estavam). No histórico, a coluna
`deproc_excluir_docs` (desde 27/11/2026, fora da aba `processos`), com
o resultado da passagem em uma frase (`RegistroDeprocExcluirDocs.resumo_exclusao`): data e hora, `N
excluído(s): <nºs SEI>`, `não excluído(s): <nºs SEI>`, `mantido(s), não
gerado(s) pelo script: <nºs SEI>`, `marcador(es) removido(s): <marcadores>`,
`nenhum documento da DEPROC`, `nenhum
documento gerado pelo deproc_calcula_copa` ou `ERRO (<tipo>): <mensagem>`.

Log: `logs/<data>_execucao_deproc_excluir_docs.log`. Há testes em
`tests/test_fluxo_deproc_excluir_docs.py`.

---

## Entrada

`dados/inputs/processos_a_processar.xlsx` (antes `processos_nao_processados.xlsx`):
**uma aba por fluxo**, com o nome do `script` na planilha de controle, e a
coluna `num_sei` (um processo por linha; linhas vazias são ignoradas):

| Aba | Fluxo |
|---|---|
| `geacs_inicial` | `poetry run task run_geacs_inicial` (`main_geacs_inicial.py`) |
| `geacs_resp_apis` | `poetry run task run_geacs_resp_apis` (`main_geacs_resp_apis.py`; **TODO**: não montado) |
| `geacs_resp_disa` | `poetry run task run_geacs_resp_disa` (`main_geacs_resp_disa.py`; **TODO**: não montado) |
| `geacs_resp_deproc` | `poetry run task run_geacs_resp_deproc` (`main_geacs_resp_deproc.py`; **TODO**: não montado) |
| `geacs_adc_pdf_ant_aut` | `poetry run task run_geacs_adc_pdf_ant_aut` (`main_geacs_adc_pdf_ant_aut.py`) |
| `geacs_adc_pdf_ant_man` | `poetry run task run_geacs_adc_pdf_ant_man` (`main_geacs_adc_pdf_ant_man.py`) |
| `geacs_canc_memo_deproc_ant` | `poetry run task run_geacs_canc_memo_deproc_ant` (`main_geacs_canc_memo_deproc_ant.py`) |
| `geacs_corrige_envio_disa` | `poetry run task run_geacs_corrige_envio_disa` (`main_geacs_corrige_envio_disa.py`) |
| `geacs_verificar_marcadores` | `poetry run task run_geacs_verificar_marcadores` (`main_geacs_verificar_marcadores.py`) |
| `geacs_todas_infos` | `poetry run task run_geacs_todas_infos` (`main_geacs_todas_infos.py`) |
| `deproc_calcula_copa` | `poetry run task run_deproc_calcula_copa` (`main_deproc_calcula_copa.py`; sem argumentos: a base de cada processo vem da planilha de controle ou da pesquisa nas bases da pasta) |
| `deproc_excluir_docs` | `poetry run task run_deproc_excluir_docs` (`main_deproc_excluir_docs.py`) |

Aba faltando ou sem a coluna `num_sei`: a execução para com erro antes do
login. Aba vazia: nenhum processo (exceto no `geacs_verificar_marcadores`,
que verifica então todos os processos da planilha de controle geral). Outras abas (ex.: `AUX`) são ignoradas.

---

## Saídas

### Planilha de controle geral

`dados/controle/controle_geral_de_processos.xlsx`, gravada por
`PlanilhaControleGeral`: lida uma vez no início da execução e regravada
**depois de cada processo** (`registrar`), para que uma interrupção não
perca os processos já tratados.

- Aba `resumo` (a **primeira**, aberta ao abrir o arquivo): quantidade de
  processos da aba `processos` por `prox_acao` (da maior para a menor; vazio
  conta como `(sem prox_acao)`), com a linha `TOTAL`. Regravada a cada
  gravação, a partir dos dados (não é fórmula).
- Aba `processos`: **uma linha por processo**, com a última passagem pelo
  fluxo. As colunas que o script grava são sobrescritas (o processo é
  reavaliado a cada passagem); as que ele não grava (ex.: colunas antigas
  do script de correção, `titular_nao_encontrado`, `deps_nao_encontrados`
  e `memo_deproc_credenciada_*`) e `primeira_passagem` são mantidas.
  **Colunas só no histórico** (desde 27/11/2026,
  `planilha_controle.COLUNAS_FORA_DA_ABA_PROCESSOS`): os detalhes de cada
  passagem não vão para a aba `processos` (de nenhum fluxo) e, na leitura,
  saem dela; continuam no histórico em CSV. São: contagens da árvore,
  `marcadores_adicionados` / `_removidos` (e os da DEPROC),
  `processo_reaberto`, `demais_marcadores` e as colunas de cada marcador
  (`tags.eh_coluna_tag`), as do ADC PDF ANT (`planilhas_sei`, `pdfs_*`), do memo
  da APIS (`ult_memo_obtido`, `conteudo_ult_memo_obtido`, `memo_apis_sei`,
  `memos_apis_geacs_sei`, `modelo_memo_apis`, `motivo_formato_invalido`),
  `memos_velho_sei`, as dos memos e relatórios criados (`<memo>_criado`,
  `_inserido_bloco`, `_na_arvore`, `_sei`, `relatorios_incluidos` /
  `_na_arvore`), as de cada passagem do DEPROC, DEPROC EXCLUIR DOCS, CANC MEMO
  DEPROC ANT, CORRIGE ENVIO DISA e TODAS INFOS (`linhas_*_deproc`,
  `relatorio_deproc_*`, `memo_deproc_resultado_*`, `memo_deproc_geacs_sei`,
  `memo_deproc_assinado`, `deproc_excluir_docs`, `canc_memo_deproc_ant_*`,
  `memos_disa_*_sei`, `corrige_envio_disa`, `caminho_todas_infos`,
  `memo_calculo_copa_*`, `memo_apis_todas_infos_*`, `relatorios_rc_sei` etc.),
  `ano_base_deproc` / `data_geracao_base_deproc` / `ano_base_deproc_todas_infos`
  e as antigas do verificar marcadores (`verificar_marcadores_acao_sugerida`,
  `_inconsistencia`, `_erro`, `_aberto_na_geacs`, `_memo_aguarda_assinado`,
  `_marcador_trocado`). Em 27/11/2026, a aba foi de 184 para 53 colunas.
  No `geacs_inicial`, a passagem que **não chega ao `processar_novo`**
  (no bloco, aguarda, concluído, VELHO, marcadores inconsistentes, sem
  acesso, fechado não reaberto; `RegistroMain.avaliou_processo` falso) não
  grava as colunas de resultado da avaliação (memo da APIS, bases APIS,
  DISA e MANTIS, `caso_disa_mantis`, relatórios e memos `*_sei`): a linha
  mantém os da última avaliação. `velho` e `memos_velho_sei` só são gravadas
  quando a passagem identifica o VELHO, e `processo_reaberto` só quando ela
  reabre o processo. Há teste em `tests/test_fluxo_novo.py`.
- **Histórico** (`HistoricoCsv`): **uma linha por passagem**, em
  `dados/controle/controle_geral_de_processos_historico.csv` (ao lado da
  planilha: `arquivo_historico`), separador `;`, UTF-8 com BOM, booleanos
  `VERDADEIRO` / `FALSO`, datas `DD/MM/AAAA HH:MM:SS` e decimal com vírgula (o
  Excel em português abre direto). A passagem é **acrescentada no fim** do
  arquivo; só uma coluna nova faz regravar o CSV (cópia temporária +
  `os.replace`). Sem conseguir gravar (ex.: CSV aberto no Excel), as linhas
  ficam pendentes e vão na gravação seguinte, e a planilha continua sendo
  gravada. Até 18/11/2026 era a aba `historico`, regravada inteira a cada
  processo (6.599 linhas: cada gravação levava ~35 s; sem ela, ~4 s, e o
  arquivo foi de 3,9 MB para 0,5 MB). **Migração** (`_migrar_aba_historico`,
  na leitura): com o CSV vazio, a aba é copiada para ele e sai da planilha
  (o backup da execução ainda a tem); com o CSV já tendo
  pelo menos as linhas da aba (cópia feita e a execução parou antes de
  gravar), só sai; com o CSV menor, a aba fica, com aviso no log, para
  conferir à mão. A aba vai para o CSV com as colunas que tinha. A planilha
  migrada (aba `historico` no CSV, colunas migradas, `script` restaurado) é
  **gravada logo na leitura**
  (`_gravar_migracao`, com o backup da execução), mesmo que a execução não
  tenha nenhum processo; se a gravação falhar, a migração vai na próxima.
- Outras abas (ex.: `BUSCA`, `ERROS`, mantidas à mão) são preservadas: só
  `processos` é substituída. Sem a aba `BUSCA`, ela é criada vazia.
- Aba `processos`: a 2ª coluna é `BUSCA`, com a fórmula
  `=MATCH(A<linha>,BUSCA!$A:$A,0)` (procura o processo na coluna A da aba
  `BUSCA`; `#N/D` se não estiver lá), regravada a cada gravação; a 3ª é
  `ERROS VERIFICADOS MANUALMENTE` (anotações do usuário; o script não grava,
  só mantém). As duas não vão para o histórico.
- Primeiras colunas (depois dessas duas, na aba `processos`): `num_processo`, `primeira_passagem`,
  `ultima_passagem` (data e hora em que o processo passou pelo fluxo),
  `script` (nome da aba de entrada: `geacs_inicial`, `geacs_resp_*`, `geacs_adc_pdf_ant_aut`, `geacs_adc_pdf_ant_man`, `geacs_canc_memo_deproc_ant`, `geacs_corrige_envio_disa`, `geacs_verificar_marcadores`, `geacs_todas_infos`, `deproc_calcula_copa` ou `deproc_excluir_docs`; nas passagens antigas, `geacs`, `deproc` e `correcao_rede_propria`),
  `data_execucao` (identifica a execução), `fluxo`, `prox_acao`,
  `estado_atual` (e `estado_atual_deproc`, do fluxo DEPROC), `tipo_erro` e
  `erro` (o verificar marcadores grava nelas, com o prefixo `VERIFICAR
  MARCADORES: `). Na aba `processos`, `script`, `ultima_passagem` e `data_execucao`
  são os do último fluxo que agiu no processo (o verificar marcadores não os
  grava; [seção](#fluxo-geacs-verificar-marcadores)).
- **No fim**: os marcadores antes e depois da passagem,
  `marcadores_pre_fluxo`, `marcadores_pos_fluxo`, `marcadores_deproc_pre_fluxo`
  e `marcadores_deproc_pos_fluxo` (separados por `; `). A ordem é aplicada a
  cada gravação (`_ordenar_colunas`, que põe também `data_geracao_base_processo`
  logo depois de `ano_processo`).
- Cada linha vem de `RegistroBase.to_dict()`: todos os campos do registro,
  exceto os de `_CAMPOS_INTERNOS` e o `marcadores_sei`, mais
  `marcadores_pre_fluxo` (os lidos no início), `marcadores_pos_fluxo` e
  `estado_atual` (`Registro.colunas_marcadores_geacs`; da DEPROC,
  `colunas_marcadores_deproc`). Na leitura da aba `processos`
  (`planilha_controle.migrar_colunas`): `marcadores_sei` / `marcadores_finais`
  (e `marcadores_deproc_sei` / `_finais`) viram `marcadores_pre_fluxo` /
  `marcadores_pos_fluxo` (e as da DEPROC; com as duas, vale a atual); sem
  `ano_processo` e `data_geracao_base_processo`, elas recebem `ano_base_deproc`
  e `data_geracao_base_deproc`; sem `estado_atual` (`estado_atual_deproc`), ela
  é calculada dos marcadores depois da passagem; e saem as colunas só do
  histórico. As outras colunas ficam como estão. Até 27/11/2026 havia uma
  coluna por marcador (até 18/11/2026, `tag_*`) e `demais_marcadores`.
  **Não renomeie as colunas existentes** (por isso as da base APIS
  continuam com `base_geral`), exceto com migração na leitura, como a das
  colunas dos marcadores (18/11/2026 e 27/11/2026).
- `ano_processo` e `data_geracao_base_processo`: a **única coluna de ano** (e a
  data de geração) da base DEPROC do processo, usadas pelo fluxo DEPROC para
  escolher a base e pelo GEACS TODAS INFOS para conferir a coparticipação.
  Gravadas pelo `deproc_calcula_copa` quando acha o processo na pesquisa nas
  bases da pasta e quando usa a base na apuração. Até 26/11/2026 vinham também
  do `-a -d` do `geacs_inicial` (antes de 25/11/2026, só o ano); até
  27/11/2026, a base da apuração ia para `ano_base_deproc` e
  `data_geracao_base_deproc` (em 27/11/2026, 159 processos só com elas).
- Rastreabilidade: `velho`, `relatorios_rp_sei` e as colunas do histórico
  (acima).
- Base DISA: `tit_usou`, `deps_que_usaram`, `deps_que_nao_usaram`.
- MANTIS: `tit_usou_mantis_rede_propria`,
  `tit_valor_total_uso_mantis_rede_propria`,
  `deps_que_usaram_mantis_rede_propria`,
  `deps_valor_total_uso_mantis_rede_propria`, as mesmas para
  `rede_credenciada`, `mats_uso_mantis_alem_disa` e `caso_disa_mantis`.
- `tem_periodo_var_deps` (sim/não) e `periodos_por_dependente` (modelo com
  período por dependente: `555: 01/2024 a 06/2024; ...`).
- Matrículas não encontradas na base APIS:
  `titular_nao_encontrado_base_geral`, `deps_nao_encontrados_base_geral` e
  `deps_nao_encontrados_ignorados` (fora também do MANTIS dos dependentes não
  encontrados).
- Formatação: cabeçalho congelado e com filtro; linha com erro em vermelho
  claro, exceto o processo parado (`prox_acao` = Aguardar resposta / retorno,
  `Registro.PROX_ACOES_AGUARDANDO`; até 27/11/2026, o `geacs_inicial`
  registrava a parada na coluna `erro`); linha do processo concluído
  (`prox_acao` = Memo à APIS (todas as informações) encaminhado) em cinza,
  mesmo com erro de passagem anterior (`planilha_controle._preenchimento_linha`);
  matrículas não encontradas em amarelo; `prox_acao`, `tipo_erro` e `erro` com
  o prefixo `VERIFICAR MARCADORES: ` em amarelo. Se a formatação falhar, a aba
  fica salva sem ela.
- **Uma execução por vez**: a `PlanilhaControleGeral` trava a planilha
  (`~em_uso_<nome>.lock`, na mesma pasta; trava do sistema operacional, liberada
  quando o processo termina, mesmo encerrado à força) do início ao fim da
  execução. Outra execução, de qualquer fluxo, para antes do login com
  `PlanilhaEmUso` (a mensagem diz o script, o pid e o início da que está
  rodando). Em 18/11/2026, duas execuções do `geacs_verificar_marcadores` (uma
  que seguiu depois do Ctrl+C, com o navegador fechado) gravaram juntas e
  corromperam a planilha; ela foi refeita do backup e dos dois
  `_NAO_INCORPORADO` (o arquivo corrompido ficou em
  `backup/CORROMPIDO_controle_geral_de_processos_2026-11-18_13-30.xlsx`).
- Gravação atômica: a planilha é gravada em `~gravando_<pid>_<nome>.xlsx`, na mesma
  pasta, e só então substitui a original (`os.replace`). Em 11/11/2026 o
  sistema operacional encerrou a execução do `geacs_verificar_marcadores` no
  meio de uma gravação e corrompeu o arquivo (as abas `processos` e
  `historico` estavam inteiras e foram recuperadas; o arquivo corrompido ficou
  em `backup/CORROMPIDO_controle_geral_de_processos_2026-11-11_21-17-51.xlsx`, fora da rotação dos backups). Um `~gravando_` que
  sobrar de uma interrupção pode ser apagado.
- Backup: uma vez por execução, antes da primeira gravação, a planilha
  anterior é copiada para
  `dados/controle/backup/controle_geral_de_processos_<data>.xlsx` (são
  mantidos os 30 mais recentes).
- Se não for possível gravar a planilha (ex.: aberta no Excel), aquela
  gravação vai para `controle_geral_de_processos_<data>_NAO_INCORPORADO.xlsx`;
  a gravação seguinte tenta de novo a planilha geral, com tudo (o log diz
  quando o arquivo à parte pode ser apagado). Se não for possível **ler**
  a planilha no início, a execução inteira vai para o arquivo à parte e
  **não** entra na planilha geral; confira e incorpore manualmente.

### Logs

- `logs/<data>_execucao_geacs_inicial.log` (fluxo inicial), `_execucao_geacs_adc_pdf_ant_aut.log`, `_execucao_geacs_adc_pdf_ant_man.log`, `_execucao_geacs_canc_memo_deproc_ant.log`, `_execucao_geacs_corrige_envio_disa.log`, `_execucao_geacs_verificar_marcadores.log`, `_execucao_geacs_todas_infos.log`, `_execucao_deproc_calcula_copa.log`, `_execucao_deproc_excluir_docs.log` e `_execucao_geacs_resp_<apis|disa|deproc>.log`, cada um com resumo final.

---

## Pontos a validar no ambiente real

- Fluxo GEACS VERIFICAR MARCADORES, na DEPROC: confirmar no SEI real que a
  troca para a unidade da DEPROC no meio da execução (`alterar_unidade_sei`,
  depois de todos os processos na GEACS) funciona, e que a DEPROC continua com
  acesso aos processos que já voltaram à GEACS (`01.12` / `01.12.1`); sem
  acesso, o processo fica com `VERIFICAR MARCADORES: Verificar acesso da DEPROC
  ao processo`.
- Fluxo GEACS VERIFICAR MARCADORES: a conferência da assinatura supõe que o
  texto dos memos da GEACS (`ler_texto_doc`) traz "Documento assinado
  eletronicamente por ..." depois da assinatura (já é assim no memo DEPROC,
  lido pelo `deproc_calcula_copa`). Se um `No Bloco` com memo assinado não for
  apontado, conferir esse texto. O `tem_incluir_documento` (só na troca do
  `No Bloco`) espera até 15 s no processo fechado no setor.
- Fluxo GEACS CORRIGE ENVIO DISA: o cancelamento do memo assinado funcionou
  no SEI real em 18/11/2026 (7 processos). Confirmar que `excluir_doc` exclui o
  memo à DISA não assinado que está no bloco (no assinado, a `sei_automacao`
  levanta `AcaoIndisponivel` sem esperar). O memo cancelado continua na árvore:
  na retomada, a leitura dele sai vazia (`DocumentoSemConteudo` da
  `sei_automacao`, tratado em `ler_texto_doc`), e o processo segue pelo estado
  N Consta. **TODO**: validar o texto do memo DEPROC com a
  rede própria do MANTIS.
- Fluxo GEACS VERIFICAR MARCADORES: confirmar no SEI real que
  `concluir_processo` da `sei_automacao` conclui o processo reaberto para a
  troca do marcador sem pedir confirmação (a função só clica no botão), e que
  o processo volta a ficar sem `Incluir Documento`.

- Fluxo GEACS CANC MEMO DEPROC ANT: o `cancelar_doc` foi corrigido na
  `sei_automacao` em 18/11/2026 (o formulário abre no `ifrVisualizacao`) e
  funcionou no CORRIGE ENVIO DISA. O memo cancelado é lido como texto vazio
  (`ler_texto_doc`), então não é encontrado de novo numa nova passagem.

- Troca de unidade (`trocar_unidade` da `sei_automacao.unidade`): confirmar no
  SEI real que funciona com `UNIDADE_GEACS` e `UNIDADE_DEPROC` (a unidade é
  procurada pelo texto na lista de unidades). A função abre antes o processo
  fixo `2010.01.0100691/2026-32`: o usuário precisa ter acesso a ele.
- Fluxo DEPROC: confirmar a grafia de `UNIDADE_DEPROC` (`IPSEMG/DEPROC-Utilização`) na
  árvore e na troca de unidade; que `obter_conteudo_doc` traz a linha
  "Documento assinado eletronicamente por ..." do memo DEPROC; e que, na
  unidade da DEPROC, o processo recebido mostra `Incluir Documento`.
- **TODO** (fluxo DEPROC): validar com a DEPROC a redação do memo (inclusive a do caso sem
  atendimento) e confirmar o cargo (`CARGO_SIGNATARIO_DEPROC`).
- Fluxo DEPROC EXCLUIR DOCS: confirmar no SEI real que `excluir_doc` funciona
  com o documento selecionado na árvore (inclusive documento externo) e qual
  erro aparece num documento assinado (hoje: qualquer falha conta como não
  excluído).
- Fluxo DEPROC: o processo VELHO (memos DISA e DEPROC antigos) não é
  separado; não inclua VELHOS na lista.

- Confirmar no SEI real a remoção de marcadores (`remover_marcador` da
  `sei_automacao`): troca de estado e remoção do `01.02.1`.
- Marcador fora dos válidos que o script ainda lê: só o manual `MANUAL`
  (VELHO fora do escopo; processo fechado não é reaberto). Os `v2v: ` e o
  `ASSINADO` não são mais lidos.
- Marcadores no SEI (11/11/2026): os da GEACS e os da DEPROC estão
  cadastrados com os nomes de `tags.py` (prefixo `v2: `).
- Processos que ainda têm `v2v: 01 - Processo NOVO` (o antigo `1`, que foi
  cadastrado de novo em vez de renomeado) não são reconhecidos como tratados:
  sem estado, recebem o `01` e seguem do início; com estado, caem na
  conferência (estado sem o `01`). Coloque o `01` à mão nesses.
- ADC PDF ANT AUT e fluxo normal: confirmar no SEI real que `reabrir_processo` funciona nos processos sem
  `Incluir Documento` (a causa, processo concluído na unidade, ainda é hipótese)
  e se os reabertos (coluna `processo_reaberto`) devem ser concluídos de novo.
  Se o 2º PDF ainda falhar na 1ª tentativa, o traceback está no log (DEBUG).
- ADC PDF ANT AUT: confirmar que apagar um `.crdownload` preso impede o arquivo de
  aparecer depois.
- ADC PDF ANT AUT: confirmar na primeira execução que abrir a planilha na árvore inicia
  o download sem pedir permissão do Chrome para vários downloads, que o PDF
  entra no fim da árvore e que o nome real dos documentos bate com o padrão.
- **TODO**: blocos dos três memos à DISA (`BLOCO_MEMO_DISA_*`) e do memo
  à APIS sem uso (`BLOCO_MEMO_APIS_SEM_USO`) em `constantes.py`, hoje
  `None`.
- **TODO**: o `MemoDeproc` tem duas versões. Só rede credenciada
  (`ASSUNTO_MEMO_DEPROC`): é a do fluxo atual. Duas redes
  (`ASSUNTO_MEMO_DEPROC_DUAS_REDES`, com `doc_relatorio_disa` e
  `doc_manifestacao_disa`): depende do processamento do retorno da DISA,
  ainda não implementado. Confirmar o assunto e o texto da versão só com a
  rede credenciada. `PADRAO_ASSUNTO_MEMO_DEPROC` aceita os dois assuntos e
  o anterior.
- Fluxo GEACS TODAS INFOS:
  - cadastrar na GEACS os marcadores `v2: 01.12 - No Bloco APIS: Todas as
    Infos` e `v2: 01.12.1 - Encaminhado APIS: Todas as Infos` (sem eles,
    `garantir_marcadores_no_sei` para o processo antes do memo);
  - o download do PDF (`baixar_pdf`) foi conferido no SEI real em 13/11/2026
    (a URL de `ifrVisualizacao` traz só a página do SEI, sem o PDF); confirmar
    que o texto do `MemoGeacsCalculoCopa` (`obter_conteudo_doc`) traz a
    tabela como "F. 1234567-8 Titular R$ 18,50" e o "Total consolidado R$ ...";
  - confirmar que as tabelas do `MemoApisComTodasAsInformacoes` são salvas (a
    `sei_automacao` não trata tabelas; o memo manda o HTML no formato do
    editor do SEI, fora do `<p>`);
  - **TODO**: caminho pela DISA (ler os valores da rede própria da resposta
    da DISA, `doc_levantamento_disa`; hoje para com erro).
- **TODO**: fluxo do processo VELHO (`main_geacs_inicial._separar_velho`).
- Confirmar que todo processo aberto no setor mostra `Incluir Documento`
  (senão o fluxo normal tenta reabrir um processo já aberto e para com
  `ProcessoFechadoNoSetor`).
- Leitura de documento da árvore (`docs_processo.selecionar_doc`): se a
  seleção falhar com "Documento não encontrado" (pastas fechadas depois de
  adicionar marcador ou reabrir) ou clique interceptado (documento no fim da
  árvore), a árvore é relida, o documento é centralizado no frame e há uma
  nova tentativa. Em 26/11/2026 o clique interceptado continuava (69 cliques
  interceptados em 77 processos do `geacs_verificar_marcadores`; 7 processos
  com erro mesmo na nova tentativa: "not clickable at point (179, -74)", o link acima da área
  visível do frame da árvore). Por isso a `sei_automacao` passou a clicar via
  JavaScript (abaixo); confirmar no SEI real que o aviso e o erro sumiram.
  Documento sem conteúdo (`DocumentoSemConteudo` da `sei_automacao`) é lido
  como texto vazio, sem nova tentativa. Desde 27/11/2026, a `sei_automacao`
  reconhece o documento cancelado antes do clique (`DocumentoCancelado`, pelo
  `title` do link) e na listagem (`cancelado`, pelo `title` do `<a>` pai do
  `<span>` do documento); confirmar no SEI real que o `title` do cancelado
  começa com "Documento Cancelado" e que está no `<a>` do item da árvore.
- `sei_automacao` (alterada em 18/11/2026, a pedido, nesta sessão): o
  `selecionar_doc_arvore` espera a página do documento clicado substituir a
  anterior; `cancelar_doc` e `excluir_doc` esperam o SEI terminar (árvore
  recarregada) e levantam `AcaoIndisponivel` na hora, sem a ação na barra; a
  abertura das pastas da árvore espera a árvore recarregar. Confirmar no SEI
  real que a seleção de documentos não ficou mais lenta (se o SEI não
  recarregar a página ao clicar no documento já aberto, cada seleção espera o
  `timeout`, 10 s). Em 26/11/2026 (a pedido): no `selecionar_doc_arvore`, o
  clique interceptado (`ElementClickInterceptedException`) centraliza o link
  (`scrollIntoView`) e clica via JavaScript (`_clicar_doc`, como em `menu.py`
  e `unidade.py`), com a mesma espera do documento carregar.
- Confirmar com um memorando real que `obter_conteudo_doc` devolve as
  linhas `Matrícula do dependente` e `Período de apuração do dependente`
  separadas (o período é lido até o fim da linha).
- **TODO**: confirmar que o pedido de "atualização do levantamento de
  utilização" é o que distingue o modelo novo_novo do novo_velho
  (`_PADRAO_ATUALIZACAO_LEVANTAMENTO` em `extrator_dados_ui.py`).
- **TODO**: usar as planilhas completas do MANTIS. As planilhas de exemplo atuais ainda têm as colunas
  antigas (`MATRICULA_BENEFICIARIO`, `DAT_ATENDIMENTO`, `VAL_PAGAR`) e não
  carregam.
- **TODO**: montar os [fluxos de resposta](#fluxos-de-resposta-todo) (os
  `Aguarda` manuais `01.05.1`, `01.06.1.1`, `01.07.1`, `01.09.1` e `01.10.1`)
  e decidir o que fazer com os da versão anterior (`01.08.1` e `01.09 Memo
  DISA`).
- Confirmar que o texto dos memorandos da GEACS (`obter_conteudo_doc`) traz
  a linha "Para: ..." e a data "Belo Horizonte, <dia> de <mês> de <ano>."
  (a identificação do VELHO depende disso). A busca lê todos os memos da
  GEACS de cada processo que vai para `processar_novo`.
- Confirmar que o nome do documento externo na árvore é `PDF <número>`
  (a retomada dos relatórios e `espera_documento_aparecer_arvore` dependem
  disso) e que o número cabe no campo do SEI.
- Confirmar que `obter_conteudo_doc` devolve a linha de **assunto** do memo.
  A retomada de todos os memos depende disso. A retomada também supõe que
  o memo encontrado já está no bloco (o log pede para conferir).
- Confirmar que `listar_documentos_arvore` logo após criar os memos traz
  os memos novos no fim da árvore, na ordem de criação. Os números SEI dos
  memos dependem disso.
- Confirmar que a leitura da lista de marcadores ("Gerenciar Marcador",
  opções `#selMarcador label.dd-option-text`) traz todos os marcadores da
  unidade e sai da tela sem salvar.
- Processos que receberam a cadeia de estados antiga (por exemplo `01.06` e
  `01.08`, ou `01.09` e `01.10 Memo DEPROC Coparticipação`, nas execuções de teste de outubro
  de 2026) caem na conferência dos marcadores (mais de um estado). Deixe só o
  estado atual. Os que ficaram com `01.10 - Concluído: Memos DISA e DEPROC`
  continuam como concluídos (versão anterior), com memo DEPROC no bloco.
- Processos da versão anterior com `01.02.1` (ou o `01.02.2`, ignorado) e sem estado são
  reprocessados do início: se a matrícula ainda falta na base APIS, recebem
  o memo à APIS; se agora está na base, o `01.02.1` é removido e o fluxo
  segue.
- A planilha de controle, o histórico em CSV, os backups, os PDFs
  (`dados/utilizacoes`) e os logs têm nomes e matrículas (LGPD). Restrinja o acesso a essas pastas.
