# ReconcileAI

## Sobre o projeto

O ReconcileAI é um agente de inteligência artificial que desenvolvi para auxiliar nas minhas atividades diárias no setor administrativo de uma empresa distribuidora de bebidas.

Durante minha rotina profissional, utilizo diferentes sistemas empresariais e planilhas de controle interno, realizando processos de transferência, cruzamento e conferência de dados para identificar registros faltantes e inconsistências.

O agente foi desenvolvido para automatizar essas atividades, reduzindo a necessidade de operações manuais e facilitando a identificação de pendências. A solução utiliza inteligência artificial integrada a ferramentas de manipulação de dados, permitindo executar tarefas administrativas por meio de comandos em linguagem natural diretamente no terminal.

Por questões de segurança e confidencialidade empresarial, os dados disponibilizados para demonstração são inteiramente fictícios.

## Funcionalidades

| Ferramenta | Operação local |
| --- | --- |
| inspect_data | Lista abas e cabeçalhos, identifica tipos, campos vazios, colunas únicas e possíveis pares de colunas. |
| compare_records | Cruza chaves simples ou compostas e identifica correspondências, faltantes, extras e divergências por campo. |
| filter_data | Aplica critérios combinados por E a campos como fornecedor, placa, período, status e valor. |
| group_data | Agrupa por uma ou mais colunas e calcula contagem, soma, média, mínimo e máximo. |
| detect_duplicates | Identifica todas as linhas com chaves repetidas. |
| export_excel | Grava tabelas selecionadas em um novo Excel com abas, ordem de colunas, filtros e formatação. |

A sessão permite escolher a aba de cada arquivo e enviar novas solicitações sobre as mesmas planilhas. Os resultados intermediários ficam disponíveis em memória até o fechamento do processo.

## Tecnologias e arquitetura

Python, Pandas, OpenPyXL, OpenAI SDK com a API Responses, Pydantic, Python-dotenv, Rich e Pytest. O modelo seleciona as ferramentas a partir da solicitação e dos resultados anteriores. Pydantic valida os argumentos e o Python executa os cruzamentos, filtros e cálculos. A primeira utilização de cada conjunto de chaves requer confirmação no terminal.

~~~mermaid
flowchart TD
    A[Solicitação no terminal] --> B[API Responses recebe contexto e ferramentas]
    B --> C{Modelo pediu uma ferramenta?}
    C -->|Não| H[Exibir resultado e aguardar próxima solicitação]
    C -->|Sim| D{Limite de chamadas atingido?}
    D -->|Sim| H
    D -->|Não| E[Validar argumentos com Pydantic]
    E -->|Válidos| F[Executar ferramenta Python local]
    E -->|Inválidos| G[Preparar retorno seguro]
    F --> G
    G --> B
~~~

~~~text
ReconcileAI/
├── data/                     # Planilhas fictícias de origem e controle
├── output/                   # Arquivos Excel gerados
├── scripts/
│   └── generate_sample_data.py
├── src/
│   ├── agent.py              # Loop da API Responses e execução validada
│   ├── config.py             # Configuração por variáveis de ambiente
│   ├── demo.py               # Demonstração com fluxo determinístico
│   ├── schemas.py            # Parâmetros das ferramentas
│   ├── spreadsheet.py        # Leitura e gravação Excel
│   ├── tools.py              # Operações de conciliação
│   └── utils.py
├── tests/
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
~~~

## Instalação no Fedora

Execute a partir do diretório do projeto com Python 3.10 ou superior.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
~~~

## Configuração da API

~~~bash
cp .env.example .env
~~~

Preencha OPENAI_API_KEY com a sua chave e OPENAI_MODEL com o identificador de um modelo habilitado para chamar funções na API Responses. MAX_TOOL_CALLS controla o número de chamadas por solicitação, incluindo pedidos inválidos. O padrão é 15. O arquivo .env está no .gitignore.

~~~bash
python main.py
~~~

Informe os caminhos das duas planilhas. Se houver mais de uma aba, selecione-a pelo número. Digite a solicitação e confirme as chaves propostas quando houver cruzamento. Digite sair ou pressione Ctrl+C para encerrar.

### Exemplos de solicitações

- Identifique os registros faltantes no controle usando Código e Código de registro. Conte as pendências por fornecedor e exporte a lista e o agrupamento.
- Compare Valor da origem com Valor registrado do controle usando tolerância de 0,01. Exporte as divergências.
- Filtre os registros da origem com status Pendente entre 2026-02-01 e 2026-02-28. Exporte Código, Fornecedor e Valor nessa ordem.
- Identifique duplicidades no controle usando Código de registro e OS como chave composta.

## Demonstração e testes

O modo de demonstração é determinístico, funciona sem API e não utiliza um agente de inteligência artificial. Ele inspeciona as planilhas fictícias, cruza por código, compara valores, agrupa pendências por fornecedor, identifica duplicatas e exporta o resultado.

~~~bash
python main.py --demo
python main.py --demo --arquivo-demo outra_demonstracao.xlsx
python -m pytest -q
~~~

Os testes simulam a API e dispensam chave ou cobrança. Para gerar novas cópias com a mesma semente, escolha um diretório sem arquivos sistema.xlsx e controle.xlsx.

~~~bash
python scripts/generate_sample_data.py --diretorio data/copias
~~~

## Segurança e privacidade

- As planilhas originais são abertas para leitura. As funções operam sobre tabelas locais da sessão e exportam arquivos novos dentro de output.
- A API recebe a solicitação digitada e metadados como rótulos conhecidos, tipos, contagens e referências de tabelas. Cabeçalhos fora da lista de rótulos comuns recebem identificadores como coluna_1. Valores das células, agrupamentos por valores, nomes das abas e caminhos de origem permanecem locais. Use os identificadores exibidos no terminal e evite incluir dados confidenciais na solicitação.
- Textos das células são tratados como dados. A exportação grava textos com tipo explícito, incluindo valores que começam com caracteres de fórmulas. A criação exclusiva impede a sobrescrita.
- O agente só pode chamar as seis ferramentas registradas. Argumentos, colunas, referências de tabelas e nomes de arquivos são validados.

## Limitações

- A entrada é .xlsx com cabeçalhos únicos e preenchidos na primeira linha da aba escolhida. Fórmulas são lidas pelo valor em cache do Excel, quando disponível.
- Zeros à esquerda são preservados em células de texto e em máscaras inteiras simples como 000000. Outros formatos personalizados de identificador podem demandar conversão prévia para texto.
- O cruzamento exige correspondência exata das chaves após remover espaços externos de texto. A identificação de colunas equivalentes é heurística. Chaves incompletas ou repetidas ficam separadas do cruzamento principal. O percentual usa todos os registros da origem como denominador.
- Para divergências, a tolerância é absoluta e se aplica a campos numéricos. Filtros de datas usam data ISO e funcionam em células Excel tipadas como datas. A sessão mantém as tabelas em memória.
- O modo com agente exige rede e acesso a um modelo habilitado na API, sujeito aos custos da conta.

## Autor e licença

João Guilherme da Silva. Licença MIT. [Texto da licença](LICENSE)
