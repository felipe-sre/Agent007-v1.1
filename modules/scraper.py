import os
import sys
import re
import requests
from bs4 import BeautifulSoup

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    from serpapi import GoogleSearch
except ImportError:
    GoogleSearch = None


def buscar_vagas_linkedin_guest(termo: str = "SRE", localizacao: str = "Brasil") -> list[dict]:
    """
    Busca vagas públicas no LinkedIn em modo Guest.
    """
    vagas_encontradas = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    
    url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={termo}&location={localizacao}&start=0"

    try:
        response = requests.get(url, headers=headers, timeout=12)
        if response.status_code != 200:
            print(f"[LINKEDIN GUEST] Erro ao buscar vagas para '{termo}' (Status {response.status_code})")
            return vagas_encontradas

        soup = BeautifulSoup(response.text, "html.parser")
        job_cards = soup.find_all("li")

        for card in job_cards:
            try:
                title_elem = card.find("h3", class_="base-search-card__title")
                company_elem = card.find("h4", class_="base-search-card__subtitle")
                link_elem = card.find("a", class_="base-card__full-link")
                location_elem = card.find("span", class_="job-search-card__location")

                if title_elem and link_elem:
                    titulo = title_elem.text.strip()
                    empresa = company_elem.text.strip() if company_elem else "Empresa não informada"
                    localizacao_vaga = location_elem.text.strip() if location_elem else "Remoto / Não informado"
                    
                    link_raw = link_elem.get("href", "")
                    link_limpo = link_raw.split("?")[0] if "?" in link_raw else link_raw

                    vagas_encontradas.append({
                        "titulo": titulo,
                        "empresa": empresa,
                        "link": link_limpo,
                        "localizacao": localizacao_vaga,
                        "descricao": f"Vaga pública do LinkedIn: {titulo} na {empresa} ({localizacao_vaga}). Acesse o link para conferir os detalhes completos e aplicar.",
                        "fonte": "LinkedIn Guest"
                    })
            except Exception as e:
                continue

        print(f"[LINKEDIN GUEST] {len(vagas_encontradas)} vagas coletadas para o termo '{termo}'.")
    except Exception as e:
        print(f"[LINKEDIN GUEST ERRO] Falha na busca pelo termo '{termo}': {e}")

    return vagas_encontradas


def buscar_vagas_google_jobs(query: str, localizacao: str = "Brazil") -> list:
    """
    Busca vagas no Google Jobs via SerpAPI.
    """
    api_key = os.getenv("SERPAPI_KEY")
    vagas_encontradas = []

    if not api_key:
        print("[AVISO] SERPAPI_KEY não definida. Pulando busca no Google Jobs.")
        return vagas_encontradas

    if GoogleSearch is None:
        print("[AVISO] Biblioteca 'google-search-results' não instalada. Pulando busca no Google Jobs.")
        return vagas_encontradas

    params = {
        "engine": "google_jobs",
        "q": query,
        "location": localizacao,
        "hl": "pt",
        "gl": "br",
        "api_key": api_key
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()
        jobs_results = results.get("jobs_results", [])

        for job in jobs_results:
            apply_options = job.get("apply_options", [])
            default_link = job.get("share_link", "")
            link_vaga = escolher_melhor_link_gratuito(apply_options, default_link)

            vagas_encontradas.append({
                "titulo": job.get("title"),
                "empresa": job.get("company_name"),
                "link": link_vaga,
                "descricao": job.get("description", ""),
                "fonte": "Google Jobs"
            })
    except Exception as e:
        print(f"[ERRO] Erro ao buscar vagas no Google Jobs: {e}")

    return vagas_encontradas


def buscar_vagas_rss_feed() -> list:
    """
    Busca vagas em feeds RSS abertos de tecnologia.
    """
    vagas = []
    rss_urls = ["https://remotar.com.br/feed/"]

    for url in rss_urls:
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, features="xml")
                items = soup.find_all("item")
                for item in items[:5]:
                    vagas.append({
                        "titulo": item.title.text if item.title else "Vaga Tech",
                        "empresa": "Portal Remotar / Web",
                        "link": item.link.text if item.link else "",
                        "descricao": item.description.text if item.description else "",
                        "fonte": "RSS Feed"
                    })
        except Exception as e:
            print(f"[AVISO] Erro ao ler RSS Feed {url}: {e}")

    return vagas


