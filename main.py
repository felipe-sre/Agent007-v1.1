import json
import os
import sys
import re
import time
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from modules.scraper import coletar_vagas_todas_fontes, vaga_ainda_ativa, extrair_email_profundo
from modules.tailor import adaptar_curriculo
from modules.pdf_generator import gerar_pdf_curriculo
from modules.dossier import gerar_dossie_vaga
from modules.cover_letter import gerar_arquivo_carta_apresentacao
from modules.database import (
    inicializar_supabase,
    vaga_ja_processada,
    salvar_vaga_base,
    salvar_vaga_processada,
    salvar_curriculo_gerado,
    salvar_dossie_entrevista
)
from modules.notifier import realizar_candidatura_auto_email, enviar_notificacao_vaga

load_dotenv()


def carregar_perfil_dinamico(supabase_client) -> tuple[dict, dict]:
    """Busca o perfil dinâmico e o design cadastrados pelo usuário no Supabase."""
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not chat_id:
        raise ValueError("TELEGRAM_CHAT_ID não definido nas variáveis de ambiente.")
        
    res = supabase_client.table("perfil_usuario").select("*").eq("telegram_chat_id", chat_id).execute()
    if res.data:
        registro = res.data[0]
        return registro["dados_perfil"], registro.get("design_config", {})
    
    raise FileNotFoundError(
        f"Nenhum perfil cadastrado no Supabase para o Chat ID {chat_id}. "
        "Envie /cadastrar_perfil no Telegram primeiro!"
    )


def extrair_email_texto(texto: str) -> str:
    emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', texto)
    return emails[0] if emails else None


def main():
    print("[INÍCIO] Executando Agente de Vagas & Candidatura Autônoma (SRE / DevOps / Infra)...")

    supabase_client = inicializar_supabase()
    
    perfil_base, design_config = carregar_perfil_dinamico(supabase_client)
    cargos_alvo = perfil_base.get("cargos_alvo", [
        "Engenheiro de Confiabilidade de Sistemas (SRE)",
        "Engenheiro DevOps",
        "Analista de Infraestrutura",
        "Cloud Engineer",
        "Platform Engineer"
    ])

    vagas_encontradas = coletar_vagas_todas_fontes(cargos_alvo)

    if not vagas_encontradas:
        print("[INFO] Nenhuma vaga nova nesta rodada.")
        return

    for vaga in vagas_encontradas:
        link = vaga.get("link")
        titulo = vaga.get("titulo")

        if vaga_ja_processada(supabase_client, vaga):
            print(f"[SKIP] Vaga já registrada/candidatada: '{titulo}' ({vaga.get('empresa')}). Pulando...")
            continue

        if link and not vaga_ainda_ativa(link):
            print(f"[SKIP] Vaga ENCERRADA ou Inativa na web: '{titulo}' ({vaga.get('empresa')}). Pulando...")
            salvar_vaga_processada(supabase_client, vaga, {"match_score": 0, "justificativa_match": "Vaga encerrada ou inativa na web"}, status_candidatura="encerrada")
            continue

        print(f"\n[VAGA] Analisando: {titulo} - {vaga.get('empresa')}")
        
        # Chama a IA para adaptação do perfil
        analise_raw = adaptar_curriculo(vaga.get("descricao", titulo), perfil_base)
        
        # Tratamento de resiliência: Garante formato de dicionário Python
        analise = {}
        if isinstance(analise_raw, str):
            try:
                analise = json.loads(analise_raw)
            except Exception:
                analise = {
                    "match_score": 0,
                    "justificativa_match": f"Falha ao interpretar retorno da IA: {analise_raw[:100]}...",
                    "resumo_adaptado": perfil_base.get("resumo_profissional", ""),
                    "habilidades_destacadas": []
                }
        elif isinstance(analise_raw, dict):
            analise = analise_raw
        else:
            analise = {"match_score": 0, "justificativa_match": "Retorno inválido da análise da IA"}

        match_score = analise.get("match_score", 0)
        print(f"[SCORE] Score de Match: {match_score}%")

        if match_score >= 80:
            clean_empresa = (re.sub(r'[^\w\-_]', '_', str(vaga.get("empresa", "Empresa"))).strip("_")[:30]) or "Empresa"
            
            pasta_cvs = "curriculos_gerados"
            os.makedirs(pasta_cvs, exist_ok=True)
            nome_candidato_clean = (re.sub(r'[^\w\-_]', '_', str(perfil_base.get("nome", "Candidato"))).strip("_")[:30]) or "Candidato"
            nome_arquivo_pdf = f"CV_{nome_candidato_clean}_{clean_empresa}.pdf"
            caminho_pdf = os.path.join(pasta_cvs, nome_arquivo_pdf)
            gerar_pdf_curriculo(perfil_base, analise, output_filename=caminho_pdf, design_config=design_config)

            caminho_dossie = gerar_dossie_vaga(vaga, analise)
            caminho_carta = gerar_arquivo_carta_apresentacao(vaga, analise, perfil_base)

            vaga_id = salvar_vaga_base(supabase_client, vaga, match_score, status="QUALIFICADA")
            salvar_curriculo_gerado(supabase_client, vaga_id, caminho_pdf, analise)
            salvar_dossie_entrevista(supabase_client, vaga_id, analise)

            email_recrutador = extrair_email_texto(vaga.get("descricao", ""))
            
            # Se não encontrou e-mail no resumo e NÃO é do LinkedIn -> Executa SCRAPING PROFUNDO
            if not email_recrutador and vaga.get("link") and "linkedin.com" not in vaga.get("link"):
                print(f"[DEEP SCRAPING] Investigando e-mail de RH na página original: {vaga.get('link')}...")
                email_recrutador = extrair_email_profundo(vaga.get("link"))

            status_envio = "alerta_manual"

            # Se encontrou e-mail de recrutador -> APLICA AUTOMÁTICO
            if email_recrutador:
                vaga["email_candidatura"] = email_recrutador
                print(f"[AUTO-APPLY] E-mail de recrutador identificado ({email_recrutador}). Executando Auto-Apply...")
                sucesso_apply = realizar_candidatura_auto_email(vaga, analise, caminho_pdf)
                if sucesso_apply:
                    status_envio = "candidatado_auto"

            enviar_notificacao_vaga(
                vaga_info=vaga,
                analise_ia=analise,
                caminho_pdf=caminho_pdf,
                caminho_dossie=caminho_dossie,
                caminho_carta=caminho_carta,
                modo_candidatura=("auto" if status_envio == "candidatado_auto" else "manual")
            )

            salvar_vaga_processada(supabase_client, vaga, analise, status_candidatura=status_envio)

            # Limpeza automática de arquivos temporários locais
            for temp_file in [caminho_pdf, caminho_dossie, caminho_carta]:
                if temp_file and os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except Exception as e:
                        print(f"[AVISO] Erro ao remover arquivo temporário ({temp_file}): {e}")
        else:
            print(f"[INFO] Vaga descartada (Score {match_score}% < 80%).")
            salvar_vaga_processada(supabase_client, vaga, analise, status_candidatura="descartado")

        time.sleep(15)

    print("\n[SUCESSO] Execução completa finalizada com sucesso!")


if __name__ == "__main__":
    main()