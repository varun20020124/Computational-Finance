import pandas as pd
import numpy as np


class CryptoDataLoader:
    def __init__(
        self,
        price_file="coin_all_prices_full.csv",
        universe_file="coin_universe_150K_40.csv"
    ):
        self.price_file = price_file
        self.universe_file = universe_file

        self.prices = None
        self.universe = None

    def load_data(self):
        self.prices = pd.read_csv(self.price_file)
        self.universe = pd.read_csv(self.universe_file)

        # Parse timestamps
        self.prices["startTime"] = pd.to_datetime(
            self.prices["startTime"],
            utc=True
        )

        self.universe["startTime"] = pd.to_datetime(
            self.universe["startTime"],
            utc=True
        )

        # Use timestamp as index
        self.prices = self.prices.set_index("startTime")
        self.universe = self.universe.set_index("startTime")

        # Remove the numeric timestamp column.
        if "time" in self.prices.columns:
            self.prices = self.prices.drop(columns="time")

        if "time" in self.universe.columns:
            self.universe = self.universe.drop(columns="time")

        # Convert all prices to numeric.
        self.prices = self.prices.apply(
            pd.to_numeric,
            errors="coerce"
        )

        # A zero/non-positive price represents unavailable data.
        self.prices = self.prices.mask(
            self.prices <= 0,
            np.nan
        )

        self.validate_data()

        return self.prices, self.universe

    def validate_data(self):
        if self.prices is None or self.universe is None:
            raise ValueError("Data must be loaded first.")

        if not self.prices.index.equals(self.universe.index):
            raise ValueError(
                "Price and universe timestamps do not match."
            )

        if "BTC" not in self.prices.columns:
            raise ValueError("BTC is missing from price data.")

        if "ETH" not in self.prices.columns:
            raise ValueError("ETH is missing from price data.")

        if len(self.universe.columns) != 40:
            raise ValueError(
                "Universe file must contain exactly 40 token columns."
            )

        return True

    def get_universe_at(self, timestamp):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        if timestamp not in self.universe.index:
            raise KeyError(
                f"Timestamp {timestamp} not found."
            )

        tokens = self.universe.loc[timestamp].dropna()

        return tokens.astype(str).tolist()

    def get_price_window(
        self,
        timestamp,
        window_size=240
    ):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        if timestamp not in self.prices.index:
            raise KeyError(
                f"Timestamp {timestamp} not found."
            )

        location = self.prices.index.get_loc(timestamp)

        start = location - window_size

        if start < 0:
            raise ValueError(
                f"Not enough history for a "
                f"{window_size}-hour window."
            )

        # Assignment uses t-M through t-1.
        return self.prices.iloc[start:location].copy()

    def get_common_tokens(
        self,
        timestamp,
        window_size=240,
        minimum_valid_fraction=0.80
    ):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        location = self.universe.index.get_loc(timestamp)
        start = location - window_size

        if start < 0:
            raise ValueError(
                f"Not enough history for a "
                f"{window_size}-hour window."
            )

        universe_window = self.universe.iloc[
            start:location
        ]

        # Tokens present in every top-40 universe in the window.
        common_tokens = None

        for _, row in universe_window.iterrows():
            tokens = set(
                row.dropna().astype(str).tolist()
            )

            if common_tokens is None:
                common_tokens = tokens
            else:
                common_tokens &= tokens

        if common_tokens is None:
            return []

        price_window = self.get_price_window(
            timestamp,
            window_size
        )

        valid_tokens = []

        for token in sorted(common_tokens):
            if token not in price_window.columns:
                continue

            valid_fraction = (
                price_window[token].notna().mean()
            )

            if valid_fraction >= minimum_valid_fraction:
                valid_tokens.append(token)

        return valid_tokens

    def get_return_window(
        self,
        timestamp,
        window_size=240,
        minimum_valid_fraction=0.80
    ):
        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        if timestamp not in self.prices.index:
            raise KeyError(
                f"Timestamp {timestamp} not found."
            )

        location = self.prices.index.get_loc(timestamp)

        # We need M+1 prices to construct M returns.
        if location - window_size - 1 < 0:
            raise ValueError(
                f"Not enough history for a "
                f"{window_size}-hour return window."
            )

        tokens = self.get_common_tokens(
            timestamp,
            window_size,
            minimum_valid_fraction
        )

        # Use only information available before time t.
        # Forward-fill first, then keep the final M+1 prices.
        price_history = (
            self.prices
            .iloc[:location][tokens]
            .ffill()
        )

        price_window = price_history.iloc[
            -(window_size + 1):
        ]

        returns = (
            price_window
            .pct_change(fill_method=None)
            .iloc[1:]
        )

        returns = returns.replace(
            [np.inf, -np.inf],
            np.nan
        )

        # A token whose earliest observations still cannot
        # be forward-filled cannot be used in PCA.
        returns = returns.dropna(
            axis=1,
            how="any"
        )

        return returns

    def prepare_price_window(
        self,
        timestamp,
        window_size=240,
        minimum_valid_fraction=0.80
    ):
        tokens = self.get_common_tokens(
            timestamp,
            window_size,
            minimum_valid_fraction
        )

        window = self.get_price_window(
            timestamp,
            window_size
        )

        window = window[tokens].copy()

        # Forward-fill sporadic missing prices.
        window = window.ffill()

        return window
