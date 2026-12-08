import ipaddress
import json
import re
from urllib.parse import urlsplit

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST


def inicio(request):
    return render(request, "index.html")


REGRAS_TEXTO = [
    (
        re.compile(
            r"\b(?:urgente|imediatamente|última chance|ultima chance|"
            r"prazo final|bloqueada|bloqueado|suspensa|suspenso)\b",
            re.IGNORECASE,
        ),
        15,
        "A mensagem usa urgência ou ameaça para pressionar.",
        "Confirme a situação pelo aplicativo ou canal oficial.",
        "golpe",
    ),
    (
        re.compile(
            r"\b(?:informe|digite|confirme|envie|atualize)"
            r"\b.{0,45}\b(?:senha|código|codigo|token|dados bancários|dados bancarios)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        45,
        "A mensagem pede senha, código ou outro dado sensível.",
        "Não compartilhe senhas ou códigos de segurança.",
        "phishing",
    ),
    (
        re.compile(
            r"\b(?:pague agora|pague hoje|faça um pix|faca um pix|"
            r"regularize o pagamento|pagamento urgente|boleto vencido)\b",
            re.IGNORECASE,
        ),
        25,
        "A mensagem pressiona para fazer um pagamento.",
        "Confirme a cobrança pelo aplicativo ou canal oficial.",
        "cobranca",
    ),
    (
        re.compile(
            r"\b(?:ganhou|prêmio|premio|sorteio|foi contemplado|foi contemplada)"
            r"\b.{0,45}\b(?:resgate|clique|cadastre|taxa|pagamento)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        20,
        "A mensagem associa prêmio ou sorteio a uma ação ou pagamento.",
        "Desconfie de prêmios que exigem pagamento ou dados pessoais.",
        "premio",
    ),
    (
        re.compile(
            r"\b(?:pague|pagamento|pix|taxa|tarifa)\b.{0,45}"
            r"\b(?:entrega|encomenda|rastreio|transportadora|correios)\b"
            r"|\b(?:entrega|encomenda|rastreio)\b.{0,45}"
            r"\b(?:taxa|tarifa|pagamento|pague|pix|liberar|liberação|liberacao)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        25,
        "A mensagem pede pagamento relacionado a uma entrega.",
        "Confira a entrega pelo aplicativo ou canal oficial da transportadora.",
        "entrega",
    ),
    (
        re.compile(
            r"\b(?:mudei de número|mudei de numero|troquei de número|"
            r"troquei de numero|meu novo número|meu novo numero|"
            r"esse é meu novo|esse e meu novo|"
            r"salva (?:esse|este|meu) (?:novo )?(?:número|numero|contato))\b",
            re.IGNORECASE,
        ),
        25,
        "A pessoa diz ter trocado de número, tática comum do golpe do falso parente.",
        "Ligue para o número antigo da pessoa ou confirme por outro meio antes de responder.",
        "parente",
    ),
    (
        re.compile(
            r"\b(?:me (?:manda|mande|empresta|empreste|transfere|faz|faça|faca)|"
            r"preciso (?:de|que)|precisando(?: de)?|precisava(?: de)?|"
            r"pode me (?:emprestar|mandar|fazer|ajudar)|"
            r"consegue me (?:emprestar|mandar|fazer|ajudar))\b"
            r".{0,40}\b(?:pix|dinheiro|transferência|transferencia|emprestado)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        25,
        "A mensagem pede dinheiro ou Pix.",
        "Não transfira dinheiro sem confirmar por voz, ligando para o número que você já conhece.",
        "parente",
    ),
    (
        re.compile(
            r"\b(?:vaga|vagas|emprego|contratação|contratacao|trabalho remoto|"
            r"trabalho em casa|home office)\b.{0,60}"
            r"\b(?:taxa|pague|pagamento|depósito|deposito|kit|uniforme|"
            r"curso obrigatório|curso obrigatorio)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        25,
        "A oferta de emprego exige pagamento antecipado.",
        "Empresas sérias não cobram para contratar. Pesquise a empresa em canais oficiais.",
        "emprego",
    ),
    (
        re.compile(
            r"\b(?:ganhe|ganhar|renda extra de|receba)\b.{0,30}"
            r"\b(?:por dia|por hora|por semana|diários|diarios)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        20,
        "A mensagem promete ganho fácil e rápido.",
        "Desconfie de promessas de dinheiro fácil, principalmente se pedirem pagamento ou dados.",
        "emprego",
    ),
    (
        re.compile(
            r"\b(?:compra|transação|transacao|movimentação|movimentacao|"
            r"transferência|transferencia)\s+(?:suspeita|não reconhecida|"
            r"nao reconhecida|não autorizada|nao autorizada|em análise|em analise)\b",
            re.IGNORECASE,
        ),
        20,
        "A mensagem alerta sobre uma compra ou transação suspeita.",
        "Não ligue para números da mensagem. Use o telefone que está no verso do cartão ou no app.",
        "suporte",
    ),
    (
        re.compile(
            r"\b(?:central de segurança|central de seguranca|setor de fraudes|"
            r"setor de segurança|setor de seguranca|departamento de fraudes)\b",
            re.IGNORECASE,
        ),
        20,
        "A mensagem se apresenta como setor de segurança ou fraudes.",
        "Não ligue para números da mensagem. Use o telefone que está no verso do cartão ou no app.",
        "suporte",
    ),
    (
        re.compile(
            r"\b(?:anydesk|teamviewer|rustdesk|acesso remoto)\b",
            re.IGNORECASE,
        ),
        40,
        "A mensagem pede para instalar um programa de acesso remoto.",
        "Nunca instale programas de acesso remoto a pedido de quem entrou em contato com você.",
        "suporte",
    ),
]

CATEGORIAS_COM_NEGACAO = {"phishing", "suporte"}

REGEX_LINK = re.compile(
    r"""(?i)\b(?:https?://|www\.)[^\s<>'"]+|"""
    r"""(?<![@\w.-])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>'"]*)?"""
)

ENCURTADORES = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl",
    "cutt.ly", "is.gd", "rebrand.ly", "ow.ly",
}

MARCAS = (
    "caixa", "paypal", "nubank", "itau", "bradesco",
    "amazon", "mercadolivre", "correios",
)

DOMINIOS_OFICIAIS = {
    "caixa.gov.br",
    "paypal.com",
    "paypal.com.br",
    "nubank.com.br",
    "itau.com.br",
    "itau.com",
    "bradesco.com.br",
    "bradesco",
    "bradescoseguros.com.br",
    "bradescocartoes.com.br",
    "amazon.com",
    "amazon.com.br",
    "amazonaws.com",
    "mercadolivre.com.br",
    "mercadolivre.com",
    "correios.com.br",
}


def dominio_e_oficial(dominio):
    return any(
        dominio == oficial or dominio.endswith(f".{oficial}")
        for oficial in DOMINIOS_OFICIAIS
    )


def normalizar_dominio_para_comparacao(rotulo):
    equivalencias = str.maketrans({"l": "i", "1": "i", "0": "o"})
    return rotulo.casefold().translate(equivalencias)


def contexto_tem_negacao(conteudo, inicio):
    separadores = ".!?;\n"
    inicio_frase = max(
        (conteudo.rfind(sinal, 0, inicio) for sinal in separadores),
        default=-1,
    ) + 1

    contexto = conteudo[inicio_frase:inicio].casefold()
    return bool(
        re.search(r"\b(?:não|nao|nunca|jamais|evite)\b", contexto)
    )


def analisar_conteudo(conteudo):
    alertas = []
    pontuacao = 0
    categorias = []
    texto = conteudo.lower()

    for regra, peso, motivo, recomendacao, categoria in REGRAS_TEXTO:
        for correspondencia in regra.finditer(conteudo):
            inicio, fim = correspondencia.span()
            if (
                categoria in CATEGORIAS_COM_NEGACAO
                and contexto_tem_negacao(conteudo, inicio)
            ):
                continue
            alertas.append({
                "trecho": conteudo[inicio:fim],
                "motivo": motivo,
                "inicio": inicio,
                "fim": fim,
                "recomendacao": recomendacao,
                "peso": peso,
                "origem": "texto",
            })
            pontuacao += peso
            categorias.append(categoria)

    for correspondencia in REGEX_LINK.finditer(conteudo):
        link = correspondencia.group().rstrip(".,;:!?)]}")
        if not link:
            continue

        inicio = correspondencia.start()
        fim = inicio + len(link)
        endereco = link if "://" in link else f"https://{link}"
        partes = urlsplit(endereco)
        dominio = (partes.hostname or "").lower()

        if not dominio:
            continue

        sinais_do_link = []

        if any(
            dominio == encurtador or dominio.endswith(f".{encurtador}")
            for encurtador in ENCURTADORES
        ):
            sinais_do_link.append((
                20,
                "O link é encurtado e esconde o endereço de destino.",
            ))
        if partes.username or partes.password:
            sinais_do_link.append((
                30,
                "O endereço contém informações que podem confundir sobre o domínio.",
            ))

        try:
            ipaddress.ip_address(dominio)
            sinais_do_link.append((
                30,
                "O link usa um endereço IP em vez de um domínio comum.",
            ))
        except ValueError:
            pass

        if "xn--" in dominio:
            sinais_do_link.append((
                25,
                "O domínio contém caracteres codificados que podem imitar outros nomes.",
            ))

        if not dominio_e_oficial(dominio):
            for rotulo in dominio.split("."):
                rotulo_normalizado = normalizar_dominio_para_comparacao(rotulo)
                marca_parecida = next(
                    (
                        marca
                        for marca in MARCAS
                        if normalizar_dominio_para_comparacao(marca) in rotulo_normalizado
                        and rotulo != marca
                    ),
                    None,
                )
                if marca_parecida:
                    sinais_do_link.append((
                        25,
                        f"O domínio contém uma grafia parecida com a marca {marca_parecida.upper()}.",
                    ))
                    break

        for peso, motivo in sinais_do_link:
            alertas.append({
                "trecho": link,
                "motivo": motivo,
                "inicio": inicio,
                "fim": fim,
                "recomendacao": (
                    "Não abra o link. Acesse o serviço pelo aplicativo "
                    "ou endereço oficial."
                ),
                "peso": peso,
                "origem": "link",
            })
            pontuacao += peso
            categorias.append("link")

    pontuacao = min(pontuacao, 100)

    if pontuacao >= 45:
        risco = "alto"
    elif pontuacao >= 20:
        risco = "médio"
    else:
        risco = "baixo"

    if not alertas:
        categoria = "Nenhum tipo identificado"
    elif "phishing" in categorias:
        categoria = "Possível phishing"
    elif "suporte" in categorias:
        categoria = "Possível falso suporte do banco"
    elif "parente" in categorias:
        categoria = "Possível golpe do falso parente ou amigo"
    elif "emprego" in categorias:
        categoria = "Possível falsa vaga de emprego"
    elif "cobranca" in categorias:
        categoria = "Possível falsa cobrança"
    elif "premio" in categorias:
        categoria = "Possível falso prêmio"
    elif "link" in categorias and any(
        palavra in texto for palavra in ("entrega", "encomenda", "rastreio", "correios")
    ):
        categoria = "Possível falsa entrega"
    elif "entrega" in categorias:
        categoria = "Possível falsa entrega"
    else:
        categoria = "Possível golpe"

    recomendacoes = list(dict.fromkeys(
        alerta["recomendacao"] for alerta in alertas
    ))

    if not recomendacoes:
        recomendacoes.append(
            "Nenhum sinal conhecido foi encontrado. Isso não garante que "
            "o conteúdo seja seguro."
        )

    alertas_para_pagina = [
        {
            chave: alerta[chave]
            for chave in ("trecho", "motivo", "inicio", "fim")
        }
        for alerta in alertas
    ]

    return {
        "risco": risco,
        "pontuacao": pontuacao,
        "categoria": categoria,
        "alertas": alertas_para_pagina,
        "recomendacoes": recomendacoes,
    }


@require_POST
def analisar_api(request):
    try:
        dados = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"erro": "Envie os dados em formato JSON válido."},
            status=400,
        )

    if not isinstance(dados, dict):
        return JsonResponse({"erro": "O conteúdo enviado é inválido."}, status=400)

    conteudo = dados.get("conteudo")

    if not isinstance(conteudo, str) or not conteudo.strip():
        return JsonResponse(
            {"erro": "Cole uma mensagem ou link para analisar."},
            status=400,
        )

    conteudo = conteudo.strip()

    if len(conteudo) > 5000:
        return JsonResponse(
            {"erro": "O conteúdo deve ter no máximo 5000 caracteres."},
            status=400,
        )

    return JsonResponse(analisar_conteudo(conteudo))