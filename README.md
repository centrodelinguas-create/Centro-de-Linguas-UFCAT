# Centro de Línguas — Sistema de Gestão

Sistema de gestão desktop para uma escola de idiomas: matrículas, frequência
(de alunos e de professores), pagamentos, cadastros e emissão de contratos.

> Documentação completa de arquitetura e decisões de projeto em [CLAUDE.md](CLAUDE.md).

## Stack

- **Python** + **SQLAlchemy 2.0** sobre **PostgreSQL**
- **Streamlit** como interface
- **bcrypt** para hash de senha
- **python-docx** / **reportlab** para geração de comprovantes e contratos

## Arquitetura

Três camadas, sem exceção:

- `database/` — modelos SQLAlchemy e conexão. Como os dados são guardados.
- `core/` — regras de negócio (matrícula, frequência, pagamento, contratos). Não sabe nada sobre telas.
- `ui/` — telas Streamlit, só chamam funções de `core/`.

## Rodando localmente

1. Instale as dependências:
   ```
   pip install -r requirements.txt
   ```
2. Copie `.env.example` para `.env` e preencha com as credenciais do seu PostgreSQL local.
3. Crie as tabelas:
   ```
   python criar_banco.py
   ```
4. Crie a primeira conta (coordenadora):
   ```
   python criar_admin.py "Seu Nome" login senha
   ```
5. Inicie o sistema:
   ```
   streamlit run main.py
   ```
   Acesse em `http://localhost:8501`.

## Estado do projeto

Roadmap incremental (ver detalhes em [CLAUDE.md](CLAUDE.md#8-roadmap-construir-nesta-ordem)):

- [x] Modelos + conexão PostgreSQL
- [x] CRUD de Aluno
- [x] Cursos, Turmas e Funcionários
- [x] Matrículas
- [x] Frequência
- [x] Pagamentos
- [x] Autenticação e permissões
- [x] Relatórios
- [x] Geração de comprovantes e contratos oficiais a partir da matrícula

## Dados de alunos

Este repositório **não inclui** dados reais de alunos (contratos preenchidos,
CPF, RG, etc.) — essas pastas ficam fora do controle de versão (`.gitignore`).
Apenas os modelos de contrato em branco usados pelo sistema estão versionados.
