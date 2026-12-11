import numpy as np
import pandas as pd


class Backtester:
    def __init__(
        self,
        data_loader,
        pca_model,
        residual_model,
        strategy
    ):
        self.data_loader = data_loader
        self.pca_model = pca_model
        self.residual_model = residual_model
        self.strategy = strategy

    @staticmethod
    def _format_timestamp(timestamp):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        return timestamp

    def _next_hour_returns(
        self,
        timestamp,
        tokens
    ):
        """
        Return S_(t+1) / S_t - 1.

        Signals at t use information through t-1,
        so positions established at t earn the return
        from t to t+1.
        """
        timestamp = self._format_timestamp(
            timestamp
        )

        location = (
            self.data_loader.prices
            .index
            .get_loc(timestamp)
        )

        if location + 1 >= len(
            self.data_loader.prices
        ):
            raise ValueError(
                "Next-hour prices are unavailable."
            )

        if not tokens:
            return pd.Series(dtype=float)

        history = (
            self.data_loader.prices[tokens]
            .iloc[:location + 2]
            .ffill()
        )

        current_prices = history.iloc[-2]
        next_prices = history.iloc[-1]

        returns = (
            next_prices
            / current_prices
            - 1.0
        )

        returns = returns.replace(
            [np.inf, -np.inf],
            np.nan
        )

        return returns

    def run_period(
        self,
        start_time,
        end_time
    ):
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

        signals = pd.DataFrame(
            0,
            index=timestamps,
            columns=output_tokens,
            dtype=int
        )

        positions = pd.DataFrame(
            0,
            index=timestamps,
            columns=output_tokens,
            dtype=int
        )

        s_scores = pd.DataFrame(
            np.nan,
            index=timestamps,
            columns=output_tokens,
            dtype=float
        )

        strategy_returns = pd.Series(
            0.0,
            index=timestamps,
            name="strategy_return"
        )

        self.strategy.reset()

        total = len(timestamps)

        for count, timestamp in enumerate(
            timestamps,
            start=1
        ):
            current_universe = set(
                self.data_loader.get_universe_at(
                    timestamp
                )
            )

            held_tokens = [
                token
                for token, position
                in self.strategy.positions.items()
                if position != 0
            ]

            for token in held_tokens:
                if token not in current_universe:
                    signal = (
                        self.strategy.generate_signal(
                            token,
                            None,
                            eligible=False
                        )
                    )

                    if token in signals.columns:
                        signals.loc[
                            timestamp,
                            token
                        ] = signal

            pca_result = self.pca_model.fit(
                timestamp
            )

            for token in current_universe:
                if token not in output_tokens:
                    continue

                result = (
                    self.residual_model.fit_token(
                        timestamp,
                        token,
                        pca_result=pca_result
                    )
                )

                score = (
                    result["s_score"]
                    if result is not None
                    else np.nan
                )

                s_scores.loc[
                    timestamp,
                    token
                ] = score

                signal = (
                    self.strategy.generate_signal(
                        token,
                        score,
                        eligible=True
                    )
                )

                signals.loc[
                    timestamp,
                    token
                ] = signal

            for token in output_tokens:
                positions.loc[
                    timestamp,
                    token
                ] = self.strategy.get_position(
                    token
                )

            active_positions = {
                token: position
                for token, position
                in self.strategy.positions.items()
                if position != 0
            }

            if active_positions:
                tokens = list(
                    active_positions.keys()
                )

                next_returns = (
                    self._next_hour_returns(
                        timestamp,
                        tokens
                    )
                )

                period_return = 0.0

                for token, position in (
                    active_positions.items()
                ):
                    token_return = (
                        next_returns.get(
                            token,
                            np.nan
                        )
                    )

                    if np.isfinite(token_return):
                        period_return += (
                            position
                            * token_return
                        )

                strategy_returns.loc[
                    timestamp
                ] = period_return

            if (
                count == 1
                or count % 100 == 0
                or count == total
            ):
                print(
                    f"Backtest progress: "
                    f"{count}/{total}"
                )

        return {
            "signals": signals,
            "positions": positions,
            "s_scores": s_scores,
            "strategy_returns": strategy_returns
        }

    @staticmethod
    def calculate_performance(strategy_returns):
        """
        Calculate performance statistics from hourly
        portfolio returns.

        Returns:
            cumulative return series
            drawdown series
            annualized Sharpe ratio
            maximum drawdown
        """
        returns = (
            strategy_returns
            .dropna()
            .astype(float)
        )

        if len(returns) < 2:
            raise ValueError(
                "Not enough returns to calculate performance."
            )

        mean_hourly = returns.mean()
        std_hourly = returns.std(ddof=1)

        # Hourly crypto data:
        # 24 * 365 = 8760 observations per year.
        if std_hourly > 0:
            sharpe_ratio = (
                np.sqrt(8760)
                * mean_hourly
                / std_hourly
            )
        else:
            sharpe_ratio = np.nan

        # Cumulative return curve used for Task 4.
        cumulative_return = returns.cumsum()

        # Include the initial portfolio level of zero when
        # determining the historical peak.
        running_peak = (
            cumulative_return
            .cummax()
            .clip(lower=0.0)
        )

        drawdown = (
            cumulative_return
            - running_peak
        )

        # Report MDD as a positive peak-to-trough magnitude.
        maximum_drawdown = (
            -drawdown.min()
        )

        annualized_return = (
            mean_hourly * 8760
        )

        annualized_volatility = (
            std_hourly
            * np.sqrt(8760)
        )

        return {
            "mean_hourly_return": mean_hourly,
            "hourly_volatility": std_hourly,
            "annualized_return": annualized_return,
            "annualized_volatility": annualized_volatility,
            "sharpe_ratio": sharpe_ratio,
            "maximum_drawdown": maximum_drawdown,
            "cumulative_return": cumulative_return,
            "drawdown": drawdown
        }

