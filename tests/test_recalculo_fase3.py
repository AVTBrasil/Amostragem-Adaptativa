import csv
import unittest

from scripts.recalcular_fase3 import RESULTADOS, gerar_csv, simular, validar_revisao
from src.metricas import adaptativa_com_judge, adaptativa_por_concordancia, anexar_aprovacoes, fixa


def problema(numeros, gabarito, scores=None):
    registro = {"indice": 1, "respostas": [{"numero": n} for n in numeros], "gabarito": gabarito}
    if scores is None:
        return registro
    return anexar_aprovacoes([registro], [{"indice": 1, "scores": scores}])[0]


class TestParadas(unittest.TestCase):
    def test_parada_no_passo_15_e_antecipada_no_passo_16_nao(self):
        for faltantes, antecipada in [(12, True), (13, False)]:
            with self.subTest(faltantes=faltantes):
                numeros = [None] * faltantes + [8] * (16 - faltantes)
                d = simular(problema(numeros, 7), adaptativa_por_concordancia(0.90), 0.90)
                self.assertEqual(d.geracoes, faltantes + 3)
                self.assertEqual(d.antecipada, antecipada)
                self.assertEqual(d.aceite_passo_16, not antecipada)
                self.assertEqual(d.primeiro_beta_passo_16, not antecipada)
                self.assertFalse(d.acerto)

    def test_judge_usa_score_original_da_primeira_ocorrencia_util(self):
        numeros = [None] * 13 + [8, 8, 8]
        for score, aceita in [(0.5, True), (0.49, False)]:
            with self.subTest(score=score):
                reg = problema(numeros, 8, [1] * 13 + [score, 1, 1])
                d = simular(reg, adaptativa_com_judge(0.90), 0.90)
                self.assertEqual(d.aceite_passo_16, aceita)
                self.assertFalse(d.antecipada)
                self.assertTrue(d.beta_passo_16)
                self.assertEqual(d.consultas, 1)
                self.assertEqual(d.consultas_passo_16, 1)
                self.assertTrue(d.acerto)

    def test_lider_vetado_anteriormente_nao_gera_nova_consulta_no_passo_16(self):
        d = simular(problema([8] * 16, 8, [0] * 16), adaptativa_com_judge(0.95), 0.95)
        self.assertTrue(d.beta_passo_16)
        self.assertFalse(d.primeiro_beta_passo_16)
        self.assertFalse(d.aceite_passo_16)
        self.assertEqual(d.consultas, 1)
        self.assertEqual(d.consultas_passo_16, 0)

    def test_novo_lider_pode_gerar_segunda_consulta_no_passo_16(self):
        numeros = [7] * 3 + [None] * 5 + [8] * 8
        scores = [0] * 8 + [1] * 8
        d = simular(problema(numeros, 8, scores), adaptativa_com_judge(0.90), 0.90)
        self.assertTrue(d.aceite_passo_16)
        self.assertFalse(d.primeiro_beta_passo_16)
        self.assertEqual(d.consultas, 2)
        self.assertEqual(d.consultas_passo_16, 1)

    def test_baseline_conta_geracoes_mesmo_sem_voto(self):
        d = simular(problema([None] * 16, 8), fixa(4))
        self.assertEqual(d.geracoes, 4)
        self.assertTrue(d.sem_resposta)
        self.assertFalse(d.acerto or d.beta_passo_16 or d.antecipada)


class TestRevisao(unittest.TestCase):
    def setUp(self):
        self.pendentes = [{"indice": 1, "posicao": 2, "estado": "ambiguo"}]
        self.textos = {(1, 2): "Tentei outros valores.\nO total é 5."}
        self.resolucao = {
            "indice": 1, "posicao": 2, "estado_p02": "ambiguo", "estado": "resolvido", "valor": 5,
            "motivo": "conclusao", "linha": 2, "evidencia": "total é 5",
        }

    def test_revisao_deduplicada_e_com_cobertura_integral(self):
        self.assertEqual(validar_revisao(self.pendentes, [self.resolucao], self.textos), {(1, 2): self.resolucao})
        with self.assertRaisesRegex(ValueError, "duplicada"):
            validar_revisao(self.pendentes, [self.resolucao] * 2, self.textos)
        with self.assertRaisesRegex(ValueError, "Faltam"):
            validar_revisao(self.pendentes, [], self.textos)

    def test_evidencia_precisa_existir_na_posicao_registrada(self):
        with self.assertRaisesRegex(ValueError, "Evidência"):
            validar_revisao(self.pendentes, [{**self.resolucao, "linha": 1}], self.textos)
        with self.assertRaisesRegex(ValueError, "Evidência"):
            validar_revisao(self.pendentes, [{**self.resolucao, "evidencia": "total é 6"}], self.textos)

    def test_revisao_nao_preenche_valor_ambiguo(self):
        decisao = {**self.resolucao, "estado": "ambiguo", "motivo": "escalas_alternativas"}
        with self.assertRaisesRegex(ValueError, "Valor preenchido"):
            validar_revisao(self.pendentes, [decisao], self.textos)


class TestExperimentoRecalculado(unittest.TestCase):
    def test_recalculo_reproduz_csv_historico_e_derivado(self):
        conteudo = gerar_csv()
        self.assertEqual(conteudo, RESULTADOS.read_bytes())
        linhas = list(csv.DictReader(conteudo.decode("utf-8").splitlines()))
        self.assertEqual(len(linhas), 28)
        for r in linhas:
            with self.subTest(politica=r["politica"], estrategia=r["estrategia"]):
                self.assertEqual(int(r["problemas"]), 200)
                self.assertEqual(int(r["geracoes_totais"]) + int(r["geracoes_economizadas"]), 3200)
                self.assertLessEqual(int(r["paradas_antecipadas_incorretas"]), int(r["paradas_antecipadas"]))
                self.assertLessEqual(int(r["aceites_no_passo_16"]), int(r["beta_no_passo_16"]))
                self.assertLessEqual(int(r["consultas_judge_no_passo_16"]), int(r["consultas_judge_totais"]))
        corrigida = next(r for r in linhas if r["politica"] == "corrigida")
        self.assertEqual(int(corrigida["geracoes_sem_voto"]), 68)
        self.assertEqual(int(corrigida["respostas_ambiguas"]), 27)
        self.assertEqual(int(corrigida["respostas_invalidas"]), 41)
