"""Acesso aos dados dos clientes (fonte atual: planilha Excel)."""
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

CAMINHO_PADRAO = Path(__file__).parent / "dados" / "clientes.xlsx"
REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COLUNAS_OBRIGATORIAS = {
    "id_cliente", "nome", "email", "telefone", "cidade", "bairro", "plano",
    "valor_mensalidade", "data_ativacao", "data_vencimento",
    "status_pagamento", "status_contrato", "aceita_comunicados",
}


@dataclass
class Cliente:
    id_cliente: int
    nome: str
    email: str
    telefone: str
    cidade: str
    bairro: str
    plano: str
    valor_mensalidade: float
    data_ativacao: date
    data_vencimento: date
    status_pagamento: str      # pago | pendente
    status_contrato: str       # ativo | suspenso | cancelado
    aceita_comunicados: bool
    problemas: list[str] = field(default_factory=list)  # problemas nos dados

    @property
    def primeiro_nome(self) -> str:
        return self.nome.split()[0]

    @property
    def dias_para_vencer(self) -> int:
        """Positivo = faltam N dias; 0 = vence hoje; negativo = N dias de atraso."""
        return (self.data_vencimento - date.today()).days

    @property
    def situacao_fatura(self) -> str:
        if self.status_pagamento == "pago":
            return "paga"
        if self.dias_para_vencer < 0:
            return "atrasada"
        if self.dias_para_vencer == 0:
            return "vence_hoje"
        return "a_vencer"


def _texto(valor) -> str:
    """Converte célula para texto limpo (célula vazia vira '')."""
    return "" if pd.isna(valor) else str(valor).strip()


def carregar_clientes(caminho: Path | str = CAMINHO_PADRAO,
                      aba: str = "clientes") -> list[Cliente]:
    """Lê a planilha e devolve a lista de clientes, já com problemas marcados."""
    df = pd.read_excel(caminho, sheet_name=aba)
    df.columns = [str(c).strip().lower() for c in df.columns]

    faltando = COLUNAS_OBRIGATORIAS - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas ausentes na planilha: {sorted(faltando)}")

    clientes = []
    for linha in df.to_dict("records"):
        clientes.append(Cliente(
            id_cliente=int(linha["id_cliente"]),
            nome=_texto(linha["nome"]),
            email=_texto(linha["email"]).lower(),
            telefone=_texto(linha["telefone"]),
            cidade=_texto(linha["cidade"]),
            bairro=_texto(linha["bairro"]),
            plano=_texto(linha["plano"]),
            valor_mensalidade=float(linha["valor_mensalidade"]),
            data_ativacao=pd.to_datetime(linha["data_ativacao"]).date(),
            data_vencimento=pd.to_datetime(linha["data_vencimento"]).date(),
            status_pagamento=_texto(linha["status_pagamento"]).lower(),
            status_contrato=_texto(linha["status_contrato"]).lower(),
            aceita_comunicados=_texto(linha["aceita_comunicados"]).lower() == "sim",
        ))

    _marcar_problemas(clientes)
    return clientes


def _marcar_problemas(clientes: list[Cliente]) -> None:
    repetidos = {e for e, n in Counter(c.email for c in clientes if c.email).items() if n > 1}
    for c in clientes:
        if not c.email:
            c.problemas.append("email_vazio")
        elif not REGEX_EMAIL.match(c.email):
            c.problemas.append("email_invalido")
        elif c.email in repetidos:
            c.problemas.append("email_duplicado")


if __name__ == "__main__":
    todos = carregar_clientes()
    print(f"{len(todos)} clientes carregados\n")
    print("Situação das faturas:", dict(Counter(c.situacao_fatura for c in todos)))
    print("\nClientes com problemas nos dados:")
    for c in todos:
        if c.problemas:
            print(f"  {c.id_cliente} | {c.nome} | {c.email or '(vazio)'} | {c.problemas}")
