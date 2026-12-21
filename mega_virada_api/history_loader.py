import requests
import json
import os
from datetime import datetime

# Fonte principal: API pública de resultados das Loterias Caixa (histórico completo, atualizado a cada sorteio).
# Atualizado em 21/12/2026: a fonte antiga (guilhermeasn/loteria.json) parou no concurso 2797.
PRIMARY_URL = "https://loteriascaixa-api.herokuapp.com/api/megasena"
LATEST_URL = "https://loteriascaixa-api.herokuapp.com/api/megasena/latest"
# Fonte reserva (formato dict {"concurso": [dezenas]}); usada só se a principal falhar.
FALLBACK_URL = "https://raw.githubusercontent.com/guilhermeasn/loteria.json/master/data/megasena.json"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(BASE_DIR, "megasena_history.json")
CACHE_MAX_AGE = 6 * 3600  # 6 horas
TIMEOUT = 30


def _normalize(raw_data):
    """Converte qualquer formato conhecido para {"concurso": [dezenas como str]}."""
    out = {}
    if isinstance(raw_data, dict):
        for k, v in raw_data.items():
            try:
                out[str(int(k))] = [str(n).zfill(2) for n in v]
            except (ValueError, TypeError):
                continue
    elif isinstance(raw_data, list):
        for draw in raw_data:
            if not isinstance(draw, dict):
                continue
            numero = draw.get("concurso", draw.get("Concurso"))
            dezenas = draw.get("dezenas", draw.get("Dezenas", []))
            try:
                out[str(int(numero))] = [str(n).zfill(2) for n in dezenas]
            except (ValueError, TypeError):
                continue
    return out


def _read_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r") as f:
            return _normalize(json.load(f))
    return {}


def fetch_history(force_update=False):
    """
    Devolve o histórico completo como {"concurso": [dezenas]}.
    Usa cache local de 6 h; se a rede falhar, cai no cache, mesmo antigo.
    """
    if not force_update and os.path.exists(CACHE_FILE):
        if (datetime.now().timestamp() - os.path.getmtime(CACHE_FILE)) < CACHE_MAX_AGE:
            return _read_cache()

    data = _read_cache()
    for url in (PRIMARY_URL, FALLBACK_URL):
        try:
            response = requests.get(url, timeout=TIMEOUT)
            response.raise_for_status()
            fresh = _normalize(response.json())
            if fresh:
                data.update(fresh)
                break
        except Exception as e:
            print(f"Erro ao buscar {url}: {e}")

    if data:
        with open(CACHE_FILE, "w") as f:
            json.dump(data, f)
    return data


def fetch_latest():
    """Último concurso com data, prêmios e próximo sorteio (fonte principal)."""
    try:
        response = requests.get(LATEST_URL, timeout=TIMEOUT)
        response.raise_for_status()
        d = response.json()
        return {
            "concurso": d.get("concurso"),
            "data": d.get("data"),
            "dezenas": sorted(int(n) for n in d.get("dezenas", [])),
            "acumulou": d.get("acumulou"),
            "premiacoes": d.get("premiacoes", []),
            "proximo_concurso": d.get("proximoConcurso"),
            "data_proximo_concurso": d.get("dataProximoConcurso"),
            "valor_estimado_proximo": d.get("valorEstimadoProximoConcurso"),
            "fonte": LATEST_URL,
        }
    except Exception as e:
        print(f"Erro ao buscar último resultado: {e}")
        draws = get_all_draws()
        if not draws:
            return None
        last = draws[-1]
        return {"concurso": last["concurso"], "dezenas": last["dezenas"], "fonte": "cache local"}


def get_all_draws():
    """
    Lista padronizada e ordenada:
    [ { "concurso": 1, "dezenas": [4, 5, 30, 33, 41, 52] }, ... ]
    """
    clean_draws = []
    for concurso_str, dezenas_list in fetch_history().items():
        try:
            clean_draws.append({
                "concurso": int(concurso_str),
                "dezenas": sorted(int(n) for n in dezenas_list),
            })
        except ValueError:
            continue
    clean_draws.sort(key=lambda x: x["concurso"])
    return clean_draws
