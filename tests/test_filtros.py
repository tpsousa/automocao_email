"""Testes das regras de elegibilidade (clientes montados em memória)."""
from datetime import date, timedelta

import pytest

import filtros
from clientes import EMAIL_DUPLICADO, EMAIL_INVALIDO, EMAIL_VAZIO, Cliente


def make_cliente(**overrides) -> Cliente:
    """Cliente válido por padrão; sobrescreva só o que importa no teste."""
    dados = {
        "id_cliente": 1,
        "nome": "Cliente Teste",
        "email": "cliente@example.com",
        "telefone": "",
        "cidade": "",
        "bairro": "",
        "plano": "",
        "valor_mensalidade": 100.0,
        "data_ativacao": date.today() - timedelta(days=30),
        "data_vencimento": date.today() + timedelta(days=3),
        "status_pagamento": "pendente",
        "status_contrato": "ativo",
        "aceita_comunicados": True,
        "problemas": [],
    }
    dados.update(overrides)
    return Cliente(**dados)


# ---------- Validação do parâmetro dias ----------

@pytest.mark.parametrize("dias", [0, -1, -30])
def test_dias_menor_que_um_levanta_value_error(dias):
    with pytest.raises(ValueError, match=r"dias deve ser >= 1"):
        filtros.lembrete_vencimento([], dias)
    with pytest.raises(ValueError, match=r"dias deve ser >= 1"):
        filtros.atraso([], dias)


@pytest.mark.parametrize("dias", ["3", 3.0, None, True])
def test_dias_com_tipo_invalido_levanta_type_error(dias):
    with pytest.raises(TypeError, match=r"dias deve ser um inteiro"):
        filtros.lembrete_vencimento([], dias)
    with pytest.raises(TypeError, match=r"dias deve ser um inteiro"):
        filtros.atraso([], dias)


def test_dias_validos_continuam_funcionando():
    lembrete = make_cliente(data_vencimento=date.today() + timedelta(days=1))
    atrasado = make_cliente(data_vencimento=date.today() - timedelta(days=1))

    assert filtros.lembrete_vencimento([lembrete], 1) == [lembrete]
    assert filtros.atraso([atrasado], 1) == [atrasado]
    assert filtros.atraso([atrasado], 2) == []


# ---------- Problemas de e-mail ----------

@pytest.mark.parametrize("problema", [EMAIL_VAZIO, EMAIL_INVALIDO, EMAIL_DUPLICADO])
def test_email_com_problema_nao_e_utilizavel(problema):
    c = make_cliente(problemas=[problema])

    assert filtros.email_utilizavel(c) is False
    assert filtros.pode_receber_transacional(c) is False
    assert filtros.lembrete_vencimento([c], 3) == []
    assert filtros.vence_hoje([c]) == []
    assert filtros.atraso([c], 5) == []
    assert filtros.marketing([c]) == []

    for tipo in ("lembrete", "vence_hoje", "atraso", "marketing"):
        assert filtros.motivo_descarte(c, tipo) == problema


def test_email_valido_e_utilizavel():
    c = make_cliente()
    assert filtros.email_utilizavel(c) is True
    assert filtros.pode_receber_transacional(c) is True


# ---------- Contrato ----------

@pytest.mark.parametrize(
    ("status", "motivo"),
    [("suspenso", "contrato_suspenso"), ("cancelado", "contrato_cancelado")],
)
def test_contrato_nao_ativo(status, motivo):
    c = make_cliente(status_contrato=status)

    assert filtros.contrato_ativo(c) is False
    assert filtros.pode_receber_transacional(c) is False
    assert filtros.lembrete_vencimento([c], 3) == []
    assert filtros.marketing([c]) == []

    for tipo in ("lembrete", "vence_hoje", "atraso", "marketing"):
        assert filtros.motivo_descarte(c, tipo) == motivo


# ---------- Marketing x cobrança ----------

def test_nao_aceita_comunicados_exclui_so_marketing():
    c = make_cliente(aceita_comunicados=False)

    assert filtros.aceita_marketing(c) is False
    assert filtros.marketing([c]) == []
    assert filtros.motivo_descarte(c, "marketing") == "nao_aceita_comunicados"

    # Cobrança não depende de consentimento de marketing.
    assert filtros.lembrete_vencimento([c], 3) == [c]
    assert filtros.motivo_descarte(c, "lembrete") is None


def test_marketing_elegivel():
    c = make_cliente()

    assert filtros.motivo_descarte(c, "marketing") is None
    assert filtros.marketing([c]) == [c]


# ---------- Fatura / janela ----------

def test_fatura_paga_nao_recebe_cobranca():
    c = make_cliente(status_pagamento="pago",
                     data_vencimento=date.today() - timedelta(days=5))

    for tipo in ("lembrete", "vence_hoje", "atraso"):
        assert filtros.motivo_descarte(c, tipo) == "fatura_paga"

    assert filtros.lembrete_vencimento([c], 5) == []
    assert filtros.vence_hoje([c]) == []
    assert filtros.atraso([c], 5) == []


def test_fora_da_janela_por_fase():
    futuro = make_cliente(data_vencimento=date.today() + timedelta(days=10))
    assert filtros.motivo_descarte(futuro, "vence_hoje") == "fora_da_janela"
    assert filtros.motivo_descarte(futuro, "atraso") == "fora_da_janela"

    atrasado = make_cliente(data_vencimento=date.today() - timedelta(days=2))
    assert filtros.motivo_descarte(atrasado, "lembrete") == "fora_da_janela"
    assert filtros.motivo_descarte(atrasado, "vence_hoje") == "fora_da_janela"


@pytest.mark.parametrize(
    ("tipo", "delta"),
    [("lembrete", 3), ("vence_hoje", 0), ("atraso", -1)],
)
def test_motivo_none_quando_elegivel(tipo, delta):
    c = make_cliente(data_vencimento=date.today() + timedelta(days=delta))
    assert filtros.motivo_descarte(c, tipo) is None


def test_tipo_invalido_levanta_value_error():
    with pytest.raises(ValueError, match=r"tipo inválido"):
        filtros.motivo_descarte(make_cliente(), "outro")
