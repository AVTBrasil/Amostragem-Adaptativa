import unittest

from scipy.stats import beta

from scripts.analisar_limiares import (
    BETAS, JUDGES, carregar, classificar, conferir_principal, eventos, exemplos, prob_beta, trajetoria, varrer,
)
from src.parada import adaptativa, adaptativa_judge, parar


class TestBeta(unittest.TestCase):
    def test_formula_e_decisao_coincidem_com_scipy_em_todos_os_pares_possiveis(self):
        for v1 in range(1, 17):
            for v2 in range(min(v1, 16 - v1) + 1):
                with self.subTest(v1=v1, v2=v2):
                    p = prob_beta(v1, v2)
                    self.assertAlmostEqual(p, beta.sf(.5, v1 + 1, v2 + 1), places=14)
                    for limiar in BETAS:
                        self.assertEqual(p >= limiar, parar([1] * v1 + [2] * v2, limiar))

    def test_empate_sem_voto_e_concorrentes_singleton(self):
        passos = trajetoria([None, 4, 5, 6, 4], [0, .5, .5, .5, .5])
        self.assertIsNone(passos[0].beta)
        self.assertEqual((passos[2].lider, passos[2].beta), (4, .5))
        self.assertEqual((passos[4].v1, passos[4].v2, passos[4].beta), (2, 1, .6875))
        self.assertEqual(passos[4].primeira_posicao, 2)

    def test_trajetoria_equivale_aos_algoritmos_de_producao(self):
        sequencias = [
            [None, 3, 3, 3, 5, 5, 5, 5, 5, 5, 3, 5, 5, 5, None, None],
            [8] * 16,
            [None] * 13 + [9, 9, 9],
        ]
        scores = [.1, .4, .2, .3, .85, .1, .7, .9, .4, .1, .7, .3, .85, .75, .4, .8]
        for numeros in sequencias:
            passos = trajetoria(numeros, scores)
            for b in BETAS:
                for j in (None, *JUDGES):
                    acoes = tuple(eventos(passos, b, j))
                    n = next((p for p, e in enumerate(acoes, 1) if e in ("beta aceito", "judge aceitou")), None)
                    consultas = sum(e in ("judge aceitou", "judge vetou") for e in acoes)
                    esperado = (passos[(n or 16) - 1].lider, n or 16, n is not None, consultas)
                    if j is None:
                        obtido = (*adaptativa(numeros, b), 0)
                    else:
                        obtido = adaptativa_judge(numeros, [s >= j for s in scores], b)
                    self.assertEqual(obtido, esperado)


class TestAnalise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = carregar()
        cls.passos = {i: trajetoria(n, s) for i, (n, s, _) in cls.dados.items()}

    def test_grade_e_reproducao_dos_resultados_principais(self):
        linhas = varrer(self.dados, self.passos)
        self.assertEqual(len(linhas), 43)
        self.assertEqual(sum(r["analise"] == "principal" for r in linhas), 7)
        conferir_principal(linhas)
        for r in linhas:
            self.assertLessEqual(r["paradas_antecipadas_incorretas"], r["paradas_antecipadas"])
            self.assertEqual(r["geracoes_economizadas"] + r["geracoes_totais"], 3200)

    def test_confusao_e_denominadores_do_judge(self):
        linhas = classificar(self.dados)
        self.assertEqual(len(linhas), 8)
        principal = next(r for r in linhas if r["analise"] == "principal")
        self.assertEqual([principal[c] for c in ("n", "excluidas", "vp", "vn", "fp", "fn")],
                         [3132, 68, 238, 1531, 2, 1361])
        for r in linhas:
            self.assertEqual(sum(r[c] for c in ("vp", "vn", "fp", "fn")), r["n"])
            self.assertEqual(r["n"] + r["excluidas"], 3200)

    def test_exemplos_registram_os_16_passos_e_o_veto(self):
        linhas = exemplos(self.dados, self.passos)
        self.assertEqual(len(linhas), 48)
        for i, p in ((517, 3), (693, 7), (687, 13)):
            r = next(r for r in linhas if (r["indice"], r["passo"]) == (i, p))
            self.assertEqual(r["prob_beta"], .9375)
            self.assertEqual(r["beta_0.9_judge_None"], "beta aceito")
            self.assertEqual(r["beta_0.9_judge_0.5"], "judge vetou")
