import numpy as np
import pandas as pd


class PCAModel:
    def __init__(
        self,
        data_loader,
        window_size=240,
        minimum_valid_fraction=0.80
    ):
        self.data_loader = data_loader
        self.window_size = window_size
        self.minimum_valid_fraction = minimum_valid_fraction

    @staticmethod
    def _format_timestamp(timestamp):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        return timestamp

    @staticmethod
    def _fix_eigenvector_sign(eigenvector):
        """
        Eigenvectors are mathematically valid with either sign.

        To make our output deterministic, orient each vector
        so its largest absolute loading is positive.
        """
        eigenvector = eigenvector.copy()

        largest_index = np.argmax(
            np.abs(eigenvector)
        )

        if eigenvector[largest_index] < 0:
            eigenvector *= -1

        return eigenvector

    def fit(self, timestamp):
        timestamp = self._format_timestamp(
            timestamp
        )

        # M hourly returns from t-M through t-1.
        returns = self.data_loader.get_return_window(
            timestamp,
            window_size=self.window_size,
            minimum_valid_fraction=self.minimum_valid_fraction
        )

        # PCA universe must also belong to Omega_t,
        # the current top-40 universe at time t.
        current_universe = set(
            self.data_loader.get_universe_at(
                timestamp
            )
        )

        tokens = [
            token
            for token in returns.columns
            if token in current_universe
        ]

        returns = returns[tokens].copy()

        # Remove tokens with invalid or zero volatility.
        volatility = returns.std(ddof=1)

        valid_tokens = volatility[
            np.isfinite(volatility)
            & (volatility > 0)
        ].index.tolist()

        returns = returns[valid_tokens]

        if len(valid_tokens) < 2:
            raise ValueError(
                "Not enough valid tokens for PCA."
            )

        mean_returns = returns.mean()
        volatility = returns.std(ddof=1)

        # Normalized returns:
        # Y_ik = (R_ik - mean(R_i)) / sigma_i
        normalized_returns = (
            returns - mean_returns
        ).divide(
            volatility,
            axis=1
        )

        # Empirical correlation matrix:
        # Sigma = Y^T Y / (M - 1)
        y = normalized_returns.to_numpy()

        correlation_values = (
            y.T @ y
        ) / (len(normalized_returns) - 1)

        correlation_matrix = pd.DataFrame(
            correlation_values,
            index=valid_tokens,
            columns=valid_tokens
        )

        # Correlation matrix is symmetric, so eigh
        # gives real eigenvalues/eigenvectors.
        eigenvalues, eigenvectors = np.linalg.eigh(
            correlation_values
        )

        # eigh returns ascending eigenvalues.
        order = np.argsort(
            eigenvalues
        )[::-1]

        eigenvalues = eigenvalues[order]
        eigenvectors = eigenvectors[:, order]

        # Keep the two largest components.
        first_vector = self._fix_eigenvector_sign(
            eigenvectors[:, 0]
        )

        second_vector = self._fix_eigenvector_sign(
            eigenvectors[:, 1]
        )

        eigenvector_1 = pd.Series(
            first_vector,
            index=valid_tokens,
            name="eigenvector_1"
        )

        eigenvector_2 = pd.Series(
            second_vector,
            index=valid_tokens,
            name="eigenvector_2"
        )

        # Eigenportfolio weights:
        # Q_i^(j) = v_i^(j) / sigma_i
        weights_1 = (
            eigenvector_1 / volatility
        )

        weights_2 = (
            eigenvector_2 / volatility
        )

        weights = pd.DataFrame({
            "eigenportfolio_1": weights_1,
            "eigenportfolio_2": weights_2
        })

        # Historical factor returns over the M-hour window.
        factor_returns = pd.DataFrame(
            index=returns.index
        )

        factor_returns["factor_1"] = (
            returns @ weights_1
        )

        factor_returns["factor_2"] = (
            returns @ weights_2
        )

        total_variance = np.trace(
            correlation_values
        )

        explained_variance = pd.Series({
            "PC1": (
                eigenvalues[0]
                / total_variance
            ),
            "PC2": (
                eigenvalues[1]
                / total_variance
            )
        })

        return {
            "timestamp": timestamp,
            "tokens": valid_tokens,
            "returns": returns,
            "mean_returns": mean_returns,
            "volatility": volatility,
            "normalized_returns": normalized_returns,
            "correlation_matrix": correlation_matrix,
            "eigenvalues": pd.Series({
                "PC1": eigenvalues[0],
                "PC2": eigenvalues[1]
            }),
            "explained_variance": explained_variance,
            "eigenvector_1": eigenvector_1,
            "eigenvector_2": eigenvector_2,
            "weights": weights,
            "factor_returns": factor_returns
        }

    def factor_returns_at_time(self, timestamp, result=None):
        timestamp = self._format_timestamp(
            timestamp
        )

        if result is None:
            result = self.fit(timestamp)

        tokens = result["tokens"]

        location = (
            self.data_loader.prices
            .index
            .get_loc(timestamp)
        )

        if location == 0:
            raise ValueError(
                "Previous price is unavailable."
            )

        prices = (
            self.data_loader.prices
            .iloc[:location + 1][tokens]
            .ffill()
        )

        previous_prices = prices.iloc[-2]
        current_prices = prices.iloc[-1]

        current_returns = (
            current_prices
            / previous_prices
            - 1.0
        )

        weights = result["weights"]

        factor_1 = (
            current_returns
            * weights["eigenportfolio_1"]
        ).sum()

        factor_2 = (
            current_returns
            * weights["eigenportfolio_2"]
        ).sum()

        return pd.Series({
            "factor_1": factor_1,
            "factor_2": factor_2
        })
    
    def run_period(
        self,
        start_time,
        end_time
    ):
        """
        Run rolling PCA for every hour in the testing period.

        Returns the two eigenvector histories, the two
        eigenportfolio return series, and BTC/ETH returns.
        """
        start_time = self._format_timestamp(
            start_time
        )

        end_time = self._format_timestamp(
            end_time
        )

        timestamps = self.data_loader.prices.loc[
            start_time:end_time
        ].index

        # Output columns are all tokens that appear in the
        # top-40 universe at least once during this period.
        universe_values = (
            self.data_loader.universe
            .loc[start_time:end_time]
            .to_numpy()
            .ravel()
        )

        output_tokens = sorted({
            str(token)
            for token in universe_values
            if pd.notna(token)
        })

        # A token outside the PCA universe at a given hour has
        # zero loading in the full-dimensional representation.
        eigenvectors_1 = pd.DataFrame(
            0.0,
            index=timestamps,
            columns=output_tokens
        )

        eigenvectors_2 = pd.DataFrame(
            0.0,
            index=timestamps,
            columns=output_tokens
        )

        factor_returns = pd.DataFrame(
            index=timestamps,
            columns=[
                "eigenportfolio_1",
                "eigenportfolio_2"
            ],
            dtype=float
        )

        btc_eth_returns = pd.DataFrame(
            index=timestamps,
            columns=["BTC", "ETH"],
            dtype=float
        )

        total = len(timestamps)

        for count, timestamp in enumerate(
            timestamps,
            start=1
        ):
            result = self.fit(timestamp)

            tokens = result["tokens"]

            eigenvectors_1.loc[
                timestamp,
                tokens
            ] = result["eigenvector_1"]

            eigenvectors_2.loc[
                timestamp,
                tokens
            ] = result["eigenvector_2"]

            current_factors = (
                self.factor_returns_at_time(
                    timestamp,
                    result=result
                )
            )

            factor_returns.loc[
                timestamp,
                "eigenportfolio_1"
            ] = current_factors["factor_1"]

            factor_returns.loc[
                timestamp,
                "eigenportfolio_2"
            ] = current_factors["factor_2"]

            location = (
                self.data_loader.prices
                .index
                .get_loc(timestamp)
            )

            for token in ["BTC", "ETH"]:
                price_history = (
                    self.data_loader.prices[token]
                    .iloc[:location + 1]
                    .ffill()
                )

                current_return = (
                    price_history.iloc[-1]
                    / price_history.iloc[-2]
                    - 1.0
                )

                btc_eth_returns.loc[
                    timestamp,
                    token
                ] = current_return

            if (
                count == 1
                or count % 500 == 0
                or count == total
            ):
                print(
                    f"PCA progress: "
                    f"{count}/{total}"
                )

        return (
            eigenvectors_1,
            eigenvectors_2,
            factor_returns,
            btc_eth_returns
        )
