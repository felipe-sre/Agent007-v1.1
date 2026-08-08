import sys
import os
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
load_dotenv()

from modules.scraper import (
    buscar_vagas_google_jobs,
    buscar_vagas_rss_feed,
    buscar_vagas_programathor,
    buscar_vagas_github_repos,
    e_cargo_e_nivel_permitido,
    e_vaga_publico_geral,
    e_candidatura_gratuita,
    e_vaga_no_brasil,
    e_vaga_remota_ou_rj
)

query_unificada = "(SRE OR DevOps OR 'Analista de Infraestrutura' OR 'Cloud Engineer' OR 'Platform Engineer') Brasil (remoto OR 'rio de janeiro')"

print("=== 1. TESTANDO GOOGLE JOBS (SerpAPI) ===")
v_google = buscar_vagas_google_jobs(query=query_unificada)
print(f"Retornadas Google Jobs: {len(v_google)}")
for v in v_google[:5]:
    ok = (e_cargo_e_nivel_permitido(v) and 
          e_vaga_publico_geral(v) and 
          e_candidatura_gratuita(v) and 
          e_vaga_no_brasil(v) and 
          e_vaga_remota_ou_rj(v))
    print(f"  - [{v.get('empresa')}] {v.get('titulo')} | Passa: {ok}")

print("\n=== 2. TESTANDO PROGRAMATHOR ===")
v_prog = buscar_vagas_programathor()
print(f"Retornadas Programathor: {len(v_prog)}")
for v in v_prog[:5]:
    ok = (e_cargo_e_nivel_permitido(v) and 
          e_vaga_publico_geral(v) and 
          e_candidatura_gratuita(v) and 
          e_vaga_no_brasil(v) and 
          e_vaga_remota_ou_rj(v))
    print(f"  - [{v.get('empresa')}] {v.get('titulo')} | Passa: {ok}")

print("\n=== 3. TESTANDO GITHUB REPOS ===")
v_gh = buscar_vagas_github_repos()
print(f"Retornadas GitHub Repos: {len(v_gh)}")
for v in v_gh[:5]:
    ok = (e_cargo_e_nivel_permitido(v) and 
          e_vaga_publico_geral(v) and 
          e_candidatura_gratuita(v) and 
          e_vaga_no_brasil(v) and 
          e_vaga_remota_ou_rj(v))
    print(f"  - [{v.get('empresa')}] {v.get('titulo')} | Passa: {ok}")