import numpy as np
import pandas as pd


class ResidualModel:
    def __init__(
        self,
        data_loader,
        pca_model,
        window_size=240,
        delta_t=1 / 8760
    ):
        self.data_loader = data_loader
        self.pca_model = pca_model
        self.window_size = window_size
        self.delta_t = delta_t

    @staticmethod
    def _format_timestamp(timestamp):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        return timestamp

    def _get_token_returns(
        self,
        timestamp,
        token
    ):
        """
        Return the M hourly returns from t-M through t-1
        for one token.
        """
        timestamp = self._format_timestamp(
            timestamp
        )

        if token not in self.data_loader.prices.columns:
            raise KeyError(
                f"{token} is not in the price data."
            )

        location = (
            self.data_loader.prices
            .index
            .get_loc(timestamp)
        )

        if location - self.window_size - 1 < 0:
            raise ValueError(
                "Not enough price history."
            )

        # Only historical information through t-1.
        price_history = (
            self.data_loader.prices[token]
            .iloc[:location]
            .ffill()
        )

        # M+1 prices are required for M returns.
        price_window = price_history.iloc[
            -(self.window_size + 1):
        ]

        returns = (
            price_window
            .pct_change(fill_method=None)
            .iloc[1:]
        )

        returns.name = token

        return returns

    def fit_token(
        self,
        timestamp,
        token,
        pca_result=None
    ):
        timestamp = self._format_timestamp(
            timestamp
        )

        # Reuse a PCA fit when calculating several tokens
        # at the same timestamp.
        if pca_result is None:
            pca_result = self.pca_model.fit(
                timestamp
            )

        factor_returns = (
            pca_result["factor_returns"]
            .copy()
        )

        token_returns = self._get_token_returns(
            timestamp,
            token
        )

        # Align the token and factor observations exactly.
        data = pd.concat(
            [
                token_returns.rename(
                    "token_return"
                ),
                factor_returns
            ],
            axis=1,
            join="inner"
        ).dropna()

        if len(data) != self.window_size:
            return None

        # --------------------------------------------------
        # 1. Factor regression
        #
        # R_i,k = beta_0 + beta_1 F_1,k
        #                   + beta_2 F_2,k + epsilon_k
        # --------------------------------------------------

        y = data[
            "token_return"
        ].to_numpy()

        factors = data[
            ["factor_1", "factor_2"]
        ].to_numpy()

        design = np.column_stack(
            [
                np.ones(len(data)),
                factors
            ]
        )

        beta, _, _, _ = np.linalg.lstsq(
            design,
            y,
            rcond=None
        )

        fitted_returns = design @ beta
        residuals = y - fitted_returns

        # --------------------------------------------------
        # 2. Auxiliary residual process
        #
        # X_l = cumulative sum of epsilon
        # --------------------------------------------------

        cumulative_residuals = np.cumsum(
            residuals
        )

        # --------------------------------------------------
        # 3. AR(1) regression
        #
        # X_(l+1) = a + b X_l + eta_(l+1)
        # --------------------------------------------------

        x_previous = cumulative_residuals[:-1]
        x_next = cumulative_residuals[1:]

        ar_design = np.column_stack(
            [
                np.ones(len(x_previous)),
                x_previous
            ]
        )

        ar_coefficients, _, _, _ = (
            np.linalg.lstsq(
                ar_design,
                x_next,
                rcond=None
            )
        )

        a = ar_coefficients[0]
        b = ar_coefficients[1]

        ar_fitted = (
            ar_design
            @ ar_coefficients
        )

        eta = x_next - ar_fitted

        # The OU mapping requires 0 < b < 1.
        if not np.isfinite(b) or not (0 < b < 1):
            return None

        variance_eta = np.var(
            eta,
            ddof=1
        )

        if (
            not np.isfinite(variance_eta)
            or variance_eta <= 0
        ):
            return None

        # --------------------------------------------------
        # 4. Convert AR(1) parameters to OU parameters
        # --------------------------------------------------

        kappa = (
            -np.log(b)
            / self.delta_t
        )

        m = (
            a
            / (1.0 - b)
        )

        sigma = np.sqrt(
            (
                variance_eta
                * 2.0
                * kappa
            )
            / (1.0 - b ** 2)
        )

        sigma_eq = np.sqrt(
            variance_eta
            / (1.0 - b ** 2)
        )

        if (
            not np.isfinite(sigma_eq)
            or sigma_eq <= 0
        ):
            return None

        # Equation (15):
        # s = (X(t) - m) / sigma_eq
        x_current = cumulative_residuals[-1]

        s_score = (
            x_current - m
        ) / sigma_eq

        return {
            "timestamp": timestamp,
            "token": token,

            "beta_0": beta[0],
            "beta_1": beta[1],
            "beta_2": beta[2],

            "residuals": pd.Series(
                residuals,
                index=data.index
            ),

            "cumulative_residuals": pd.Series(
                cumulative_residuals,
                index=data.index
            ),

            "a": a,
            "b": b,
            "variance_eta": variance_eta,

            "kappa": kappa,
            "m": m,
            "sigma": sigma,
            "sigma_eq": sigma_eq,

            "x_current": x_current,
            "s_score": s_score
        }

    def fit_tokens(
        self,
        timestamp,
        tokens
    ):
        """
        Fit several tokens while reusing the same PCA
        calculation for the timestamp.
        """
        pca_result = self.pca_model.fit(
            timestamp
        )

        results = {}

        for token in tokens:
            results[token] = self.fit_token(
                timestamp,
                token,
                pca_result=pca_result
            )

        return results

    def run_s_score_period(
        self,
        start_time,
        end_time,
        tokens
    ):
        """
        Compute hourly s-scores for selected tokens over
        a requested period.

        PCA is fitted only once per timestamp and reused
        across all requested tokens.
        """
        start_time = self._format_timestamp(
            start_time
        )

        end_time = self._format_timestamp(
            end_time
        )

        timestamps = (
            self.data_loader.prices
            .loc[start_time:end_time]
            .index
        )

        s_scores = pd.DataFrame(
            np.nan,
            index=timestamps,
            columns=tokens,
            dtype=float
        )

        total = len(timestamps)

        for count, timestamp in enumerate(
            timestamps,
            start=1
        ):
            pca_result = self.pca_model.fit(
                timestamp
            )

            for token in tokens:

                # Requested tokens such as BTC and ETH are
                # evaluated against the PCA factors whenever
                # sufficient price history is available.
                result = self.fit_token(
                    timestamp,
                    token,
                    pca_result=pca_result
                )

                if result is not None:
                    s_scores.loc[
                        timestamp,
                        token
                    ] = result["s_score"]

            if (
                count == 1
                or count % 100 == 0
                or count == total
            ):
                print(
                    f"S-score progress: "
                    f"{count}/{total}"
                )

        return s_scores

