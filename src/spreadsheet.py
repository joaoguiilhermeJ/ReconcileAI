import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from numbers import Integral, Real
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


@dataclass
class Planilha:
    caminho: Path
    abas: list[str]
    aba: str
    dados: pd.DataFrame


def caminho_excel(caminho):
    arquivo = Path(caminho).expanduser().resolve()
    if arquivo.suffix.lower() != ".xlsx" or not arquivo.is_file():
        raise ValueError("Informe o caminho de um arquivo .xlsx existente.")
    return arquivo


def abas_excel(caminho):
    livro = load_workbook(caminho_excel(caminho), read_only=True, data_only=True)
    try:
        return livro.sheetnames
    finally:
        livro.close()


def valor_celula(celula):
    valor = celula.value
    if (isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0
            and re.fullmatch(r"0{2,}", celula.number_format or "")):
        return str(valor).zfill(len(celula.number_format))
    return None if isinstance(valor, str) and not valor.strip() else valor


def ler_planilha(caminho, aba=None):
    caminho = caminho_excel(caminho)
    livro = load_workbook(caminho, read_only=True, data_only=True)
    try:
        abas = livro.sheetnames
        aba = abas[0] if aba is None else aba
        if aba not in abas:
            raise ValueError("A aba selecionada não existe.")
        linhas = iter(livro[aba].iter_rows())
        primeira = list(next(linhas, ()))
        while primeira and primeira[-1].value is None:
            primeira.pop()
        colunas = [str(c.value).strip() if c.value is not None else "" for c in primeira]
        if not colunas or "" in colunas or len(set(colunas)) != len(colunas):
            raise ValueError("A primeira linha deve ter cabeçalhos preenchidos e únicos.")
        registros = []
        for linha in linhas:
            valores = [valor_celula(c) for c in linha]
            if any(v is not None for v in valores[len(colunas):]):
                raise ValueError("Há registros em colunas sem cabeçalho.")
            if any(v is not None for v in valores):
                registros.append(valores[:len(colunas)])
        return Planilha(caminho, abas, aba, pd.DataFrame(registros, columns=colunas, dtype=object))
    finally:
        livro.close()


def escrever_celula(celula, valor):
    if pd.isna(valor):
        return
    if isinstance(valor, str):
        celula.value = ILLEGAL_CHARACTERS_RE.sub("", valor)
        # Células de texto explícitas impedem interpretação como fórmulas.
        celula.data_type = "s"
    elif isinstance(valor, (datetime, date)):
        celula.value = valor
        celula.number_format = "dd/mm/yyyy hh:mm:ss" if isinstance(valor, datetime) and valor.time() != datetime.min.time() else "dd/mm/yyyy"
    elif isinstance(valor, bool):
        celula.value = valor
    elif isinstance(valor, Integral):
        celula.value = int(valor)
        if re.search(r"valor|soma|média|media|mínimo|máximo", str(celula.parent.cell(1, celula.column).value), re.I):
            celula.number_format = "#,##0.00"
    elif isinstance(valor, Real):
        if math.isfinite(valor):
            celula.value = float(valor)
            celula.number_format = "#,##0.00"
    else:
        escrever_celula(celula, str(valor))


def salvar_excel(destino, tabelas):
    livro = Workbook()
    livro.remove(livro.active)
    for nome, dados in tabelas:
        aba = livro.create_sheet(nome)
        larguras = []
        for coluna, titulo in enumerate(dados.columns, 1):
            celula = aba.cell(1, coluna)
            escrever_celula(celula, str(titulo))
            celula.font = Font(bold=True, color="FFFFFF")
            celula.fill = PatternFill("solid", fgColor="243B53")
            larguras.append(len(str(titulo)))
        for indice, registro in enumerate(dados.itertuples(index=False, name=None), 2):
            for coluna, valor in enumerate(registro, 1):
                celula = aba.cell(indice, coluna)
                escrever_celula(celula, valor)
                if celula.value is not None:
                    larguras[coluna - 1] = max(larguras[coluna - 1], len(str(celula.value)))
        for coluna, largura in enumerate(larguras, 1):
            aba.column_dimensions[get_column_letter(coluna)].width = min(60, max(12, largura + 3))
        aba.freeze_panes = "A2"
        aba.auto_filter.ref = aba.dimensions
    criado = False
    try:
        with destino.open("xb") as arquivo:
            criado = True
            livro.save(arquivo)
    except BaseException:
        if criado:
            destino.unlink(missing_ok=True)
        raise
    finally:
        livro.close()
