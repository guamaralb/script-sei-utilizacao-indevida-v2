import logging
import traceback
from dataclasses import dataclass, field, fields
from datetime import datetime
from typing import ClassVar

from docs_processo import filtrar_docs_geacs, filtrar_memos_geacs
from tags import (
    COLUNA_ESTADO_ATUAL,
    COLUNA_ESTADO_ATUAL_DEPROC,
    TAG_ENCAMINHADO_APIS_TODAS_INFOS,
    TAG_MEMO_APIS_FORMATO_INVALIDO,
    TAG_MEMO_APIS_MAT_NAO_ENCONTRADAS,
    TAG_MEMO_APIS_PERIODO_DEPENDENTES,
    TAG_MEMO_APIS_SEM_MEMO,
    TAG_MEMO_DEPROC_COPARTICIPACAO,
    TAG_MEMOS_DISA_DEPROC_COPARTICIPACAO,
    TAG_NO_BLOCO_APIS_SEM_USO,
    TAG_NO_BLOCO_APIS_TODAS_INFOS,
    TAG_NO_BLOCO_DISA_SEM_MANTIS_RELATORIO,
    TAG_NO_BLOCO_DISA_VALIDAR_CONSTA,
    TAG_NO_BLOCO_DISA_VALIDAR_NAO_CONSTA,
    TAGS_AGUARDA_RESPOSTA_APIS,
    TAGS_AGUARDA_RESPOSTA_DEPROC,
    TAGS_AGUARDA_RESPOSTA_DISA,
    TAGS_ESTADO_DEPROC,
    descrever_estado,
)

from script_sei_utilizacao_indevida_v2.memorandos.DadosUI import DadosUI
from script_sei_utilizacao_indevida_v2.memorandos.DocArvore import DocArvore

logger = logging.getLogger(__name__)


# Fluxo GEACS VERIFICAR MARCADORES: prefixo da prox_acao (o que fazer com o
# processo), do tipo_erro e do erro (inconsistências e erros da passagem)
PREFIXO_VERIFICAR_MARCADORES = 'VERIFICAR MARCADORES: '


class ProxAcao:
    """Valores padronizados da coluna prox_acao (facilitam o filtro e o
    resumo do log). Detalhes ficam nas demais colunas e no log."""

    # Fluxo normal
    ASSINAR_DEPROC = 'Assinar memo DEPROC e encaminhar'
    ASSINAR_MEMO_DISA_VALIDAR_CONSTA = 'Assinar memo à DISA (validar e complementar) e encaminhar'
    ASSINAR_MEMO_DISA_VALIDAR_NAO_CONSTA = 'Assinar memo à DISA (validar; não consta na base DISA) e encaminhar'
    ASSINAR_MEMO_DISA_SEM_MANTIS_RELATORIO = 'Assinar memo à DISA (sem MANTIS: solicita relatório) e encaminhar'
    # Concluído na versão anterior do fluxo
    ASSINAR_DISA_DEPROC = 'Assinar memos DISA e DEPROC e encaminhar'

    # VELHOS (enviados à DISA e à DEPROC antes da avaliação)
    VELHO_AGUARDAR_DEFINICAO = 'VELHO: não processado (fluxo ainda não definido)'
    FORA_DO_ESCOPO = 'Fora do escopo (tratado manualmente)'

    # Verificações manuais
    VERIFICAR_FORMATO_MEMO = 'Verificar formato do memo da APIS'
    ASSINAR_MEMO_APIS_MAT_NAO_ENCONTRADAS = 'Assinar memo à APIS (matrículas não encontradas) e encaminhar'
    ASSINAR_MEMO_APIS_SEM_MEMO = 'Assinar memo à APIS (sem memorando para a GEACS) e encaminhar'
    ASSINAR_MEMO_APIS_FORMATO_INVALIDO = 'Assinar memo à APIS (formato do memorando inválido) e encaminhar'
    ASSINAR_MEMO_APIS_PERIODO_DEPS = 'Assinar memo à APIS (período dos dependentes) e encaminhar'
    ASSINAR_MEMO_APIS_SEM_USO = 'Assinar memo à APIS (nenhum uso nas bases) e encaminhar'
    # Fluxo GEACS TODAS INFOS (retorno final à APIS)
    ASSINAR_MEMO_APIS_TODAS_INFOS = 'Assinar memo à APIS (todas as informações) e encaminhar'
    MEMO_APIS_TODAS_INFOS_ENCAMINHADO = 'Memo à APIS (todas as informações) encaminhado (concluído)'
    AGUARDAR_RESPOSTA_MEMO = 'Aguardar resposta ao memo enviado (processo parado)'
    # Fluxo GEACS VERIFICAR MARCADORES: "Aguarda" com o memo assinado (a
    # unidade que deve responder)
    AGUARDAR_RETORNO_APIS = 'Aguardar retorno da APIS ao memo enviado (processo parado)'
    AGUARDAR_RETORNO_DISA = 'Aguardar retorno da DISA ao memo enviado (processo parado)'
    AGUARDAR_RETORNO_DEPROC = 'Aguardar retorno da DEPROC ao memo enviado (processo parado)'
    # Fluxo GEACS VERIFICAR MARCADORES: "Aguarda" / "Encaminhado" (manuais,
    # depois da assinatura) sem o memo na árvore ou com o memo não assinado
    VERIFICAR_CRIAR_MEMO_DO_MARCADOR = 'Verificar: criar o memo do marcador Aguarda / Encaminhado (memo não encontrado)'
    VERIFICAR_ASSINAR_MEMO_DO_MARCADOR = 'Verificar: assinar o memo do marcador Aguarda / Encaminhado (memo não assinado)'
    # Fluxo GEACS CORRIGE ENVIO DISA: o memo à DISA (N Consta) não pôde ser
    # excluído (ex.: assinado); nada foi criado
    VERIFICAR_MEMO_DISA_NAO_EXCLUIDO = 'Verificar o que fazer: memo à DISA (não consta) não excluído'
    VERIFICAR_MARCADORES = 'Verificar marcadores inconsistentes (corrigir no SEI)'
    VERIFICAR_ERRO = 'Verificar erro'
    VERIFICAR_ACESSO_UNIDADE = 'Verificar acesso da unidade ao processo'

    # Fluxo alternativo ADC PDF ANT AUT
    ADC_PDF_ANT_AUT_AGUARDA_FLUXO_NORMAL = 'ADC PDF ANT AUT: PDFs inseridos; aguarda o fluxo normal'
    ADC_PDF_ANT_AUT_ESTADO_MANTIDO = 'ADC PDF ANT AUT: PDFs inseridos; processo mantido no estado atual'
    ADC_PDF_ANT_AUT_SEM_PLANILHAS = 'ADC PDF ANT AUT: nenhuma planilha no processo (verificar)'

    # Fluxo ADC PDF ANT MAN (planilhas da pasta)
    ADC_PDF_ANT_MAN_AGUARDA_FLUXO_NORMAL = 'ADC PDF ANT MAN: PDFs inseridos; aguarda o fluxo normal'
    ADC_PDF_ANT_MAN_ESTADO_MANTIDO = 'ADC PDF ANT MAN: PDFs inseridos; processo mantido no estado atual'
    ADC_PDF_ANT_MAN_SEM_PLANILHAS = 'ADC PDF ANT MAN: nenhuma planilha na pasta (verificar)'

    # Fluxo DEPROC (coparticipação)
    DEPROC_ASSINAR_MEMO_RESULTADO = 'DEPROC: assinar memo de resultado da coparticipação e encaminhar à GEACS'
    DEPROC_MEMO_ENCAMINHADO = 'DEPROC: memo de resultado da coparticipação encaminhado à GEACS (concluído)'


