# Agente Autônomo de Vagas, Auto-Apply e Otimização de CV (AI-Driven ATS)

Agente autônomo em Python 3.10+ desenvolvido para buscar, filtrar, analisar e aplicar automaticamente para vagas de Tecnologia no Brasil com foco estrito em SRE, DEVOPS, ANALISTA DE INFRAESTRUTURA, CLOUD ENGINEER e PLATFORM ENGINEER (níveis Júnior e Pleno).

A versão **v1.2** expande as fontes de coleta com o **LinkedIn Guest Mode Scraper**, introduz suporte à hospedagem 24/7 na **Oracle Cloud Infrastructure (OCI)** via serviço `systemd` e aumenta a resiliência no parsing e tratamento do perfil dinâmico em todo o pipeline.

O sistema utiliza a API da Groq (llama-3.3-70b-versatile) para calcular o score de aderência ATS (Match %), gerar currículos customizados em PDF via ReportLab, criar dossiês de preparação para entrevista e cartas de apresentação, enviando candidaturas automáticas por e-mail quando identificados e-mails diretos de RH.

---

## Arquitetura do Repositório

```text
agente-vagaas/
├── .github/
│   └── workflows/
│       ├── cron_agente.yml
│       ├── cron_daily_report.yml
│       └── cron_weekly_report.yml
├── modules/
│   ├── __init__.py
│   ├── cover_letter.py
│   ├── database.py
│   ├── dossier.py
│   ├── notifier.py
│   ├── pdf_generator.py
│   ├── scraper.py
│   ├── tailor.py
│   └── telegram_bot.py
├── scratch/
│   ├── test_queries.py
│   └── test_scraper.py
├── .env
├── .gitignore
├── main.py
├── README.md
├── requirements.txt
├── schema_supabase.sql
├── vagas_processadas.json
└── weekly_report.py
```

---

## Novidades e Melhorias da v1.2

- **LinkedIn Guest Scraper**: Coleta direta de vagas públicas no LinkedIn sem necessidade de autenticação por cookies ou credenciais de conta.
- **Hospedagem Continuada 24/7 (OCI)**: Guia completo para provisionamento em VPS Always Free da Oracle Cloud operando via `systemd` (Polling interativo sem necessidade de manter o PC local ligado).
- **Resiliência no Parsing do Perfil Dinâmico**: Otimização nos módulos `tailor.py` e `cover_letter.py` para interpretar dinamicamente campos em formato de `string` bruta ou `dicionário` salvos pelo bot do Telegram.
- **Sanitização Reforçada na IA**: Filtros nativos para impedir alucinações e exclusão automática de ferramentas de dev puro/QA não cadastradas no perfil mestre.

## Principais Funcionalidades
### Cadastro e Gestão Dinâmica de Perfil
- **Interactive Bot Handler (`/cadastrar_perfil`)**: Conduz um assistente passo a passo pelo Telegram para capturar todos os dados do candidato:
  - Dados Pessoais & Contato (`Cidade, Estado | Telefone | E-mail`)
  - Resumo Profissional
  - Experiências Profissionais (com repetição interativa)
  - Certificações
  - Projetos Técnicos Destacados (título e lista de tópicos/conquistas)
  - Formação Acadêmica (com repetição interativa)
  - Habilidades Técnicas agrupadas por categorias (`IaC & Nuvem: AWS, Terraform; Containers: Docker, K8s`)
  - Idiomas e Níveis
  - Competências Comportamentais (Soft Skills)
- **Persistência Centralizada**: Salva todos os dados na tabela `perfil_usuario` do Supabase via `TELEGRAM_CHAT_ID`, servindo como única fonte da verdade para o pipeline.

---

### Gerador de PDF ATS-Friendly Customizável
- **Formatador ATS Otimizado**: Estruturado estritamente segundo as melhores práticas para leitura por robôs de recrutamento (cabeçalho centralizado, títulos de seções em caixa alta, espaçamentos padronizados e bullets limpos).
- **Suporte a Layout Dinâmico**: Permite injeção de configurações visuais (como alteração de cor primária e temas de seção) salvas diretamente no perfil do usuário.

---

