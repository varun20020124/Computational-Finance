from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from data_loader import CryptoDataLoader
from pca_model import PCAModel


TEST_START = "2021-09-26T00:00:00+00:00"
TEST_END = "2022-09-25T23:00:00+00:00"


class FinalProjectRunner:
    def __init__(self):
        self.output_dir = Path("outputs")
        self.plot_dir = Path("plots")

        self.output_dir.mkdir(
            exist_ok=True
        )

        self.plot_dir.mkdir(
            exist_ok=True
        )

        self.data_loader = CryptoDataLoader()
        self.data_loader.load_data()

        self.pca_model = PCAModel(
            self.data_loader,
            window_size=240,
            minimum_valid_fraction=0.80
        )

    def run_task1(self):
        print("================================")
        print("TASK 1: ROLLING PCA")
        print("================================")

        (
            eigenvector_1,
            eigenvector_2,
            factor_returns,
            btc_eth_returns
        ) = self.pca_model.run_period(
            TEST_START,
            TEST_END
        )

        # --------------------------------------------------
        # Task 1a: required eigenvector CSV files
        # --------------------------------------------------

        file_1 = (
            self.output_dir
            / "task1a_1.csv"
        )

        file_2 = (
            self.output_dir
            / "task1a_2.csv"
        )

        eigenvector_1.to_csv(
            file_1,
            index_label="startTime"
        )

        eigenvector_2.to_csv(
            file_2,
            index_label="startTime"
        )

        print("\nTask 1a complete.")
        print(
            "Eigenvector 1 shape:",
            eigenvector_1.shape
        )
        print(
            "Eigenvector 2 shape:",
            eigenvector_2.shape
        )
        print(
            "Saved:",
            file_1
        )
        print(
            "Saved:",
            file_2
        )

        # --------------------------------------------------
        # Task 1b: cumulative-return figure
        # --------------------------------------------------

        all_returns = pd.concat(
            [
                factor_returns,
                btc_eth_returns
            ],
            axis=1
        )

        # Equation (9) defines the PCA factors directly as
        # portfolio-return increments. We accumulate these
        # hourly return series through time.
        cumulative_returns = (
            all_returns.cumsum()
        )

        plt.figure(
            figsize=(12, 7)
        )

        plt.plot(
            cumulative_returns.index,
            cumulative_returns[
                "eigenportfolio_1"
            ],
            label="Eigenportfolio 1"
        )

        plt.plot(
            cumulative_returns.index,
            cumulative_returns[
                "eigenportfolio_2"
            ],
            label="Eigenportfolio 2"
        )

        plt.plot(
            cumulative_returns.index,
            cumulative_returns["BTC"],
            label="BTC"
        )

        plt.plot(
            cumulative_returns.index,
            cumulative_returns["ETH"],
            label="ETH"
        )

        plt.title(
            "Cumulative Returns over Testing Period"
        )

        plt.xlabel("Time")
        plt.ylabel("Cumulative Return")

        plt.legend()
        plt.grid(True)
        plt.tight_layout()

        plot_file = (
            self.plot_dir
            / "task1_cumulative_returns.png"
        )

        plt.savefig(
            plot_file,
            dpi=200
        )

        plt.close()

        print("\nTask 1b complete.")
        print(
            "Saved:",
            plot_file
        )

        return {
            "eigenvector_1": eigenvector_1,
            "eigenvector_2": eigenvector_2,
            "factor_returns": factor_returns,
            "btc_eth_returns": btc_eth_returns,
            "cumulative_returns": cumulative_returns
        }


if __name__ == "__main__":
    runner = FinalProjectRunner()
    runner.run_task1()
