import unittest

from scripts.auditar_extracao import RAIZ
from src.dados import extrair_gabarito, montar_problemas, sortear_indices
from src.extracao import analisar_resposta, extrair_resposta
from src.proveniencia import indexar_jsonl


# Solução registrada no output da célula 3 de a812600:amostragem_adaptativa.ipynb.
PATOS_DE_JANET = (
    "Janet sells 16 - 3 - 4 = <<16-3-4=9>>9 duck eggs a day.\n"
    "She makes 9 * 2 = $<<9*2=18>>18 every day at the farmer’s market.\n#### 18"
)


class TestGabaritoGSM8K(unittest.TestCase):
    def test_exemplos_reais_do_notebook_historico(self):
        for texto, esperado in [(PATOS_DE_JANET, 18), ("#### 26", 26)]:
            with self.subTest(esperado=esperado):
                self.assertEqual(extrair_gabarito(texto), esperado)

    def test_sinal_milhar_decimal_e_espacos(self):
        self.assertEqual(extrair_gabarito("conta\r\n  #### -1,234.50 \r\n\r\n"), -1234.5)
        self.assertEqual(extrair_gabarito("#### +0"), 0)

    def test_ausencia_de_delimitador_em_linha_final(self):
        for texto in ("", "18", "conta #### 18", "#### 18\noutra linha"):
            with self.subTest(texto=texto):
                with self.assertRaisesRegex(ValueError, "Delimitador #### ausente"):
                    extrair_gabarito(texto)

    def test_valores_malformados(self):
        for texto in ("##### 18", "####", "#### 1,2", "#### 9 bananas", "#### NaN", "#### 1 #### 2"):
            with self.subTest(texto=texto):
                with self.assertRaisesRegex(ValueError, "Gabarito GSM8K inválido"):
                    extrair_gabarito(texto)

    def test_tipo_invalido_e_estouro(self):
        with self.assertRaisesRegex(ValueError, "deve ser texto"):
            extrair_gabarito(None)
        with self.assertRaisesRegex(ValueError, "fora do intervalo"):
            extrair_gabarito("#### " + "9" * 400)

    def test_montagem_do_manifesto_sem_dataset_externo(self):
        split = [
            {"question": "Janet’s ducks lay 16 eggs per day.", "answer": PATOS_DE_JANET},
            {"question": "Outra pergunta", "answer": "#### 26"},
        ]
        indices = sortear_indices(len(split), 2, 42)
        self.assertEqual(indices, [0, 1])
        self.assertEqual(montar_problemas(split, indices), [
            {"indice": 0, "pergunta": split[0]["question"], "gabarito": 18},
            {"indice": 1, "pergunta": split[1]["question"], "gabarito": 26},
        ])


class TestRespostaNumerica(unittest.TestCase):
    def test_inteiros_decimais_moedas_e_separadores(self):
        exemplos = [
            ("Resposta final: 42", 42),
            ("Resposta final: -R$ 8,00", -8),
            ("Resposta final: $−8.00", -8),
            ("Resposta final: +€ 0,75", 0.75),
            ("Resposta final: .25", 0.25),
            ("Resposta final: 0,125", 0.125),
            ("Resposta final: 1,234.56", 1234.56),
            ("Resposta final: 1.234,56", 1234.56),
            ("Resposta final: 1,234,567", 1234567),
            ("Resposta final: 1.234.567", 1234567),
            ("Resposta final: 1\u202f234,50", 1234.50),
            ("Resposta final: 1 234", 1234),
            ("Resposta final: 30 m2", 30),
            ("Resposta final: 30%", 30),
        ]
        for texto, esperado in exemplos:
            with self.subTest(texto=texto):
                self.assertEqual(extrair_resposta(texto), esperado)
                self.assertEqual(analisar_resposta(texto).estado, "extraido")

    def test_marcadores_e_limites_do_trecho_final(self):
        exemplos = [
            ("Calculei 20.\n**Resposta final:** 4\n\nNota: custa 50.", 4),
            ("Final answer: 4", 4),
            ("Final resposta: 4", 4),
            ("Resposta final\n4", 4),
            ("#### 4", 4),
            ("Tentei 20.\nAo final, 4 reais.", 4),
            ("Calculei 20.\n\\boxed{4}\n\\]", 4),
            ("Resposta final: 4.\nResposta final: 4,0.", 4),
        ]
        for texto, esperado in exemplos:
            with self.subTest(texto=texto):
                self.assertEqual(extrair_resposta(texto), esperado)

    def test_multiplos_valores_e_expressoes_sinalizados(self):
        exemplos = [
            ("Resposta final: 3 ou 5", "multiplos_valores", ("3", "5")),
            ("Resposta final: 3\nResposta final: 5", "multiplos_valores", ("3", "5")),
            ("Resposta final: 1,234", "formato_numerico", ("1,234",)),
            ("Resposta final: 12.875", "formato_numerico", ("12.875",)),
            ("Resposta final: 1e3", "formato_numerico", ("1e3",)),
            ("Resposta final: 12,34,567", "formato_numerico", ("12,34,567",)),
            ("Resposta final: 1234 567", "formato_numerico", ("1234 567",)),
            ("Resposta final: 1/1", "fracao_ou_expressao", ("1", "1")),
            ("Resposta final: 2+2", "fracao_ou_expressao", ("2", "2")),
        ]
        for texto, motivo, candidatos in exemplos:
            with self.subTest(texto=texto):
                resultado = analisar_resposta(texto)
                self.assertEqual(resultado.estado, "ambiguo")
                self.assertEqual(resultado.motivo, motivo)
                self.assertEqual(resultado.candidatos, candidatos)
                self.assertIsNone(resultado.valor)

    def test_sem_valor_nao_recupera_numeros_do_raciocinio(self):
        for texto in ("", "Calculei 20.\nResposta final: impossível.", "Calculei 20.\nInconclusivo."):
            with self.subTest(texto=texto):
                resultado = analisar_resposta(texto)
                self.assertEqual(resultado.estado, "sem_valor")
                self.assertIsNone(resultado.valor)

    def test_regressoes_em_textos_historicos(self):
        respostas = indexar_jsonl(RAIZ / "data/respostas.jsonl")
        for indice, posicao, antes, esperado in [
            (608, 5, 800.0, 8.0), (608, 11, 250.0, 2.5),
            (74, 13, 8800.0, 88.0), (74, 15, 8800.0, 88.0),
            (1067, 11, 245.0, 2.45),
        ]:
            with self.subTest(indice=indice, posicao=posicao):
                resposta = respostas[indice]["respostas"][posicao - 1]
                self.assertEqual(resposta["numero"], antes)
                self.assertEqual(extrair_resposta(resposta["texto"]), esperado)
