# Statistical Arbitrage Strategy

This project implements the statistical arbitrage strategy described by Avellaneda and Lee (2010) on hourly cryptocurrency data.

The strategy uses rolling Principal Component Analysis (PCA) to construct two market factors, estimates token-specific residual processes using linear regression and an Ornstein-Uhlenbeck model, converts those residual processes into s-scores, generates trading signals, and evaluates the resulting strategy over the required testing period.

## Project Structure

```text
Statistical_Arbitrage/
├── main.py
├── data_loader.py
├── pca_model.py
├── residual_model.py
├── trading_strategy.py
├── backtester.py
├── test.py
├── requirements.txt
│
├── coin_all_prices_full.csv
├── coin_universe_150K_40.csv
│
├── outputs/
│   ├── task1a_1.csv
│   ├── task1a_2.csv
│   └── trading_signal.csv
│
├── plots/
│   ├── task1_cumulative_returns.png
│   ├── task2_weights_2021-09-26_12.png
│   ├── task2_weights_2022-04-15_20.png
│   ├── task3_btc_s_score.png
│   ├── task3_eth_s_score.png
│   ├── cumulative_return.png
│   └── hist_return.png
│
└── screenshots/
```

## Requirements

Python 3 is required.

Install the project dependencies with:

```bash
python3 -m pip install -r requirements.txt
```

The main dependencies are:

- NumPy
- pandas
- Matplotlib
- scikit-learn
- statsmodels

## Input Data

The project uses two supplied datasets:

- `coin_all_prices_full.csv` — hourly prices for more than 120 cryptocurrency tokens.
- `coin_universe_150K_40.csv` — the 40 largest market-cap tokens at each hourly timestamp.

The price and universe datasets contain 14,015 aligned hourly observations from February 19, 2021 through September 26, 2022.

Non-positive prices are treated as missing observations. Sporadic missing observations are forward-filled as required by the project specification.

## Testing Period

The required strategy testing period is:

```text
2021-09-26 00:00:00+00:00
through
2022-09-25 23:00:00+00:00
```

This contains 8,760 hourly observations.

The rolling estimation window is:

```text
M = 240 hours
```

## Implementation

### CryptoDataLoader

Defined in `data_loader.py`.

Responsibilities:

- reads the price and universe datasets;
- parses and aligns timestamps;
- handles invalid and missing prices;
- obtains the top-40 token universe at a timestamp;
- constructs rolling 240-hour price and return windows;
- selects tokens with sufficient valid historical observations.

### PCAModel

Defined in `pca_model.py`.

For every hour, the model:

1. calculates the previous 240 hourly token returns;
2. normalizes each return series;
3. constructs the empirical correlation matrix;
4. calculates its eigenvalues and eigenvectors;
5. retains the two eigenvectors associated with the largest eigenvalues;
6. constructs the two eigenportfolio weight vectors;
7. calculates the corresponding factor returns.

Eigenvector signs are made deterministic by orienting each eigenvector so that its largest absolute loading is positive.

### ResidualModel

Defined in `residual_model.py`.

For each token, the model estimates

```text
R_i = beta_0 + beta_1 F_1 + beta_2 F_2 + epsilon_i
```

using the two PCA factor returns.

The residuals are accumulated to construct the auxiliary process `X`. An AR(1) model

```text
X_(l+1) = a + b X_l + eta_(l+1)
```

is then estimated and converted into the corresponding Ornstein-Uhlenbeck parameters.

The time increment is:

```text
delta_t = 1 / 8760
```

The equilibrium standard deviation is used to calculate the token's s-score.

### StatArbStrategy

Defined in `trading_strategy.py`.

The trading parameters are:

```text
Buy-to-open threshold:   1.25
Sell-to-open threshold:  1.25
Buy-to-close threshold:  0.75
Sell-to-close threshold: 0.50
```

Trading rules:

```text
s < -1.25     -> buy one share to open a long position
s >  1.25     -> sell one share to open a short position

long position:
s > -0.50     -> sell one share to close

short position:
s <  0.75     -> buy one share to close
```

A token position is also closed if the token leaves the current top-40 universe.

Signals use:

```text
 1 = buy
 0 = no transaction
-1 = sell
```

Positions use:

```text
 1 = long one share
 0 = flat
-1 = short one share
```

### Backtester

Defined in `backtester.py`.

The backtester connects the PCA, residual, and trading models.

At each timestamp it:

1. determines the current top-40 universe;
2. calculates the PCA factors;
3. calculates token s-scores;
4. generates trading signals;
5. updates positions;
6. applies the resulting holdings to the following hourly token returns;
7. records the portfolio return.

The backtester also calculates:

- cumulative strategy return;
- annualized Sharpe ratio using a 0% benchmark rate;
- maximum drawdown.

## Running the Project

Individual tasks can be executed from the project directory.

### Task 1

```bash
python3 main.py task1
```

Outputs:

```text
outputs/task1a_1.csv
outputs/task1a_2.csv
plots/task1_cumulative_returns.png
```

### Task 2

```bash
python3 main.py task2
```

Outputs:

```text
plots/task2_weights_2021-09-26_12.png
plots/task2_weights_2022-04-15_20.png
```

### Task 3

```bash
python3 main.py task3
```

Outputs:

```text
plots/task3_btc_s_score.png
plots/task3_eth_s_score.png
```

### Task 4

```bash
python3 main.py task4
```

Outputs:

```text
outputs/trading_signal.csv
plots/cumulative_return.png
plots/hist_return.png
```

## Unit Tests

Run:

```bash
python3 test.py
```

The project contains ten unit and integration tests covering:

- input data dimensions;
- rolling-return construction;
- PCA eigenvalues;
- PCA eigenvector normalization and orthogonality;
- correlation-matrix construction;
- BTC residual/OU estimation;
- ETH residual/OU estimation;
- trading-rule state transitions;
- top-40 universe exits;
- integrated first-hour trading signals.

Current result:

```text
Ran 10 tests
OK
```

All 10 tests pass.

## Output Summary

The final trading-signal file contains:

```text
8,760 hourly rows
72 distinct token columns
9,529 total transactions
4,763 buy transactions
4,766 sell transactions
```

The 72 columns represent the union of tokens appearing in the dynamically changing top-40 universe during the testing period.

## Strategy Performance

Over the required testing period:

```text
Mean hourly return:       -0.0011286885
Hourly volatility:         0.0541622091

Annualized return:        -9.8873109113
Annualized volatility:     5.0693050118

Sharpe ratio:             -1.9504273048
Maximum drawdown:         10.2756306897

Final cumulative return:  -9.8873109113

Minimum hourly return:    -0.8589431899
Maximum hourly return:     0.9662851050
```

The negative Sharpe ratio and declining cumulative-return series indicate that the implemented strategy was not profitable over this cryptocurrency testing period using the specified PCA construction and example s-score thresholds.

## Reference

Avellaneda, M. and Lee, J.-H. (2010). “Statistical Arbitrage in the US Equities Market.” *Quantitative Finance*, 10(7), 761–782.