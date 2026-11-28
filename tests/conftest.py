import pandas as pd
import pytest

from src.spreadsheet import Planilha
from src.tools import Sessao


@pytest.fixture
def sessao(tmp_path):
    origem = pd.DataFrame([
        ["001", "A", "F1", 10, pd.Timestamp("2026-01-01")],
        ["001", "B", "F1", 20, pd.Timestamp("2026-02-01")],
        ["002", "A", "F2", 30, None],
        ["003", "A", None, 40, pd.Timestamp("2026-02-02")],
        ["004", "A", "F2", 50, pd.Timestamp("2026-02-03")],
        [None, "A", "F2", None, None],
    ], columns=["Código", "OS", "Fornecedor", "Valor", "Data"], dtype=object)
    controle = pd.DataFrame([
        ["001", "A", 10.005], ["001", "B", 21], ["002", "A", 30],
        ["003", "A", 40], ["003", "A", 42], ["005", "A", 90],
    ], columns=["Código de registro", "OS", "Total"], dtype=object)
    return Sessao(
        Planilha(tmp_path / "a.xlsx", ["Dados", "Notas"], "Dados", origem),
        Planilha(tmp_path / "b.xlsx", ["Dados"], "Dados", controle),
        tmp_path / "output", lambda _: True,
    )
