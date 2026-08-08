import os
import sys
import time
import socket
import asyncio
import requests
from dotenv import load_dotenv

from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

# Configura encoding de saída para evitar crash com emojis no console do Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def garantir_instancia_unica(port: int = 47891):
    """
    Garante que apenas UMA única instância do bot do Telegram rode na máquina por vez.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", port))
        return sock
    except socket.error:
        print(f"[BOT LOCK] Outra instância do bot já está rodando (Porta {port}). Encerrando duplicata.")
        sys.exit(0)


# Adiciona o diretório raiz ao PYTHONPATH
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

ENV_FILE = os.path.join(BASE_DIR, ".env")
if os.path.exists(ENV_FILE):
    load_dotenv(dotenv_path=ENV_FILE)
else:
    load_dotenv()

from modules.database import inicializar_supabase
import main

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "")).strip()

# Estados do Fluxo do Perfil Dinâmico (ConversationHandler)
(
    NOME, CONTATO, RESUMO,
    EXP_PERGUNTA, EXP_DADOS,
    CERTIFICADO,
    PROJ_PERGUNTA, PROJ_TITULO, PROJ_TOPICOS,
    FORMACAO_PERGUNTA, FORMACAO_DADOS,
    HABILIDADES, IDIOMAS, SOFT_SKILLS
) = range(14)


# FUNÇÕES DE CONSULTA E STATUS EXISTENTES

def consultar_uso_serpapi() -> dict:
    """Consulta os dados reais de uso da API SerpAPI."""
    api_key = os.getenv("SERPAPI_KEY")
    if not api_key:
        return {}
    try:
        url = f"https://serpapi.com/account?api_key={api_key}"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "usadas": data.get("this_month_usage", 0),
                "restantes": data.get("total_searches_left", 0),
                "limite": data.get("searches_per_month", 250),
                "renovacao": data.get("plan_renewal_date", "N/A")
            }
    except Exception as e:
        print(f"[ERRO SERPAPI ACCOUNT] {e}")
    return {}


async def comando_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gera o relatório de status consultando o Supabase e a API do SerpAPI ao vivo."""
    if str(update.effective_chat.id) != TELEGRAM_CHAT_ID:
        return

    supabase = inicializar_supabase()
    if not supabase:
        await update.message.reply_text("⚠️ <b>Erro:</b> Supabase não configurado ou indisponível.", parse_mode="HTML")
        return

    try:
        res_proc = supabase.table("vagas_processadas").select("id, status_candidatura", count="exact").execute()
        total_proc = res_proc.count if res_proc.count is not None else len(res_proc.data or [])

        res_vagas = supabase.table("vagas").select("id", count="exact").execute()
        total_qual = res_vagas.count if res_vagas.count is not None else len(res_vagas.data or [])

        auto_applies = sum(1 for item in (res_proc.data or []) if item.get("status_candidatura") == "candidatado_auto")

        info_serp = consultar_uso_serpapi()
        usadas = info_serp.get("usadas", "N/A")
        restantes = info_serp.get("restantes", "N/A")
        limite = info_serp.get("limite", 250)
        renovacao = info_serp.get("renovacao", "N/A")

        mensagem = f"""📊 <b>[STATUS DO AGENTE DE VAGAS]</b>

🔍 <b>Vagas Analisadas:</b> {total_proc}
🎯 <b>Vagas Qualificadas (Match >= 80%):</b> {total_qual}
🤖 <b>Auto-Applies Efetuados:</b> {auto_applies}

💳 <b>[COTA SERPAPI AO VIVO]</b>
• <b>Pesquisas Usadas Este Mês:</b> {usadas} / {limite}
• <b>Pesquisas Restantes:</b> {restantes}
• <b>Data de Renovação:</b> {renovacao}

🟢 <i>O robô está configurado para execuções automatizadas via CI/CD.</i>"""
        await update.message.reply_text(mensagem, parse_mode="HTML")
    except Exception as e:
        await update.message.reply_text(f"⚠️ <b>Erro ao obter status:</b> {e}", parse_mode="HTML")


BUSCA_EM_ANDAMENTO = False


