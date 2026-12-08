import json

from django.test import TestCase
from django.urls import reverse

from .views import analisar_conteudo


class AnaliseDeConteudoTests(TestCase):

    def test_mensagem_comum_tem_risco_baixo(self):
        resultado = analisar_conteudo("Oi, tudo bem? Vamos almoçar amanhã?")
        self.assertEqual(resultado["risco"], "baixo")
        self.assertEqual(resultado["alertas"], [])
        self.assertEqual(resultado["categoria"], "Nenhum tipo identificado")

    def test_pedido_de_senha_com_urgencia_e_phishing_de_risco_alto(self):
        resultado = analisar_conteudo(
            "Urgente! Sua conta foi bloqueada. Informe sua senha pelo link."
        )
        self.assertEqual(resultado["risco"], "alto")
        self.assertEqual(resultado["categoria"], "Possível phishing")

    def test_orientacao_de_seguranca_com_negacao_nao_gera_alerta(self):
        resultado = analisar_conteudo("Nunca informe sua senha a ninguém.")
        self.assertEqual(resultado["risco"], "baixo")
        self.assertEqual(resultado["alertas"], [])

    def test_link_encurtado_gera_alerta(self):
        resultado = analisar_conteudo("Veja: bit.ly/abc123")
        self.assertEqual(resultado["risco"], "médio")
        self.assertTrue(
            any("encurtado" in alerta["motivo"] for alerta in resultado["alertas"])
        )

    def test_link_com_endereco_ip_gera_alerta(self):
        resultado = analisar_conteudo("Acesse http://192.168.0.1/login")
        self.assertTrue(
            any("endereço IP" in alerta["motivo"] for alerta in resultado["alertas"])
        )

    def test_alerta_marca_o_trecho_correto(self):
        conteudo = "Veja: bit.ly/abc123"
        alerta = analisar_conteudo(conteudo)["alertas"][0]
        self.assertEqual(conteudo[alerta["inicio"]:alerta["fim"]], alerta["trecho"])

    def test_dominio_oficial_da_marca_nao_gera_alerta(self):
        resultado = analisar_conteudo("Acesse paypal.com")
        self.assertEqual(resultado["alertas"], [])

    def test_dominio_que_imita_marca_com_numero_gera_alerta(self):
        resultado = analisar_conteudo("Acesse paypa1.com agora")
        self.assertTrue(
            any("PAYPAL" in alerta["motivo"] for alerta in resultado["alertas"])
        )

    def test_dominio_que_imita_marca_com_palavra_extra_gera_alerta(self):
        resultado = analisar_conteudo("Promoção em amazon-ofertas.com")
        self.assertTrue(
            any("AMAZON" in alerta["motivo"] for alerta in resultado["alertas"])
        )


class DominiosOficiaisTests(TestCase):
    def test_amazonaws_nao_e_marcado_como_imitacao(self):
        resultado = analisar_conteudo("Arquivo em https://s3.amazonaws.com/relatorio")
        self.assertEqual(resultado["alertas"], [])

    def test_site_legitimo_do_mesmo_grupo_nao_e_marcado(self):
        resultado = analisar_conteudo("Acesse https://www.bradescoseguros.com.br")
        self.assertEqual(resultado["alertas"], [])

    def test_subdominio_oficial_nao_e_marcado(self):
        resultado = analisar_conteudo("Entre em https://internetbanking.caixa.gov.br")
        self.assertEqual(resultado["alertas"], [])

    def test_dominio_falso_terminado_em_nome_oficial_e_marcado(self):
        resultado = analisar_conteudo("Acesse caixa-gov.br.com agora")
        self.assertNotEqual(resultado["alertas"], [])


