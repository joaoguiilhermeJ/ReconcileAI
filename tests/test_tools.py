import pytest

from src import schemas
from src.agent import Executor


def comparar(sessao, composta=True, tolerancia=0.01):
    chaves = [{"origem": "Código", "controle": "Código de registro"}]
    if composta:
        chaves.append({"origem": "OS", "controle": "OS"})
    return sessao.compare_records(schemas.Comparacao(
        chaves=chaves, campos=[{"origem": "Valor", "controle": "Total"}], tolerancia=tolerancia,
    ))


def test_cruzamento_composto_e_divergencias(sessao):
    resultado = comparar(sessao)
    resumo = resultado["resumo"]
    assert resumo["correspondentes"] == 3
    assert resumo["faltantes_no_controle"] == resumo["extras_no_controle"] == 1
    assert resumo["registros_com_divergencia"] == 1
    assert resumo["chaves_duplicadas"] == resumo["origem_com_chave_vazia"] == 1
    faltantes = sessao.tabela(resultado["tabelas"]["faltantes"]["tabela"])
    assert faltantes["Código"].tolist() == ["004"]
    assert comparar(sessao, tolerancia=0)["resumo"]["campos_divergentes"] == 2


def test_cruzamento_simples_separa_duplicados(sessao):
    resumo = comparar(sessao, composta=False)["resumo"]
    assert resumo["correspondentes"] == 1
    assert resumo["origem_com_chave_ambigua"] == 3
    assert resumo["controle_com_chave_ambigua"] == 4


def test_confirmacao_chave(sessao):
    chamadas = []
    sessao.confirmar = lambda pares: chamadas.append(pares) or False
    assert "erro" in comparar(sessao)
    assert chamadas == [(("Código", "Código de registro"), ("OS", "OS"))]
    assert set(sessao.tabelas) == {"origem", "controle"}


def test_duplicidades_e_nulos(sessao):
    resultado = sessao.detect_duplicates(schemas.Duplicidades(tabela="origem", colunas=["Código"]))
    assert resultado["registros"] == 2
    assert resultado["chaves_duplicadas"] == resultado["registros_com_chave_vazia"] == 1
    assert len(sessao.tabela("origem")) == 6


@pytest.mark.parametrize(("criterios", "esperado"), [
    ([{"coluna": "Data", "operador": "entre", "valor": "2026-02-01", "ate": "2026-02-02"},
      {"coluna": "Valor", "operador": "maior_igual", "valor": 20}], ["001", "003"]),
    ([{"coluna": "Fornecedor", "operador": "vazio"}], ["003"]),
    ([{"coluna": "Fornecedor", "operador": "contem", "valor": "f2"}], ["002", "004", None]),
    ([{"coluna": "Código", "operador": "igual", "valor": "ausente"},
      {"coluna": "OS", "operador": "igual", "valor": "A"}], []),
])
def test_filtros(sessao, criterios, esperado):
    retorno = sessao.filter_data(schemas.Filtro(tabela="origem", criterios=criterios))
    assert sessao.tabela(retorno["tabela"])["Código"].tolist() == esperado


def test_agrupamento(sessao):
    retorno = sessao.group_data(schemas.Grupo(
        tabela="origem", colunas=["Fornecedor"],
        agregacoes=[{"operacao": "contagem", "nome": "linhas"}] +
        [{"operacao": op, "coluna": "Valor", "nome": op}
         for op in ["soma", "media", "minimo", "maximo", "contagem"]],
    ))
    dados = sessao.tabela(retorno["tabela"])
    assert dados.loc[0].tolist() == ["F1", 2, 30, 15, 10, 20, 2]
    assert dados.loc[1].tolist() == ["F2", 3, 80, 40, 30, 50, 2]
    assert dados["Fornecedor"].isna().sum() == 1


def test_validacao_e_escopo(sessao):
    chamadas = []
    executor = Executor(sessao, chamadas.append)
    assert "erro" in executor.executar("inspect_data", {"arquivo": "/fora.xlsx"})
    assert "erro" in executor.executar("compare_records", {"chaves": []})
    assert "erro" in executor.executar("detect_duplicates", {"tabela": 0, "colunas": ["Código"]})
    assert chamadas == []
    assert "erro" in executor.executar("detect_duplicates", {"tabela": "origem", "colunas": ["inexistente"]})
    assert "erro" in executor.executar("export_excel", {
        "arquivo": "../fora.xlsx", "abas": [{"nome": "Dados", "tabela": "origem"}],
    })
    assert chamadas == ["detect_duplicates", "export_excel"]
