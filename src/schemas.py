from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Escalar = str | int | float | bool


class Parametros(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Inspecao(Parametros):
    pass


class Par(Parametros):
    origem: str
    controle: str


class Comparacao(Parametros):
    chaves: list[Par] = Field(min_length=1)
    campos: list[Par] = Field(default_factory=list)
    tolerancia: float = Field(default=0, ge=0)


class Criterio(Parametros):
    coluna: str
    operador: Literal["igual", "diferente", "maior", "maior_igual", "menor",
                      "menor_igual", "contem", "entre", "vazio", "preenchido"]
    valor: Escalar | None = None
    ate: Escalar | None = None


class Filtro(Parametros):
    tabela: str
    criterios: list[Criterio] = Field(min_length=1)


class Agregacao(Parametros):
    operacao: Literal["contagem", "soma", "media", "minimo", "maximo"]
    coluna: str | None = None
    nome: str


class Grupo(Parametros):
    tabela: str
    colunas: list[str] = Field(min_length=1)
    agregacoes: list[Agregacao] = Field(min_length=1)


class Duplicidades(Parametros):
    tabela: str
    colunas: list[str] = Field(min_length=1)


class Aba(Parametros):
    tabela: str
    nome: str
    colunas: list[str] | None = Field(default=None, min_length=1)


class Exportacao(Parametros):
    arquivo: str
    abas: list[Aba] = Field(min_length=1)