class NovosTiposDeGolpeTests(TestCase):
    def test_falso_parente_estou_precisando_de_pix_e_risco_alto(self):
        resultado = analisar_conteudo(
            "Oi mãe, mudei de número. Estou precisando de um pix de 500 reais."
        )
        self.assertEqual(resultado["risco"], "alto")

    def test_falso_parente_precisava_de_dinheiro_e_risco_alto(self):
        resultado = analisar_conteudo(
            "Pai, troquei de número. Precisava de um dinheiro emprestado hoje."
        )
        self.assertEqual(resultado["risco"], "alto")

    def test_falso_parente_com_pedido_de_pix_e_risco_alto(self):
        resultado = analisar_conteudo(
            "Oi mãe, mudei de número. Me manda um pix de 500 que eu devolvo amanhã"
        )
        self.assertEqual(resultado["risco"], "alto")
        self.assertEqual(
            resultado["categoria"], "Possível golpe do falso parente ou amigo"
        )

    def test_falsa_vaga_com_taxa(self):
        resultado = analisar_conteudo(
            "Vaga para trabalho em casa! Para garantir sua vaga, pague a taxa de R$ 50."
        )
        self.assertEqual(resultado["categoria"], "Possível falsa vaga de emprego")
        self.assertNotEqual(resultado["risco"], "baixo")

    def test_promessa_de_ganho_por_dia(self):
        resultado = analisar_conteudo("Ganhe R$ 300 por dia trabalhando de casa")
        self.assertEqual(resultado["categoria"], "Possível falsa vaga de emprego")

    def test_falso_suporte_do_banco(self):
        resultado = analisar_conteudo(
            "Identificamos uma compra suspeita no seu cartão. "
            "Ligue para a central de segurança."
        )
        self.assertEqual(resultado["categoria"], "Possível falso suporte do banco")
        self.assertEqual(resultado["risco"], "médio")

    def test_pedido_de_acesso_remoto_com_falso_suporte_e_risco_alto(self):
        resultado = analisar_conteudo(
            "Aqui é do setor de fraudes. Instale o AnyDesk para cancelarmos a compra."
        )
        self.assertEqual(resultado["risco"], "alto")

    def test_orientacao_contra_acesso_remoto_nao_gera_alerta(self):
        resultado = analisar_conteudo(
            "Nunca instale AnyDesk a pedido de quem ligou para você."
        )
        self.assertEqual(resultado["alertas"], [])

    def test_pergunta_sobre_valor_de_conta_nao_vira_golpe(self):
        resultado = analisar_conteudo("Preciso de saber o valor da conta de luz")
        self.assertEqual(resultado["alertas"], [])

    def test_mensagem_comum_com_pedido_de_ajuda_nao_vira_golpe(self):
        resultado = analisar_conteudo("Pode me ajudar com o trabalho de amanhã?")
        self.assertEqual(resultado["alertas"], [])


class ApiAnalisarTests(TestCase):

    def postar(self, corpo):
        return self.client.post(
            reverse("analisar_api"),
            data=corpo,
            content_type="application/json",
        )

    def test_requisicao_valida_retorna_200_com_campos_esperados(self):
        resposta = self.postar(json.dumps({"conteudo": "Veja: bit.ly/abc123"}))
        self.assertEqual(resposta.status_code, 200)
        for campo in ("risco", "pontuacao", "categoria", "alertas", "recomendacoes"):
            self.assertIn(campo, resposta.json())

    def test_get_nao_e_permitido(self):
        resposta = self.client.get(reverse("analisar_api"))
        self.assertEqual(resposta.status_code, 405)

    def test_json_invalido_retorna_400(self):
        resposta = self.postar("{isso não é json")
        self.assertEqual(resposta.status_code, 400)

    def test_conteudo_vazio_retorna_400(self):
        resposta = self.postar(json.dumps({"conteudo": "   "}))
        self.assertEqual(resposta.status_code, 400)

    def test_conteudo_que_nao_e_texto_retorna_400(self):
        resposta = self.postar(json.dumps({"conteudo": 123}))
        self.assertEqual(resposta.status_code, 400)

    def test_conteudo_acima_do_limite_retorna_400(self):
        resposta = self.postar(json.dumps({"conteudo": "a" * 5001}))
        self.assertEqual(resposta.status_code, 400)


class PaginaInicialTests(TestCase):
    def test_pagina_inicial_carrega(self):
        resposta = self.client.get(reverse("inicio"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Sentinela")