# Memo no bloco, ainda sem o marcador manual "Aguarda" (colocado depois da
# assinatura): falta assinar e encaminhar (main_geacs_inicial e a conferência
# do main_geacs_verificar_marcadores)
PROX_ACAO_POR_NO_BLOCO = {
    TAG_MEMO_APIS_SEM_MEMO: ProxAcao.ASSINAR_MEMO_APIS_SEM_MEMO,
    TAG_MEMO_APIS_FORMATO_INVALIDO: ProxAcao.ASSINAR_MEMO_APIS_FORMATO_INVALIDO,
    TAG_MEMO_APIS_MAT_NAO_ENCONTRADAS: ProxAcao.ASSINAR_MEMO_APIS_MAT_NAO_ENCONTRADAS,
    TAG_MEMO_APIS_PERIODO_DEPENDENTES: ProxAcao.ASSINAR_MEMO_APIS_PERIODO_DEPS,
    TAG_NO_BLOCO_DISA_VALIDAR_CONSTA: ProxAcao.ASSINAR_MEMO_DISA_VALIDAR_CONSTA,
    TAG_NO_BLOCO_DISA_VALIDAR_NAO_CONSTA: ProxAcao.ASSINAR_MEMO_DISA_VALIDAR_NAO_CONSTA,
    TAG_NO_BLOCO_DISA_SEM_MANTIS_RELATORIO: ProxAcao.ASSINAR_MEMO_DISA_SEM_MANTIS_RELATORIO,
    TAG_MEMO_DEPROC_COPARTICIPACAO: ProxAcao.ASSINAR_DEPROC,
    TAG_NO_BLOCO_APIS_SEM_USO: ProxAcao.ASSINAR_MEMO_APIS_SEM_USO,
    TAG_NO_BLOCO_APIS_TODAS_INFOS: ProxAcao.ASSINAR_MEMO_APIS_TODAS_INFOS,
}
# Os 1.11 (VELHO, versão anterior) não chegam aqui: o VELHO é separado antes
PROX_ACAO_POR_CONCLUSAO = {
    TAG_MEMOS_DISA_DEPROC_COPARTICIPACAO: ProxAcao.ASSINAR_DISA_DEPROC,
    TAG_ENCAMINHADO_APIS_TODAS_INFOS: ProxAcao.MEMO_APIS_TODAS_INFOS_ENCAMINHADO,
}
# "Aguarda" com o memo assinado: a unidade que deve responder (fluxo GEACS
# VERIFICAR MARCADORES; o geacs_inicial dá AGUARDAR_RESPOSTA_MEMO)
PROX_ACAO_POR_AGUARDA = {
    **dict.fromkeys(TAGS_AGUARDA_RESPOSTA_APIS, ProxAcao.AGUARDAR_RETORNO_APIS),
    **dict.fromkeys(TAGS_AGUARDA_RESPOSTA_DISA, ProxAcao.AGUARDAR_RETORNO_DISA),
    **dict.fromkeys(TAGS_AGUARDA_RESPOSTA_DEPROC, ProxAcao.AGUARDAR_RETORNO_DEPROC),
}


# Próximas ações definidas antes do erro que devem ser mantidas
_PROX_ACOES_DE_ERRO = frozenset({
    ProxAcao.VERIFICAR_FORMATO_MEMO,
    ProxAcao.ASSINAR_MEMO_APIS_MAT_NAO_ENCONTRADAS,
    ProxAcao.AGUARDAR_RESPOSTA_MEMO,
    ProxAcao.VERIFICAR_MARCADORES,
    ProxAcao.VERIFICAR_MEMO_DISA_NAO_EXCLUIDO,
})

# prox_acao que pedem uma verificação manual (erro da passagem): valem com
# qualquer marcador na conferência do fluxo GEACS VERIFICAR MARCADORES. Toda
# prox_acao nova de erro entra aqui (há teste: as "Verificar ..." todas)
PROX_ACOES_A_VERIFICAR = frozenset({
    ProxAcao.VERIFICAR_ERRO,
    ProxAcao.VERIFICAR_ACESSO_UNIDADE,
    ProxAcao.VERIFICAR_FORMATO_MEMO,
    ProxAcao.VERIFICAR_MEMO_DISA_NAO_EXCLUIDO,
    ProxAcao.VERIFICAR_CRIAR_MEMO_DO_MARCADOR,
    ProxAcao.VERIFICAR_ASSINAR_MEMO_DO_MARCADOR,
    ProxAcao.ADC_PDF_ANT_AUT_SEM_PLANILHAS,
    ProxAcao.ADC_PDF_ANT_MAN_SEM_PLANILHAS,
})


def mensagem_erro(erro: Exception) -> str:
    """Mensagem curta para a planilha. Erros do Selenium trazem o
    stacktrace do chromedriver no texto; fica só a primeira linha útil ou,
    sem mensagem, a função do script/biblioteca em que o erro ocorreu."""
    texto = (getattr(erro, 'msg', None) or str(erro)).strip()
    primeira_linha = texto.splitlines()[0].strip() if texto else ''
    if primeira_linha and primeira_linha != 'Message:':
        return primeira_linha

    quadros = traceback.extract_tb(erro.__traceback__)
    quadro = next((q for q in reversed(quadros) if 'selenium' not in q.filename.replace('\\', '/')), None)
    local = f' em {quadro.name}' if quadro else ''
    if type(erro).__name__ == 'TimeoutException':
        return f'Tempo esgotado esperando elemento do SEI{local} (detalhes no log)'
    return f'{type(erro).__name__} sem mensagem{local} (detalhes no log)'


def registrar_erro(registro, erro: Exception) -> None:
    registro.tipo_erro = type(erro).__name__
    registro.erro = mensagem_erro(erro)
    if registro.prox_acao not in _PROX_ACOES_DE_ERRO:
        registro.prox_acao = ProxAcao.VERIFICAR_ERRO


