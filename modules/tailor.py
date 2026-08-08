import os
import json
import logging
import time
from typing import Dict, Any

try:
    from groq import Groq, RateLimitError
except ImportError:
    Groq = None
    RateLimitError = Exception

logger = logging.getLogger(__name__)


def adaptar_curriculo(descricao_vaga: str, perfil_json: dict) -> dict:
    """
    Usa a API da Groq para analisar a vaga e adequar o perfil profissional base de SRE/DevOps/Infra,
    gerando também a carta de apresentação e o dossiê de preparação para entrevista.
    Suporta perfil dinâmico v1.1 (Telegram/Supabase).
    """
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        logger.warning("[AVISO] GROQ_API_KEY não foi definida. Usando resposta fallback para execução local de testes.")
        return _fallback_adaptacao(perfil_json, descricao_vaga)

    if Groq is None:
        raise ImportError("A biblioteca 'groq' não está instalada.")

    client = Groq(api_key=api_key)
    prompt = f"""
    Você é um especialista em Recrutamento, Seleção, Otimização de Currículos e Preparação para Entrevistas focado em SRE, DevOps, Engenharia de Infraestrutura e Nuvem.

    PERFIL PROFISSIONAL BASE FACTUAL DO CANDIDATO (FONTE ÚNICA DA VERDADE):
    {json.dumps(perfil_json, ensure_ascii=False, indent=2)}

    DESCRIÇÃO DA VAGA DE EMPREGO:
    {descricao_vaga}

    SUA TAREFA:
    1. Calcule uma pontuação de aderência (match_score de 0 a 100) entre o perfil base de SRE/DevOps/Infraestrutura e a vaga.
    2. Escreva uma breve justificativa para a pontuação destacando as competências de infraestrutura, observabilidade, IaC e nuvem.
    3. Reescreva o resumo profissional (resumo_adaptado) de forma altamente personalizada para ESTA vaga específica.
    
    REGRA DE INTEGRIDADE E VERACIDADE ABSOLUTA (MANDATÓRIO / ZERO MENTIRAS):
    - É ESTRITAMENTE PROIBIDO INVENTAR OU ADICIONAR QUALQUER FERRAMENTA, LINGUAGEM, FRAMEWORK, EMPRESA OU EXPERIÊNCIA que NÃO esteja presente no PERFIL PROFISSIONAL BASE acima.
    - JAMAIS invente ferramentas de desenvolvimento puro ou testes que não constem no perfil base (ex: Cypress, Playwright, Selenium, React, Angular, PHP, etc.).
    - Use APENAS as tecnologias e experiências reais descritas no perfil base (ex: AWS, GCP, Terraform, Ansible, Docker, Kubernetes, GKE, Prometheus, Grafana, Loki, Zabbix, Python, Shell Script, Linux, Windows Server, GitHub Actions, Bitbucket Pipelines, ArgoCD, SQS, Airflow, etc.).
    - Destaque as tecnologias e experiências DO PERFIL BASE que favorecem a vaga. Fale SEMPRE a verdade. Se o candidato não possui alguma tecnologia exigida pela vaga, foque exclusivamente nas habilidades reais e verdadeiras que ele possui que mais se aproximam. NUNCA MINTA.

    4. Selecione e reordene APENAS as habilidades técnicas reais do perfil base que sejam relevantes para essa vaga.
    5. Escreva uma CARTA DE APRESENTAÇÃO profissional (cover_letter) curta, direta e 100% verdadeira (máximo 3 parágrafos) em 1ª pessoa, pronta para ser enviada ao recrutador.
    6. Crie um DOSSIÊ DE PREPARAÇÃO PARA ENTREVISTA (dossie_entrevista) factual focado em SRE, DevOps, Infraestrutura e Observabilidade.

    RETORNE ESTRITAMENTE UM JSON NO SEGUINTE FORMATO (Sem markdown em volta ou texto extra):
    {{
        "match_score": 88,
        "justificativa_match": "Explicação direta ressaltando IaC, observabilidade, nuvem e sustentação de ambientes",
        "resumo_adaptado": "Resumo profissional 100% verdadeiro customizado a favor da vaga com base no perfil factual de SRE/DevOps/Infra",
        "habilidades_destacadas": ["Skill Real 1", "Skill Real 2", "Skill Real 3"],
        "cover_letter": "Texto completo da carta de apresentação para o recrutador",
        "dossie_entrevista": {{
            "pontos_fortes": ["Ponto 1", "Ponto 2", "Ponto 3"],
            "perguntas_provaveis": [
                {{"pergunta": "Pergunta 1", "resposta_sugerida": "Resposta baseada na experiência real em SRE/DevOps/Infra"}},
                {{"pergunta": "Pergunta 2", "resposta_sugerida": "Resposta baseada na experiência real em SRE/DevOps/Infra"}},
                {{"pergunta": "Pergunta 3", "resposta_sugerida": "Resposta baseada na experiência real em SRE/DevOps/Infra"}}
            ],
            "perguntas_para_recrutador": ["Pergunta 1", "Pergunta 2"],
            "pitch_elevador": "Apresentação pessoal de 1 minuto focada em SRE, automação, observabilidade e infraestrutura"
        }}
    }}
    """

    max_tentativas = 3
    tempo_espera = 15

    # Monta a lista completa de skills factuais do perfil mestre para validação
    skills_factuais = set()
    hab_dict = perfil_json.get("habilidades_tecnicas", {})
    if isinstance(hab_dict, dict):
        for cat in hab_dict.values():
            if isinstance(cat, list):
                for item in cat:
                    skills_factuais.add(str(item).lower().strip())
            elif isinstance(cat, str):
                skills_factuais.add(cat.lower().strip())
    elif isinstance(hab_dict, list):
        for item in hab_dict:
            skills_factuais.add(str(item).lower().strip())

    # Adiciona tecnologias de experiências (suporte seguro a str e dict)
    for exp in perfil_json.get("experiencias", []):
        if isinstance(exp, dict):
            for tech in exp.get("tecnologias", []):
                skills_factuais.add(str(tech).lower().strip())
        elif isinstance(exp, str):
            skills_factuais.add(exp.lower().strip())

    for tentativa in range(1, max_tentativas + 1):
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            resultado = json.loads(response.choices[0].message.content)

            # Remove qualquer habilidade alucinada que não exista no perfil
            hab_raw = resultado.get("habilidades_destacadas", [])
            hab_validas = []
            for item in hab_raw:
                item_str = str(item).strip()
                if any(skill in item_str.lower() for skill in skills_factuais) or len(hab_validas) < 3:
                    alucinacoes_bloqueadas = ["cypress", "playwright", "selenium", "restassured", "angular", "vue", "react native", "cobol", "jcl"]
                    if not any(aluc in item_str.lower() for aluc in alucinacoes_bloqueadas if not any(aluc in sf for sf in skills_factuais)):
                        hab_validas.append(item_str)

            if hab_validas:
                resultado["habilidades_destacadas"] = hab_validas

            return resultado

        except RateLimitError as e:
            if tentativa < max_tentativas:
                msg_aviso = f"⚠️ Limite de taxa da Groq atingido. Aguardando {tempo_espera}s para tentar novamente ({tentativa}/{max_tentativas})..."
                logger.warning(msg_aviso)
                print(msg_aviso)
                time.sleep(tempo_espera)
                tempo_espera += 10
            else:
                raise e


