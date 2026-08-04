# Centro de Línguas — Sistema de Gestão

> Documento de especificação e contexto do projeto.
> Esta é a **fonte da verdade**: qualquer agente de IA (Claude Code, Antigravity, etc.)
> deve ler este arquivo antes de gerar ou modificar código.
> Mantenha-o atualizado conforme decisões mudarem.

---

## 1. Visão geral

Sistema de gestão para uma escola de idiomas chamada **Centro de Línguas**.

- **Plataforma:** aplicação **desktop**, rodando **localmente** (sem servidor/nuvem por enquanto).
- **Objetivo:** controlar matrículas, frequência (de alunos e de professores), pagamentos e cadastros.
- **Usuários do sistema (com login):** coordenadora, secretários e professores.
- **Alunos NÃO têm acesso ao sistema** nesta fase — são apenas registros manipulados pelos funcionários. (Acesso de aluno pode ser adicionado no futuro sem retrabalho de modelagem.)

---

## 2. Stack tecnológico

| Camada | Tecnologia | Observação |
|---|---|---|
| Linguagem | **Python** | Linguagem principal |
| Banco de dados | **PostgreSQL** | Servidor de banco. Roda localmente na máquina, ou numa máquina central da escola à qual os outros computadores se conectam. |
| Driver do banco | **psycopg** (psycopg3) | DBAPI que o SQLAlchemy usa para falar com o PostgreSQL. Instalar com `pip install "psycopg[binary]"`. |
| Acesso ao banco (ORM) | **SQLAlchemy 2.0** | Modelos como classes Python (estilo `Mapped`/`mapped_column`); troca de banco com mínimo esforço. |
| Configuração | **variáveis de ambiente** (`.env`) | Credenciais do banco ficam FORA do código (via `python-dotenv`). |
| Interface (UI) | **PySide6** (preferido) **ou Streamlit** | PySide6 = desktop profissional; Streamlit = protótipo rápido no navegador local. Decisão em aberto. |
| Hash de senha | **bcrypt** (ou equivalente) | Senhas NUNCA em texto puro. |

**Regra de ouro da modelagem:** continuar usando o SQLAlchemy como camada de abstração (o código não fala SQL direto), e manter as credenciais do banco em variáveis de ambiente, nunca escritas no código.

---

## 3. Arquitetura — três camadas

Separação obrigatória de responsabilidades desde o início:

1. **Banco de dados (`database/`)** — modelos SQLAlchemy e configuração de conexão. Define *como os dados são guardados*.
2. **Lógica de negócio (`core/`)** — funções como `matricular_aluno`, `registrar_pagamento`, `marcar_frequencia`. **Não sabe nada sobre telas.** Define *as regras*.
3. **Interface (`ui/`)** — telas que apenas chamam as funções da camada de negócio. Define *como o usuário interage*.

Benefício: trocar a UI (Streamlit ↔ PySide6) ou o banco (SQLite ↔ PostgreSQL) não quebra o núcleo do sistema.

### Estrutura de pastas

```
centro_de_linguas/
├── database/
│   ├── models.py        # classes: Usuario, Aluno, Curso, Turma, Matricula,
│   │                    #          Pagamento, FrequenciaAluno, FrequenciaProfessor
│   ├── conexao.py       # configuração do SQLAlchemy + PostgreSQL (engine, session, Base)
│   └── __init__.py      # torna 'database' um pacote Python
├── core/
│   ├── matriculas.py    # regras de negócio de matrícula
│   ├── frequencia.py    # regras de frequência (alunos e professores)
│   ├── pagamentos.py    # regras de pagamento
│   ├── cadastros.py     # CRUD de alunos, cursos, turmas, usuários
│   └── auth.py          # login, hash de senha, verificação de papel/permissão
├── ui/
│   └── ...              # telas (PySide6 ou Streamlit)
├── CLAUDE.md            # este documento
├── criar_banco.py       # script que cria as tabelas no PostgreSQL
├── requirements.txt     # dependências do projeto
├── .env.example         # modelo das variáveis de ambiente (versionado)
├── .env                 # credenciais reais do banco (NÃO versionar — colocar no .gitignore)
└── main.py              # ponto de entrada da aplicação
```