def registrar_sem_acesso(registro, erro: Exception) -> None:
    """A unidade não tem acesso ao processo (UnidadeSemAcessoException da
    sei_automacao, levantada por acessar_processo): erro, sem nenhuma ação
    no SEI."""
    registrar_erro(registro, erro)
    registro.prox_acao = ProxAcao.VERIFICAR_ACESSO_UNIDADE
    logger.warning('Unidade sem acesso ao processo')


def _juntar(valores: list[str]) -> str:
    return '; '.join(valores)


def _agora() -> datetime:
    return datetime.now().replace(microsecond=0)


# Dados de trabalho da passagem, fora da planilha de controle
_CAMPOS_INTERNOS = frozenset({
    'marcadores_atuais',
    'tds_docs',
    'docs_geacs',
    'memos_geacs',
    'docs_rodada',
    'memos_criados',
    'dados_ui',
    'memo_apis',
    'processo_fechado',
    'marcadores_lidos',
    'inconsistencias',
    'acoes_sugeridas',
    'aberto_na_geacs',
    'memos_aguarda_assinados',
    'prox_acao_atualizada',
    'marcadores_trocados',
    'concluido_de_novo',
    'avaliou_processo',
    'prox_acao_planilha',
    'erro_planilha',
    'prox_acao_esperada',
    'memo_resultado_deproc_assinado',
    'marcadores_deproc',
    'marcadores_deproc_lidos',
    'erros_deproc',
})

# Resultados do fluxo principal: o ADC PDF ANT AUT não os avalia e não pode apagá-los da
# linha do processo na planilha de controle
_CAMPOS_SO_FLUXO_PRINCIPAL = frozenset({
    'tit_usou',
    'deps_que_usaram',
    'deps_que_nao_usaram',
    'titular_nao_encontrado_base_geral',
    'deps_nao_encontrados_base_geral',
    'deps_nao_encontrados_ignorados',
    'memo_apis_mat_nao_encontradas_criado',
    'memo_apis_mat_nao_encontradas_inserido_bloco',
    'memo_apis_mat_nao_encontradas_na_arvore',
    'memo_apis_mat_nao_encontradas_sei',
})


# Marcadores do processo antes e depois da passagem (GEACS e DEPROC). Até
# 27/11/2026: marcadores_sei / marcadores_finais (e marcadores_deproc_sei /
# marcadores_deproc_finais), com uma coluna por marcador e demais_marcadores
COLUNA_MARCADORES_PRE_FLUXO = 'marcadores_pre_fluxo'
COLUNA_MARCADORES_POS_FLUXO = 'marcadores_pos_fluxo'
COLUNA_MARCADORES_DEPROC_PRE_FLUXO = 'marcadores_deproc_pre_fluxo'
COLUNA_MARCADORES_DEPROC_POS_FLUXO = 'marcadores_deproc_pos_fluxo'


def colunas_marcadores_geacs(pre_fluxo: list[str], pos_fluxo: list[str]) -> dict:
    """marcadores_pre_fluxo, marcadores_pos_fluxo e estado_atual."""
    return {
        COLUNA_MARCADORES_PRE_FLUXO: _juntar(pre_fluxo),
        COLUNA_MARCADORES_POS_FLUXO: _juntar(pos_fluxo),
        COLUNA_ESTADO_ATUAL: descrever_estado(pos_fluxo),
    }


def colunas_marcadores_deproc(pre_fluxo: list[str], pos_fluxo: list[str]) -> dict:
    """marcadores_deproc_pre_fluxo, marcadores_deproc_pos_fluxo e
    estado_atual_deproc."""
    return {
        COLUNA_MARCADORES_DEPROC_PRE_FLUXO: _juntar(pre_fluxo),
        COLUNA_MARCADORES_DEPROC_POS_FLUXO: _juntar(pos_fluxo),
        COLUNA_ESTADO_ATUAL_DEPROC: descrever_estado(pos_fluxo, TAGS_ESTADO_DEPROC),
    }


@dataclass
class RegistroBase:
    """Uma passagem de um processo pelo fluxo: dados da árvore e dos
    marcadores, o que foi feito e o resultado (uma linha da planilha de
    controle)."""

    num_processo: str
    data_execucao: str | None = None
    ultima_passagem: datetime = field(default_factory=_agora)

    fluxo: str | None = None
    prox_acao: str | None = None
    tipo_erro: str | None = None
    erro: str | None = None

    qnt_docs_geacs_na_arvore: int | None = None
    qnt_memos_geacs_na_arvore: int | None = None

    # Lidos no início, adicionados e removidos na passagem
    marcadores_sei: list[str] = field(default_factory=list)
    marcadores_adicionados: list[str] = field(default_factory=list)
    marcadores_removidos: list[str] = field(default_factory=list)

    # Processo sem "Incluir Documento" reaberto na unidade (o script não
    # conclui de novo)
    processo_reaberto: bool = False

    # Uso da rede própria
    tit_usou: bool | None = None
    deps_que_usaram: list[str] = field(default_factory=list)
    deps_que_nao_usaram: list[str] = field(default_factory=list)
    # Matrículas não encontradas na base APIS (as colunas mantêm o nome
    # antigo, "base_geral")
    titular_nao_encontrado_base_geral: str | None = None
    deps_nao_encontrados_base_geral: list[str] = field(default_factory=list)
    # Dependentes fora da base APIS e do MANTIS dos dependentes não
    # encontrados: ignorados no restante do fluxo
    deps_nao_encontrados_ignorados: list[str] = field(default_factory=list)
    memo_apis_mat_nao_encontradas_criado: bool = False
    memo_apis_mat_nao_encontradas_inserido_bloco: bool = False
    memo_apis_mat_nao_encontradas_na_arvore: bool = False
    memo_apis_mat_nao_encontradas_sei: str | None = None

    # Internos (ver _CAMPOS_INTERNOS)
    # Sem "Incluir Documento" ao abrir o processo (fluxo normal)
    processo_fechado: bool = False
    marcadores_atuais: list[str] = field(default_factory=list)
    tds_docs: list[dict] = field(default_factory=list)
    docs_geacs: list[dict] = field(default_factory=list)
    memos_geacs: list[dict] = field(default_factory=list)
    # Documentos da rodada atual: depois do último memo da APIS destinado à
    # GEACS (toda a árvore até ele ser encontrado). É onde memos e
    # relatórios já criados são procurados (retomada)
    docs_rodada: list[dict] = field(default_factory=list)
    # Memos criados na passagem, na ordem de criação (prefixo dos atributos
    # <memo>_sei), para obter o número SEI relendo a árvore
    memos_criados: list[str] = field(default_factory=list)

    def registrar_arvore(self, tds_docs: list[dict]) -> None:
        self.tds_docs = tds_docs
        self.docs_rodada = tds_docs
        self.docs_geacs = filtrar_docs_geacs(tds_docs)
        self.memos_geacs = filtrar_memos_geacs(tds_docs)
        self.qnt_docs_geacs_na_arvore = len(self.docs_geacs)
        self.qnt_memos_geacs_na_arvore = len(self.memos_geacs)

    def to_dict(self) -> dict:
        dados = {}
        for campo in fields(self):
            if campo.name in _CAMPOS_INTERNOS or campo.name == 'marcadores_sei':
                continue
            valor = getattr(self, campo.name)
            dados[campo.name] = _juntar(valor) if isinstance(valor, list) else valor
        dados.update(colunas_marcadores_geacs(self.marcadores_sei, self.marcadores_atuais))
        return dados