### Fonte de Coleta Multi-Canal
1. **Google Jobs (SerpAPI)**: Pesquisas direcionadas por tecnologia (`SRE`, `DevOps`, `Analista de Infraestrutura`, `Cloud Engineer`, `Platform Engineer`). Indexa automaticamente portais como **Gupy**, **Catho**, **Glassdoor**, **LinkedIn**, **WhatJobs**, entre outros.
2. **Programathor**: Scraper direto da seção `/jobs-devops` (**0 consumo de cota**).
3. **Fóruns & Comunidades Dev no GitHub**: Coleta em tempo real via API REST nos principais repositórios de vagas (`DevOps-Brasil/Vagas`, `backend-br/vagas`).
4. **Feeds RSS Tech**: Varredura contínua em feeds de vagas remotas.

---

### Regra de Veracidade Absoluta (Zero Alucinações)
- **Bloqueio Factual**: O gerador de currículos e cartas é limitado estritamente às competências cadastradas no perfil do candidato no Supabase. Ferramentas ou linguagens inexistentes no perfil (ex: *Cypress, Playwright, Selenium, Angular, PHP, COBOL*) são bloqueadas e sanitizadas antes da construção do PDF.

---

### Deep Scraping & Auto-Apply por E-mail
- **Varredura Profunda de Contatos**: Inspeciona a página oficial da vaga em busca de e-mails diretos de recrutadores (`recrutamento@`, `rh@`, `vagas@`).
- **Auto-Apply Automático**: Encontra o e-mail de RH e dispara a candidatura instantaneamente via SMTP (Gmail), anexando o PDF gerado (`CV_[Nome]_[Empresa].pdf`) e notificando o usuário com cópia no Telegram.

---

### Filtros Estritos de Qualificação e Localidade

- **Aprovados**:
  - **Localização**: 100% Remoto (Home Office / Remote em qualquer lugar do Brasil) OU Híbrido/Presencial localizado **estritamente no Estado do Rio de Janeiro (RJ)**.
  - **Cargos**: SRE, DevOps, Analista de Infraestrutura, Cloud Engineer e Platform Engineer (**Júnior, Trainee ou Pleno**).
  - **Candidatura**: 100% Gratuita.
- **Descartados**:
  - **Localização Incompatível**: 100% de descarte de vagas presenciais ou híbridas fora do RJ (ex: São Paulo, Barueri, Alphaville, Belo Horizonte, Curitiba, Porto Alegre, Brasília, etc.).
  - **Sites Pagos / Paywall VIP**: Portais com cobrança *"Seja VIP"* ou cadastro pago (ex: Bebee, TrabalhaES).
  - **Vagas Afirmativas Restritas**: Anúncios exclusivos para públicos específicos aos quais você não pertence (*Elas in Tech*, *Women in Tech*, *Exclusiva PCD*).
  - **Tecnologias Fora do Escopo**: PHP, Mobile / Flutter, C++, Firmware.
  - **Áreas Fora do Escopo**: Suporte Técnico, Helpdesk, Engenharia de Dados, Vendas, Comercial, Marketing, RH.
  - **Senioridade Alta**: Níveis *Sênior, Sr, Lead, Principal, Architect, Especialista*.

---

### Trava de Instância Única, UTF-8 & Proteção de Caminhos no Windows
- **Socket Process Lock (`garantir_instancia_unica`)**: O bot do Telegram utiliza um socket binding na porta `47891` em `modules/telegram_bot.py` que impede a execução de instâncias duplicadas simultâneas. Se um novo processo for aberto, ele encerra automaticamente para evitar mensagens repetidas no Telegram.
- **Proteção UTF-8 (`sys.stdout.reconfigure`)**: Reconfigura o console no Windows para prevenir falhas de `UnicodeEncodeError` com emojis presentes nos títulos das vagas.
- **Higienização e Limite de Caminhos de Arquivo (Windows MAX_PATH)**: Trunca automaticamente nomes sanitizados de empresas e títulos de vagas para um limite seguro (máximo 30/35 caracteres), eliminando completamente erros `OSError: [Errno 22] Invalid argument` no Windows ao salvar PDFs, Dossiês e Cartas de Apresentação.

---

## Hospedagem 24/7 na Oracle Cloud (OCI via `systemd`)

Para manter o bot do Telegram respondendo interativamente a qualquer momento sem depender de seu computador local ligado:

