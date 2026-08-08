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


def buscar_vagas_google_jobs(query: str, localizacao: str = "Brazil") -> list:
    """
    Busca vagas no Google Jobs via SerpAPI (100 buscas grátis por mês).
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
    rss_urls = [
        "https://remotar.com.br/feed/"
    ]

    for url in rss_urls:
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, features="xml")
                items = soup.find_all("item")
                for item in items[:5]:  # Pega as 5 mais recentes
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
    """
    Dada a lista de opções de candidatura do Google Jobs, escolhe prioritariamente 
    links diretos e gratuitos (Gupy, LinkedIn, Glassdoor, site da empresa, etc.) 
    em vez de redirecionadores agregadores.
    """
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
    """
    Verifica se a candidatura para esta vaga específica é 100% gratuita.
    Descarte anúncios específicos que exijam assinatura paga, plano VIP ou pagamento.
    """
    link = str(vaga.get("link", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    texto_completo = f"{link} {titulo} {empresa} {descricao}"

    if "bebee.com" in link:
        print(f"[FILTRO BEBEE] Vaga descartada por ser do portal Bebee: '{vaga.get('titulo')}'")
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
        r'fa[cç]a\s+um\s+plano\s+para\b',
        r'candidatura\s+paga\b',
        r'pague\s+para\s+candidatar\b',
        r'empresa\s+confidencial\b.*?\bvip\b',
        r'trabalhaes\.com\.br',
        r'bebee\.com'
    ]

    for padrao in padroes_paywall:
        if re.search(padrao, texto_completo, re.IGNORECASE):
            print(f"[FILTRO CANDIDATURA PAGA] Vaga descartada por requerer assinatura VIP/Pagamento: '{vaga.get('titulo')}'")
            return False

    return True


# Exclusão de funções que não fazem parte do escopo (Ensino, Suporte Básico N1, Vendas, Design, etc.)
CARGOS_EXCLUIDOS_REGEX = [
    r'\bhelpdesk\b', r'\bservice\s*desk\b', r'\bn1\b', r'\batendimento\b', r'\bsupport\s*n1\b',
    r'\bprofessor[a]?\b', r'\bdocente\b', r'\binstrutor[a]?\b', r'\btutor[a]?\b', r'\btreinador[a]?\b',
    r'\bcomercial\b', r'\bvendas\b', r'\bvendedor[a]?\b', r'\bsdr\b', r'\bbdr\b',
    r'\bscrum\s*master\b', r'\bagile\s*coach\b', r'\bproduct\s*owner\b', r'\bproduct\s*manager\b',
    r'\bdesigner\b', r'\bux\b', r'\bui\b'
]

# Exclusão de Senioridade Alta (Apenas Júnior e Pleno são aceitos)
SENIORIDADE_ALTA_REGEX = [
    r'\bs[eê]nior\b', r'\bsr\.?\b', r'\bsnr\b',
    r'\blead\b', r'\bl[ií]der\b', r'\bcoordenador\b', r'\bgerente\b', r'\bmanager\b',
    r'\bhead\b', r'\bdiretor\b', r'\barquitet[oa]\b', r'\barchitect\b', r'\bespecialista\b', r'\bspecialist\b',
    r'\bprincipal\b'
]


def e_cargo_e_nivel_permitido(vaga: dict) -> bool:
    """
    Filtra estritamente para garantir que a vaga seja de SRE, DevOps, Infraestrutura, Platform ou Cloud:
    - Níveis permitidos: JÚNIOR, TRAINEE, PLENO (ou sem especificação de nível desde que não seja Sênior).
    - Descarte de vagas de Desenvolvedor (Backend, Frontend, Fullstack, Mobile, etc.).
    - Descarte de Suporte N1/Helpdesk, Ensino, Vendas e Níveis Sênior/Liderança.
    """
    titulo = str(vaga.get("titulo", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()

    # 1. Descarte de Senioridade Alta
    for sen in SENIORIDADE_ALTA_REGEX:
        if re.search(sen, titulo, re.IGNORECASE):
            print(f"[FILTRO SENIORIDADE ALTA] Vaga descartada por ser de nível Sênior/Lead ({sen}): '{vaga.get('titulo')}'")
            return False

    # 2. Descarte de Funções/Áreas Excluídas
    for area in CARGOS_EXCLUIDOS_REGEX:
        if re.search(area, titulo, re.IGNORECASE):
            print(f"[FILTRO ÁREA EXCLUÍDA] Vaga descartada por ser de área não desejada ({area}): '{vaga.get('titulo')}'")
            return False

    # 3. Padrões de Cargos Alvo (SRE, DevOps, Infraestrutura, Platform, Cloud)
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
        print(f"[FILTRO CARGO INCOMPATÍVEL] Vaga descartada por não ser de SRE, DevOps, Infra, Platform ou Cloud: '{vaga.get('titulo')}'")
        return False

    # 4. Descarte Explícito de Desenvolvedores / Programadores
    padroes_dev_puro = [
        r'\bdesenvolvedor[a]?\b', r'\bdeveloper\b', r'\bprogramador[a]?\b', r'\bprogrammer\b',
        r'\bfrontend\b', r'\bfront\s*-?\s*end\b', r'\bbackend\b', r'\bback\s*-?\s*end\b',
        r'\bfullstack\b', r'\bfull\s*-?\s*stack\b', r'\bmobile\b', r'\bflutter\b', r'\breact\b',
        r'\bsoftware\s+engineer\b', r'\bengenheiro[a]?\s+de\s+software\b'
    ]

    # Se contiver termos de dev no título e NÃO for explicitamente SRE/DevOps/Platform, descarta
    e_dev_puro = any(re.search(d, titulo, re.IGNORECASE) for d in padroes_dev_puro)
    e_sre_devops_explicito = any(re.search(p, titulo, re.IGNORECASE) for p in [r'\bsre\b', r'\bdevops\b', r'\bdevsecops\b', r'\bplatform\b'])

    if e_dev_puro and not e_sre_devops_explicito:
        print(f"[FILTRO DESENVOLVEDOR] Vaga descartada por ser foco em Desenvolvimento de Software: '{vaga.get('titulo')}'")
        return False

    return True


PAISES_ESTRANGEIROS_BLOQUEADOS = [
    r'\bunited\s+states\b', r'\busa?\b(?!\s*a\b)', r'\bcanada\b', r'\bgermany\b', r'\balemanha\b',
    r'\bunited\s+kingdom\b', r'\buk\b', r'\bportugal\b', r'\blisboa\b', r'\bporto\b',
    r'\bspain\b', r'\bespanha\b', r'\bmadrid\b', r'\bnetherlands\b', r'\bamsterdam\b',
    r'\bpoland\b', r'\bpolonia\b', r'\bindia\b', r'\baustralia\b'
]


def e_vaga_no_brasil(vaga: dict) -> bool:
    """
    Garante que a vaga seja localizada no Brasil.
    Bloqueia vagas internacionais que exigem moradia/relocação fora do Brasil.
    """
    link = str(vaga.get("link", "")).lower()
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto_completo = f"{link} {titulo} {empresa} {descricao}"

    marcas_brasil = [
        r'\bbrasil\b', r'\bbrazil\b', r'\brj\b', r'\brio\s*de\s*janeiro\b',
        r'\bremoto\s*brasil\b', r'\bremote\s*\(\s*brazil\s*\)\b', r'\blatam\s*\(\s*brazil\s*\)\b',
        r'\blatam\b', r'\bsouth\s*america\b', r'\bamérica\s*latina\b'
    ]
    for mb in marcas_brasil:
        if re.search(mb, texto_completo, re.IGNORECASE):
            return True

    termos_exclusao_exterior = [
        r'relocat(e|ion)\s+to',
        r'must\s+be\s+located\s+in\s+the\s+u\.?s\.?',
        r'us\s+work\s+authorization',
        r'must\s+reside\s+in\s+europe',
        r'eu\s+work\s+permit',
        r'presencial\s+em\s+portugal',
        r'presencial\s+em\s+madrid'
    ]
    for te in termos_exclusao_exterior:
        if re.search(te, texto_completo, re.IGNORECASE):
            print(f"[FILTRO INTERNACIONAL] Vaga descartada por exigir relocalização no exterior: '{vaga.get('titulo')}'")
            return False

    for pe in PAISES_ESTRANGEIROS_BLOQUEADOS:
        if re.search(pe, texto_completo, re.IGNORECASE):
            print(f"[FILTRO INTERNACIONAL] Vaga descartada por localização no exterior ({pe}): '{vaga.get('titulo')}'")
            return False

    return True


def e_vaga_remota_ou_rj(vaga: dict) -> bool:
    """
    Verifica se a vaga é estritamente:
    1. 100% Remota (Home Office / Remote em qualquer lugar do Brasil).
    2. Híbrida ou Presencial localizada ESTRITAMENTE no Rio de Janeiro (RJ).
    """
    titulo = str(vaga.get("titulo", "")).lower()
    empresa = str(vaga.get("empresa", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto = f"{titulo} {empresa} {descricao}"

    outras_regioes_regex = r'\b(s[aã]o\s*paulo|sp|barueri|alphaville|campinas|santo\s*andr[eé]|s[aã]o\s*bernardo|guarulhos|osasco|sorocaba|s[aã]o\s*jos[eé]|belo\s*horizonte|mg|curitiba|pr|porto\s*alegre|rs|florian[oó]polis|sc|blumenau|bras[íi]lia|df|salvador|ba|recife|pe|fortaleza|ce|goi[aâ]nia|go)\b'
    marcas_rj_regex = r'\b(rio\s*de\s*janeiro|rj|barra\s*da\s*tijuca|centro\s*-\s*rj|botafogo|niter[oó]i|tijuca|duque\s*de\s*caxias)\b'

    e_hibrido = bool(re.search(r'\b(h[ií]brid[oa]|hybrid|hibrida)\b', texto))
    e_presencial = bool(re.search(r'\b(presencial|on-site|onsite|no\s+escrit[oó]rio)\b', texto))
    e_remoto_100 = bool(re.search(r'\b(100%\s*remoto|remoto\s*brasil|totalmente\s*remoto|remota|remote|home\s*office|teletrabalho|work\s*from\s*home|anywhere)\b', texto))
    tem_marca_rj = bool(re.search(marcas_rj_regex, texto))
    tem_outra_regiao = bool(re.search(outras_regioes_regex, texto))

    if (e_hibrido or e_presencial) and tem_outra_regiao and not tem_marca_rj:
        print(f"[FILTRO LOCALIDADE] Vaga Híbrida/Presencial descartada por ser fora do RJ: '{vaga.get('titulo')}' ({vaga.get('empresa')})")
        return False

    if e_presencial and not tem_marca_rj:
        print(f"[FILTRO LOCALIDADE] Vaga Presencial descartada por não ser no RJ: '{vaga.get('titulo')}' ({vaga.get('empresa')})")
        return False

    if e_hibrido and not tem_marca_rj:
        print(f"[FILTRO LOCALIDADE] Vaga Híbrida descartada por não ser no RJ: '{vaga.get('titulo')}' ({vaga.get('empresa')})")
        return False

    if e_remoto_100 and not (e_hibrido and tem_outra_regiao):
        return True

    if tem_marca_rj:
        return True

    print(f"[FILTRO LOCALIDADE] Vaga descartada por não ser 100% Remota nem no RJ: '{vaga.get('titulo')}' ({vaga.get('empresa')})")
    return False


TERMOS_EXCLUSIVOS_GRUPO_REGEX = [
    r'\belas\s+in\s+tech\b', r'\belas\s+na\s+tech\b', r'\belas\s+em\s+tech\b', r'\bprograma\s+elas\b',
    r'\bwomen\s+in\s+tech\b', r'\bwomen\s+tech\b', r'\bexclusiva\b.*?\bmulheres\b',
    r'\bafirmativa\b.*?\bmulheres\b', r'\bexclusivo\b.*?\bmulheres\b', r'\bsomente\b.*?\bmulheres\b',
    r'\bapenas\b.*?\bmulheres\b', r'\bvaga\s+para\s+mulheres\b', r'\bmulheres\s+na\s+tech\b',
    r'\bmulheres\s+in\s+tech\b', r'\bvaga\s+feminina\b', r'\bpara\s+elas\b',
    r'\bpcd\b', r'\bexclusiva\b.*?\bpcd\b', r'\bafirmativa\b.*?\bpcd\b', r'\bexclusivo\b.*?\bpcd\b',
    r'\bsomente\b.*?\bpcd\b', r'\bapenas\b.*?\bpcd\b', r'\bvaga\s+pcd\b', r'\bvagas?\s+pcd\b',
    r'\bexclusiva\s+para\s+pesso[as]\s+com\s+defici[êe]ncia\b', r'\bpesso[as]\s+com\s+defici[êe]ncia\b'
]


def e_vaga_publico_geral(vaga: dict) -> bool:
    """
    Descarte anúncios de vagas afirmativas ou exclusivas para públicos específicos.
    """
    titulo = str(vaga.get("titulo", "")).lower()
    descricao = str(vaga.get("descricao", "")).lower()
    texto_completo = f"{titulo} {descricao}"

    if re.search(r'\bpcd\b', titulo, re.IGNORECASE):
        print(f"[FILTRO PCD] Vaga descartada por ser direcionada a PCD (marcação no título): '{vaga.get('titulo')}'")
        return False

    for p_excl in TERMOS_EXCLUSIVOS_GRUPO_REGEX:
        if re.search(p_excl, texto_completo, re.IGNORECASE):
            print(f"[FILTRO AFIRMATIVO EXCLUSIVO] Vaga descartada por ser exclusiva para público específico: '{vaga.get('titulo')}'")
            return False

    return True


def buscar_vagas_programathor() -> list:
    """
    Busca vagas de infraestrutura abertas diretamente no portal Programathor.
    """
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
        print(f"[AVISO PROGRAMATHOR] Erro ao buscar vagas no Programathor: {e}")

    return vagas


def buscar_vagas_github_repos() -> list:
    """
    Busca vagas em tempo real em repositórios da comunidade tech do Brasil no GitHub.
    """
    vagas_github = []
    repos = [
        "DevOps-Brasil/Vagas",
        "backend-br/vagas"
    ]
    headers = {
        "User-Agent": "AgenteVagasBot",
        "Accept": "application/vnd.github.v3+json"
    }

    for repo in repos:
        try:
            url = f"https://api.github.com/repos/{repo}/issues?state=open&per_page=20"
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                issues = resp.json()
                for issue in issues:
                    if "pull_request" in issue:
                        continue

                    titulo = issue.get("title", "Vaga Tech")
                    body = issue.get("body", "") or titulo

                    vagas_github.append({
                        "titulo": titulo,
                        "empresa": f"Comunidade GitHub ({repo.split('/')[0]})",
                        "link": issue.get("html_url"),
                        "descricao": body,
                        "fonte": f"GitHub Fórum ({repo})"
                    })
        except Exception as e:
            print(f"[AVISO GITHUB REPOS] Erro ao buscar vagas no repositório '{repo}': {e}")

    return vagas_github


def coletar_vagas_todas_fontes(cargos_alvo: list = None) -> list:
    """
    Executa a varredura focada nas áreas de SRE, DevOps, Infraestrutura, Platform e Cloud.
    """
    todas_vagas = []

    queries_google = [
        "SRE Junior Brasil",
        "SRE Pleno Brasil",
        "DevOps Junior Brasil",
        "DevOps Pleno Brasil",
        "Analista de Infraestrutura Junior Brasil",
        "Analista de Infraestrutura Pleno Brasil",
        "Platform Engineer Junior Brasil",
        "Platform Engineer Pleno Brasil",
        "Cloud Engineer Junior Brasil",
        "Cloud Engineer Pleno Brasil",
        "Engenheiro de Confiabilidade Brasil"
    ]

    print("[BUSCA GOOGLE JOBS] Disparando pesquisas direcionadas no Google Jobs via SerpAPI...")
    for query in queries_google:
        vagas_g = buscar_vagas_google_jobs(query=query)
        print(f"[GOOGLE JOBS] Query '{query}' retornou {len(vagas_g)} vagas.")
        todas_vagas.extend(vagas_g)

    print("[BUSCA PROGRAMATHOR] Varrendo portal Programathor...")
    vagas_programathor = buscar_vagas_programathor()

    print("[BUSCA FORUNS TECH] Varrendo fóruns de comunidade no GitHub...")
    vagas_github_forums = buscar_vagas_github_repos()

    print("[BUSCA FEEDS] Varrendo RSS Feeds...")
    vagas_rss = buscar_vagas_rss_feed()

    todas_coletadas = todas_vagas + vagas_programathor + vagas_github_forums + vagas_rss
    vagas_filtradas = []

    for vaga in todas_coletadas:
        if e_cargo_e_nivel_permitido(vaga):
            if e_vaga_publico_geral(vaga):
                if e_candidatura_gratuita(vaga):
                    if e_vaga_no_brasil(vaga):
                        if e_vaga_remota_ou_rj(vaga):
                            vagas_filtradas.append(vaga)

    print(f"[SUCESSO] Total de vagas filtradas (SRE/DevOps/Infra/Cloud - Remoto/RJ): {len(vagas_filtradas)}")
    return vagas_filtradas


def vaga_ainda_ativa(url: str, timeout: int = 8) -> bool:
    """
    Verifica se a vaga no link informado continua ativa.
    """
    if not url or not str(url).startswith("http"):
        return False

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)

        if response.status_code >= 400:
            print(f"[VALIDAÇÃO] Link inativo ou indisponível (HTTP {response.status_code}): {url}")
            return False

        final_url = response.url.lower().rstrip("/")
        path_parts = [p for p in final_url.replace("https://", "").replace("http://", "").split("/") if p]
        if len(path_parts) <= 1:
            print(f"[VALIDAÇÃO] Link redirecionou para a página inicial (vaga removida): {url} -> {response.url}")
            return False

        soup = BeautifulSoup(response.content, "html.parser")
        texto_pagina = soup.get_text().lower()

        expressoes_encerramento = [
            "vaga encerrada", "vaga finalizada", "vaga inativa", "vaga expirada",
            "vaga preenchida", "vaga desativada", "vaga suspensa", "não aceita mais candidaturas",
            "nao aceita mais candidaturas", "não está mais aceitando", "nao esta mais aceitando",
            "esta vaga expirou", "vaga não disponível", "vaga nao disponivel", "job closed",
            "no longer accepting applications", "job is no longer available", "página não encontrada",
            "pagina nao encontrada", "404 not found"
        ]

        for expr in expressoes_encerramento:
            if expr in texto_pagina:
                print(f"[VALIDAÇÃO] Vaga encerrada detectada ('{expr}'): {url}")
                return False

        expressoes_paywall = [
            "seja vip", "torne-se vip", "empresa confidencial (torne-se vip",
            "assine para se candidatar", "exclusivo para assinantes", "membro premium",
            "plano vip", "candidatura paga"
        ]

        for pw in expressoes_paywall:
            if pw in texto_pagina:
                print(f"[VALIDAÇÃO PAYWALL] Vaga descartada por exigir plano VIP/Pagamento ('{pw}'): {url}")
                return False

        return True

    except Exception as e:
        print(f"[AVISO] Não foi possível checar status HTTP do link ({url}): {e}")
        return True


EMAILS_IGNORADOS = [
    "noreply", "no-reply", "donotreply", "do-not-reply",
    "support@", "suporte@", "privacy@", "privacidade@", "info@google",
    "example", "glassdoor", "gupy.io", "linkedin", "sentry.io", "github.com",
    "w3.org", "schema.org", "domain.com", "email.com"
]


def extrair_email_profundo(url: str, timeout: int = 8) -> str:
    """
    Realiza o Scraping Profundo acessando a página web do anúncio em tempo real
    para localizar e-mails diretos de recrutadores e RH.
    """
    if not url or not str(url).startswith("http"):
        return None

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        if response.status_code >= 400:
            return None

        soup = BeautifulSoup(response.content, "html.parser")
        texto_pagina = soup.get_text()

        emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', texto_pagina)

        for email in emails:
            email_lower = email.lower()
            if not any(ign in email_lower for ign in EMAILS_IGNORADOS):
                print(f"[DEEP SCRAPING] E-mail de recrutador/RH encontrado na página original: {email} (Link: {url})")
                return email

    except Exception as e:
        print(f"[AVISO DEEP SCRAPING] Erro ao buscar e-mail em {url}: {e}")

    return None