@dataclass
class RegistroMain(RegistroBase):
    # Enviado à DISA e à DEPROC antes da avaliação da rede própria
    velho: bool | None = None
    # Memos da GEACS à DISA e à DEPROC que identificaram o VELHO (número SEI)
    memos_velho_sei: list[str] = field(default_factory=list)

    # Instruções da APIS
    ult_memo_obtido: bool = False
    conteudo_ult_memo_obtido: bool = False
    memo_apis_sei: str | None = None
    # Último memo da APIS destinado à GEACS, como na árvore (interno; o
    # número vai em memo_apis_sei)
    memo_apis: DocArvore | None = None
    memos_apis_geacs_sei: list[str] = field(default_factory=list)
    modelo_memo_apis: str | None = None
    motivo_formato_invalido: str | None = None
    dados_ui: DadosUI | None = None

    # Memos à APIS que param o fluxo normal
    memo_apis_sem_memo_criado: bool = False
    memo_apis_sem_memo_inserido_bloco: bool = False
    memo_apis_sem_memo_na_arvore: bool = False
    memo_apis_sem_memo_sei: str | None = None
    memo_apis_formato_invalido_criado: bool = False
    memo_apis_formato_invalido_inserido_bloco: bool = False
    memo_apis_formato_invalido_na_arvore: bool = False
    memo_apis_formato_invalido_sei: str | None = None
    memo_apis_periodo_deps_criado: bool = False
    memo_apis_periodo_deps_inserido_bloco: bool = False
    memo_apis_periodo_deps_na_arvore: bool = False
    memo_apis_periodo_deps_sei: str | None = None
    memo_apis_sem_uso_criado: bool = False
    memo_apis_sem_uso_inserido_bloco: bool = False
    memo_apis_sem_uso_na_arvore: bool = False
    memo_apis_sem_uso_sei: str | None = None

    # Uso da rede própria e da rede credenciada no MANTIS (período do titular)
    tit_usou_mantis_rede_propria: bool | None = None
    tit_valor_total_uso_mantis_rede_propria: float | None = None
    deps_que_usaram_mantis_rede_propria: list[str] = field(default_factory=list)
    deps_valor_total_uso_mantis_rede_propria: float | None = None
    tit_usou_mantis_rede_credenciada: bool | None = None
    tit_valor_total_uso_mantis_rede_credenciada: float | None = None
    deps_que_usaram_mantis_rede_credenciada: list[str] = field(default_factory=list)
    deps_valor_total_uso_mantis_rede_credenciada: float | None = None
    # Uso da rede própria no MANTIS que a base DISA marca como não uso
    mats_uso_mantis_alem_disa: list[str] = field(default_factory=list)
    # Comparação base DISA x MANTIS, ex.: "DISA sim, MANTIS RP não, MANTIS RC sim"
    caso_disa_mantis: str | None = None
    # Relatórios em PDF do MANTIS: anexados na passagem (nome na árvore) e
    # já na árvore (número SEI, retomada)
    relatorios_incluidos: list[str] = field(default_factory=list)
    relatorios_na_arvore: list[str] = field(default_factory=list)

    # Memos DISA (um dos três casos) e DEPROC. <memo>_na_arvore: o memo já
    # estava na árvore sem marcador e foi reaproveitado (retomada)
    memo_disa_criado: bool = False
    memo_disa_inserido_bloco: bool = False
    memo_disa_na_arvore: bool = False
    memo_disa_sei: str | None = None
    memo_deproc_criado: bool = False
    memo_deproc_inserido_bloco: bool = False
    memo_deproc_na_arvore: bool = False
    memo_deproc_sei: str | None = None

    # Interno: a passagem chegou ao processar_novo (avaliou o memo da APIS e
    # as bases). Sem isso, as colunas de resultado não são gravadas
    avaliou_processo: bool = False

    def to_dict(self) -> dict:
        dados = self._to_dict_completo()
        if not self.avaliou_processo:
            # Passagem que parou no roteamento (no bloco, aguarda, concluído,
            # VELHO, erro antes da avaliação): a linha do processo mantém os
            # resultados da última avaliação
            dados = {coluna: valor for coluna, valor in dados.items() if coluna not in _colunas_resultado_main()}
            if self.velho is None:
                dados = {coluna: valor for coluna, valor in dados.items() if coluna not in _COLUNAS_VELHO}
            if not self.processo_reaberto:
                dados.pop('processo_reaberto', None)
        return dados

    def _to_dict_completo(self) -> dict:
        dados = super().to_dict()
        dados_ui = self.dados_ui
        periodo_deps = dados_ui.periodo_dependentes if dados_ui else None
        colunas_ui = {
            'matricula_titular': dados_ui.matricula_titular if dados_ui else None,
            'nome_titular': dados_ui.nome_titular if dados_ui else None,
            'periodo_titular': dados_ui.periodo_titular if dados_ui else None,
            'matriculas_dependentes': dados_ui.matriculas_dependentes if dados_ui else None,
            # Só indica se há período variável (sem as datas)
            'tem_periodo_var_deps': bool(periodo_deps) if dados_ui else None,
            # Modelo com período por dependente: "555: 01/2024 a 06/2024; ..."
            'periodos_por_dependente': '; '.join(f'{m}: {p}' for m, p in dados_ui.periodos_por_dependente.items()) if dados_ui and dados_ui.periodos_por_dependente else None,
        }
        # Logo depois das colunas de resultado (até "erro")
        itens = list(dados.items())
        posicao = list(dados).index('erro') + 1
        return dict(itens[:posicao] + list(colunas_ui.items()) + itens[posicao:])


# Colunas que só a avaliação (processar_novo) preenche: dados do memo da APIS,
# bases APIS, DISA e MANTIS, relatórios e memos criados
_COLUNAS_UI = frozenset({'matricula_titular', 'nome_titular', 'periodo_titular', 'matriculas_dependentes', 'tem_periodo_var_deps', 'periodos_por_dependente'})
# Preenchidas na separação do VELHO (no roteamento): gravadas só quando ela
# identifica o VELHO
_COLUNAS_VELHO = frozenset({'velho', 'memos_velho_sei'})


