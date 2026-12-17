"""Acesso ao Postgres."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from . import config


@contextmanager
def conectar(leitor: bool = False):
    """Abre uma conexão. leitor=True usa o usuário somente-leitura dos agentes."""
    url = config.DATABASE_URL_LEITOR if leitor else config.DATABASE_URL
    with psycopg.connect(url, row_factory=dict_row) as conn:
        yield conn


def consultar(sql: str, params=None, leitor: bool = False) -> list[dict]:
    with conectar(leitor) as conn:
        return conn.execute(sql, params).fetchall()


def executar(sql: str, params=None) -> None:
    with conectar() as conn:
        conn.execute(sql, params)
