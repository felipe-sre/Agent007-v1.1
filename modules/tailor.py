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
    for cat in hab_dict.values():
        if isinstance(cat, list):
            for item in cat:
                skills_factuais.add(item.lower().strip())

    # Adiciona tecnologias de experiências
    for exp in perfil_json.get("experiencias", []):
        for tech in exp.get("tecnologias", []):
            skills_factuais.add(tech.lower().strip())

    for tentativa in range(1, max_tentativas + 1):
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            resultado = json.loads(response.choices[0].message.content)

            # Remove qualquer habilidade alucinada que não exista no master_profile.json
            hab_raw = resultado.get("habilidades_destacadas", [])
            hab_validas = []
            for item in hab_raw:
                item_str = str(item).strip()
                # Valida se contém termos autorizados do perfil
                if any(skill in item_str.lower() for skill in skills_factuais) or len(hab_validas) < 3:
                    # Remove alucinações conhecidas de dev puro/QA se não estiverem no perfil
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
    nome_candidato = perfil_json.get("nome", "Luis Felipe Santana Gomes")
    return {
        "match_score": 88,
        "justificativa_match": "Forte correspondência técnica em SRE, automação com Terraform/Ansible, observabilidade (Prometheus/Grafana) e gestão de ambientes em nuvem (AWS/GCP).",
        "resumo_adaptado": perfil_json.get(
            "resumo_profissional",
            "Profissional de TI com experiência prática em infraestrutura, automação e monitoramento de sistemas. Atuo como SRE em ambiente de produção, com forte base em troubleshooting, sistemas Linux e provisionamento em nuvem."
        ),
        "habilidades_destacadas": [
            "SRE & Observabilidade (Prometheus, Grafana, Loki, CloudWatch)",
            "Infraestrutura como Código - IaC (Terraform & Ansible)",
            "Cloud & Containers (AWS, GCP, Docker, Kubernetes/GKE)",
            "CI/CD & Automação (GitHub Actions, Bitbucket Pipelines, Python, Shell Script)",
            "Sistemas Linux, Redes TCP/IP & Troubleshooting"
        ],
        "cover_letter": (
            f"Prezado(a) Recrutador(a),\n\n"
            f"Tenho grande interesse na oportunidade. Atuo como Engenheiro de Confiabilidade de Sistemas (SRE) e Administrador de Infraestrutura, com sólida experiência no suporte e manutenção de ambientes de produção em nuvem (AWS e GCP), automação via Terraform e Ansible, e implementação de stacks completas de observabilidade com Prometheus e Grafana.\n\n"
            f"Tenho facilidade para atuar em resolução de incidentes, criação de pipelines CI/CD automatizados e definição de métricas de confiabilidade (SLIs/SLOs).\n\n"
            f"Fico à disposição para agendarmos uma conversa e detalhar como minha vivência técnica pode agregar valor ao time.\n\n"
            f"Atenciosamente,\n{nome_candidato}"
        ),
        "dossie_entrevista": {
            "pontos_fortes": [
                "Atuação prática como SRE em ambiente de produção com AWS, Linux, Prometheus e Grafana.",
                "Provisionamento 100% via Infraestrutura como Código (IaC) com Terraform e Ansible.",
                "Criação e manutenção de pipelines CI/CD automatizados (GitHub Actions e Bitbucket Pipelines)."
            ],
            "perguntas_provaveis": [
                {
                    "pergunta": "Como você aborda a implementação de observabilidade e monitoramento proativo?",
                    "resposta_sugerida": "Estruturo stacks com Prometheus, Grafana e Loki para coleta de métricas e logs estruturados, definindo SLIs e SLOs críticos para identificar anomalias antes que impactem o usuário final."
                },
                {
                    "pergunta": "Qual é a sua experiência com Infraestrutura como Código (IaC) e automação de deploys?",
                    "resposta_sugerida": "Utilizo Terraform para provisionamento declarativo em nuvem (AWS e GCP) e Ansible para automação de configurações e gerenciamento de servidores, integrando tudo a pipelines CI/CD no GitHub Actions e Bitbucket Pipelines."
                }
            ],
            "perguntas_para_recrutador": [
                "Qual é a stack atual de observabilidade e a maturidade da cultura SRE na equipe?",
                "Como são estruturados os fluxos de deploy CI/CD e o gerenciamento de incidentes no dia a dia?"
            ],
            "pitch_elevador": (
                "Sou Engenheiro de Confiabilidade de Sistemas (SRE) e Administrador de Infraestrutura. "
                "Tenho experiência prática na sustentação de ambientes de produção em nuvem (AWS e GCP), "
                "automação com Terraform, Ansible e Python, além da implementação de monitoramento proativo "
                "com Prometheus e Grafana para garantir alta disponibilidade e SLOs do negócio."
            )
        }
    }