def _colunas_resultado_main() -> frozenset[str]:
    proprias = {campo.name for campo in fields(RegistroMain)} - {campo.name for campo in fields(RegistroBase)}
    return frozenset(proprias - _COLUNAS_VELHO - _CAMPOS_INTERNOS) | _CAMPOS_SO_FLUXO_PRINCIPAL | _COLUNAS_UI


@dataclass
class RegistroAdcPdfAnt(RegistroBase):
    """Uma passagem pelo fluxo alternativo ADC PDF ANT AUT (main_geacs_adc_pdf_ant_aut.py) ou pelo fluxo
    PDF (main_geacs_adc_pdf_ant_man.py)."""

    # Planilhas na árvore (número SEI), PDFs anexados na passagem (nome na
    # árvore) e PDFs que já estavam na árvore (número SEI, retomada)
    planilhas_sei: list[str] = field(default_factory=list)
    pdfs_incluidos: list[str] = field(default_factory=list)
    pdfs_na_arvore: list[str] = field(default_factory=list)
    # PDFs de Anexo no modelo antigo (número SEI), a excluir manualmente
    pdfs_antigos_a_excluir: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {coluna: valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_SO_FLUXO_PRINCIPAL}


# Colunas que o fluxo DEPROC não grava na linha do processo: os resultados
# dos outros fluxos ficam como estão
_CAMPOS_FORA_DEPROC = _CAMPOS_SO_FLUXO_PRINCIPAL | {'processo_reaberto'}
# Os marcadores lidos na unidade da DEPROC não são os da GEACS: vão para
# colunas próprias (marcadores_deproc_*), sem apagar as da GEACS
_COLUNAS_MARCADORES_DEPROC = {
    'marcadores_adicionados': 'marcadores_deproc_adicionados',
    'marcadores_removidos': 'marcadores_deproc_removidos',
}
# Colunas dos marcadores da GEACS (RegistroBase.to_dict), que os fluxos que
# não leem os marcadores da GEACS não gravam
_COLUNAS_MARCADORES_GEACS = frozenset({COLUNA_MARCADORES_PRE_FLUXO, COLUNA_MARCADORES_POS_FLUXO, COLUNA_ESTADO_ATUAL})


# Ano e data de geração da base DEPROC do processo: a única coluna de ano (até
# 27/11/2026 havia também ano_base_deproc e data_geracao_base_deproc, da base
# usada na apuração, que é sempre a do processo)
COLUNAS_BASE_PROCESSO = ('ano_processo', 'data_geracao_base_processo')


@dataclass
class RegistroDeproc(RegistroBase):
    """Uma passagem pelo fluxo DEPROC (main_deproc_calcula_copa.py), na unidade da DEPROC."""

    # Instruções da APIS (mesmas colunas do fluxo normal)
    ult_memo_obtido: bool = False
    conteudo_ult_memo_obtido: bool = False
    memo_apis_sei: str | None = None
    memos_apis_geacs_sei: list[str] = field(default_factory=list)
    modelo_memo_apis: str | None = None

    # Memo DEPROC da GEACS na rodada e assinatura
    memo_deproc_geacs_sei: str | None = None
    memo_deproc_assinado: bool | None = None

    # Ano e data de geração da base DEPROC do processo (constantes.BaseDeproc;
    # a data é citada no memo): gravados quando a base é encontrada pela
    # pesquisa nas bases da pasta (main_deproc_calcula_copa.pesquisar_base) e
    # quando é usada na apuração. A passagem sem a base (memo no bloco,
    # encaminhado, erro antes) não os apaga. O fluxo GEACS TODAS INFOS confere
    # a coparticipação na mesma base
    ano_processo: str | None = None
    data_geracao_base_processo: str | None = None

    # Base DEPROC (aba Resultado): linhas do processo (coluna SEI), linhas
    # fora do período de apuração, com VALOR_BASE_COPA 0 (ignoradas) e
    # atendimentos no relatório
    linhas_base_deproc: int | None = None
    linhas_fora_periodo_deproc: int | None = None
    linhas_base_copa_zero_deproc: int | None = None
    atendimentos_deproc: int | None = None
    # Matrículas da base DEPROC que não estão no memo da APIS
    matriculas_divergentes_deproc: list[str] = field(default_factory=list)
    valor_total_coparticipacao: float | None = None
    valor_total_descontado: float | None = None
    valor_total_em_aberto: float | None = None

    # Relatório em PDF: anexado na passagem (nome na árvore) ou já na árvore
    relatorio_deproc_incluido: str | None = None
    relatorio_deproc_na_arvore: bool = False
    relatorio_deproc_sei: str | None = None

    # Memo de resultado da DEPROC à GEACS
    memo_deproc_resultado_criado: bool = False
    memo_deproc_resultado_inserido_bloco: bool = False
    memo_deproc_resultado_na_arvore: bool = False
    memo_deproc_resultado_sei: str | None = None

    # Internos (ver _CAMPOS_INTERNOS)
    memo_apis: DocArvore | None = None
    dados_ui: DadosUI | None = None

    def to_dict(self) -> dict:
        # Os marcadores da GEACS (marcadores_pre_fluxo, marcadores_pos_fluxo e
        # estado_atual) são de outra unidade
        dados = {_COLUNAS_MARCADORES_DEPROC.get(coluna, coluna): valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_FORA_DEPROC and coluna not in _COLUNAS_MARCADORES_GEACS}
        # Sem a base nesta passagem: mantém o ano e a data gravados antes
        for coluna in COLUNAS_BASE_PROCESSO:
            if dados.get(coluna) is None:
                dados.pop(coluna, None)
        dados.update(colunas_marcadores_deproc(self.marcadores_sei, self.marcadores_atuais))
        return dados


# Colunas que o fluxo de cancelar o memo DEPROC antigo não grava na linha do
# processo: a prox_acao, o fluxo e os marcadores são dos outros fluxos
_CAMPOS_FORA_CANC_MEMO_DEPROC_ANT = (
    _CAMPOS_SO_FLUXO_PRINCIPAL
    | _COLUNAS_MARCADORES_GEACS
    | {
        'prox_acao',
        'fluxo',
        'processo_reaberto',
        'marcadores_adicionados',
        'marcadores_removidos',
    }
)
# O erro deste fluxo vai para colunas próprias, sem apagar o dos outros
_COLUNAS_ERRO_CANC_MEMO_DEPROC_ANT = {'tipo_erro': 'canc_memo_deproc_ant_tipo_erro', 'erro': 'canc_memo_deproc_ant_erro'}


