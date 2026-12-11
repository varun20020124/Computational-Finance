import numpy as np


class StatArbStrategy:
    """
    Stateful implementation of the Avellaneda-Lee
    s-score trading rules.

    Signal convention:
         1 = buy one share
        -1 = sell one share
         0 = no transaction

    Position convention:
         1 = long one share
        -1 = short one share
         0 = flat
    """

    def __init__(
        self,
        buy_open=1.25,
        sell_open=1.25,
        buy_close=0.75,
        sell_close=0.50
    ):
        self.buy_open = buy_open
        self.sell_open = sell_open
        self.buy_close = buy_close
        self.sell_close = sell_close

        self.positions = {}

    def get_position(self, token):
        return self.positions.get(token, 0)

    def generate_signal(
        self,
        token,
        s_score,
        eligible=True
    ):
        """
        Generate one transaction signal and update the
        token's position.

        Parameters
        ----------
        token : str
            Token name.

        s_score : float
            Current s-score.

        eligible : bool
            Whether the token is currently in the trading
            universe. If a held token leaves the universe,
            its position is closed.
        """
        position = self.get_position(token)

        # If a token leaves the current universe,
        # close any existing position.
        if not eligible:
            if position == 1:
                self.positions[token] = 0
                return -1

            if position == -1:
                self.positions[token] = 0
                return 1

            return 0

        # Invalid OU/s-score estimate:
        # make no new transaction.
        if s_score is None or not np.isfinite(s_score):
            return 0

        signal = 0

        # --------------------------------------------------
        # Currently flat
        # --------------------------------------------------

        if position == 0:

            # Buy to open.
            if s_score < -self.buy_open:
                signal = 1
                self.positions[token] = 1

            # Sell to open.
            elif s_score > self.sell_open:
                signal = -1
                self.positions[token] = -1

        # --------------------------------------------------
        # Currently long
        # --------------------------------------------------

        elif position == 1:

            # Close long position.
            if s_score > -self.sell_close:
                signal = -1
                self.positions[token] = 0

        # --------------------------------------------------
        # Currently short
        # --------------------------------------------------

        elif position == -1:

            # Close short position.
            if s_score < self.buy_close:
                signal = 1
                self.positions[token] = 0

        return signal

    def reset(self):
        self.positions = {}
