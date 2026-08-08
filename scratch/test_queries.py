import os
import sys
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
    e_cargo_e_nivel_permitido,
    e_vaga_publico_geral,
    e_candidatura_gratuita,
    e_vaga_no_brasil,
    e_vaga_remota_ou_rj
)

queries = [
    "SRE Junior Brasil",
    "SRE Pleno Brasil",
    "DevOps Junior Brasil",
    "DevOps Pleno Brasil",
    "Analista de Infraestrutura Junior Brasil",
    "Analista de Infraestrutura Pleno Brasil",
    "Cloud Engineer Junior Brasil",
    "Platform Engineer Junior Brasil"
]

for q in queries:
    res = buscar_vagas_google_jobs(query=q)
    print(f"\nQuery '{q}' -> Retornou {len(res)} vagas no Google Jobs:")
    for v in res[:4]:
        ok = (e_cargo_e_nivel_permitido(v) and 
              e_vaga_publico_geral(v) and 
              e_candidatura_gratuita(v) and 
              e_vaga_no_brasil(v) and 
              e_vaga_remota_ou_rj(v))
        print(f"   - [{v.get('empresa')}] {v.get('titulo')} | Passa Filtros: {ok}")