async def comando_buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Executa a busca de vagas em tempo real e notifica o Telegram."""
    global BUSCA_EM_ANDAMENTO
    chat_id = str(update.effective_chat.id)
    if chat_id != TELEGRAM_CHAT_ID:
        return

    if BUSCA_EM_ANDAMENTO:
        await update.message.reply_text("⏳ <b>[BUSCA EM ANDAMENTO]</b> O robô já está varrendo a web neste momento. Aguarde a conclusão da rodada atual!", parse_mode="HTML")
        return

    BUSCA_EM_ANDAMENTO = True
    await update.message.reply_text("⚡ <b>[BUSCA INICIADA]</b> Varrendo a web por novas vagas agora... Aguarde alguns instantes!", parse_mode="HTML")

    try:
        # Executa main em thread para não travar o loop de eventos async do bot
        await asyncio.to_thread(main.main)
        await update.message.reply_text("✅ <b>[BUSCA CONCLUÍDA]</b> Varredura finalizada com sucesso! Se houverem novas vagas qualificadas, elas já foram enviadas.", parse_mode="HTML")
    except Exception as e:
        await update.message.reply_text(f"❌ <b>[ERRO NA BUSCA]</b> Falha ao executar varredura: {e}", parse_mode="HTML")
    finally:
        BUSCA_EM_ANDAMENTO = False


async def comando_relatorio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gera o resumo diário de desempenho (Daily Digest)."""
    if str(update.effective_chat.id) != TELEGRAM_CHAT_ID:
        return

    from datetime import datetime, timezone, timedelta
    fuso_brt = timezone(timedelta(hours=-3))
    agora_brt = datetime.now(fuso_brt)
    data_brt_str = agora_brt.strftime("%d/%m/%Y às %H:%M")

    inicio_dia_brt = agora_brt.replace(hour=0, minute=0, second=0, microsecond=0)
    inicio_utc_str = inicio_dia_brt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    total_proc_hoje = 0
    qualificadas_hoje = 0
    auto_applies_hoje = 0
    fonte_dados = "Supabase 🟢"

    supabase = inicializar_supabase()
    if supabase:
        try:
            res_proc = supabase.table("vagas_processadas").select("id, status_candidatura, created_at").gte("created_at", inicio_utc_str).execute()
            proc_hoje = res_proc.data or []
            total_proc_hoje = len(proc_hoje)
            auto_applies_hoje = sum(1 for item in proc_hoje if item.get("status_candidatura") == "candidatado_auto")

            res_vagas = supabase.table("vagas").select("id, created_at").gte("created_at", inicio_utc_str).execute()
            qualificadas_hoje = len(res_vagas.data or [])
        except Exception as e:
            print(f"[AVISO RELATORIO] Erro ao consultar Supabase: {e}")
            supabase = None

    if not supabase:
        fonte_dados = "Base Local 🟠"
        local_file = "vagas_processadas.json"
        if os.path.exists(local_file):
            try:
                import json
                with open(local_file, "r", encoding="utf-8") as f:
                    local_data = json.load(f)
                    total_proc_hoje = len(local_data)
                    qualificadas_hoje = sum(1 for item in local_data if item.get("match_score", 0) >= 80)
            except Exception:
                pass

    info_serp = consultar_uso_serpapi()
    usadas = info_serp.get("usadas", "N/A")
    limite = info_serp.get("limite", 250)

    mensagem = f"""⚡ <b>[RELATÓRIO SOB DEMANDA - /relatorio]</b>
📅 <b>Emitido em:</b> {data_brt_str} (<i>{fonte_dados}</i>)

🔍 <b>Vagas Analisadas Hoje:</b> {total_proc_hoje}
🎯 <b>Vagas Qualificadas Hoje (Match >= 80%):</b> {qualificadas_hoje}
🤖 <b>Candidaturas Automáticas (Auto-Applies):</b> {auto_applies_hoje}

💳 <b>[COTA SERPAPI AO VIVO]</b>
• <b>Pesquisas Usadas Este Mês:</b> {usadas} / {limite}

💡 <i>Relatório gerado instantaneamente via Telegram.</i>"""

    await update.message.reply_text(mensagem, parse_mode="HTML")


async def comando_ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Exibe o menu com todos os comandos disponíveis."""
    if str(update.effective_chat.id) != TELEGRAM_CHAT_ID:
        return

    ajuda_texto = """🤖 <b>[MENU DO AGENTE DE VAGAS AGENT007]</b>

