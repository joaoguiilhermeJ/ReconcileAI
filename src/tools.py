import operator
import re
from collections import defaultdict
from datetime import date, datetime
from difflib import SequenceMatcher
from numbers import Real
from pathlib import Path

import pandas as pd

from . import schemas
from .spreadsheet import salvar_excel
from .utils import ErroOperacao, normalizar, rotulo_seguro, validar_colunas, vazio


FERRAMENTAS = {
    "inspect_data": (schemas.Inspecao, "Inspeciona metadados e sugere pares de chaves. Use os identificadores de coluna retornados."),
    "compare_records": (schemas.Comparacao, "Cruza origem e controle. Retorna referências de tabelas para operações posteriores."),
    "filter_data": (schemas.Filtro, "Filtra uma tabela por critérios combinados com E. Use datas ISO e valores previamente informados pelo usuário."),
    "group_data": (schemas.Grupo, "Agrupa uma tabela. Contagem sem coluna conta linhas. Outras operações precisam de uma coluna numérica."),
    "detect_duplicates": (schemas.Duplicidades, "Localiza todas as linhas que compartilham uma chave preenchida."),
    "export_excel": (schemas.Exportacao, "Exporta tabelas locais para um novo arquivo .xlsx em output. Permite selecionar a ordem das colunas."),
}


def chave(registro):
    if any(vazio(valor) for valor in registro):
        return None
    return tuple((valor.strip() if isinstance(valor, str) else
                  valor.isoformat() if isinstance(valor, date) else str(valor))
                 for valor in registro)


def indexar(dados, colunas):
    indices = defaultdict(list)
    nulos = []
    for i, linha in enumerate(dados[colunas].itertuples(index=False, name=None)):
        valor = chave(linha)
        if valor is None:
            nulos.append(i)
        else:
            indices[valor].append(i)
    return indices, nulos


def iguais(a, b, tolerancia):
    if vazio(a) or vazio(b):
        return vazio(a) and vazio(b)
    if all(isinstance(v, Real) and not isinstance(v, bool) for v in (a, b)):
        return abs(a - b) <= tolerancia
    return type(a) is type(b) and a == b


OPERADORES = {
    "igual": operator.eq, "diferente": operator.ne, "maior": operator.gt,
    "maior_igual": operator.ge, "menor": operator.lt, "menor_igual": operator.le,
}


def atende(dado, criterio):
    op = criterio.operador
    if op in ("vazio", "preenchido"):
        return vazio(dado) == (op == "vazio")
    if vazio(dado):
        return False
    valor, ate = criterio.valor, criterio.ate
    if op == "contem":
        return str(valor).casefold() in str(dado).casefold()
    if isinstance(dado, date):
        dado = dado.date() if isinstance(dado, datetime) else dado
        try:
            valor = date.fromisoformat(str(valor))
            ate = date.fromisoformat(str(ate)) if op == "entre" else None
        except ValueError:
            raise ErroOperacao("Use datas válidas no formato AAAA-MM-DD.") from None
    try:
        return valor <= dado <= ate if op == "entre" else OPERADORES[op](dado, valor)
    except TypeError:
        raise ErroOperacao("O tipo do critério é incompatível com os dados da coluna.") from None


