from openpyxl import Workbook, load_workbook
import pytest

from src import schemas
from src.spreadsheet import abas_excel, ler_planilha


def test_leitura_abas_zeros_nulos_e_formula(tmp_path):
    caminho = tmp_path / "dados.xlsx"
    livro = Workbook()
    aba = livro.create_sheet("Controle")
    aba.append(["Código", "Descrição"])
    aba.append(["00012", None])
    aba.append([13, "   "])
    aba["A3"].number_format = "00000"
    aba.append(["00014", "=1+1"])
    livro.save(caminho)
    assert abas_excel(caminho) == ["Sheet", "Controle"]
    planilha = ler_planilha(caminho, "Controle")
    assert planilha.dados["Código"].tolist() == ["00012", "00013", "00014"]
    assert planilha.dados["Descrição"].isna().all()
    with pytest.raises(ValueError, match="aba"):
        ler_planilha(caminho, "Inexistente")
    with pytest.raises(ValueError, match="existente"):
        ler_planilha(tmp_path / "ausente.xlsx")


def test_exportacao_ordenada_segura_e_sem_sobrescrita(sessao):
    sessao.tabela("origem").at[0, "Fornecedor"] = '=HYPERLINK("https://exemplo.invalid")'
    sessao.tabela("origem").at[1, "Fornecedor"] = "@instrucao"
    sessao.tabela("origem").at[2, "Fornecedor"] = "+1+1"
    sessao.tabela("origem").at[3, "Fornecedor"] = "-1+1"
    parametros = schemas.Exportacao(arquivo="pendencias.xlsx", abas=[
        {"nome": "Pendências", "tabela": "origem", "colunas": ["Fornecedor", "Código", "Valor"]},
    ])
    sessao.export_excel(parametros)
    destino = sessao.saida / parametros.arquivo
    livro = load_workbook(destino)
    try:
        assert livro.sheetnames == ["Pendências"]
        aba = livro.active
        assert [c.value for c in aba[1]] == ["Fornecedor", "Código", "Valor"]
        assert all(aba[f"A{i}"].data_type == "s" for i in range(2, 6))
        assert aba["A2"].value.startswith("=HYPERLINK")
        assert aba["B2"].value == "001"
        assert aba["C2"].number_format == "#,##0.00"
        assert aba.auto_filter.ref == "A1:C7"
        assert aba.freeze_panes == "A2"
    finally:
        livro.close()
    anterior = destino.read_bytes()
    with pytest.raises(FileExistsError):
        sessao.export_excel(parametros)
    assert destino.read_bytes() == anterior


def test_bloqueia_saida_por_link_simbolico(sessao, tmp_path):
    destino = tmp_path / "fora"
    destino.mkdir()
    sessao.saida.symlink_to(destino, target_is_directory=True)
    with pytest.raises(ValueError, match="local"):
        sessao.export_excel(schemas.Exportacao(arquivo="novo.xlsx", abas=[
            {"nome": "Dados", "tabela": "origem"},
        ]))
    assert not list(destino.iterdir())
