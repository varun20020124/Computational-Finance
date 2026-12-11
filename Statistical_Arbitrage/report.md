# Final Project: Implementing a Statistical Arbitrage Strategy

**ISyE 6767 — Systems and Computational Finance**  
**Fall 2026**

**Varun Jhaveri**  
**Vidhi Chaturvedi**

---

## 1. Project Overview

The objective of this project is to implement and evaluate the statistical arbitrage framework proposed by Avellaneda and Lee (2010) using hourly cryptocurrency price data.

The dataset contains hourly prices for more than 120 cryptocurrency tokens. At each hour, the 40 tokens with the largest market capitalization define the trading universe. The required testing period is

\[
\text{September 26, 2021 00:00:00}
\]

through

\[
\text{September 25, 2022 23:00:00},
\]

giving a total of **8,760 hourly observations**.

The strategy consists of four main stages:

1. estimate two systematic risk factors using Principal Component Analysis (PCA);
2. regress individual token returns on these factors and model the residual process as an Ornstein-Uhlenbeck process;
3. calculate an s-score for each token and generate mean-reversion trading signals;
4. backtest the resulting long/short strategy and evaluate its performance.

A rolling estimation window of

\[
M=240
\]

hourly observations is used throughout the implementation.

---

## 2. Statistical Model

### 2.1 Hourly Returns

For token \(i\), the hourly return is

\[
R_{i,k}
=
\frac{S_{i,k}-S_{i,k-1}}
{S_{i,k-1}},
\]

where \(S_{i,k}\) is the token price at hour \(k\).

Tokens without sufficient valid historical data are excluded from the PCA calculation for the corresponding rolling window. Sporadic missing observations are forward-filled.

---

### 2.2 Normalized Returns and PCA

For every eligible token, returns are standardized as

\[
Y_{i,k}
=
\frac{R_{i,k}-\bar{R}_i}
{\bar{\sigma}_i},
\]

where \(\bar{R}_i\) and \(\bar{\sigma}_i\) are the sample mean and sample standard deviation over the rolling window.

The empirical correlation matrix is

\[
\Sigma
=
\frac{1}{M-1}Y^\top Y.
\]

The eigenvectors corresponding to the two largest eigenvalues are denoted by

\[
v^{(1)},\qquad v^{(2)}.
\]

The corresponding eigenportfolio weights are

\[
Q_i^{(j)}
=
\frac{v_i^{(j)}}{\bar{\sigma}_i},
\qquad j=1,2.
\]

The factor returns are then

\[
F_{j,k}
=
\sum_i Q_i^{(j)}R_{i,k}.
\]

The two PCA factors therefore summarize the dominant common movements in the cross-section of cryptocurrency returns.

---

### 2.3 Residual Model

For each token, its hourly return is regressed on the two PCA factor returns:

\[
R_{i,k}
=
\beta_{i,0}
+
\beta_{i,1}F_{1,k}
+
\beta_{i,2}F_{2,k}
+
\epsilon_{i,k}.
\]

The cumulative residual process is

\[
X_l
=
\sum_{n=0}^{l}\epsilon_{i,n}.
\]

An AR(1) model is then fitted:

\[
X_{l+1}
=
a+bX_l+\eta_{l+1}.
\]

The discrete-time parameters are mapped to an Ornstein-Uhlenbeck process using

\[
\Delta t=\frac{1}{8760}.
\]

The mean-reversion rate and equilibrium mean are

\[
\kappa
=
-\frac{\ln b}{\Delta t},
\]

and

\[
m
=
\frac{a}{1-b}.
\]

The equilibrium standard deviation is

\[
\sigma_{eq}
=
\sqrt{
\frac{\operatorname{Var}(\eta)}
{1-b^2}
}.
\]

The resulting s-score is

\[
s_i
=
\frac{X_i-m_i}
{\sigma_{eq,i}}.
\]

Because the factor regression contains an intercept, the residuals over the estimation window sum approximately to zero. The s-score therefore measures how far the estimated equilibrium residual level is from the current residual state in equilibrium-standard-deviation units.

---

### 2.4 Trading Rules

The trading thresholds used in the implementation are