---

## 4. Entidades e campos

Cada entidade abaixo é uma tabela do banco. Campos marcados com `PK` = chave primária; `FK` = chave estrangeira.

### Usuário (funcionários com login)
Tabela única para coordenadora, secretário e professor, diferenciados pelo campo `papel`.

| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| nome | str | nome completo |
| cpf | str | |
| email | str | |
| telefone | str | |
| login | str | |
| senha_hash | str | hash (bcrypt), nunca texto puro |
| papel | str | `coordenadora` \| `secretario` \| `professor` |
| ativo | bool | ativo/inativo |
| data_cadastro | date | |

### Aluno (registro, sem login)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| nome | str | |
| cpf | str | |
| nascimento | date | |
| contato | str | telefone/email |
| responsavel | str | se menor de idade |
| endereco | str | |
| data_matricula | date | |
| status | str | `ativo` \| `trancado` \| `concluido` \| `desistente` |

### Curso (o que a escola oferece)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| idioma | str | ex.: Inglês, Espanhol |
| nivel | str | ex.: A1, A2, B1 ou básico/intermediário/avançado |
| carga_horaria | int | horas |
| mensalidade | decimal | valor padrão |

### Turma (oferta concreta de um curso)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| curso_id | int (FK → Curso) | |
| professor_id | int (FK → Usuario) | usuário com papel `professor` |
| dias_horario | str | ex.: "Seg/Qua 19h" |
| sala | str | |
| inicio | date | |
| fim | date | |
| vagas | int | número máximo |

### Matrícula (liga aluno ↔ turma — coração do sistema)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| aluno_id | int (FK → Aluno) | |
| turma_id | int (FK → Turma) | |
| data | date | data da matrícula |
| status | str | `ativa` \| `cancelada` \| `concluida` |
| valor_acordado | decimal | pode diferir da mensalidade padrão (descontos/bolsas) |

### Pagamento (vinculado à matrícula)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| matricula_id | int (FK → Matricula) | |
| referencia | str | mês/competência |
| valor | decimal | |
| vencimento | date | |
| data_pagamento | date | nulo enquanto não pago |
| forma_pagamento | str | |
| status | str | `pago` \| `pendente` \| `atrasado` |

### Frequência de aluno (uma linha por aluno por aula)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| matricula_id | int (FK → Matricula) | |
| data_aula | date | |
| situacao | str | `presente` \| `ausente` \| `justificado` |

### Frequência de professor (uma linha por aula da turma)
| Campo | Tipo | Observação |
|---|---|---|
| id | int (PK) | |
| turma_id | int (FK → Turma) | a turma já define qual professor |
| data_aula | date | |
| situacao | str | `dada` \| `cancelada` |

---

## 5. Relações entre entidades (ERD)

```mermaid
erDiagram
  USUARIO ||--o{ TURMA : leciona
  CURSO ||--o{ TURMA : "oferta de"
  ALUNO ||--o{ MATRICULA : possui
  TURMA ||--o{ MATRICULA : contem
  MATRICULA ||--o{ PAGAMENTO : gera
  MATRICULA ||--o{ FREQUENCIA_ALUNO : registra
  TURMA ||--o{ FREQUENCIA_PROFESSOR : registra
```

Em palavras:
- Um **usuário** (professor) leciona várias **turmas**.
- Um **curso** dá origem a várias **turmas** ao longo do tempo.
- Um **aluno** possui várias **matrículas**.
- Uma **turma** contém várias **matrículas**.
- Uma **matrícula** gera vários **pagamentos** e várias linhas de **frequência de aluno**.
- Uma **turma** gera várias linhas de **frequência de professor**.

Tudo que envolve dinheiro ou presença de aluno pendura na **matrícula**, nunca "solto".

---

## 6. Permissões por papel

✅ = visualizar + criar + editar · 👁 = somente visualizar · — = sem acesso