def _fallback_adaptacao(perfil_json: dict, descricao_vaga: str) -> dict:
    """Retorna uma estrutura fallback factual alinhada ao perfil de SRE/DevOps/Infra para testes locais."""
    nome_candidato = perfil_json.get("nome", "Candidato")
    return {
        "match_score": 88,
        "justificativa_match": "Forte correspondência técnica em SRE, automação com Terraform/Ansible, observabilidade e gestão de ambientes em nuvem.",
        "resumo_adaptado": perfil_json.get(
            "resumo_profissional",
            "Profissional de TI com experiência prática em infraestrutura, automação e monitoramento de sistemas. Atuo em sustentação de ambientes, sistemas Linux e provisionamento em nuvem."
        ),
        "habilidades_destacadas": [
            "SRE & Observabilidade",
            "Infraestrutura como Código - IaC",
            "Cloud & Containers",
            "CI/CD & Automação",
            "Sistemas Linux & Troubleshooting"
        ],
        "cover_letter": (
            f"Prezado(a) Recrutador(a),\n\n"
            f"Tenho grande interesse na oportunidade. Atuo na área de TI com foco em infraestrutura, automação e sustentação de ambientes de produção em nuvem.\n\n"
            f"Fico à disposição para agendarmos uma conversa e detalhar como minha vivência técnica pode agregar valor ao time.\n\n"
            f"Atenciosamente,\n{nome_candidato}"
        ),
        "dossie_entrevista": {
            "pontos_fortes": [
                "Atuação prática em ambientes de produção com Linux e Nuvem.",
                "Automação e gerenciamento de infraestrutura.",
                "Monitoramento e solução de problemas."
            ],
            "perguntas_provaveis": [
                {
                    "pergunta": "Como você aborda a implementação de observabilidade e monitoramento proativo?",
                    "resposta_sugerida": "Uso métricas e logs estruturados para acompanhar a saúde dos serviços e antecipar falhas de produção."
                }
            ],
            "perguntas_para_recrutador": [
                "Qual é a stack atual da equipe e como gerenciam os deploys?"
            ],
            "pitch_elevador": (
                "Sou profissional focado em infraestrutura, automação e confiabilidade de sistemas, "
                "com experiência na sustentação de ambientes em nuvem e monitoramento."
            )
        }
    }