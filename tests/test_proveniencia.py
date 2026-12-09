from contextlib import redirect_stderr
import importlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from scripts.auditar_extracao import RAIZ, SAIDA, carregar_experimento, comparar, serializar
from src.proveniencia import indexar_jsonl, validar_experimento, validar_vinculo_respostas


class TestProveniencia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.problemas = indexar_jsonl(RAIZ / "data/historico/problems.jsonl")
        cls.respostas = indexar_jsonl(RAIZ / "data/respostas.jsonl")
        cls.julgamentos = indexar_jsonl(RAIZ / "data/julgamentos_judge.jsonl")

    def validar(self, problemas, respostas, julgamentos):
        validar_experimento(problemas, respostas, julgamentos, n_problemas=200, n_geracoes=16)

    def test_integridade_manifesto_e_preservacao_dos_originais(self):
        self.assertEqual(carregar_experimento(RAIZ), self.respostas)
        self.assertEqual(len(self.problemas), 200)
        self.assertEqual(sum(len(r["respostas"]) for r in self.respostas.values()), 3200)
        self.assertEqual(sum(len(j["scores"]) for j in self.julgamentos.values()), 3200)

    def test_manifesto_atual_nao_corresponde_ao_historico(self):
        atual = indexar_jsonl(RAIZ / "data/problems.jsonl")
        sorteio = json.loads((RAIZ / "data/dados.json").read_bytes())
        self.assertEqual(atual.keys(), set(sorteio["indices"]))
        self.assertEqual(len(atual.keys() & self.respostas.keys()), 23)
        with self.assertRaisesRegex(ValueError, "177 índices"):
            validar_vinculo_respostas(atual, self.respostas)

    def test_divergencia_de_pergunta_ou_gabarito(self):
        indice = next(iter(self.respostas))
        for campo, valor in [("pergunta", "alterada"), ("gabarito", -999)]:
            with self.subTest(campo=campo):
                respostas = dict(self.respostas)
                respostas[indice] = {**respostas[indice], campo: valor}
                with self.assertRaisesRegex(ValueError, f"divergência de {campo}"):
                    self.validar(self.problemas, respostas, self.julgamentos)

    def test_jsonl_detecta_indice_duplicado(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.jsonl"
            caminho.write_text('{"indice": 5}\n{"indice": 5}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "índice duplicado 5"):
                indexar_jsonl(caminho)

    def test_jsonl_detecta_registro_truncado(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.jsonl"
            caminho.write_text('{"indice": 5}\n{"indice": ', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, ":2: registro inválido"):
                indexar_jsonl(caminho)

    def test_julgamento_ausente_e_julgamento_excedente(self):
        julgamentos = dict(self.julgamentos)
        indice = next(iter(julgamentos))
        julgamentos[99999] = julgamentos.pop(indice)
        with self.assertRaisesRegex(ValueError, rf"ausentes: \[{indice}\]; excedentes: \[99999\]"):
            self.validar(self.problemas, self.respostas, julgamentos)

    def test_detecta_contagens_por_problema(self):
        indice = next(iter(self.respostas))
        respostas = dict(self.respostas)
        respostas[indice] = {**respostas[indice], "respostas": []}
        with self.assertRaisesRegex(ValueError, "esperadas 16 gerações"):
            self.validar(self.problemas, respostas, self.julgamentos)
        julgamentos = dict(self.julgamentos)
        julgamentos[indice] = {"scores": [0.5] * 15}
        with self.assertRaisesRegex(ValueError, "esperados 16 julgamentos"):
            self.validar(self.problemas, self.respostas, julgamentos)

    def test_detecta_total_de_problemas_incorreto(self):
        with self.assertRaisesRegex(ValueError, "Esperados 200 problemas"):
            self.validar({}, {}, {})

    def test_detecta_score_invalido(self):
        indice = next(iter(self.julgamentos))
        julgamentos = {**self.julgamentos, indice: {"scores": [0.5] * 15 + [1.01]}}
        with self.assertRaisesRegex(ValueError, "score inválido"):
            self.validar(self.problemas, self.respostas, julgamentos)

    def test_derivado_determinista_de_todas_as_respostas(self):
        registros = list(comparar(self.respostas))
        self.assertEqual(len(registros), 3200)
        self.assertEqual(len({(r["indice"], r["posicao"]) for r in registros}), 3200)
        self.assertEqual(serializar(registros), serializar(comparar(self.respostas)))
        self.assertEqual(SAIDA.read_bytes(), serializar(registros))


class TestProtecaoGeracao(unittest.TestCase):
    def setUp(self):
        self.modulo = importlib.import_module("scripts.01_gerar")
        self.config = ModuleType("src.config")
        self.config.ARQUIVO_RESPOSTAS = RAIZ / "data/respostas.jsonl"
        self.config.ARQUIVO_PROBLEMAS = RAIZ / "data/problems.jsonl"

    def test_entrada_padrao_recusa_mistura_antes_de_carregar_modelo(self):
        stderr = io.StringIO()
        with patch.dict(sys.modules, {"src.config": self.config, "src.gerador": None}):
            with patch.object(sys, "argv", ["01_gerar.py"]), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as erro:
                    self.modulo.main()
        self.assertEqual(erro.exception.code, 2)
        self.assertIn("177 índices", stderr.getvalue())

    def test_manifesto_historico_valido_reconhece_arquivo_completo(self):
        caminhos = ["01_gerar.py", "--manifesto", str(RAIZ / "data/historico/problems.jsonl")]
        with patch.dict(sys.modules, {"src.config": self.config, "src.gerador": None}):
            with patch.object(sys, "argv", caminhos):
                self.modulo.main()

    def test_preparacao_do_zero_entrega_gabarito_correto_ao_gerador_simulado(self):
        with TemporaryDirectory() as pasta:
            self.config.ARQUIVO_PROBLEMAS = Path(pasta) / "problems.jsonl"
            self.config.ARQUIVO_RESPOSTAS = Path(pasta) / "respostas.jsonl"
            self.config.N_PROBLEMAS = 1
            self.config.SEED = 42
            gerador = ModuleType("src.gerador")
            gerador.carregar_gerador = Mock(return_value=("tokenizador", "modelo"))
            gerador.gerar_todas = Mock()
            split = [{"question": "Quanto é 20 + 6?", "answer": "20 + 6 = 26\n#### 26"}]
            with patch.dict(sys.modules, {"src.config": self.config, "src.gerador": gerador}):
                with patch.object(sys, "argv", ["01_gerar.py"]):
                    with patch("src.dados.carregar_gsm8k_test", return_value=split):
                        self.modulo.main()
            problemas, caminho, tokenizer, modelo = gerador.gerar_todas.call_args.args
            self.assertEqual(list(problemas), [{"indice": 0, "pergunta": split[0]["question"], "gabarito": 26.0}])
            self.assertEqual(caminho, self.config.ARQUIVO_RESPOSTAS)
            self.assertEqual((tokenizer, modelo), ("tokenizador", "modelo"))
            self.assertFalse(caminho.exists())
