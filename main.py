import argparse
import re
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException
from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from src.agent import Agente, Executor
from src.config import ROOT, configuracao
from src.demo import demonstrar
from src.spreadsheet import abas_excel, ler_planilha
from src.tools import Sessao
from src.utils import vazio

console = Console()
INDICADORES = {
    "registros_origem": "Registros na origem",
    "registros_controle": "Registros no controle",
    "correspondentes": "Registros correspondentes",
    "faltantes_no_controle": "Registros faltantes no controle",
    "extras_no_controle": "Registros exclusivos do controle",
    "registros_com_divergencia": "Registros com divergência",
    "campos_divergentes": "Campos divergentes",
    "chaves_duplicadas": "Chaves duplicadas",
    "origem_com_chave_ambigua": "Origem com chave ambígua",
    "controle_com_chave_ambigua": "Controle com chave ambígua",
    "origem_com_chave_vazia": "Origem com chave vazia",
    "controle_com_chave_vazia": "Controle com chave vazia",
    "percentual_correspondencia": "Percentual de correspondência",
}


def texto_seguro(valor, estilo=""):
    return Text(re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", str(valor)), style=estilo)


def imprimir(texto, estilo=None):
    console.print(texto_seguro(texto, estilo or ""))


def selecionar(rotulo):
    caminho = Path(Prompt.ask(rotulo, console=console)).expanduser()
    abas = abas_excel(caminho)
    if len(abas) == 1:
        return ler_planilha(caminho, abas[0])
    for i, aba in enumerate(abas, 1):
        imprimir(f"{i}. {aba}")
    indice = Prompt.ask("Informe o número da aba", choices=[str(i) for i in range(1, len(abas) + 1)],
                        default="1", console=console)
    return ler_planilha(caminho, abas[int(indice) - 1])


def confirmar(pares):
    imprimir("Chave proposta (origem → controle)", "bold")
    for a, b in pares:
        imprimir(f"  {a} → {b}")
    return Confirm.ask("Usar esta chave para cruzar os registros?", default=False, console=console)


def mostrar(resultado, sessao):
    imprimir("\nRESULTADO DO PROCESSAMENTO", "bold")
    for nome, dados in resultado.operacoes:
        if "erro" in dados:
            imprimir(f"{nome} · {dados['erro']}", "yellow")
            continue
        if nome == "inspect_data":
            for lado, planilha in sessao.planilhas.items():
                imprimir(f"{lado.capitalize()} · aba {planilha.aba} de {len(planilha.abas)} · {len(planilha.dados)} registros")
                tabela = Table("Coluna", "Referência", "Tipos", "Vazios", "Chave única")
                for alias, original in sessao.aliases(planilha.dados).items():
                    perfil = dados[lado]["colunas"][alias]
                    tabela.add_row(texto_seguro(original), texto_seguro(alias), ", ".join(perfil["tipos"]) or "—",
                                   str(perfil["vazios"]), "Sim" if perfil["chave_simples_unica"] else "—")
                console.print(tabela)
                imprimir("Abas disponíveis · " + ", ".join(planilha.abas))
            if dados["pares_por_nome"]:
                imprimir("Possíveis pares de colunas")
                for par in dados["pares_por_nome"]:
                    imprimir(f"  {par['origem']} → {par['controle']}")
        elif nome == "compare_records":
            tabela = Table("Indicador", "Resultado")
            for chave, valor in dados["resumo"].items():
                valor = f"{valor:g}%" if chave == "percentual_correspondencia" else str(valor)
                tabela.add_row(INDICADORES[chave], valor)
            console.print(tabela)
        elif nome == "export_excel":
            imprimir(f"Arquivo gerado · output/{dados['arquivo']}")
        else:
            imprimir(f"{nome} · {dados['registros']} registros ({dados['tabela']})")
            if nome == "detect_duplicates":
                imprimir(f"Chaves duplicadas · {dados['chaves_duplicadas']} | Linhas sem chave · {dados['registros_com_chave_vazia']}")
            quadro = sessao.tabela(dados["tabela"])
            if nome in {"filter_data", "group_data"} and not quadro.empty:
                tabela = Table()
                for coluna in quadro.columns:
                    tabela.add_column(header=texto_seguro(coluna))
                for linha in quadro.head(12).itertuples(index=False, name=None):
                    tabela.add_row(*(texto_seguro("—" if vazio(v) else v) for v in linha))
                console.print(tabela)
                if len(quadro) > 12:
                    imprimir("Visualização das primeiras 12 linhas.")
    imprimir(resultado.mensagem)


def main():
    parser = argparse.ArgumentParser(description="ReconcileAI — conciliação de planilhas no terminal")
    parser.add_argument("--demo", action="store_true", help="Executa a demonstração determinística sem IA.")
    parser.add_argument("--arquivo-demo", default="pendencias_demo.xlsx", help="Nome do arquivo Excel da demonstração.")
    args = parser.parse_args()
    imprimir("RECONCILE AI", "bold cyan")
    imprimir("Agente de conciliação de dados empresariais\n")

    try:
        if args.demo:
            imprimir("Demonstração determinística sem agente de inteligência artificial.")
            origem = ler_planilha(ROOT / "data/sistema.xlsx")
            controle = ler_planilha(ROOT / "data/controle.xlsx")
        else:
            from openai import OpenAI

            chave, modelo, limite = configuracao()
            origem = selecionar("Planilha de origem")
            controle = selecionar("Planilha de controle")
        sessao = Sessao(origem, controle, ROOT / "output", (lambda _: True) if args.demo else confirmar)
        imprimir(f"Origem · {origem.caminho.name} / {origem.aba}")
        imprimir(f"Controle · {controle.caminho.name} / {controle.aba}")
        executor = Executor(sessao, lambda nome: imprimir(f"[TOOL] {nome}", "cyan"))
        if args.demo:
            resultado = demonstrar(executor, args.arquivo_demo)
            mostrar(resultado, sessao)
            return int(any("erro" in dados for _, dados in resultado.operacoes))

        for lado, planilha in sessao.planilhas.items():
            for alias, coluna in sessao.aliases(planilha.dados).items():
                if alias != coluna:
                    imprimir(f"Referência em {lado} · {alias} → {coluna}")

        from openai import APIError

        with OpenAI(api_key=chave, timeout=45) as cliente:
            agente = Agente(cliente, modelo, limite, executor)
            imprimir("A solicitação é enviada à API. Evite inserir informações confidenciais.")
            while True:
                solicitacao = Prompt.ask("\nSolicitação (ou sair)", default="sair", console=console).strip()
                if solicitacao.casefold() == "sair":
                    return 0
                if solicitacao:
                    try:
                        mostrar(agente.executar(solicitacao), sessao)
                    except APIError:
                        imprimir("Falha na API OpenAI. Verifique a configuração e a conectividade.", "red")
    except (KeyboardInterrupt, EOFError):
        imprimir("\nSessão encerrada.")
        return 0
    except (ValueError, OSError, BadZipFile, InvalidFileException, KeyError, ParseError) as erro:
        if type(erro) is ValueError:
            imprimir(str(erro), "red")
        else:
            imprimir("Não foi possível abrir ou processar a planilha.", "red")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
