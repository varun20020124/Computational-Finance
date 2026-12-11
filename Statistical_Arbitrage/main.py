from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from data_loader import CryptoDataLoader
from pca_model import PCAModel
from residual_model import ResidualModel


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

        self.residual_model = ResidualModel(
            self.data_loader,
            self.pca_model,
            window_size=240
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

    def run_task2(self):
        print("================================")
        print("TASK 2: EIGENPORTFOLIO WEIGHTS")
        print("================================")

        timestamps = [
            "2021-09-26T12:00:00+00:00",
            "2022-04-15T20:00:00+00:00"
        ]

        for timestamp in timestamps:
            result = self.pca_model.fit(timestamp)

            weights = result["weights"]

            weight_1 = (
                weights["eigenportfolio_1"]
                .sort_values(ascending=False)
            )

            weight_2 = (
                weights["eigenportfolio_2"]
                .sort_values(ascending=False)
            )

            print(
                f"\nTimestamp: {timestamp}"
            )
            print(
                "Tokens in PCA:",
                len(weights)
            )

            print(
                "\nEigenportfolio 1 range:",
                weight_1.min(),
                "to",
                weight_1.max()
            )

            print(
                "Eigenportfolio 2 range:",
                weight_2.min(),
                "to",
                weight_2.max()
            )

            fig, axes = plt.subplots(
                2,
                1,
                figsize=(14, 10)
            )

            # ------------------------------------------
            # Eigenportfolio 1
            # ------------------------------------------

            axes[0].plot(
                range(len(weight_1)),
                weight_1.values,
                marker="o",
                markersize=4
            )

            axes[0].axhline(
                0,
                linewidth=1
            )

            axes[0].set_xticks(
                range(len(weight_1))
            )

            axes[0].set_xticklabels(
                weight_1.index,
                rotation=90
            )

            axes[0].set_title(
                "Eigenportfolio 1 Weights"
            )

            axes[0].set_ylabel(
                "Portfolio Weight"
            )

            axes[0].grid(True)

            # ------------------------------------------
            # Eigenportfolio 2
            # ------------------------------------------

            axes[1].plot(
                range(len(weight_2)),
                weight_2.values,
                marker="o",
                markersize=4
            )

            axes[1].axhline(
                0,
                linewidth=1
            )

            axes[1].set_xticks(
                range(len(weight_2))
            )

            axes[1].set_xticklabels(
                weight_2.index,
                rotation=90
            )

            axes[1].set_title(
                "Eigenportfolio 2 Weights"
            )

            axes[1].set_xlabel(
                "Tokens, sorted by portfolio weight"
            )

            axes[1].set_ylabel(
                "Portfolio Weight"
            )

            axes[1].grid(True)

            fig.suptitle(
                f"Eigenportfolio Weights at {timestamp}",
                fontsize=14
            )

            plt.tight_layout()

            date_string = (
                pd.Timestamp(timestamp)
                .strftime("%Y-%m-%d_%H")
            )

            plot_file = (
                self.plot_dir
                / f"task2_weights_{date_string}.png"
            )

            plt.savefig(
                plot_file,
                dpi=200
            )

            plt.close()

            print(
                "Saved:",
                plot_file
            )

        print("\nTask 2 complete.")

    def run_task3(self):
        print("================================")
        print("TASK 3: S-SCORE EVOLUTION")
        print("================================")

        start_time = (
            "2021-09-26T00:00:00+00:00"
        )

        end_time = (
            "2021-10-25T23:00:00+00:00"
        )

        s_scores = (
            self.residual_model
            .run_s_score_period(
                start_time,
                end_time,
                ["BTC", "ETH"]
            )
        )

        print("\nS-score rows:")
        print(len(s_scores))

        for token in ["BTC", "ETH"]:

            series = s_scores[token]

            print(
                f"\n{token} valid observations:",
                series.notna().sum()
            )

            print(
                f"{token} missing observations:",
                series.isna().sum()
            )

            print(
                f"{token} s-score range:",
                series.min(),
                "to",
                series.max()
            )

            plt.figure(
                figsize=(12, 6)
            )

            plt.plot(
                series.index,
                series.values,
                linewidth=1.2,
                label=f"{token} s-score"
            )

            plt.axhline(
                0,
                linewidth=1
            )

            plt.title(
                f"{token} S-Score Evolution"
            )

            plt.xlabel("Time")
            plt.ylabel("S-Score")

            plt.legend()
            plt.grid(True)
            plt.tight_layout()

            plot_file = (
                self.plot_dir
                / f"task3_{token.lower()}_s_score.png"
            )

            plt.savefig(
                plot_file,
                dpi=200
            )

            plt.close()

            print(
                "Saved:",
                plot_file
            )

        print("\nTask 3 complete.")

        return s_scores


if __name__ == "__main__":
    import sys

    runner = FinalProjectRunner()

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 main.py task1")
        print("  python3 main.py task2")
        print("  python3 main.py task3")

    elif sys.argv[1] == "task1":
        runner.run_task1()

    elif sys.argv[1] == "task2":
        runner.run_task2()

    elif sys.argv[1] == "task3":
        runner.run_task3()

    else:
        print(
            f"Unknown task: {sys.argv[1]}"
        )
