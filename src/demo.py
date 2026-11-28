from .agent import Resultado


def demonstrar(executor, nome):
    operacoes = []

    def executar(ferramenta, argumentos):
        resultado = executor.executar(ferramenta, argumentos)
        operacoes.append((ferramenta, resultado))
        if "erro" in resultado:
            raise ValueError(resultado["erro"])
        return resultado

    try:
        executar("inspect_data", {})
        comparacao = executar("compare_records", {
            "chaves": [{"origem": "Código", "controle": "Código de registro"}],
            "campos": [{"origem": "Valor", "controle": "Valor registrado"}],
            "tolerancia": 0.001,
        })
        tabelas = comparacao["tabelas"]
        grupo = executar("group_data", {
            "tabela": tabelas["faltantes"]["tabela"], "colunas": ["Fornecedor"],
            "agregacoes": [{"operacao": "contagem", "nome": "Pendências"},
                           {"operacao": "soma", "coluna": "Valor", "nome": "Soma de valores"}],
        })
        duplicados = executar("detect_duplicates", {"tabela": "controle", "colunas": ["Código de registro"]})
        executar("export_excel", {"arquivo": nome, "abas": [
            {"tabela": tabelas["resumo"]["tabela"], "nome": "Resumo"},
            {"tabela": tabelas["faltantes"]["tabela"], "nome": "Registros faltantes"},
            {"tabela": tabelas["divergencias"]["tabela"], "nome": "Divergências"},
            {"tabela": duplicados["tabela"], "nome": "Duplicidades"},
            {"tabela": grupo["tabela"], "nome": "Análise por fornecedor"},
        ]})
    except ValueError as erro:
        return Resultado(str(erro), operacoes)
    return Resultado("Demonstração concluída.", operacoes)