\[
\bar{s}_{bo}
=
\bar{s}_{so}
=
1.25,
\]

\[
\bar{s}_{bc}=0.75,
\qquad
\bar{s}_{sc}=0.50.
\]

The resulting trading rules are:

| Current State | Condition | Action |
|---|---|---|
| Flat | \(s<-1.25\) | Buy one share and open long |
| Flat | \(s>1.25\) | Sell one share and open short |
| Long | \(s>-0.50\) | Sell one share and close long |
| Short | \(s<0.75\) | Buy one share and close short |

A position is also closed when a token leaves the current top-40 trading universe.

Signals are represented as

\[
1=\text{buy},\qquad
0=\text{no action},\qquad
-1=\text{sell}.
\]

Each transaction has a quantity of one token.

---

## 3. Implementation Structure

The project is implemented in Python using an object-oriented design.

### `CryptoDataLoader`

The `CryptoDataLoader` class is responsible for:

- loading the price and universe CSV files;
- parsing timestamps;
- converting invalid prices to missing values;
- obtaining the top-40 universe at a specified hour;
- constructing rolling price windows;
- calculating hourly return windows;
- identifying tokens with sufficient valid historical data;
- forward-filling sporadic missing observations.

**Inputs:** price-data CSV, universe CSV, timestamp, rolling-window size.  
**Outputs:** cleaned price data, universe data, eligible tokens, and rolling return windows.

---

### `PCAModel`

The `PCAModel` class performs the PCA factor construction.

Its main responsibilities are:

- standardizing token returns;
- computing the empirical correlation matrix;
- obtaining the two largest eigenvalues and eigenvectors;
- constructing the two eigenportfolio weight vectors;
- calculating historical and current factor returns;
- performing rolling PCA over a requested time period.

**Inputs:** cleaned rolling return data.  
**Outputs:** eigenvalues, eigenvectors, eigenportfolio weights, correlation matrices, and factor returns.

Eigenvector signs are made deterministic by orienting each vector so that its largest absolute loading is positive.

---

### `ResidualModel`

The `ResidualModel` class estimates the token-specific residual process.

It:

- regresses each token return on the two PCA factors;
- calculates the residual series;
- constructs the cumulative residual process;
- estimates the AR(1) coefficients \(a\) and \(b\);
- converts them to Ornstein-Uhlenbeck parameters;
- calculates the equilibrium volatility;
- produces the resulting s-score.

**Inputs:** token, timestamp, PCA factor returns.  
**Outputs:** regression coefficients, residuals, OU parameters, and s-score.

---

### `StatArbStrategy`

The `StatArbStrategy` class maintains the trading state for each token.

It:

- applies the opening and closing s-score thresholds;
- generates buy, sell, or hold signals;
- tracks long, short, and flat positions;
- closes positions when tokens leave the eligible universe.

**Input:** token s-score and current position.  
**Output:** trading signal and updated position.

---

### `Backtester`

The `Backtester` class combines the data, PCA, residual, and trading models.

At each hour it:

1. determines the current trading universe;
2. fits the PCA model;
3. calculates token s-scores;
4. generates trading signals;
5. updates token positions;
6. applies the positions to subsequent hourly returns;
7. records portfolio returns;
8. calculates performance statistics.

It also calculates the annualized Sharpe ratio and maximum drawdown.

---

### `FinalProjectRunner`

The `FinalProjectRunner` class in `main.py` coordinates the complete workflow and generates the required CSV files and plots for Tasks 1–4.

---

## 4. Unit Testing

The implementation contains ten unit and integration tests covering the principal numerical components.

| Test | Result |
|---|---:|
| Data dimensions | Pass |
| Rolling return-window construction | Pass |
| PCA eigenvalues | Pass |
| PCA eigenvector normalization and orthogonality | Pass |
| Correlation-matrix diagonal | Pass |
| BTC residual/OU model | Pass |
| ETH residual/OU model | Pass |
| Trading-rule state transitions | Pass |
| Universe-exit handling | Pass |
| Integrated first-hour trading signals | Pass |
| **Total** | **10/10 Passed** |

The final test run produced:

```text
Ran 10 tests in 0.295s

OK
```

A successful execution of the complete unit-test suite is shown below.