1. **Instale os pacotes no servidor Ubuntu da OCI:**
   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo apt install -y python3 python3-pip python3-venv git
   ```
2. **Clone o repositório e configure o ambiente:**
   ```bash
   git clone [https://github.com/felipe-sre/Agent007-v1.1.git](https://github.com/felipe-sre/Agent007-v1.1.git) agente-vagaas
   cd agente-vagaas
   python3 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. **Crie e configure o arquivo .env:**   
   ```bash
   nano .env
   ```
   Cole suas variáveis de ambiente:
   ```
   GROQ_API_KEY=gsk_sua_chave_groq_aqui
   SUPABASE_URL=[https://seu-projeto.supabase.co](https://seu-projeto.supabase.co)
   SUPABASE_KEY=sua_chave_anon_ou_service_role
   GMAIL_USER=seu_email@gmail.com
   GMAIL_APP_PASSWORD=sua_senha_de_aplicativo_gmail
   NOTIFY_EMAIL=seu_email@gmail.com
   SERPAPI_KEY=sua_chave_serpapi_aqui
   TELEGRAM_BOT_TOKEN=seu_token_bot_telegram
   TELEGRAM_CHAT_ID=seu_chat_id_telegra
   ```
4. **Crie o serviço systemd para inicialização automática:**
   ```bash
   sudo nano /etc/systemd/system/agent007-bot.service
   ```
   Cole o conteúdo abaixo:
   ```Ini, TOML
   [Unit]
   Description=Bot Telegram Agent007 v1.2
   After=network.target

   [Service]
   Type=simple
   User=ubuntu
   WorkingDirectory=/home/ubuntu/agente-vagaas
   ExecStart=/home/ubuntu/agente-vagaas/.venv/bin/python modules/telegram_bot.py
   Restart=always
   RestartSec=10
   Environment=PYTHONUNBUFFERED=1

   [Install]
   WantedBy=multi-user.target
   ```
5. **Inicie e ative o serviço:**
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable agent007-bot
   sudo systemctl start agent007-bot
   ```   

---
## Configuração do Banco de Dados no Supabase

Execute o arquivo **`schema_supabase.sql`** no **SQL Editor** do seu painel Supabase (https://supabase.com/dashboard):

```sql
-- 1. Habilita extensões para UUID
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 2. Tabela de Perfil Dinâmico do Usuário (v1.1/v1.2)
CREATE TABLE IF NOT EXISTS public.perfil_usuario (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    telegram_chat_id TEXT UNIQUE NOT NULL,
    dados_perfil JSONB NOT NULL,
    design_config JSONB DEFAULT '{
        "estilo": "padrao_curriculo",
        "cor_primaria": "#000000",
        "cor_secundaria": "#2B6CB0",
        "fonte": "Helvetica"
    }'::jsonb,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc'::text, NOW()) NOT NULL
);

-- 3. Tabela vagas (Vagas qualificadas com match >= 80%)
CREATE TABLE IF NOT EXISTS public.vagas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    titulo TEXT NOT NULL,
    empresa TEXT,
    link TEXT UNIQUE,
    descricao TEXT,
    match_score INT,
    status TEXT DEFAULT 'QUALIFICADA',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc'::text, NOW()) NOT NULL
);

-- 4. Tabela vagas_processadas (Histórico completo de análise)
CREATE TABLE IF NOT EXISTS public.vagas_processadas (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    titulo_vaga TEXT NOT NULL,
    empresa TEXT,
    link_vaga TEXT,
    match_score INT,
    justificativa TEXT,
    resumo_adaptado TEXT,
    status_candidatura TEXT DEFAULT 'alerta_manual',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc'::text, NOW()) NOT NULL
);

-- 5. Tabela curriculos_gerados
CREATE TABLE IF NOT EXISTS public.curriculos_gerados (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vaga_id UUID REFERENCES public.vagas(id) ON DELETE CASCADE,
    pdf_url TEXT,
    conteudo_json JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc'::text, NOW()) NOT NULL
);

-- 6. Tabela prep_dossies
CREATE TABLE IF NOT EXISTS public.prep_dossies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vaga_id UUID REFERENCES public.vagas(id) ON DELETE CASCADE,
    resumo_empresa TEXT,
    perguntas_sugeridas JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT TIMEZONE('utc'::text, NOW()) NOT NULL
);

-- 7. Hardening de Segurança (RLS Ativado e Permissões Exclusivas)
ALTER TABLE public.perfil_usuario ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vagas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vagas_processadas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.curriculos_gerados ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.prep_dossies ENABLE ROW LEVEL SECURITY;

-- Revoga acessos públicos não autenticados (anon)
REVOKE ALL ON public.perfil_usuario FROM anon;
REVOKE ALL ON public.vagas FROM anon;
REVOKE ALL ON public.vagas_processadas FROM anon;
REVOKE ALL ON public.curriculos_gerados FROM anon;
REVOKE ALL ON public.prep_dossies FROM anon;