Comandos disponíveis:
📝 /cadastrar_perfil - Inicia o assistente para cadastrar/atualizar seu perfil profissional dinâmico.
❌ /excluir_perfil - Exclui um perfil do banco de dados.
📊 /status - Exibe estatísticas de vagas e cota ao vivo da SerpAPI.
📅 /relatorio - Exibe o resumo de desempenho do dia de hoje (Daily Digest).
⚡ /buscar - Dispara uma busca de vagas imediatamente na web.
❓ /ajuda - Exibe este menu de ajuda."""
    await update.message.reply_text(ajuda_texto, parse_mode="HTML")


# FLUXO DO PERFIL DINÂMICO (v1.1)

async def iniciar_cadastro_perfil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Inicia o cadastro do perfil profissional do usuário."""
    if str(update.effective_chat.id) != TELEGRAM_CHAT_ID:
        return ConversationHandler.END

    context.user_data["perfil"] = {
        "experiencias": [],
        "certificacoes": [],
        "projetos_tecnicos": [],
        "formacao": [],
        "habilidades_tecnicas": {},
        "idiomas_str": "",
        "soft_skills": []
    }
    await update.message.reply_text(
        "📝 <b>[CADASTRO DE PERFIL PROFISSIONAL v1.1]</b>\n\n"
        "Vamos estruturar seu perfil dinâmico no Supabase!\n\n"
        "1️⃣ Digite seu <b>Nome Completo</b>:",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove()
    )
    return NOME


async def receber_nome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["nome"] = update.message.text.strip()
    await update.message.reply_text(
        "2️⃣ Informe seus dados de contato no formato exato:\n"
        "<code>Cidade, Estado | (00) 90000-0000 | email@exemplo.com</code>",
        parse_mode="HTML"
    )
    return CONTATO