![Successful Unit Test Run](screenshots/test_run.png)

The numerical PCA tests confirmed that, at the first testing timestamp,

\[
\lambda_1=22.282805,
\qquad
\lambda_2=0.950927.
\]

The two retained eigenvectors had unit norm and a dot product numerically equal to zero, verifying their normalization and orthogonality.

For the residual model, the first-hour s-scores were independently validated as approximately

\[
s_{\mathrm{BTC}}=-0.609493,
\]

and

\[
s_{\mathrm{ETH}}=-0.294276.
\]

---

## 5. Task 1 — PCA Eigenportfolios

For every hour over the testing period, the two eigenvectors corresponding to the largest eigenvalues of the rolling empirical correlation matrix were calculated.

The required output files are:

- `outputs/task1a_1.csv`
- `outputs/task1a_2.csv`

Each file contains **8,760 timestamped rows**.

Because membership of the top-40 cryptocurrency universe changes over time, 72 distinct tokens appear at least once during the complete testing period. Tokens outside the applicable PCA universe at a particular hour have zero loading in the full-dimensional output representation.

The cumulative returns of the two PCA eigenportfolios are compared with BTC and ETH below.

![Task 1 — Cumulative Returns](plots/task1_cumulative_returns.png)

The first PCA component explains approximately **71.88%** of the standardized return variation at the first test timestamp, while the second explains approximately **3.07%**.

The eigenportfolio factor returns are on a different scale from the raw BTC and ETH returns because the eigenportfolio weights contain the inverse-volatility scaling \(v_i/\bar{\sigma}_i\). Consequently, BTC and ETH appear comparatively close to zero in the combined figure.

---

## 6. Task 2 — Eigenportfolio Weights

The eigenportfolio weights were examined at the two required timestamps.

### September 26, 2021 at 12:00 UTC

![Task 2 — Eigenportfolio Weights, September 26 2021](plots/task2_weights_2021-09-26_12.png)

At this timestamp, 31 tokens were included in the PCA model.

The first eigenportfolio weights are predominantly positive, consistent with a broad common-market component. The second eigenportfolio contains both positive and negative exposures and therefore captures a cross-sectional factor distinct from the overall market movement.

### April 15, 2022 at 20:00 UTC

![Task 2 — Eigenportfolio Weights, April 15 2022](plots/task2_weights_2022-04-15_20.png)

At this timestamp, 32 tokens were included in the PCA model.

The composition and magnitudes of both eigenportfolios changed substantially relative to September 2021. This illustrates the dynamic nature of the cryptocurrency return correlation structure and motivates recomputing the PCA factors each hour.

---

## 7. Task 3 — S-Score Evolution

The s-score was calculated hourly for BTC and ETH over the required period from September 26, 2021 through October 25, 2021.

There are **720 hourly observations** for each token, with no missing s-score values.

### BTC

The BTC s-score ranged from approximately

\[
-1.4984
\]

to

\[
2.2934.
\]

![Task 3 — BTC S-Score](plots/task3_btc_s_score.png)

The BTC residual process repeatedly moved above and below its estimated equilibrium level. Several observations crossed the opening thresholds, illustrating how the s-score can produce mean-reversion trading opportunities.

### ETH

The ETH s-score ranged from approximately

\[
-3.2330
\]

to

\[
2.0187.
\]

![Task 3 — ETH S-Score](plots/task3_eth_s_score.png)

ETH exhibits larger s-score extremes than BTC over this period, including observations below the long-entry threshold and above the short-entry threshold.

---

## 8. Task 4 — Trading Strategy

The complete statistical arbitrage strategy was evaluated over all **8,760 hours** of the required testing period.

The required trading signal file is:

`outputs/trading_signal.csv`

The output contains 72 token columns representing the union of tokens appearing in the dynamically changing top-40 universe.

The strategy generated:

| Statistic | Result |
|---|---:|
| Total transactions | 9,529 |
| Buy transactions | 4,763 |
| Sell transactions | 4,766 |
| Hours with at least one transaction | 5,522 |

The nearly equal number of buy and sell transactions is consistent with a stateful mean-reversion strategy that repeatedly opens and closes long and short positions.

---

