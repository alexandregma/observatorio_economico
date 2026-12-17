"""Linha de comando do Observatório Econômico.

Uso (dentro do Docker):
    docker compose run --rm app pipeline              # roda o time completo
    docker compose run --rm app perguntar "texto"     # uma pergunta ao Analista SQL
    docker compose run --rm app chat                  # conversa com o Analista SQL
    docker compose run --rm app status                # últimas execuções e checagens
    docker compose run --rm app grafo                 # desenha o fluxo do Orquestrador (Mermaid)
"""
import argparse
import sys

from . import db, llm


def cmd_pipeline(_args) -> int:
    from .agentes.orquestrador import rodar_pipeline

    estado = rodar_pipeline()
    print("\n" + "=" * 60)
    if estado.get("status") == "sucesso":
        print(f"Pipeline concluído com SUCESSO (execução #{estado['execucao_id']}).")
        for tabela, linhas in estado.get("transformacao", {}).items():
            print(f"  {tabela:<26} {linhas:>7} linhas")
        avisos = estado.get("qualidade", {}).get("avisos") or []
        if avisos:
            print("  Avisos de qualidade: " + ", ".join(avisos))
    else:
        print(f"Pipeline FALHOU (execução #{estado['execucao_id']}).")
        print("  Motivo: " + estado.get("motivo_falha", "desconhecido"))

    diagnostico = estado.get("qualidade", {}).get("diagnostico")
    if diagnostico:
        print("\nDiagnóstico do Agente de Qualidade:\n" + diagnostico)
    if estado.get("economista", {}).get("gerado"):
        print("\nBoletim: " + estado["economista"]["arquivo"])
    return 0 if estado.get("status") == "sucesso" else 1


def cmd_perguntar(args) -> int:
    from .agentes.analista_sql import perguntar

    print(perguntar(" ".join(args.pergunta)))
    return 0


def cmd_chat(_args) -> int:
    from .agentes.analista_sql import criar_agente, perguntar

    agente = criar_agente()
    print("Analista SQL pronto. Pergunte sobre Selic, IPCA, IGP-M, dólar... (sair para encerrar)")
    while True:
        try:
            pergunta = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if pergunta:
            print("\nAnalista: " + perguntar(pergunta, agente))
    return 0


def cmd_status(_args) -> int:
    execucoes = db.consultar(
        "SELECT id, iniciado_em, finalizado_em, status FROM ops.execucoes ORDER BY id DESC LIMIT 5"
    )
    print("Últimas execuções:")
    for e in execucoes:
        print(f"  #{e['id']:<4} {e['status']:<8} {e['iniciado_em']:%d/%m/%Y %H:%M}")
    if execucoes:
        checagens = db.consultar(
            """SELECT checagem, severidade, aprovada, ocorrencias
               FROM ops.qualidade_resultados WHERE execucao_id = %s ORDER BY id""",
            (execucoes[0]["id"],),
        )
        print(f"\nChecagens da execução #{execucoes[0]['id']}:")
        for c in checagens:
            marca = "ok" if c["aprovada"] else f"{c['severidade']} ({c['ocorrencias']})"
            print(f"  {c['checagem']:<28} {marca}")
    print(f"\nLLM configurado: {'sim' if llm.llm_disponivel() else 'não'}")
    return 0


def cmd_grafo(_args) -> int:
    from .agentes.orquestrador import montar_grafo

    print(montar_grafo().get_graph().draw_mermaid())
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="observatorio", description="Observatório Econômico com Agentes")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("pipeline", help="roda ingestão, transformação, qualidade e boletim").set_defaults(func=cmd_pipeline)
    p = sub.add_parser("perguntar", help="faz uma pergunta ao Agente Analista SQL")
    p.add_argument("pergunta", nargs="+")
    p.set_defaults(func=cmd_perguntar)
    sub.add_parser("chat", help="conversa com o Agente Analista SQL").set_defaults(func=cmd_chat)
    sub.add_parser("status", help="mostra as últimas execuções").set_defaults(func=cmd_status)
    sub.add_parser("grafo", help="imprime o grafo do Orquestrador em Mermaid").set_defaults(func=cmd_grafo)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
