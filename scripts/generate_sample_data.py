"""Gera as duas planilhas fictícias com uma semente fixa."""
import argparse
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# Permite executar o arquivo diretamente a partir do terminal.
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from src.spreadsheet import salvar_excel


def gerar(destino):
    origem = destino / "sistema.xlsx"
    controle = destino / "controle.xlsx"
    if origem.exists() or controle.exists():
        raise FileExistsError("Escolha um diretório sem sistema.xlsx e controle.xlsx.")
    destino.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026)
    campos = ["Código", "Ordem de serviço", "Placa", "Fornecedor", "Descrição", "Data", "Valor", "Status"]
    equivalentes = ["Código de registro", "OS", "Placa", "Prestador", "Descrição", "Data de lançamento",
                    "Valor registrado", "Situação"]
    faltantes = set(rng.sample(range(1, 501), 40))
    restantes = sorted(set(range(1, 501)) - faltantes)
    divergentes = set(rng.sample(restantes, 12))
    duplicados = set(rng.sample(sorted(set(restantes) - divergentes), 5))
    sistema, interno = [], []
    for i in range(1, 501):
        linha = [
            f"{i:06d}", f"OS-{i:05d}", f"ZZZ{(i % 10000):04d}", f"Fornecedor Fictício {rng.randrange(1, 9):02d}",
            rng.choice(["Revisão", "Manutenção", "Inspeção"]), datetime(2026, 1, 1) + timedelta(days=rng.randrange(180)),
            rng.randrange(3500, 250000) / 100, rng.choice(["Pendente", "Concluído", "Em andamento"]),
        ]
        sistema.append(linha)
        if i in faltantes:
            continue
        registro = linha.copy()
        if i in divergentes:
            registro[6] = round(registro[6] + 25, 2)
        if i % 17 == 0:
            registro[4] = None
        if i % 23 == 0:
            registro[7] = None
        interno.append(registro)
        if i in duplicados:
            interno.append(registro.copy())
    sem_codigo = sistema[0].copy()
    sem_codigo[0] = None
    interno.append(sem_codigo)
    rng.shuffle(interno)
    metadados = pd.DataFrame({"Descrição": ["Dados integralmente fictícios"]})
    salvar_excel(origem, [("Exportação", pd.DataFrame(sistema, columns=campos)), ("Informações", metadados)])
    try:
        salvar_excel(controle, [("Controle", pd.DataFrame(interno, columns=equivalentes)), ("Informações", metadados)])
    except BaseException:
        origem.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diretorio", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    try:
        gerar(args.diretorio)
    except OSError as erro:
        parser.exit(1, f"{erro}\n")
    print(f"Planilhas fictícias geradas em {args.diretorio}")


if __name__ == "__main__":
    main()