@dataclass
class RegistroCancMemoDeprocAnt(RegistroBase):
    """Uma passagem pelo fluxo de cancelar o memo DEPROC antigo
    (main_geacs_canc_memo_deproc_ant.py). Não altera a prox_acao."""

    # Sinalizador: o processo passou pelo fluxo (data e hora da passagem)
    canc_memo_deproc_ant_em: datetime | None = None
    canc_memo_deproc_ant_cancelado: bool = False
    # Memos cancelados: número SEI e nome na árvore
    canc_memo_deproc_ant_sei: list[str] = field(default_factory=list)
    canc_memo_deproc_ant_nome: list[str] = field(default_factory=list)
    # Memos DEPROC antigos não cancelados (número SEI): sem a opção de cancelar
    # ou sem data legível
    canc_memo_deproc_ant_nao_cancelados: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.canc_memo_deproc_ant_em = self.ultima_passagem

    def to_dict(self) -> dict:
        return {_COLUNAS_ERRO_CANC_MEMO_DEPROC_ANT.get(coluna, coluna): valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_FORA_CANC_MEMO_DEPROC_ANT}

    def para_log(self) -> dict:
        """Linha do resumo do log (com erro e próxima ação)."""
        acao = f'{len(self.canc_memo_deproc_ant_sei)} memo(s) DEPROC antigo(s) cancelado(s)' if self.canc_memo_deproc_ant_cancelado else 'Nenhum memo DEPROC antigo cancelado'
        return {'num_processo': self.num_processo, 'tipo_erro': self.tipo_erro, 'erro': self.erro, 'prox_acao': acao}


@dataclass
class RegistroResposta(RegistroBase):
    """Uma passagem por um fluxo de resposta (main_geacs_resp_apis.py,
    main_geacs_resp_disa.py e main_geacs_resp_deproc.py)."""

    # Marcador "Aguarda" com que o processo entrou no fluxo
    marcador_aguarda: str | None = None

    def to_dict(self) -> dict:
        return {coluna: valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_SO_FLUXO_PRINCIPAL | {'processo_reaberto'}}


@dataclass
class RegistroDeprocExcluirDocs(RegistroBase):
    """Uma passagem pelo fluxo de excluir os documentos da DEPROC
    (main_deproc_excluir_docs.py). Na planilha de controle, grava só a coluna
    própria deproc_excluir_docs (sem prox_acao, fluxo, erro e marcadores)."""

    # Documentos da DEPROC na árvore, gerados pelo deproc_calcula_copa
    # (relatório de coparticipação e memo de resultado), mantidos (os outros),
    # excluídos e não excluídos (número SEI). Os cancelados na árvore (não
    # clicáveis) são tratados como inexistentes: saem das outras listas
    docs_deproc: list[str] = field(default_factory=list)
    docs_gerados: list[str] = field(default_factory=list)
    docs_mantidos: list[str] = field(default_factory=list)
    docs_excluidos: list[str] = field(default_factory=list)
    docs_nao_excluidos: list[str] = field(default_factory=list)
    docs_cancelados: list[str] = field(default_factory=list)
    # Marcadores da DEPROC lidos (só depois de excluir todos os gerados): as
    # colunas deles são gravadas (interno)
    marcadores_lidos: bool = False

    def resumo_exclusao(self) -> str:
        partes = [self.ultima_passagem.strftime('%d/%m/%Y %H:%M')]
        if self.erro is None and not self.docs_deproc:
            partes.append('nenhum documento da DEPROC')
        elif self.erro is None and not self.docs_gerados:
            partes.append('nenhum documento gerado pelo deproc_calcula_copa')
        if self.docs_excluidos:
            partes.append(f'{len(self.docs_excluidos)} excluído(s): {_juntar(self.docs_excluidos)}')
        if self.docs_nao_excluidos:
            partes.append(f'não excluído(s): {_juntar(self.docs_nao_excluidos)}')
        if self.docs_mantidos:
            partes.append(f'mantido(s), não gerado(s) pelo script: {_juntar(self.docs_mantidos)}')
        if self.docs_cancelados:
            partes.append(f'cancelado(s) na árvore, tratado(s) como inexistente(s): {_juntar(self.docs_cancelados)}')
        if self.marcadores_removidos:
            partes.append(f'marcador(es) removido(s): {_juntar(self.marcadores_removidos)}')
        if self.erro is not None:
            partes.append(f'ERRO ({self.tipo_erro}): {self.erro}')
        return ' | '.join(partes)

    def to_dict(self) -> dict:
        return {
            'num_processo': self.num_processo,
            'ultima_passagem': self.ultima_passagem,
            'data_execucao': self.data_execucao,
            'deproc_excluir_docs': self.resumo_exclusao(),
            **(self._colunas_marcadores_deproc() if self.marcadores_lidos else {}),
        }

    def _colunas_marcadores_deproc(self) -> dict:
        """As mesmas colunas de marcadores do fluxo DEPROC, para não ficarem
        com os marcadores removidos."""
        return {
            'marcadores_deproc_removidos': _juntar(self.marcadores_removidos),
            **colunas_marcadores_deproc(self.marcadores_sei, self.marcadores_atuais),
        }

    def para_log(self) -> dict:
        """Linha do resumo do log (com erro e próxima ação)."""
        acao = f'DEPROC: {len(self.docs_excluidos)} documento(s) excluído(s)' if self.docs_excluidos else 'DEPROC: nenhum documento excluído'
        return {'num_processo': self.num_processo, 'tipo_erro': self.tipo_erro, 'erro': self.erro, 'prox_acao': acao}


@dataclass
class RegistroTodasInfos(RegistroBase):
    """Uma passagem pelo fluxo GEACS TODAS INFOS (main_geacs_todas_infos.py):
    retorno final à APIS (MemoApisComTodasAsInformacoes) depois do retorno da
    DEPROC. Os resultados do fluxo inicial (base DISA, base APIS) não são
    gravados e continuam como estão."""

    # Instruções da APIS (mesmas colunas do fluxo normal)
    ult_memo_obtido: bool = False
    conteudo_ult_memo_obtido: bool = False
    memo_apis_sei: str | None = None
    memos_apis_geacs_sei: list[str] = field(default_factory=list)
    modelo_memo_apis: str | None = None

    # Caminho do processo: "DEPROC" (direto) ou "DISA" (passou pela DISA
    # antes); memo da GEACS à DISA e resposta da DISA na rodada
    caminho_todas_infos: str | None = None
    memo_disa_geacs_sei: str | None = None
    resposta_disa_sei: str | None = None

    # Memo da DEPROC à GEACS (MemoGeacsCalculoCopa) na rodada e assinatura
    memo_calculo_copa_sei: str | None = None
    memo_calculo_copa_assinado: bool | None = None
    # Documento citado como detalhamento da coparticipação: o relatório da
    # DEPROC ou, sem coparticipação, o próprio memo
    doc_coparticipacao_sei: str | None = None

    # PDFs do MANTIS lidos (número SEI) e valores conferidos
    relatorios_rc_sei: list[str] = field(default_factory=list)
    relatorios_rp_sei: list[str] = field(default_factory=list)
    valor_total_rc_todas_infos: float | None = None
    valor_total_rp_todas_infos: float | None = None
    valor_total_copart_todas_infos: float | None = None
    # Por beneficiário: "<matrícula>: RC R$ x; RP R$ y; copart. R$ z"
    valores_todas_infos: list[str] = field(default_factory=list)
    # Valores que não batem entre o SEI e o recálculo (o processo para)
    divergencias_todas_infos: list[str] = field(default_factory=list)

    # Memo à APIS com todas as informações
    memo_apis_todas_infos_criado: bool = False
    memo_apis_todas_infos_inserido_bloco: bool = False
    memo_apis_todas_infos_na_arvore: bool = False
    memo_apis_todas_infos_sei: str | None = None

    # Internos (ver _CAMPOS_INTERNOS)
    memo_apis: DocArvore | None = None
    dados_ui: DadosUI | None = None

    def to_dict(self) -> dict:
        return {coluna: valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_SO_FLUXO_PRINCIPAL | {'processo_reaberto'}}