-- Concede acesso total apenas para a chave interna de serviço (service_role)
GRANT ALL ON public.perfil_usuario TO service_role;
GRANT ALL ON public.vagas TO service_role;
GRANT ALL ON public.vagas_processadas TO service_role;
GRANT ALL ON public.curriculos_gerados TO service_role;
GRANT ALL ON public.prep_dossies TO service_role;
```


---

## Variáveis de Ambiente (`.env` & GitHub Secrets)

Crie o arquivo `.env` na raiz do projeto (e cadastre as mesmas chaves em **GitHub Settings ➔ Secrets ➔ Actions**):

```env
GROQ_API_KEY=gsk_sua_chave_groq_aqui
SUPABASE_URL=[https://seu-projeto.supabase.co](https://seu-projeto.supabase.co)
SUPABASE_KEY=sua_chave_service_role_aqui
GMAIL_USER=seu_email@gmail.com
GMAIL_APP_PASSWORD=sua_senha_de_aplicativo_gmail
NOTIFY_EMAIL=seu_email@gmail.com
SERPAPI_KEY=sua_chave_serpapi_aqui
TELEGRAM_BOT_TOKEN=seu_token_bot_telegram
TELEGRAM_CHAT_ID=seu_chat_id_telegram
```

---

## Comandos Interativos do Telegram

Interaja com o agente diretamente pelo aplicativo do Telegram (Primeiro **/cadastrar_perfil**, depois **/buscar** por uma vaga):

- **`/start`**: Inicia o diálogo com o agente.

- **`/cadastrar_perfil`**: Inicia o assistente interativo para cadastrar ou atualizar seu perfil profissional dinâmico no Supabase.

- **`/status`**: Exibe estatísticas de vagas do banco e cota ao vivo de pesquisas na SerpAPI.

- **`/relatorio`**: Exibe o resumo de desempenho do dia (Daily Digest).

- **`/buscar`**: Dispara uma varredura completa por novas vagas na web imediatamente.

- **`/ajuda`**: Exibe o menu com todos os comandos disponíveis.

- **`/cancelar`**: Cancela o fluxo de cadastro do perfil a qualquer momento.

---

## Disparos Automáticos Agendados (CI/CD)

| Automação | Cron (UTC) | Horário (BRT) | Descrição |
| :--- | :--- | :--- | :--- |
| **Varredura & Auto-Apply** | `0 14,22 * * *` | 2x ao dia (11:00 e 19:00) | Varre a web, filtra vagas de SRE/DevOps, gera CV/Dossiê/Carta, executa Auto-Apply e notifica no Telegram. |
| **Relatório Diário** | `0 23 * * *` | Diariamente às 20:00 | Envia o Digest Diário automatizado no Telegram. |
| **Relatório Semanal** | `0 12 * * 0` | Todo domingo às 12:00 | Envia o relatório de métricas semanal por E-mail e Telegram. |

---

## Conformidade & Auditoria GRC (Governance, Risk & Compliance)

- **Veracidade Factual Absoluta**: Garantia de zero invenções de competências ou mentiras em currículos, mantendo integridade factual perante o mercado e órgãos reguladores.
- **Sincronização de Fuso Horário**: Todos os relatórios utilizam o Horário de Brasília (BRT / UTC-3), garantindo que as contagens de vagas batam 100% entre a nuvem (GitHub Actions) e o seu Telegram.
- **Proteção contra Injeção HTML**: Aplicação obrigatória de `html.escape` nas entradas web para prevenir erros de parse na API do Telegram.
- **Sanitização de URLs de Banco**: O sistema higieniza URLs e chaves removendo aspas e adicionando `https://` automaticamente.
- **Formatação ATS-Friendly**: PDF gerado sem tabelas complexas ou elementos gráficos que prejudiquem a pontuação em robôs leitores de currículos.

---

## Como Executar Localmente

1. **Clone o repositório:**
   ```bash
   git clone https://github.com/felipe-sre/Agent007-v1.1.git
   cd agente-vagaas
   ```

2. **Crie e ative um ambiente virtual Python:**
   ```bash
   python -m venv .venv
   # PowerShell:
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

3. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Inicie o Bot do Telegram e cadastre seu perfil:**
   ```bash
   python modules/telegram_bot.py
   ```

5. **Execute uma busca completa de vagas:**
   ```bash
   python main.py
   ```