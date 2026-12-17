from types import SimpleNamespace

import docs_processo
import pytest
from sei_automacao.exceptions import DocumentoCancelado, DocumentoNaoEncontrado, DocumentoSemConteudo
from selenium.common.exceptions import ElementClickInterceptedException

DOC = {'nome_arvore': 'Memorando 7', 'unidade': 'IPSEMG/APIS-Utilização', 'numero_sei': '123'}


class _Switch:
    @staticmethod
    def default_content():
        return None

    @staticmethod
    def frame(nome):
        return None


class _Driver:
    switch_to = _Switch

    def __init__(self):
        self.rolagens = 0

    @staticmethod
    def find_element(by, xpath):
        return 'elemento'

    def execute_script(self, script, elemento):
        self.rolagens += 1


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setattr(docs_processo, 'obter_conteudo_doc', lambda driver, formato: 'texto')
    return _Driver()


def _seleciona_na_tentativa(monkeypatch, erro: Exception | None, tentativas_com_erro: int) -> list[str]:
    chamadas: list[str] = []

    def selecionar(driver, numero_sei):
        chamadas.append('selecionar')
        if erro is not None and chamadas.count('selecionar') <= tentativas_com_erro:
            raise erro

    monkeypatch.setattr(docs_processo, 'selecionar_doc_arvore', selecionar)
    monkeypatch.setattr(docs_processo, 'listar_documentos_arvore', lambda driver: chamadas.append('listar') or [])
    return chamadas


@pytest.mark.parametrize(
    'erro',
    [
        # Pastas da árvore fechadas depois de adicionar marcador
        DocumentoNaoEncontrado('Documento não encontrado'),
        # Documento no fim da árvore
        ElementClickInterceptedException('element click intercepted'),
    ],
)
def test_reles_a_arvore_e_tenta_de_novo(monkeypatch, driver, erro):
    chamadas = _seleciona_na_tentativa(monkeypatch, erro, tentativas_com_erro=1)

    assert docs_processo.ler_texto_doc(driver, DOC) == 'texto'
    assert chamadas == ['selecionar', 'listar', 'selecionar']
    assert driver.rolagens == 1


def test_segunda_falha_propaga(monkeypatch, driver):
    _seleciona_na_tentativa(monkeypatch, ElementClickInterceptedException('x'), tentativas_com_erro=2)

    with pytest.raises(ElementClickInterceptedException):
        docs_processo.ler_texto_doc(driver, DOC)


def test_outro_erro_nao_tenta_de_novo(monkeypatch, driver):
    chamadas = _seleciona_na_tentativa(monkeypatch, RuntimeError('outro'), tentativas_com_erro=1)

    with pytest.raises(RuntimeError):
        docs_processo.ler_texto_doc(driver, DOC)
    assert chamadas == ['selecionar']


def test_documento_sem_conteudo_e_lido_como_vazio(monkeypatch, driver):
    # Abriu sem o iframe do conteúdo; não tenta de novo
    chamadas = _seleciona_na_tentativa(monkeypatch, DocumentoSemConteudo('cancelado?'), tentativas_com_erro=1)

    assert not docs_processo.ler_texto_doc(driver, DOC)
    assert chamadas == ['selecionar']


def test_documento_cancelado_nao_clicavel(monkeypatch, driver):
    # A sei_automacao levanta antes do clique: DocCancelado, com o item da
    # árvore, sem nova tentativa
    chamadas = _seleciona_na_tentativa(monkeypatch, DocumentoCancelado('Memorando 7', 'motivo'), tentativas_com_erro=1)

    with pytest.raises(docs_processo.DocCancelado) as erro:
        docs_processo.selecionar_doc(driver, DOC)
    assert erro.value.doc is DOC
    assert erro.value.motivo == 'motivo'
    # Quem trata o documento sem conteúdo continua tratando
    assert isinstance(erro.value, DocumentoSemConteudo)
    assert chamadas == ['selecionar']


def test_documento_cancelado_na_nova_tentativa(monkeypatch, driver):
    chamadas: list[str] = []

    def selecionar(driver, numero_sei):
        chamadas.append('selecionar')
        if len(chamadas) == 1:
            raise DocumentoNaoEncontrado('pastas fechadas')
        raise DocumentoCancelado('Memorando 7')

    monkeypatch.setattr(docs_processo, 'selecionar_doc_arvore', selecionar)
    monkeypatch.setattr(docs_processo, 'listar_documentos_arvore', lambda driver: [])

    with pytest.raises(docs_processo.DocCancelado):
        docs_processo.selecionar_doc(driver, DOC)


def test_texto_do_documento_cancelado(monkeypatch, driver):
    # Como se não existisse: vazio (não casa com nenhum assunto) ou None
    _seleciona_na_tentativa(monkeypatch, DocumentoCancelado('Memorando 7'), tentativas_com_erro=2)

    assert docs_processo.ler_texto_se_existe(driver, DOC) is None
    assert not docs_processo.ler_texto_doc(driver, DOC)


def test_texto_do_documento_sem_conteudo_nao_e_none(monkeypatch, driver):
    _seleciona_na_tentativa(monkeypatch, DocumentoSemConteudo('x'), tentativas_com_erro=1)

    texto = docs_processo.ler_texto_se_existe(driver, DOC)
    assert texto is not None
    assert not texto


def test_descartar_doc_tira_o_documento_da_arvore_do_registro():
    outro = {**DOC, 'numero_sei': '456'}
    registro = SimpleNamespace(tds_docs=[DOC, outro], docs_rodada=[DOC, outro], docs_geacs=[], memos_geacs=[DOC])

    docs_processo.descartar_doc(registro, DOC)

    assert registro.tds_docs == [outro]
    assert registro.docs_rodada == [outro]
    assert registro.memos_geacs == []


def test_listar_documentos_arvore_desconsidera_os_cancelados(monkeypatch):
    cancelado = {**DOC, 'numero_sei': '456', 'cancelado': True}
    monkeypatch.setattr(docs_processo, 'listar_arvore_sei', lambda driver: [{**DOC, 'cancelado': False}, cancelado])

    assert docs_processo.listar_documentos_arvore(object()) == [{**DOC, 'cancelado': False}]