class Sessao:
    def __init__(self, origem, controle, saida, confirmar):
        self.planilhas = {"origem": origem, "controle": controle}
        self.tabelas = {nome: planilha.dados for nome, planilha in self.planilhas.items()}
        self.saida = Path(saida)
        self.confirmar = confirmar
        self.chaves_confirmadas = set()

    def aliases(self, dados):
        return {coluna if rotulo_seguro(coluna) else f"coluna_{i}": coluna
                for i, coluna in enumerate(dados.columns, 1)}

    def tabela(self, nome):
        if nome not in self.tabelas:
            raise ErroOperacao("Tabela desconhecida. Use uma referência retornada por uma ferramenta.")
        return self.tabelas[nome]

    def colunas(self, dados, colunas):
        aliases = self.aliases(dados)
        validar_colunas(aliases, colunas)
        return [aliases[coluna] for coluna in colunas]

    def guardar(self, prefixo, dados):
        nome = f"{prefixo}_{len(self.tabelas) - 1}"
        self.tabelas[nome] = dados.reset_index(drop=True)
        return {"tabela": nome, "registros": len(dados), "colunas": list(self.aliases(dados))}

    def catalogo(self):
        return [
            {"tabela": nome, "registros": len(dados), "colunas": list(self.aliases(dados))}
            for nome, dados in list(self.tabelas.items())[2:][-15:]
        ]

    def inspect_data(self, parametros):
        resposta = {}
        for nome, planilha in self.planilhas.items():
            dados = planilha.dados
            colunas = {}
            for alias, coluna in self.aliases(dados).items():
                preenchidos = dados[coluna].dropna()
                distintas = len({chave((v,)) for v in preenchidos})
                colunas[alias] = {
                    "tipos": sorted({type(v).__name__ for v in preenchidos}),
                    "vazios": len(dados) - len(preenchidos),
                    "distintos": distintas,
                    "chave_simples_unica": bool(len(dados) and len(dados) == distintas),
                }
            resposta[nome] = {
                "registros": len(dados), "colunas": colunas,
                "abas": list(range(1, len(planilha.abas) + 1)),
                "aba_ativa": planilha.abas.index(planilha.aba) + 1,
            }
        equivalencias = [
            {"codigo", "id", "codigo interno", "codigo de registro", "cod registro", "identificador"},
            {"ordem de servico", "os"},
            {"valor", "total", "montante", "valor total", "valor registrado"},
            {"fornecedor", "prestador"}, {"status", "situacao"},
            {"data", "data de lancamento", "data lancamento"},
        ]
        pares = []
        for a, original_a in self.aliases(self.tabelas["origem"]).items():
            for b, original_b in self.aliases(self.tabelas["controle"]).items():
                nome_a, nome_b = normalizar(original_a), normalizar(original_b)
                nomes_equivalentes = any({nome_a, nome_b} <= grupo for grupo in equivalencias)
                if nomes_equivalentes or SequenceMatcher(None, nome_a, nome_b).ratio() >= 0.75:
                    pares.append({"origem": a, "controle": b})
        resposta["pares_por_nome"] = pares
        return resposta

    def compare_records(self, parametros):
        origem, controle = self.tabelas["origem"], self.tabelas["controle"]
        a = self.colunas(origem, [p.origem for p in parametros.chaves])
        b = self.colunas(controle, [p.controle for p in parametros.chaves])
        ca = self.colunas(origem, [p.origem for p in parametros.campos])
        cb = self.colunas(controle, [p.controle for p in parametros.campos])
        pares = tuple(zip(a, b))
        if pares not in self.chaves_confirmadas:
            if not self.confirmar(pares):
                return {"erro": "Usuário não confirmou a chave de comparação."}
            self.chaves_confirmadas.add(pares)
        ia, na = indexar(origem, a)
        ib, nb = indexar(controle, b)
        duplicadas = {k for indice in (ia, ib) for k, pos in indice.items() if len(pos) > 1}
        correspondentes, faltantes, extras, divergencias = [], [], [], []
        divergentes = set()
        for k, pos in ia.items():
            if k in duplicadas:
                continue
            i = pos[0]
            if k not in ib:
                faltantes.append(i)
                continue
            j = ib[k][0]
            correspondentes.append(i)
            for x, y in zip(ca, cb):
                antes, depois = origem.at[i, x], controle.at[j, y]
                if not iguais(antes, depois, parametros.tolerancia):
                    divergentes.add(i)
                    divergencias.append([*k, i + 1, j + 1, x, y, antes, depois])
        extras = [pos[0] for k, pos in ib.items() if k not in ia and k not in duplicadas]
        ambiguos_a = sorted(i for k in (ia.keys() & duplicadas) for i in ia[k])
        ambiguos_b = sorted(i for k in (ib.keys() & duplicadas) for i in ib[k])
        resumo = {
            "registros_origem": len(origem), "registros_controle": len(controle),
            "correspondentes": len(correspondentes), "faltantes_no_controle": len(faltantes),
            "extras_no_controle": len(extras), "registros_com_divergencia": len(divergentes),
            "campos_divergentes": len(divergencias), "chaves_duplicadas": len(duplicadas),
            "origem_com_chave_ambigua": len(ambiguos_a), "controle_com_chave_ambigua": len(ambiguos_b),
            "origem_com_chave_vazia": len(na), "controle_com_chave_vazia": len(nb),
            "percentual_correspondencia": round(100 * len(correspondentes) / len(origem), 2) if len(origem) else 0,
        }
        tabelas = {
            "resumo": pd.DataFrame(resumo.items(), columns=["Indicador", "Resultado"]),
            "correspondentes": origem.iloc[correspondentes], "faltantes": origem.iloc[faltantes],
            "extras": controle.iloc[extras], "ambiguos_origem": origem.iloc[ambiguos_a],
            "ambiguos_controle": controle.iloc[ambiguos_b], "chave_vazia_origem": origem.iloc[na],
            "chave_vazia_controle": controle.iloc[nb],
            "divergencias": pd.DataFrame(divergencias, columns=[
                *(f"Chave {i} ({coluna})" for i, coluna in enumerate(a, 1)),
                "Registro origem", "Registro controle", "Campo origem", "Campo controle",
                "Valor origem", "Valor controle",
            ], dtype=object),
        }
        return {"resumo": resumo, "tabelas": {nome: self.guardar(nome, dados) for nome, dados in tabelas.items()}}

    def filter_data(self, parametros):
        dados = self.tabela(parametros.tabela)
        for criterio in parametros.criterios:
            coluna = self.colunas(dados, [criterio.coluna])[0]
            if criterio.operador not in ("vazio", "preenchido") and criterio.valor is None:
                raise ErroOperacao("O operador selecionado exige um valor.")
            if criterio.operador == "entre" and criterio.ate is None:
                raise ErroOperacao("O operador entre exige os dois limites.")
            dados = dados.loc[dados[coluna].map(lambda valor: atende(valor, criterio)).astype(bool)]
        return self.guardar("filtro", dados)

    def group_data(self, parametros):
        dados = self.tabela(parametros.tabela)
        colunas = self.colunas(dados, parametros.colunas)
        nomes = [a.nome for a in parametros.agregacoes]
        if any(not n.strip() for n in nomes) or len(set(colunas + nomes)) != len(colunas + nomes):
            raise ErroOperacao("Defina nomes de agregação preenchidos e distintos das colunas.")
        grupos = dados.groupby(colunas, dropna=False, sort=False)
        series = []
        for agregacao in parametros.agregacoes:
            op, nome = agregacao.operacao, agregacao.nome
            if op == "contagem" and agregacao.coluna is None:
                series.append(grupos.size().rename(nome))
                continue
            if agregacao.coluna is None:
                raise ErroOperacao("A operação selecionada exige uma coluna.")
            coluna = self.colunas(dados, [agregacao.coluna])[0]
            if op != "contagem" and any(not isinstance(v, Real) or isinstance(v, bool)
                                       for v in dados[coluna].dropna()):
                raise ErroOperacao("Selecione uma coluna numérica para esta operação.")
            operacoes = {"contagem": "count", "media": "mean", "minimo": "min", "maximo": "max"}
            valores = grupos[coluna]
            serie = valores.sum(min_count=1) if op == "soma" else valores.agg(operacoes[op])
            series.append(serie.rename(nome))
        return self.guardar("grupo", pd.concat(series, axis=1).reset_index())

    def detect_duplicates(self, parametros):
        dados = self.tabela(parametros.tabela)
        colunas = self.colunas(dados, parametros.colunas)
        indice, nulos = indexar(dados, colunas)
        grupos = [pos for pos in indice.values() if len(pos) > 1]
        resultado = self.guardar("duplicidades", dados.iloc[sorted(i for pos in grupos for i in pos)])
        return {**resultado, "chaves_duplicadas": len(grupos), "registros_com_chave_vazia": len(nulos)}

    def export_excel(self, parametros):
        nome = parametros.arquivo
        if not re.fullmatch(r"[\w-][\w .-]{0,95}\.xlsx", nome, re.I):
            raise ErroOperacao("Use um nome simples de arquivo com extensão .xlsx.")
        tabelas = []
        vistos = set()
        for aba in parametros.abas:
            if (not aba.nome.strip() or len(aba.nome) > 31 or aba.nome.startswith("'")
                    or aba.nome.endswith("'") or re.search(r"[\x00-\x1f\\/*?:\[\]]", aba.nome)
                    or aba.nome.casefold() in vistos):
                raise ErroOperacao("Use nomes de abas válidos, únicos e com até 31 caracteres.")
            vistos.add(aba.nome.casefold())
            dados = self.tabela(aba.tabela)
            tabelas.append((aba.nome, dados[self.colunas(dados, aba.colunas)] if aba.colunas else dados))
        if self.saida.is_symlink():
            raise ErroOperacao("O diretório de saída deve ser local ao projeto.")
        self.saida.mkdir(parents=True, exist_ok=True)
        caminho = self.saida / nome
        salvar_excel(caminho, tabelas)
        return {"arquivo": nome, "abas_exportadas": len(tabelas), "registros_por_aba": [len(d) for _, d in tabelas]}
