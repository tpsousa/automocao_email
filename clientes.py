"""Acesso aos dados dos clientes (fonte atual: planilha Excel)."""
import math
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
STATUS_PAGAMENTO_VALIDOS = {"pago", "pendente"}
STATUS_CONTRATO_VALIDOS = {"ativo", "suspenso", "cancelado"}
ACEITA_COMUNICADOS_VALIDOS = {"sim", "nao"}


@dataclass
class Cliente:
    id_cliente: int | None
    nome: str
    email: str
    telefone: str
    cidade: str
    bairro: str
    plano: str
    valor_mensalidade: float | None
    data_ativacao: date | None
    data_vencimento: date | None
    status_pagamento: str      # pago | pendente
    status_contrato: str       # ativo | suspenso | cancelado
    aceita_comunicados: bool
    problemas: list[str] = field(default_factory=list)  # problemas nos dados

    @property
    def primeiro_nome(self) -> str:
        partes = self.nome.split()
        return partes[0] if partes else ""

    @property
    def dias_para_vencer(self) -> int | None:
        """Positivo = faltam N dias; 0 = vence hoje; negativo = N dias de atraso.

        Devolve None quando não há data de vencimento válida.
        """
        if self.data_vencimento is None:
            return None
        return (self.data_vencimento - date.today()).days

    @property
    def situacao_fatura(self) -> str:
        if self.status_pagamento == "pago":
            return "paga"
        if self.data_vencimento is None:
            return "sem_data"
        dias = self.dias_para_vencer
        if dias < 0:
            return "atrasada"
        if dias == 0:
            return "vence_hoje"
        return "a_vencer"


def _texto(valor) -> str:
    """Converte célula para texto limpo (vazio/NaN/None viram '')."""
    if valor is None:
        return ""
    try:
        if pd.isna(valor):
            return ""
    except (TypeError, ValueError):
        # pd.isna de listas/arrays devolve array e não pode ser usado em if
        pass
    return str(valor).strip()


def _para_inteiro(valor) -> int | None:
    """Converte para int; devolve None quando vazio ou não numérico."""
    texto = _texto(valor)
    if not texto:
        return None
    try:
        numero = float(texto.replace(",", "."))
    except ValueError:
        return None
    if not math.isfinite(numero) or not numero.is_integer():
        return None
    return int(numero)


def _para_float(valor) -> float | None:
    """Converte números, inclusive texto com vírgula decimal (ex.: '99,90')."""
    texto = _texto(valor).replace("R$", "").replace(" ", "")
    if not texto:
        return None
    if "," in texto and "." in texto:
        # formato pt-BR: 1.234,56
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        numero = float(texto)
    except ValueError:
        return None
    if not math.isfinite(numero):
        return None
    return numero


def _para_data(valor) -> date | None:
    """Converte datas (datetime do Excel ou texto) em date; None se inválida."""
    if isinstance(valor, date):
        # datetime também é instância de date; normaliza para date
        return valor.date() if hasattr(valor, "date") else valor
    texto = _texto(valor)
    if not texto:
        return None
    try:
        resultado = pd.to_datetime(texto, dayfirst=True, errors="coerce")
    except (TypeError, ValueError):
        return None
    if pd.isna(resultado):
        return None
    return resultado.date()


def carregar_clientes(caminho: Path | str = CAMINHO_PADRAO,
                      aba: str = "clientes") -> list[Cliente]:
    """Lê a planilha e devolve a lista de clientes, já com problemas marcados."""
    df = pd.read_excel(caminho, sheet_name=aba)

    colunas = [str(c).strip().lower() for c in df.columns]
    duplicadas = sorted(c for c, n in Counter(colunas).items() if n > 1)
    if duplicadas:
        raise ValueError(f"Colunas duplicadas na planilha: {duplicadas}")
    df.columns = colunas

    faltando = COLUNAS_OBRIGATORIAS - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas ausentes na planilha: {sorted(faltando)}")

    clientes = []
    for linha in df.to_dict("records"):
        problemas: list[str] = []

        id_cliente = _para_inteiro(linha["id_cliente"])
        if id_cliente is None:
            problemas.append("id_invalido")

        valor_mensalidade = _para_float(linha["valor_mensalidade"])
        if valor_mensalidade is None:
            problemas.append("valor_mensalidade_invalido")

        data_ativacao = _para_data(linha["data_ativacao"])
        if data_ativacao is None:
            problemas.append("data_ativacao_invalida")

        data_vencimento = _para_data(linha["data_vencimento"])
        if data_vencimento is None:
            problemas.append("data_vencimento_invalida")

        aceita_texto = _texto(linha["aceita_comunicados"]).lower()
        if aceita_texto not in ACEITA_COMUNICADOS_VALIDOS:
            problemas.append("aceita_comunicados_invalido")

        clientes.append(Cliente(
            id_cliente=id_cliente,
            nome=_texto(linha["nome"]),
            email=_texto(linha["email"]).lower(),
            telefone=_texto(linha["telefone"]),
            cidade=_texto(linha["cidade"]),
            bairro=_texto(linha["bairro"]),
            plano=_texto(linha["plano"]),
            valor_mensalidade=valor_mensalidade,
            data_ativacao=data_ativacao,
            data_vencimento=data_vencimento,
            status_pagamento=_texto(linha["status_pagamento"]).lower(),
            status_contrato=_texto(linha["status_contrato"]).lower(),
            aceita_comunicados=aceita_texto == "sim",
            problemas=problemas,
        ))

    _marcar_problemas(clientes)
    return clientes


EMAIL_VAZIO = "email_vazio"
EMAIL_INVALIDO = "email_invalido"
EMAIL_DUPLICADO = "email_duplicado"
PROBLEMAS_EMAIL = {EMAIL_VAZIO, EMAIL_INVALIDO, EMAIL_DUPLICADO}


def _marcar_problemas(clientes: list[Cliente]) -> None:
    repetidos = {e for e, n in Counter(c.email for c in clientes if c.email).items() if n > 1}
    for c in clientes:
        if not c.nome:
            c.problemas.append("nome_vazio")
        if not c.email:
            c.problemas.append(EMAIL_VAZIO)
        elif not REGEX_EMAIL.match(c.email):
            c.problemas.append(EMAIL_INVALIDO)
        if c.email and c.email in repetidos:
            c.problemas.append(EMAIL_DUPLICADO)
        if c.status_pagamento not in STATUS_PAGAMENTO_VALIDOS:
            c.problemas.append("status_pagamento_invalido")
        if c.status_contrato not in STATUS_CONTRATO_VALIDOS:
            c.problemas.append("status_contrato_invalido")


if __name__ == "__main__":
    todos = carregar_clientes()
    print(f"{len(todos)} clientes carregados\n")
    print("Situação das faturas:", dict(Counter(c.situacao_fatura for c in todos)))
    print("\nClientes com problemas nos dados:")
    for c in todos:
        if c.problemas:
            print(f"  {c.id_cliente} | {c.nome} | {c.email or '(vazio)'} | {c.problemas}")

