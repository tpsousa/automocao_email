"""Regras de elegibilidade: quem pode receber cada tipo de e-mail."""
from clientes import PROBLEMAS_EMAIL, Cliente, carregar_clientes


# ---------- Regras gerais ----------

def _validar_dias(dias: int, nome: str = "dias") -> int:
    """Garante que `dias` seja um inteiro >= 1."""
    if isinstance(dias, bool) or not isinstance(dias, int):
        raise TypeError(f"{nome} deve ser um inteiro, recebido {type(dias).__name__}")
    if dias < 1:
        raise ValueError(f"{nome} deve ser >= 1, recebido {dias}")
    return dias


def email_utilizavel(c: Cliente) -> bool:
    """E-mail presente, válido e não duplicado."""
    return not PROBLEMAS_EMAIL.intersection(c.problemas)


def contrato_ativo(c: Cliente) -> bool:
    return c.status_contrato == "ativo"


def aceita_marketing(c: Cliente) -> bool:
    """Só vale para e-mails promocionais/avisos gerais, não para cobrança."""
    return c.aceita_comunicados


def pode_receber_transacional(c: Cliente) -> bool:
    """Base para e-mails de cobrança/aviso de fatura."""
    return email_utilizavel(c) and contrato_ativo(c)


# ---------- Filtros por tipo de e-mail ----------

def lembrete_vencimento(clientes: list[Cliente], dias: int = 3) -> list[Cliente]:
    """Fatura pendente que vence daqui a `dias` dias."""
    dias = _validar_dias(dias)
    return [
        c for c in clientes
        if pode_receber_transacional(c)
        and c.situacao_fatura == "a_vencer"
        and c.dias_para_vencer == dias
    ]


def vence_hoje(clientes: list[Cliente]) -> list[Cliente]:
    """Fatura pendente com vencimento hoje."""
    return [
        c for c in clientes
        if pode_receber_transacional(c) and c.situacao_fatura == "vence_hoje"
    ]


def atraso(clientes: list[Cliente], dias: int) -> list[Cliente]:
    """Fatura pendente atrasada há exatamente `dias` dias."""
    dias = _validar_dias(dias)
    return [
        c for c in clientes
        if pode_receber_transacional(c)
        and c.situacao_fatura == "atrasada"
        and -c.dias_para_vencer == dias
    ]


def marketing(clientes: list[Cliente]) -> list[Cliente]:
    """Clientes ativos que aceitam receber comunicados gerais."""
    return [
        c for c in clientes
        if email_utilizavel(c) and contrato_ativo(c) and aceita_marketing(c)
    ]


# ---------- Explicação de descarte (modo --dry-run) ----------

_TIPOS_EMAIL = {"lembrete", "vence_hoje", "atraso", "marketing"}


def _motivo_email(c: Cliente) -> str | None:
    for problema in c.problemas:
        if problema in PROBLEMAS_EMAIL:
            return problema
    return None


def _motivo_contrato(c: Cliente) -> str | None:
    if contrato_ativo(c):
        return None
    if c.status_contrato == "suspenso":
        return "contrato_suspenso"
    if c.status_contrato == "cancelado":
        return "contrato_cancelado"
    return "contrato_inativo"


def motivo_descarte(c: Cliente, tipo: str) -> str | None:
    """Motivo pelo qual `c` não receberia o e-mail de `tipo`; None se elegível.

    `tipo` deve ser "lembrete", "vence_hoje", "atraso" ou "marketing".
    Para os tipos de cobrança, a janela exata de dias é decidida pelas funções
    de filtro (ex.: ``atraso(clientes, dias)``); aqui verifica-se apenas a fase
    da fatura (a_vencer, vence_hoje ou atrasada).
    """
    if tipo not in _TIPOS_EMAIL:
        raise ValueError(f"tipo inválido: {tipo!r}; use um de {sorted(_TIPOS_EMAIL)}")

    motivo = _motivo_email(c)
    if motivo:
        return motivo

    motivo = _motivo_contrato(c)
    if motivo:
        return motivo

    if tipo == "marketing":
        if not aceita_marketing(c):
            return "nao_aceita_comunicados"
        return None

    if c.situacao_fatura == "paga":
        return "fatura_paga"

    fase_esperada = {
        "lembrete": "a_vencer",
        "vence_hoje": "vence_hoje",
        "atraso": "atrasada",
    }[tipo]
    if c.situacao_fatura != fase_esperada:
        return "fora_da_janela"
    return None


# TODO (robustez): tratar contrato suspenso em atrasos longos e evitar reenvio
# (consultar log).


if __name__ == "__main__":
    todos = carregar_clientes()
    print(f"Total de clientes: {len(todos)}")
    print(f"Lembrete (vence em 3 dias): {len(lembrete_vencimento(todos, 3))}")
    print(f"Vence hoje:                 {len(vence_hoje(todos))}")
    for d in (1, 5, 15, 30):
        print(f"Atraso de {d:>2} dias:           {len(atraso(todos, d))}")
    print(f"Marketing:                  {len(marketing(todos))}")
