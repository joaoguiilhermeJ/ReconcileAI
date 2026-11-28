import re
import unicodedata

import pandas as pd

# A API recebe somente rótulos conhecidos. Outros cabeçalhos recebem identificadores.
ROTULOS = set("codigo|id|identificador|ordem|ordem de servico|os|placa|fornecedor|descricao|data|valor|status|categoria|situacao|total|documento|nota|nota fiscal|nf|chave|empresa|filial|centro de custo|vencimento|emissao|data de emissao|valor total|quantidade|codigo do fornecedor|codigo do item|codigo interno|codigo de registro|cod registro|prestador|montante|data lancamento|data de lancamento|valor registrado|indicador|resultado|registro origem|registro controle|campo origem|campo controle|valor origem|valor controle".split("|"))


def normalizar(texto):
    ascii_texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", ascii_texto.lower()).strip()


def rotulo_seguro(texto):
    return normalizar(texto) in ROTULOS and bool(re.fullmatch(r"[\w ._-]{1,40}", texto))


class ErroOperacao(ValueError):
    pass


def validar_colunas(dados, colunas):
    if len(set(colunas)) != len(colunas):
        raise ErroOperacao("Selecione colunas distintas.")
    if any(coluna not in dados for coluna in colunas):
        raise ErroOperacao("Uma ou mais colunas não existem na tabela selecionada.")


def vazio(valor):
    return bool(pd.isna(valor))