# prox_acao do processo parado, aguardando a resposta ao memo enviado: não é
# erro (tipo_erro e erro vazios na planilha de controle, linha sem vermelho)
PROX_ACOES_AGUARDANDO = frozenset({ProxAcao.AGUARDAR_RESPOSTA_MEMO, ProxAcao.AGUARDAR_RETORNO_APIS, ProxAcao.AGUARDAR_RETORNO_DISA, ProxAcao.AGUARDAR_RETORNO_DEPROC})
# prox_acao de erro que o fluxo GEACS VERIFICAR MARCADORES pode resolver (o
# erro da passagem anterior sai junto)
_PROX_ACOES_DE_ERRO_RESOLVIVEIS = PROX_ACOES_A_VERIFICAR | {ProxAcao.VERIFICAR_MARCADORES}
# tipo_erro das inconsistências encontradas pelo verificar marcadores
TIPO_INCONSISTENCIA = 'Inconsistencia'


@dataclass
class RegistroVerificarMarcadores(RegistroBase):
    """Uma passagem pelo fluxo de verificar os marcadores
    (main_geacs_verificar_marcadores.py), na GEACS e, para os processos que já
    deveriam estar ou ter passado pela DEPROC, na DEPROC.

    Na planilha de controle, grava os marcadores (marcadores_pre_fluxo,
    marcadores_pos_fluxo e estado_atual; da DEPROC, marcadores_deproc_pre_fluxo,
    marcadores_deproc_pos_fluxo e estado_atual_deproc), a data da passagem
    (verificar_marcadores_em; script e ultima_passagem só vão para o
    histórico), a prox_acao e o erro:

    - prox_acao (prox_acao_final): o que fazer com o processo, com o prefixo
      PREFIXO_VERIFICAR_MARCADORES ("VERIFICAR MARCADORES: Rodar
      geacs_todas_infos"), ou a da situação do processo (troca do "No Bloco",
      memo do "Aguarda" assinado, marcadores e árvore). Na conclusão, sempre a
      de concluído;
    - tipo_erro e erro: as inconsistências e os erros da passagem (GEACS e
      DEPROC), com o mesmo prefixo. Sem eles, o erro de outro fluxo fica,
      exceto no processo aguardando resposta ou concluído, no erro de uma
      passagem anterior do verificar e no erro resolvido (a prox_acao de erro
      trocada pela da situação): aí tipo_erro e erro ficam vazios.

    Não grava fluxo. Os outros campos (memos dos "Aguarda" assinados, troca do
    "No Bloco", aberto na GEACS) vão só para o histórico
    (planilha_controle.COLUNAS_FORA_DA_ABA_PROCESSOS)."""

    # Internos (ver _CAMPOS_INTERNOS)
    marcadores_lidos: bool = False
    # Inconsistências da prox_acao da planilha com os marcadores e os
    # memorandos do processo (uma frase cada)
    inconsistencias: list[str] = field(default_factory=list)
    # O que fazer com o processo (curtas, filtráveis; ver AcaoSugerida)
    acoes_sugeridas: list[str] = field(default_factory=list)
    # "Incluir Documento" na GEACS (None: não conferido)
    aberto_na_geacs: bool | None = None
    # Memos dos marcadores "Aguarda" assinados (conferencia_prox_acao.
    # conferir_memos_aguarda): "<marcador>: <nº SEI> (<signatário>)"
    memos_aguarda_assinados: list[str] = field(default_factory=list)
    # prox_acao atualizada pela situação do processo (None: a da planilha fica
    # como está). Separada da prox_acao, que registrar_erro altera
    prox_acao_atualizada: str | None = None
    # "No Bloco" trocado pelo marcador de assinado (conferencia_prox_acao.
    # trocar_no_bloco_assinado): "<No Bloco> -> <novo>: <nº SEI> (<signatário>)"
    marcadores_trocados: list[str] = field(default_factory=list)
    # Processo fechado reaberto para a troca e concluído de novo
    concluido_de_novo: bool = False
    # prox_acao e erro da planilha antes da passagem (carregar_planilha)
    prox_acao_planilha: str | None = None
    erro_planilha: str | None = None
    # A prox_acao que o geacs_inicial daria aos marcadores: substitui a
    # "VERIFICAR MARCADORES: ..." de uma passagem anterior, se nada mais a
    # define nesta
    prox_acao_esperada: str | None = None
    # Memo de resultado da DEPROC assinado na rodada (só com o "Aguarda
    # DEPROC"; None: não conferido)
    memo_resultado_deproc_assinado: bool | None = None
    # Marcadores lidos na unidade da DEPROC e erros da passagem por ela
    # (tipo, mensagem)
    marcadores_deproc: list[str] = field(default_factory=list)
    marcadores_deproc_lidos: bool = False
    erros_deproc: list[tuple[str, str]] = field(default_factory=list)

    # Colunas que a passagem grava só no histórico: na aba processos, script,
    # ultima_passagem e data_execucao continuam os do último fluxo que agiu
    # no processo (a passagem do verificar fica em verificar_marcadores_em)
    COLUNAS_SO_HISTORICO: ClassVar[frozenset[str]] = frozenset({'script', 'ultima_passagem', 'data_execucao'})

    def carregar_planilha(self, linha: dict | None) -> None:
        """A prox_acao e o erro da linha do processo (None: planilha não
        lida)."""
        if linha:
            self.prox_acao_planilha = linha.get('prox_acao') or None
            self.erro_planilha = linha.get('erro') or None

    def _estado_conclusao(self) -> str | None:
        estado = descrever_estado(self.marcadores_atuais) if self.marcadores_lidos else None
        return estado if estado in PROX_ACAO_POR_CONCLUSAO else None

    def prox_acao_final(self) -> tuple[bool, str | None]:
        """(se grava, a prox_acao). Na conclusão, a de concluído; com ação a
        fazer, "VERIFICAR MARCADORES: <ações>"; senão, a da situação do
        processo, ou a esperada no lugar da "VERIFICAR MARCADORES: ..." de uma
        passagem anterior. Sem nenhuma delas, a da planilha fica."""
        conclusao = self._estado_conclusao()
        if conclusao is not None:
            return True, PROX_ACAO_POR_CONCLUSAO[conclusao]
        acoes = list(dict.fromkeys(self.acoes_sugeridas))
        if acoes:
            return True, PREFIXO_VERIFICAR_MARCADORES + ' | '.join(acoes)
        if self.prox_acao_atualizada is not None:
            return True, self.prox_acao_atualizada
        if str(self.prox_acao_planilha or '').startswith(PREFIXO_VERIFICAR_MARCADORES):
            return True, self.prox_acao_esperada
        return False, None

    def erros(self) -> list[tuple[str, str]]:
        """Os erros (GEACS e DEPROC) e as inconsistências da passagem: (tipo,
        mensagem)."""
        erros = [(self.tipo_erro, self.erro)] if self.erro is not None else []
        return [*erros, *self.erros_deproc, *((TIPO_INCONSISTENCIA, frase) for frase in self.inconsistencias)]

    def _limpa_erro(self, grava: bool, prox_acao: str | None) -> bool:
        """Sem erro nesta passagem: tipo_erro e erro da planilha saem no
        processo aguardando resposta ou concluído (agora ou na planilha: o
        geacs_inicial registrava a parada como erro), no erro de uma passagem
        anterior do verificar e no erro resolvido (prox_acao de erro trocada)."""
        final = prox_acao if grava else self.prox_acao_planilha
        if final in PROX_ACOES_AGUARDANDO or final in PROX_ACAO_POR_CONCLUSAO.values() or self.prox_acao_planilha in PROX_ACOES_AGUARDANDO:
            return True
        if str(self.erro_planilha or '').startswith(PREFIXO_VERIFICAR_MARCADORES):
            return True
        return grava and self.prox_acao_planilha in _PROX_ACOES_DE_ERRO_RESOLVIVEIS and final not in _PROX_ACOES_DE_ERRO_RESOLVIVEIS

    def to_dict(self) -> dict:
        dados = {
            'num_processo': self.num_processo,
            # Só no histórico (COLUNAS_SO_HISTORICO): na aba processos, a
            # passagem do verificar vai para verificar_marcadores_em
            'ultima_passagem': self.ultima_passagem,
            'data_execucao': self.data_execucao,
            'verificar_marcadores_em': self.ultima_passagem,
        }
        grava, prox_acao = self.prox_acao_final()
        if grava:
            dados['prox_acao'] = prox_acao
        erros = self.erros()
        if erros:
            dados['tipo_erro'] = PREFIXO_VERIFICAR_MARCADORES + ', '.join(dict.fromkeys(tipo for tipo, _ in erros))
            dados['erro'] = PREFIXO_VERIFICAR_MARCADORES + ' | '.join(mensagem for _, mensagem in erros)
        elif self._limpa_erro(grava, prox_acao):
            dados['tipo_erro'] = dados['erro'] = None
        # Só no histórico (fora da aba processos)
        if self.aberto_na_geacs is not None:
            dados['verificar_marcadores_aberto_na_geacs'] = self.aberto_na_geacs
        if self.memos_aguarda_assinados:
            dados['verificar_marcadores_memo_aguarda_assinado'] = ' | '.join(self.memos_aguarda_assinados)
        if self.marcadores_trocados:
            dados['verificar_marcadores_marcador_trocado'] = ' | '.join(self.marcadores_trocados)
            dados['marcadores_adicionados'] = _juntar(self.marcadores_adicionados)
            dados['marcadores_removidos'] = _juntar(self.marcadores_removidos)
        # Sem conseguir ler os marcadores, as colunas deles ficam como estão
        if self.marcadores_lidos:
            dados.update(colunas_marcadores_geacs(self.marcadores_sei, self.marcadores_atuais))
        if self.marcadores_deproc_lidos:
            # Na DEPROC, o verificar não mexe nos marcadores
            dados.update(colunas_marcadores_deproc(self.marcadores_deproc, self.marcadores_deproc))
        return dados

    def para_log(self) -> dict:
        """Linha do resumo do log (com erro e próxima ação)."""
        erros = self.erros()
        _, prox_acao = self.prox_acao_final()
        return {
            'num_processo': self.num_processo,
            'tipo_erro': ', '.join(dict.fromkeys(tipo for tipo, _ in erros)) or None,
            'erro': ' | '.join(mensagem for _, mensagem in erros) or None,
            'prox_acao': prox_acao or 'Marcadores verificados',
        }