async def receber_contato(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["contato_str"] = update.message.text.strip()
    await update.message.reply_text(
        "3️⃣ Envie o seu <b>Resumo Profissional</b> (um parágrafo conciso destacando sua atuação principal):",
        parse_mode="HTML"
    )
    return RESUMO


async def receber_resumo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["resumo_profissional"] = update.message.text.strip()
    reply_keyboard = [["Sim", "Não"]]
    await update.message.reply_text(
        "4️⃣ Deseja adicionar uma <b>Experiência Profissional</b>?",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return EXP_PERGUNTA


async def exp_pergunta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.lower() == "sim":
        await update.message.reply_text(
            "Envie a Experiência Profissional no formato:\n"
            "<code>Empresa - Cargo | Mês/Ano - Mês/Ano | Descrição breve das atividades...</code>",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return EXP_DADOS
    else:
        await update.message.reply_text(
            "5️⃣ Envie suas <b>Certificações</b> separadas por vírgula (ou digite 'Pular'):\n"
            "Exemplo: <i>AWS Cloud Practitioner (CLF-C02), HashiCorp Terraform Associate</i>",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return CERTIFICADO


async def receber_exp_dados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["experiencias"].append(update.message.text.strip())
    reply_keyboard = [["Sim", "Não"]]
    await update.message.reply_text(
        "Deseja adicionar mais uma Experiência Profissional?",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return EXP_PERGUNTA


async def receber_certificacoes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text.strip()
    if texto.lower() != "pular":
        context.user_data["perfil"]["certificacoes"] = [c.strip() for c in texto.split(",") if c.strip()]

    reply_keyboard = [["Sim", "Não"]]
    await update.message.reply_text(
        "6️⃣ Deseja adicionar um <b>Projeto Técnico Destacado</b>?",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return PROJ_PERGUNTA


async def proj_pergunta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.lower() == "sim":
        await update.message.reply_text(
            "Digite o <b>Título do Projeto</b> (ex: <i>Sistema Resiliente de Ingestão (AWS)</i>):",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return PROJ_TITULO
    else:
        reply_keyboard = [["Sim", "Não"]]
        await update.message.reply_text(
            "7️⃣ Deseja adicionar uma <b>Formação Acadêmica</b>?",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
        )
        return FORMACAO_PERGUNTA


async def receber_proj_titulo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["temp_proj_titulo"] = update.message.text.strip()
    await update.message.reply_text(
        "Envie os <b>Tópicos/Atividades do Projeto</b> separados por ponto e vírgula (<code>;</code>):\n"
        "Exemplo: <i>Desacoplei processamento via SQS; Provisionei 100% IaC com Terraform; Criei dashboards Grafana</i>",
        parse_mode="HTML"
    )
    return PROJ_TOPICOS


async def receber_proj_topicos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    topicos = [t.strip() for t in update.message.text.split(";") if t.strip()]
    context.user_data["perfil"]["projetos_tecnicos"].append({
        "titulo": context.user_data["temp_proj_titulo"],
        "topicos": topicos
    })
    reply_keyboard = [["Sim", "Não"]]
    await update.message.reply_text(
        "Deseja adicionar mais um Projeto Técnico?",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return PROJ_PERGUNTA


async def formacao_pergunta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.lower() == "sim":
        await update.message.reply_text(
            "Envie a Formação Acadêmica no formato:\n"
            "<code>Curso - Instituição | Jan 2026 - Jan 2029 (Em curso)</code>",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return FORMACAO_DADOS
    else:
        await update.message.reply_text(
            "8️⃣ Envie suas <b>Habilidades Técnicas</b> divididas por categorias usando o formato:\n"
            "<code>IaC & Nuvem: AWS, GCP, Terraform; Containers: Docker, Kubernetes; Observabilidade: Prometheus, Grafana</code>",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return HABILIDADES


async def receber_formacao_dados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["formacao"].append(update.message.text.strip())
    reply_keyboard = [["Sim", "Não"]]
    await update.message.reply_text(
        "Deseja adicionar mais uma Formação Acadêmica?",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return FORMACAO_PERGUNTA


async def receber_habilidades(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text.strip()
    grupos = texto.split(";")
    hab_dict = {}
    for g in grupos:
        if ":" in g:
            cat, items = g.split(":", 1)
            hab_dict[cat.strip()] = [i.strip() for i in items.split(",") if i.strip()]
    context.user_data["perfil"]["habilidades_tecnicas"] = hab_dict

    await update.message.reply_text(
        "9️⃣ Envie seus <b>Idiomas e Níveis</b>:\n"
        "Exemplo: <code>Inglês (Avançado) | Espanhol (Intermediário) | Português (Nativo)</code>",
        parse_mode="HTML"
    )
    return IDIOMAS


async def receber_idiomas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["perfil"]["idiomas_str"] = update.message.text.strip()
    await update.message.reply_text(
        "🔟 Envie suas <b>Competências Comportamentais (Soft Skills)</b> separadas por vírgula:\n"
        "Exemplo: <i>Empatia, Comunicação Clara, Trabalho em Equipe, Liderança, Resiliência</i>",
        parse_mode="HTML"
    )
    return SOFT_SKILLS


async def receber_soft_skills(update: Update, context: ContextTypes.DEFAULT_TYPE):
    skills = [s.strip() for s in update.message.text.split(",") if s.strip()]
    context.user_data["perfil"]["soft_skills"] = skills

    chat_id = str(update.effective_chat.id)
    perfil_final = context.user_data["perfil"]

    supabase = inicializar_supabase()
    if supabase:
        try:
            supabase.table("perfil_usuario").upsert({
                "telegram_chat_id": chat_id,
                "dados_perfil": perfil_final
            }, on_conflict="telegram_chat_id").execute()

            await update.message.reply_text(
                "✅ <b>[PERFIL ATUALIZADO COM SUCESSO!]</b>\n\n"
                "Seus dados foram salvos dinamicamente no Supabase. O agente utilizará essas informações para otimizar currículos e aplicar para vagas sem depender de arquivos locais!",
                parse_mode="HTML"
            )
        except Exception as e:
            await update.message.reply_text(f"❌ <b>Erro ao salvar perfil no Supabase:</b> {e}", parse_mode="HTML")
    else:
        await update.message.reply_text("⚠️ Supabase indisponível. Não foi possível salvar o perfil.", parse_mode="HTML")

    return ConversationHandler.END


async def cancelar_cadastro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Cadastro de perfil cancelado.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

async def comando_excluir_perfil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    if chat_id != TELEGRAM_CHAT_ID:
        return

    supabase = inicializar_supabase()
    if supabase:
        try:
            supabase.table("perfil_usuario").delete().eq("telegram_chat_id", chat_id).execute()
            await update.message.reply_text("🗑️ <b>Seu perfil foi removido com sucesso do Supabase!</b>", parse_mode="HTML")
        except Exception as e:
            await update.message.reply_text(f"❌ Erro ao excluir perfil: {e}", parse_mode="HTML")

# EXECUÇÃO DO BOT PRINCIPAL

def escutar_comandos():
    """Inicia o bot do Telegram usando python-telegram-bot."""
    garantir_instancia_unica()

    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("[BOT TELEGRAM] TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID não definidos.")
        return

    print("🤖 [BOT TELEGRAM INTERATIVO v1.1] Escutando comandos... (Pressione Ctrl+C para parar)")

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Configuração do ConversationHandler para o Perfil Dinâmico
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("cadastrar_perfil", iniciar_cadastro_perfil)],
        states={
            NOME: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_nome)],
            CONTATO: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_contato)],
            RESUMO: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_resumo)],
            EXP_PERGUNTA: [MessageHandler(filters.TEXT & ~filters.COMMAND, exp_pergunta)],
            EXP_DADOS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_exp_dados)],
            CERTIFICADO: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_certificacoes)],
            PROJ_PERGUNTA: [MessageHandler(filters.TEXT & ~filters.COMMAND, proj_pergunta)],
            PROJ_TITULO: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_proj_titulo)],
            PROJ_TOPICOS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_proj_topicos)],
            FORMACAO_PERGUNTA: [MessageHandler(filters.TEXT & ~filters.COMMAND, formacao_pergunta)],
            FORMACAO_DADOS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_formacao_dados)],
            HABILIDADES: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_habilidades)],
            IDIOMAS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_idiomas)],
            SOFT_SKILLS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receber_soft_skills)],
        },
        fallbacks=[CommandHandler("cancelar", cancelar_cadastro)],
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("start", comando_ajuda))
    app.add_handler(CommandHandler("ajuda", comando_ajuda))
    app.add_handler(CommandHandler("help", comando_ajuda))
    app.add_handler(CommandHandler("status", comando_status))
    app.add_handler(CommandHandler("relatorio", comando_relatorio))
    app.add_handler(CommandHandler("buscar", comando_buscar))
    app.add_handler(CommandHandler("excluir_perfil", comando_excluir_perfil))

    app.run_polling()


