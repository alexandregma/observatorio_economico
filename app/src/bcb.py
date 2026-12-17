"""Cliente da API pública de séries temporais do Banco Central (SGS).

Documentação: https://dadosabertos.bcb.gov.br
Endpoint: https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json
Regra da API: cada consulta pode cobrir no máximo 10 anos, então períodos
longos são quebrados em janelas menores.
"""
import time
from datetime import date, timedelta

import requests

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
JANELA_MAXIMA = timedelta(days=365 * 9)  # margem de segurança abaixo dos 10 anos


class ErroAPI(Exception):
    pass


def _janelas(inicio: date, fim: date):
    atual = inicio
    while atual <= fim:
        final_janela = min(atual + JANELA_MAXIMA, fim)
        yield atual, final_janela
        atual = final_janela + timedelta(days=1)


def _buscar_janela(codigo: int, inicio: date, fim: date, tentativas: int = 3) -> list[dict]:
    params = {
        "formato": "json",
        "dataInicial": inicio.strftime("%d/%m/%Y"),
        "dataFinal": fim.strftime("%d/%m/%Y"),
    }
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(URL.format(codigo=codigo), params=params, timeout=30)
            # A API devolve 404 quando não há dados no período (ex.: fim de semana)
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            dados = resp.json()
            if isinstance(dados, dict):  # resposta de erro em JSON
                raise ErroAPI(str(dados))
            return dados
        except (requests.RequestException, ValueError, ErroAPI) as erro:
            if tentativa == tentativas:
                raise ErroAPI(f"série {codigo}: {erro}") from erro
            time.sleep(2 ** tentativa)  # espera 2s, 4s... antes de tentar de novo
    return []


def buscar_serie(codigo: int, inicio: date, fim: date) -> list[dict]:
    """Retorna [{'data': 'dd/mm/aaaa', 'valor': '10.50'}, ...] entre inicio e fim."""
    resultado = []
    for ini, fi in _janelas(inicio, fim):
        resultado.extend(_buscar_janela(codigo, ini, fi))
    return resultado