@dataclass
class RegistroCorrigeEnvioDisa(RegistroBase):
    """Uma passagem pelo fluxo GEACS CORRIGE ENVIO DISA
    (main_geacs_corrige_envio_disa.py): troca o memo à DISA "Validar (N
    Consta)" pelo memo DEPROC. Os resultados do fluxo inicial (base DISA,
    base APIS) não são gravados e continuam como estão."""

    # Instruções da APIS (mesmas colunas do fluxo normal)
    ult_memo_obtido: bool = False
    conteudo_ult_memo_obtido: bool = False
    memo_apis_sei: str | None = None
    memos_apis_geacs_sei: list[str] = field(default_factory=list)
    modelo_memo_apis: str | None = None

    # Memo(s) da GEACS à DISA (N Consta) na rodada: excluídos, cancelados (não
    # puderam ser excluídos) e nem excluídos nem cancelados
    memos_disa_n_consta_sei: list[str] = field(default_factory=list)
    memos_disa_excluidos_sei: list[str] = field(default_factory=list)
    memos_disa_cancelados_sei: list[str] = field(default_factory=list)
    memos_disa_nao_excluidos_sei: list[str] = field(default_factory=list)

    # Caso base DISA x MANTIS recalculado e relatórios do MANTIS citados no
    # memo DEPROC
    caso_disa_mantis: str | None = None
    relatorios_rp_sei: list[str] = field(default_factory=list)
    relatorios_rc_sei: list[str] = field(default_factory=list)

    # Memo DEPROC (mesmas colunas do fluxo inicial)
    memo_deproc_criado: bool = False
    memo_deproc_inserido_bloco: bool = False
    memo_deproc_na_arvore: bool = False
    memo_deproc_sei: str | None = None

    # Resultado da passagem em uma frase (data e hora, o que foi feito)
    corrige_envio_disa: str | None = None

    # Internos (ver _CAMPOS_INTERNOS)
    memo_apis: DocArvore | None = None
    dados_ui: DadosUI | None = None

    def to_dict(self) -> dict:
        return {coluna: valor for coluna, valor in super().to_dict().items() if coluna not in _CAMPOS_SO_FLUXO_PRINCIPAL | {'processo_reaberto'}}
