import unittest

import numpy as np
import pandas as pd

from data_loader import CryptoDataLoader
from pca_model import PCAModel
from residual_model import ResidualModel
from trading_strategy import StatArbStrategy
from backtester import Backtester


TEST_TIME = "2021-09-26T00:00:00+00:00"


class TestStatisticalArbitrage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.loader = CryptoDataLoader()
        cls.loader.load_data()

        cls.pca = PCAModel(
            cls.loader
        )

        cls.residual = ResidualModel(
            cls.loader,
            cls.pca
        )

    # --------------------------------------------------
    # Data loader tests
    # --------------------------------------------------

    def test_01_data_dimensions(self):
        self.assertEqual(
            self.loader.prices.shape,
            (14015, 125)
        )

        self.assertEqual(
            self.loader.universe.shape,
            (14015, 40)
        )

    def test_02_return_window(self):
        returns = (
            self.loader.get_return_window(
                TEST_TIME,
                window_size=240
            )
        )

        self.assertEqual(
            returns.shape,
            (240, 31)
        )

        self.assertEqual(
            returns.isna().sum().sum(),
            0
        )

    # --------------------------------------------------
    # PCA tests
    # --------------------------------------------------

    def test_03_pca_eigenvalues(self):
        result = self.pca.fit(
            TEST_TIME
        )

        self.assertAlmostEqual(
            result["eigenvalues"]["PC1"],
            22.282805,
            places=5
        )

        self.assertAlmostEqual(
            result["eigenvalues"]["PC2"],
            0.950927,
            places=5
        )

    def test_04_pca_orthogonality(self):
        result = self.pca.fit(
            TEST_TIME
        )

        vector_1 = (
            result["eigenvector_1"]
            .to_numpy()
        )

        vector_2 = (
            result["eigenvector_2"]
            .to_numpy()
        )

        self.assertAlmostEqual(
            np.linalg.norm(vector_1),
            1.0,
            places=10
        )

        self.assertAlmostEqual(
            np.linalg.norm(vector_2),
            1.0,
            places=10
        )

        self.assertAlmostEqual(
            np.dot(
                vector_1,
                vector_2
            ),
            0.0,
            places=10
        )

    def test_05_correlation_diagonal(self):
        result = self.pca.fit(
            TEST_TIME
        )

        diagonal = np.diag(
            result[
                "correlation_matrix"
            ]
        )

        np.testing.assert_allclose(
            diagonal,
            np.ones(len(diagonal)),
            atol=1e-10
        )

    # --------------------------------------------------
    # Residual / OU tests
    # --------------------------------------------------

    def test_06_btc_residual_model(self):
        result = (
            self.residual.fit_token(
                TEST_TIME,
                "BTC"
            )
        )

        self.assertIsNotNone(
            result
        )

        self.assertEqual(
            len(result["residuals"]),
            240
        )

        self.assertAlmostEqual(
            result[
                "residuals"
            ].mean(),
            0.0,
            places=12
        )

        self.assertTrue(
            0 < result["b"] < 1
        )

        self.assertGreater(
            result["kappa"],
            0
        )

        self.assertGreater(
            result["sigma_eq"],
            0
        )

        self.assertAlmostEqual(
            result["s_score"],
            -0.6094934621,
            places=6
        )

    def test_07_eth_residual_model(self):
        result = (
            self.residual.fit_token(
                TEST_TIME,
                "ETH"
            )
        )

        self.assertIsNotNone(
            result
        )

        self.assertTrue(
            0 < result["b"] < 1
        )

        self.assertGreater(
            result["sigma_eq"],
            0
        )

        self.assertAlmostEqual(
            result["s_score"],
            -0.2942761914,
            places=6
        )

    # --------------------------------------------------
    # Trading strategy tests
    # --------------------------------------------------

    def test_08_trading_rules(self):
        strategy = StatArbStrategy()

        tests = [
            (-1.40,  1,  1),
            (-0.80,  0,  1),
            (-0.40, -1,  0),

            (1.40, -1, -1),
            (1.00,  0, -1),
            (0.70,  1,  0)
        ]

        for (
            score,
            expected_signal,
            expected_position
        ) in tests:

            signal = (
                strategy.generate_signal(
                    "TEST",
                    score
                )
            )

            self.assertEqual(
                signal,
                expected_signal
            )

            self.assertEqual(
                strategy.get_position(
                    "TEST"
                ),
                expected_position
            )

    def test_09_universe_exit(self):
        strategy = StatArbStrategy()

        strategy.generate_signal(
            "BTC",
            -1.50
        )

        self.assertEqual(
            strategy.get_position("BTC"),
            1
        )

        signal = (
            strategy.generate_signal(
                "BTC",
                None,
                eligible=False
            )
        )

        self.assertEqual(
            signal,
            -1
        )

        self.assertEqual(
            strategy.get_position("BTC"),
            0
        )

    # --------------------------------------------------
    # Integrated first-hour test
    # --------------------------------------------------

    def test_10_first_hour_signals(self):
        strategy = StatArbStrategy()

        backtester = Backtester(
            self.loader,
            self.pca,
            self.residual,
            strategy
        )

        result = backtester.run_period(
            TEST_TIME,
            TEST_TIME
        )

        signals = (
            result["signals"]
            .iloc[0]
        )

        expected_buys = {
            "AUDIO",
            "CEL",
            "CRV",
            "HT",
            "OKB",
            "ZRX"
        }

        expected_sells = {
            "LINK",
            "FTT",
            "YFI"
        }

        actual_buys = set(
            signals[
                signals == 1
            ].index
        )

        actual_sells = set(
            signals[
                signals == -1
            ].index
        )

        self.assertEqual(
            actual_buys,
            expected_buys
        )

        self.assertEqual(
            actual_sells,
            expected_sells
        )


if __name__ == "__main__":
    unittest.main(
        verbosity=2
    )