def enviar_mensagem_telegram(chat_id: str, texto: str) -> bool:
    """Envia uma mensagem síncrona via HTTP API do Telegram."""
    if not TELEGRAM_TOKEN or not chat_id:
        print("[TELEGRAM] TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID não configurados.")
        return False
    
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML"
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"[ERRO ENVIAR TELEGRAM] {e}")
        return False


def gerar_relatorio_diario_telegram(automatico: bool = True) -> str:
    """Gera a string formatada do relatório diário (Daily Digest)."""
    from datetime import datetime, timezone, timedelta
    fuso_brt = timezone(timedelta(hours=-3))
    agora_brt = datetime.now(fuso_brt)
    data_brt_str = agora_brt.strftime("%d/%m/%Y às %H:%M")

    inicio_dia_brt = agora_brt.replace(hour=0, minute=0, second=0, microsecond=0)
    inicio_utc_str = inicio_dia_brt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    total_proc_hoje = 0
    qualificadas_hoje = 0
    auto_applies_hoje = 0
    fonte_dados = "Supabase 🟢"

    supabase = inicializar_supabase()
    if supabase:
        try:
            res_proc = supabase.table("vagas_processadas").select("id, status_candidatura, created_at").gte("created_at", inicio_utc_str).execute()
            proc_hoje = res_proc.data or []
            total_proc_hoje = len(proc_hoje)
            auto_applies_hoje = sum(1 for item in proc_hoje if item.get("status_candidatura") == "candidatado_auto")

            res_vagas = supabase.table("vagas").select("id, created_at").gte("created_at", inicio_utc_str).execute()
            qualificadas_hoje = len(res_vagas.data or [])
        except Exception as e:
            print(f"[AVISO RELATORIO] Erro ao consultar Supabase: {e}")
            supabase = None

    if not supabase:
        fonte_dados = "Base Local 🟠"
        local_file = "vagas_processadas.json"
        if os.path.exists(local_file):
            try:
                import json
                with open(local_file, "r", encoding="utf-8") as f:
                    local_data = json.load(f)
                    total_proc_hoje = len(local_data)
                    qualificadas_hoje = sum(1 for item in local_data if item.get("match_score", 0) >= 80)
            except Exception:
                pass

    info_serp = consultar_uso_serpapi()
    usadas = info_serp.get("usadas", "N/A")
    limite = info_serp.get("limite", 250)

    titulo = "🤖 <b>[DAILY DIGEST AUTOMÁTICO]</b>" if automatico else "⚡ <b>[RELATÓRIO SOB DEMANDA]</b>"

    return f"""{titulo}
📅 <b>Emitido em:</b> {data_brt_str} (<i>{fonte_dados}</i>)

🔍 <b>Vagas Analisadas Hoje:</b> {total_proc_hoje}
🎯 <b>Vagas Qualificadas Hoje (Match >= 80%):</b> {qualificadas_hoje}
🤖 <b>Candidaturas Automáticas (Auto-Applies):</b> {auto_applies_hoje}

💳 <b>[COTA SERPAPI AO VIVO]</b>
• <b>Pesquisas Usadas Este Mês:</b> {usadas} / {limite}"""

if __name__ == "__main__":
    escutar_comandos()