def escolher_melhor_link_gratuito(apply_options: list, default_link: str) -> str:
    if not apply_options:
        return default_link

    preferenciais = [
        "linkedin.com", "gupy.io", "glassdoor", "smartrecruiters", 
        "greenhouse.io", "lever.co", "workable", "solides.jobs", "programathor"
    ]
    
    for opt in apply_options:
        link_opt = str(opt.get("link", "")).lower()
        title_opt = str(opt.get("title", "")).lower()
        for pref in preferenciais:
            if pref in link_opt or pref in title_opt:
                return opt.get("link")

    return apply_options[0].get("link", default_link)


def e_candidatura_gratuita(vaga: dict) -> bool:
    link = str(vaga.get("link", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    texto_completo = f"{link} {titulo} {empresa} {descricao}"

    if "bebee.com" in link:
        return False

    padroes_paywall = [
        r'assine\b.*?\bpara\s+(se\s+)?candidatar\b',
        r'vaga\s+exclusiva\s+para\s+assinantes\b',
        r'membros?\s+premium\b',
        r'plano\s+vip\b',
        r'seja\s+vip\b',
        r'torne-se\s+vip\b',
        r'\bvaga\s+vip\b',
        r'\bárea\s+vip\b',
        r'assinatura\s+paga\b',
        r'trabalhaes\.com\.br',
        r'bebee\.com'
    ]

    for padrao in padroes_paywall:
        if re.search(padrao, texto_completo, re.IGNORECASE):
            return False

    return True


CARGOS_EXCLUIDOS_REGEX = [
    r'\bhelpdesk\b', r'\bservice\s*desk\b', r'\bn1\b', r'\batendimento\b', r'\bsupport\s*n1\b',
    r'\bprofessor[a]?\b', r'\bdocente\b', r'\binstrutor[a]?\b', r'\btutor[a]?\b',
    r'\bcomercial\b', r'\bvendas\b', r'\bvendedor[a]?\b', r'\bsdr\b', r'\bbdr\b',
    r'\bscrum\s*master\b', r'\bagile\s*coach\b', r'\bproduct\s*owner\b', r'\bproduct\s*manager\b',
    r'\bdesigner\b', r'\bux\b', r'\bui\b'
]

SENIORIDADE_ALTA_REGEX = [
    r'\bs[eê]nior\b', r'\bsr\.?\b', r'\bsnr\b',
    r'\blead\b', r'\bl[ií]der\b', r'\bcoordenador\b', r'\bgerente\b', r'\bmanager\b',
    r'\bhead\b', r'\bdiretor\b', r'\barquitet[oa]\b', r'\barchitect\b', r'\bespecialista\b', r'\bspecialist\b',
    r'\bprincipal\b'
]


def e_cargo_e_nivel_permitido(vaga: dict) -> bool:
    titulo = str(vaga.get("titulo", "")).lower()

    for sen in SENIORIDADE_ALTA_REGEX:
        if re.search(sen, titulo, re.IGNORECASE):
            return False

    for area in CARGOS_EXCLUIDOS_REGEX:
        if re.search(area, titulo, re.IGNORECASE):
            return False

    padroes_alvo = [
        r'\bsre\b', r'\bsite\s+reliability\b', r'\bconfiabilidade\b',
        r'\bdevops\b', r'\bdevsecops\b',
        r'\banalista\s+de\s+infraestrutura\b', r'\binfraestrutura\b', r'\binfra\b', 
        r'\bsysadmin\b', r'\badministrador\s+de\s+sistemas\b',
        r'\bplatform\s+engineer\b', r'\bengenheiro[a]?\s+de\s+plataforma\b',
        r'\bcloud\b', r'\bnuvem\b'
    ]

    e_cargo_alvo = any(re.search(p, titulo, re.IGNORECASE) for p in padroes_alvo)
    if not e_cargo_alvo:
        return False

    padroes_dev_puro = [
        r'\bdesenvolvedor[a]?\b', r'\bdeveloper\b', r'\bprogramador[a]?\b',
        r'\bfrontend\b', r'\bbackend\b', r'\bfullstack\b', r'\bmobile\b',
        r'\bsoftware\s+engineer\b'
    ]

    e_dev_puro = any(re.search(d, titulo, re.IGNORECASE) for d in padroes_dev_puro)
    e_sre_devops_explicito = any(re.search(p, titulo, re.IGNORECASE) for p in [r'\bsre\b', r'\bdevops\b', r'\bdevsecops\b', r'\bplatform\b'])

    if e_dev_puro and not e_sre_devops_explicito:
        return False

    return True


PAISES_ESTRANGEIROS_BLOQUEADOS = [
    r'\bunited\s+states\b', r'\busa?\b(?!\s*a\b)', r'\bcanada\b', r'\bgermany\b', r'\balemanha\b',
    r'\bunited\s+kingdom\b', r'\buk\b', r'\bportugal\b', r'\blisboa\b', r'\bporto\b',
    r'\bspain\b', r'\bespanha\b', r'\bmadrid\b', r'\bnetherlands\b', r'\bamsterdam\b'
]


def e_vaga_no_brasil(vaga: dict) -> bool:
    link = str(vaga.get("link", "")).lower()
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto_completo = f"{link} {titulo} {empresa} {descricao}"

    marcas_brasil = [
        r'\bbrasil\b', r'\bbrazil\b', r'\brj\b', r'\brio\s*de\s*janeiro\b',
        r'\bremoto\s*brasil\b', r'\bremote\s*\(\s*brazil\s*\)\b', r'\blatam\b'
    ]
    for mb in marcas_brasil:
        if re.search(mb, texto_completo, re.IGNORECASE):
            return True

    for pe in PAISES_ESTRANGEIROS_BLOQUEADOS:
        if re.search(pe, texto_completo, re.IGNORECASE):
            return False

    return True


def e_vaga_remota_ou_rj(vaga: dict) -> bool:
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto = f"{titulo} {empresa} {descricao}"

    outras_regioes_regex = r'\b(s[aã]o\s*paulo|sp|barueri|alphaville|campinas|santo\s*andr[eé]|belo\s*horizonte|mg|curitiba|pr|porto\s*alegre|rs|florian[oó]polis|sc|bras[íi]lia|df)\b'
    marcas_rj_regex = r'\b(rio\s*de\s*janeiro|rj|barra\s*da\s*tijuca|centro\s*-\s*rj|botafogo|niter[oó]i|tijuca|duque\s*de\s*caxias)\b'

    e_hibrido = bool(re.search(r'\b(h[ií]brid[oa]|hybrid|hibrida)\b', texto))
    e_presencial = bool(re.search(r'\b(presencial|on-site|onsite|no\s+escrit[oó]rio)\b', texto))
    e_remoto_100 = bool(re.search(r'\b(100%\s*remoto|remoto\s*brasil|totalmente\s*remoto|remota|remote|home\s*office|teletrabalho)\b', texto))
    tem_marca_rj = bool(re.search(marcas_rj_regex, texto))
    tem_outra_regiao = bool(re.search(outras_regioes_regex, texto))

    if (e_hibrido or e_presencial) and tem_outra_regiao and not tem_marca_rj:
        return False

    if e_presencial and not tem_marca_rj:
        return False

    if e_hibrido and not tem_marca_rj:
        return False

    if e_remoto_100 and not (e_hibrido and tem_outra_regiao):
        return True

    if tem_marca_rj:
        return True

    return False


TERMOS_EXCLUSIVOS_GRUPO_REGEX = [
    r'\belas\s+in\s+tech\b', r'\bwomen\s+in\s+tech\b', r'\bexclusiva\b.*?\bmulheres\b',
    r'\bpcd\b', r'\bexclusiva\b.*?\bpcd\b', r'\bafirmativa\b.*?\bpcd\b'
]


def e_vaga_publico_geral(vaga: dict) -> bool:
    titulo = str(vaga.get("titulo", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto_completo = f"{titulo} {descricao}"

    if re.search(r'\bpcd\b', titulo, re.IGNORECASE):
        return False

    for p_excl in TERMOS_EXCLUSIVOS_GRUPO_REGEX:
        if re.search(p_excl, texto_completo, re.IGNORECASE):
            return False

    return True


def buscar_vagas_programathor() -> list:
    vagas = []
    url = "https://programathor.com.br/jobs-devops"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, "html.parser")
            containers = soup.find_all("div", class_=lambda c: c and "cell-list" in c)

            for c in containers:
                a_tag = c.find("a", href=True)
                if a_tag:
                    link = "https://programathor.com.br" + a_tag["href"]
                    h3 = c.find("h3")
                    titulo = h3.get_text().strip() if h3 else "Vaga Infra/DevOps"
                    spans = c.find_all("span")
                    empresa = spans[0].get_text().strip() if spans else "Programathor Tech"
                    vagas.append({
                        "titulo": titulo,
                        "empresa": empresa,
                        "link": link,
                        "descricao": f"{titulo} na empresa {empresa}. Vaga pública no Programathor.",
                        "fonte": "Programathor"
                    })
    except Exception as e:
        print(f"[AVISO PROGRAMATHOR] Erro: {e}")

    return vagas


def buscar_vagas_github_repos() -> list:
    vagas_github = []
    repos = ["DevOps-Brasil/Vagas", "backend-br/vagas"]
    headers = {"User-Agent": "AgenteVagasBot", "Accept": "application/vnd.github.v3+json"}

    for repo in repos:
        try:
            url = f"https://api.github.com/repos/{repo}/issues?state=open&per_page=20"
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                issues = resp.json()
                for issue in issues:
                    if "pull_request" in issue:
                        continue
                    vagas_github.append({
                        "titulo": issue.get("title", "Vaga Tech"),
                        "empresa": f"Comunidade GitHub ({repo.split('/')[0]})",
                        "link": issue.get("html_url"),
                        "descricao": issue.get("body", "") or issue.get("title"),
                        "fonte": f"GitHub Fórum ({repo})"
                    })
        except Exception as e:
            print(f"[AVISO GITHUB REPOS] Erro em '{repo}': {e}")

    return vagas_github


def coletar_vagas_todas_fontes(cargos_alvo: list = None) -> list:
    """
    Executa a varredura unificada em todas as fontes (Google Jobs, LinkedIn Guest, Programathor, GitHub e RSS).
    """
    todas_vagas = []

    # 1. Busca no LinkedIn Guest
    print("[BUSCA LINKEDIN GUEST] Varrendo vagas públicas do LinkedIn...")
    termos_linkedin = ["SRE", "Analista de Infraestrutura", "DevOps"]
    vagas_linkedin = []
    for termo in termos_linkedin:
        vagas_li = buscar_vagas_linkedin_guest(termo=termo, localizacao="Brasil")
        vagas_linkedin.extend(vagas_li)

    # 2. Busca no Google Jobs
    queries_google = [
        "SRE Junior Brasil", "SRE Pleno Brasil",
        "DevOps Junior Brasil", "DevOps Pleno Brasil",
        "Analista de Infraestrutura Junior Brasil", "Analista de Infraestrutura Pleno Brasil"
    ]
    print("[BUSCA GOOGLE JOBS] Disparando pesquisas no Google Jobs via SerpAPI...")
    for query in queries_google:
        vagas_g = buscar_vagas_google_jobs(query=query)
        todas_vagas.extend(vagas_g)

    # 3. Outros Scrapers
    print("[BUSCA PROGRAMATHOR] Varrendo portal Programathor...")
    vagas_programathor = buscar_vagas_programathor()

    print("[BUSCA FORUNS TECH] Varrendo fóruns no GitHub...")
    vagas_github_forums = buscar_vagas_github_repos()

    print("[BUSCA FEEDS] Varrendo RSS Feeds...")
    vagas_rss = buscar_vagas_rss_feed()

    todas_coletadas = todas_vagas + vagas_linkedin + vagas_programathor + vagas_github_forums + vagas_rss
    vagas_filtradas = []

    for vaga in todas_coletadas:
        if e_cargo_e_nivel_permitido(vaga):
            if e_vaga_publico_geral(vaga):
                if e_candidatura_gratuita(vaga):
                    if e_vaga_no_brasil(vaga):
                        if e_vaga_remota_ou_rj(vaga):
                            vagas_filtradas.append(vaga)

    print(f"[SUCESSO] Total de vagas filtradas: {len(vagas_filtradas)}")
    return vagas_filtradas


def vaga_ainda_ativa(url: str, timeout: int = 8) -> bool:
    if not url or not str(url).startswith("http"):
        return False

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        if response.status_code >= 400:
            return False

        soup = BeautifulSoup(response.content, "html.parser")
        texto_pagina = soup.get_text().lower()

        expressoes_encerramento = [
            "vaga encerrada", "vaga inativa", "vaga expirada", "vaga preenchida",
            "não aceita mais candidaturas", "nao aceita mais candidaturas",
            "job closed", "no longer accepting applications", "404 not found"
        ]

        for expr in expressoes_encerramento:
            if expr in texto_pagina:
                return False

        return True

    except Exception:
        return True


EMAILS_IGNORADOS = [
    "noreply", "no-reply", "donotreply", "support@", "privacy@",
    "glassdoor", "gupy.io", "linkedin", "sentry.io", "github.com"
]


def extrair_email_profundo(url: str, timeout: int = 8) -> str:
    if not url or not str(url).startswith("http"):
        return None

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        if response.status_code >= 400:
            return None

        soup = BeautifulSoup(response.content, "html.parser")
        emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', soup.get_text())

        for email in emails:
            email_lower = email.lower()
            if not any(ign in email_lower for ign in EMAILS_IGNORADOS):
                return email

    except Exception:
        pass

    return None