| Funcionalidade | Coordenadora | Secretário | Professor |
|---|---|---|---|
| Cadastrar/editar funcionários | ✅ | — | — |
| Cadastrar/editar alunos | ✅ | ✅ | — |
| Criar turmas e cursos | ✅ | ✅ | — |
| Fazer matrículas | ✅ | ✅ | — |
| Registrar pagamentos | ✅ | ✅ | — |
| Marcar frequência de alunos | ✅ | 👁 | ✅ (só suas turmas) |
| Registrar frequência de professores | ✅ | ✅ | 👁 (própria) |
| Gerar relatórios | ✅ | 👁 (parcial) | 👁 (suas turmas) |
| Ver dados financeiros gerais | ✅ | ✅ | — |

O professor só enxerga e mexe nas **próprias turmas**. A verificação de permissão deve ficar na camada `core/auth.py`, não espalhada pela UI.

---

## 7. Convenções de código

- Código em **Python**, seguindo PEP 8.
- Nomes de classes, funções e variáveis em **português** (coerente com o domínio: `Aluno`, `matricular_aluno`, `turma_id`).
- Modelos SQLAlchemy em `database/models.py`; usar `declarative_base` (ou `DeclarativeBase`).
- A camada `core/` **não importa nada da UI**. A UI importa de `core/`. Nunca o contrário.
- Senhas: sempre via `core/auth.py` com hash bcrypt. Proibido armazenar ou logar senha em texto puro.
- Datas como `date`/`datetime`; valores monetários como `Decimal` (não `float`).
- Cada regra de negócio é uma função testável na camada `core/`, independente de tela.

---

## 8. Roadmap (construir nesta ordem)

Construir **um MVP incremental** — uma funcionalidade completa de cada vez, ponta a ponta.

1. **[CONCLUÍDO] Modelos de dados + conexão PostgreSQL** — `database/conexao.py`, `database/models.py`, `criar_banco.py`. Tabelas criadas no PostgreSQL 17 local. Python 3.12 instalado.
2. **[CONCLUÍDO] CRUD de Aluno** — `core/cadastros.py` (criar, listar, buscar, atualizar, excluir) + `ui/alunos.py` (Streamlit: lista com filtro/busca, formulário de cadastro, edição e exclusão com confirmação) + `main.py`. Testado e funcionando.
3. **[CONCLUÍDO] Cursos e Turmas** — `core/cadastros.py` (CRUD Curso, Turma, Professor mínimo) + `ui/cursos_turmas.py` (3 abas: Cursos, Turmas, Professores). Correção: `cpf` de Usuario tornado nullable.
4. **[CONCLUÍDO] Matrículas** — `core/matriculas.py` (regras: sem duplicata ativa, cheque de vagas, valor padrão da mensalidade) + `ui/matriculas.py` (lista com filtro/busca, ações Concluir/Cancelar, formulário com busca de aluno reativa).
5. **[EM ANDAMENTO] Frequência** — de alunos e de professores.
5. **Frequência** — de alunos e de professores.
6. **Pagamentos** — geração e baixa de pagamentos por matrícula.
7. **Autenticação e permissões** — login e controle por papel.
8. **Relatórios.**

Não tentar fazer tudo de uma vez. Cada item só começa quando o anterior estiver funcionando.

---

## 9. Estado atual

- [x] Levantamento de entidades e campos
- [x] Tabela de permissões definida
- [x] ERD desenhado
- [x] Arquitetura e stack definidos (banco: **PostgreSQL**)
- [x] Modelos SQLAlchemy + conexão PostgreSQL implementados (`database/`)
- [x] Banco gerado e validado (PostgreSQL 17 local, 7 tabelas criadas)
- [x] CRUD de Aluno — `core/cadastros.py` + `ui/alunos.py` + `main.py`
- [x] Cursos e Turmas — `ui/cursos_turmas.py` (3 abas)
- [x] Matrículas — `core/matriculas.py` + `ui/matriculas.py` ← **concluído**
- [ ] Frequência ← **próximo passo**
- [ ] Matrículas
- [ ] Frequência
- [ ] Pagamentos
- [ ] Autenticação e permissões
- [ ] Relatórios