### 8.1 Cumulative Strategy Return

![Task 4 — Cumulative Strategy Return](plots/cumulative_return.png)

The cumulative return declined over the testing period and finished at

\[
-9.887311.
\]

The strategy experienced several distinct drawdown episodes, including large declines around late October 2021, May 2022, and June 2022.

The results indicate that the particular PCA residual mean-reversion strategy and threshold configuration did **not** generate profitable performance on this cryptocurrency sample.

---

### 8.2 Distribution of Hourly Returns

![Task 4 — Hourly Return Distribution](plots/hist_return.png)

Most hourly portfolio returns are concentrated close to zero, but the distribution contains substantial positive and negative tails.

The observed hourly return statistics were:

| Statistic | Value |
|---|---:|
| Mean hourly return | -0.001129 |
| Hourly volatility | 0.054162 |
| Minimum hourly return | -0.858943 |
| Maximum hourly return | 0.966285 |
| Annualized return | -9.887311 |
| Annualized volatility | 5.069305 |

Using a 0% benchmark rate and annualizing the hourly observations using 8,760 hours per year gives:

<p style="color:green"><strong>Sharpe Ratio = -1.950427</strong></p>

<p style="color:green"><strong>Maximum Drawdown (MDD) = 10.275631</strong></p>

The negative Sharpe ratio indicates that the strategy generated a negative average return relative to its realized volatility.

The maximum drawdown measures the largest peak-to-trough decline in the cumulative strategy-return series. Its large magnitude is consistent with the downward trajectory shown in the cumulative-return plot.

---

## 9. Discussion

The implementation successfully reproduces the main components of the Avellaneda-Lee statistical arbitrage methodology: rolling PCA factor extraction, residual-return estimation, Ornstein-Uhlenbeck fitting, s-score construction, state-dependent trading rules, and portfolio backtesting.

However, the empirical results show that the strategy is not profitable over the selected cryptocurrency testing period.

Several practical factors may contribute to this result.

First, the original methodology was developed for a large cross-section of U.S. equities. Cryptocurrency markets can exhibit substantially different correlation structures, volatility regimes, and market microstructure.

Second, the top-40 cryptocurrency universe changes over time. Tokens can enter and leave the eligible universe, causing changes in the cross-sectional correlation matrix and estimated eigenportfolios.

Third, the first principal component frequently explains a large proportion of cross-sectional return variation. This indicates strong common-market movement among tokens and may leave less persistent idiosyncratic mean-reverting behavior for the residual strategy to exploit.

Fourth, the strategy uses fixed s-score thresholds throughout the full testing period. Optimal thresholds may differ across volatility regimes or tokens.

Finally, the backtest does not incorporate transaction costs, bid-ask spreads, market impact, borrowing constraints, or liquidity limitations. Since the strategy generated 9,529 transactions during the year, realistic trading frictions would likely reduce performance further.

Therefore, although the statistical model produces mathematically valid signals and demonstrates the intended PCA/residual framework, the tested parameterization does not appear practically attractive for this cryptocurrency dataset.

---

## 10. Conclusion

This project implemented an object-oriented statistical arbitrage system based on Avellaneda and Lee (2010).

The system successfully:

- processed a dynamically changing cryptocurrency universe;
- calculated rolling 240-hour PCA models;
- generated the two required eigenportfolios;
- estimated token-specific residual processes;
- converted residual dynamics into Ornstein-Uhlenbeck parameters and s-scores;
- generated stateful long/short trading signals;
- produced all required output CSV files and figures;
- passed all 10 numerical and integration tests;
- evaluated strategy performance over 8,760 hourly observations.

The final strategy generated 9,529 transactions but produced a **Sharpe ratio of -1.950427** and a **maximum drawdown of 10.275631**.

The results demonstrate that successful implementation of a statistical arbitrage model does not guarantee profitable out-of-sample performance. In this cryptocurrency application, the specified PCA mean-reversion strategy produced poor risk-adjusted returns and would not be considered practically attractive without substantial modification and further validation.

---

## References

Avellaneda, M., and Lee, J.-H. (2010). “Statistical Arbitrage in the US Equities Market.” *Quantitative Finance*, 10(7), 761–782.