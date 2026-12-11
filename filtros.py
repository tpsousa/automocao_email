"""Regras de elegibilidade: quem pode receber cada tipo de e-mail."""
from clientes import Cliente, carregar_clientes


# ---------- Regras gerais ----------

PROBLEMAS_EMAIL = {"email_vazio", "email_invalido", "email_duplicado"}


def _validar_dias(dias: int, nome: str = "dias") -> int:
    """Garante que `dias` seja um inteiro >= 0."""
    if isinstance(dias, bool) or not isinstance(dias, int):
        raise TypeError(f"{nome} deve ser um inteiro, recebido {type(dias).__name__}")
    if dias < 0:
        raise ValueError(f"{nome} deve ser >= 0, recebido {dias}")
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
        and c.dias_para_vencer is not None
        and -c.dias_para_vencer == dias
    ]


def marketing(clientes: list[Cliente]) -> list[Cliente]:
    """Clientes ativos que aceitam receber comunicados gerais."""
    return [
        c for c in clientes
        if email_utilizavel(c) and contrato_ativo(c) and aceita_marketing(c)
    ]


# TODO (robustez): tratar contrato suspenso em atrasos longos, evitar reenvio
# (consultar log), registrar motivo de descarte de cada cliente, adicionar testes.


if __name__ == "__main__":
    todos = carregar_clientes()
    print(f"Total de clientes: {len(todos)}")
    print(f"Lembrete (vence em 3 dias): {len(lembrete_vencimento(todos, 3))}")
    print(f"Vence hoje:                 {len(vence_hoje(todos))}")
    for d in (1, 5, 15, 30):
        print(f"Atraso de {d:>2} dias:           {len(atraso(todos, d))}")
    print(f"Marketing:                  {len(marketing(todos))}")
