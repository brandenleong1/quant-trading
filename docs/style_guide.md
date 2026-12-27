# Clean Code Style Guide

Code is read far more often than it's written. Write for the next reader: clear intent, little to hold in your head,
easy to change. A trading system has a second reason: code that's hard to read hides lookahead, unit mix-ups, and
orders nobody meant to send.

This guide is about structure, not formatting. For Python, layout belongs to `yapf`
(`.style.yapf`: spaces around `=` in named arguments and defaults), and quotes (single) and import order to
`ruff check`. For C++ it's `.clang-format`, once `cpp/` has code.

**Python is the default language** for research, backtests, strategies, orchestration, and the broker adapter, at the
version `pyproject.toml` pins. The examples use type hints, `X | None`, and dataclasses. **C++17 is for measured hot
paths only**, bound to Python with pybind11 ([section 9](#9-hot-paths-and-c)).

**Use judgement.** When a rule would hurt a particular piece of code, break it and leave a one-line note saying why,
in the code or the commit. Hold new code, and the code you touch, to these rules; leave working code you aren't
changing alone.

**Consistency within a file beats this guide.** In an existing file, follow its conventions, naming included.

## 1. Functions

Most structure lives in functions, and most confusion starts in one that does too much.

### 1.1 One Job Each (Single Responsibility)

A function does one thing. If it has numbered steps, blank-line sections with headings, or a name with "and" in it
(`load_and_validate_and_save`), split it.

- **Keep orchestration apart from detail.** The top-level function reads like a summary of the steps; each step is a
  call whose name says what it's for.
- **Pull out a function** when other code wants it too, when it deserves a test of its own, or when leaving it
  inline drags the caller into detail.
- **Leave it in place** when extracting it would mean passing half the caller's locals along.
- **Not every name needs a function.** A value computed once can be a well-named local.
- **Something indivisible is one operation**, even with two verbs in it. Checking and claiming an order ID under one
  lock is a single step: call it by what it achieves, `claim_order_id`, not `check_and_record`.

```python
# Avoid: three jobs in one body, separated by comments
def run_paper_session(session: PaperSession) -> None:
    # load the latest bars
    # ... 30 lines ...
    # compute target weights
    # ... 25 lines ...
    # check limits and send orders
    # ... 20 lines ...


# Prefer: the body is the summary; each step can be tested alone
def run_paper_session(session: PaperSession) -> None:
    bars = load_daily_bars(session.universe, as_of=session.as_of)
    targets = session.strategy.target_weights(bars, as_of=session.as_of)
    approved = session.risk_manager.approve(targets, session.broker.account())
    session.order_manager.rebalance_to(approved)
```

```python
# Avoid: the reader jumps to a one-caller helper to see a single comparison
def _trending_up(closes: pd.DataFrame, lookback_days: int) -> pd.DataFrame:
    return closes.pct_change(lookback_days) > 0

is_long = _trending_up(closes, lookback_days)

# Prefer: a well-named local, right where it matters
trailing_return = closes.pct_change(lookback_days)
is_long = trailing_return > 0
```

```python
# Fine: the check and the claim must happen under one lock, so they are one named operation
def claim_order_id(self, client_order_id: str) -> bool:
    """Claims `client_order_id` for a single submission; False if it was already claimed."""
    with self._lock:
        if client_order_id in self._claimed_ids:
            return False
        self._claimed_ids.add(client_order_id)
        return True
```

### 1.2 One Level of Abstraction

Each function stays at one altitude. Don't mix the domain story ("store the raw bars, store the processed bars") with
mechanics (timezone surgery, index arithmetic, parsing, string building) in the same body: give the mechanics a name
of their own.

```python
# Avoid: timestamp conversion in the middle of the ingestion steps
def ingest_daily_bars(raw: pd.DataFrame, store: BarStore) -> None:
    bars = raw.copy()
    bars["timestamp"] = pd.to_datetime(bars["timestamp"])
    if bars["timestamp"].dt.tz is None:
        bars["timestamp"] = bars["timestamp"].dt.tz_localize("America/New_York")
    bars["timestamp"] = bars["timestamp"].dt.tz_convert("UTC")
    store.write_raw(raw)
    store.write_processed(bars)

# Prefer: one call that says what the conversion is for
def ingest_daily_bars(raw: pd.DataFrame, store: BarStore) -> None:
    store.write_raw(raw)
    store.write_processed(with_utc_timestamps(raw))
```

Here the helper pays for itself: every provider's bars, the exchange calendar, and the broker's fill times go through
the same conversion, and naive timestamps and daylight saving time have edge cases worth their own tests. If only one
place needed it, a named local would do (1.1).

### 1.3 Few Parameters, No Boolean Flags

Long parameter lists are hard to read at the call site and easy to get in the wrong order.

- **Aim for 0–2 parameters; 3 is fine.** Beyond that, pass a frozen dataclass with named fields.
- **A `bool` that switches the whole function between two behaviours means two functions:** `write_csv()` and
  `write_parquet()`, not `write(report, True)`.
- **A choice that tweaks a shared body is an `Enum`**, which names itself where it's passed.
- **A `bool` or option parameter is keyword-only** (after a bare `*`), so the call says what it means.

```python
# Avoid: a bare `True` the reader has to look up
bars = load_bars(symbols, period, True)

# Prefer, when the two share most of the code: an enum that reads at the call
class Adjustment(Enum):
    RAW = "raw"  # as traded
    ALL = "all"  # adjusted for splits and dividends

bars = load_bars(symbols, period, Adjustment.ALL)

# Prefer, when they share little: two functions
write_csv(report, path)
write_parquet(report, path)

# Fine: a keyword-only flag, which names itself at the call
def copy_partition(source: Path, target: Path, *, overwrite: bool = False) -> None: ...

copy_partition(source, target, overwrite=True)
```

```python
# Avoid: six arguments, half of them options
def run_backtest(prices, strategy, cost_bps, initial_cash, rebalance, allow_short): ...

# Prefer: the inputs, plus an options dataclass
@dataclass(frozen=True)
class BacktestOptions:
    cost_bps: float  # charged on traded notional; no default, so every run states its cost
    initial_cash_usd: float = 100_000.0
    rebalance: Rebalance = Rebalance.DAILY
    allow_short: bool = False

def run_backtest(prices: pd.DataFrame, strategy: Strategy, options: BacktestOptions) -> BacktestResult: ...

result = run_backtest(prices, momentum, BacktestOptions(cost_bps=5.0))
```

### 1.4 Ask or Do, Not Both (Command-Query Separation)

A query returns data and changes nothing; a command changes state and returns nothing, or a status. Don't hide a
change inside something that reads like a getter or a property. Python won't hold you to it, so the names have to:
queries are nouns (`positions()`, `buying_power`), commands are verbs (`cancel_stale_orders()`).

Two kinds of exception are fine. Some operations exist to act and report in one step: `dict.pop` hands back what it
removed, `claim_order_id()` above says whether the claim was new, and a `next_fill()` returns a `Fill | None`. And
memoising a query is fine, since callers can't tell; say beside the cache what clears it.

```python
# Avoid: looking at positions quietly cancels orders
def positions(self) -> dict[str, Position]:
    self._cancel_stale_orders()
    return dict(self._positions)

# Prefer: the command and the query apart
def cancel_stale_orders(self, as_of: pd.Timestamp) -> None: ...
def positions(self) -> dict[str, Position]: ...
```

```python
# Fine: a cache no caller can observe, cleared where its inputs change
class Portfolio:
    def __init__(self) -> None:
        self._fills: list[Fill] = []
        self._cached_quantities: dict[str, float] | None = None

    def quantities(self) -> dict[str, float]:
        if self._cached_quantities is None:
            self._cached_quantities = net_quantities(self._fills)
        return dict(self._cached_quantities)

    def record_fill(self, fill: Fill) -> None:
        self._fills.append(fill)
        self._cached_quantities = None  # every fill moves a quantity
```

### 1.5 Extend What Exists, Don't Add a Near-Copy

Before adding a function, a flag, or a special case, look for one that already does the job, or nearly does. Two
functions that answer the same question drift apart: a fix lands in one and not the other, and every caller has to
know which one to ask.

- **Extend it, don't add a sibling.** When the existing function is right but for one condition, widen it: a
  parameter, an option, a broader predicate. Don't add a copy beside it that differs in that one condition.
- **Widen what it covers, not what it does.** The new case fits the function's name and purpose; a flag that switches
  it between two bodies is two functions under one name (1.3). If the wider job needs a wider name, rename it and
  update the callers.
- **Take the established path.** When the codebase already has a way to do this kind of thing (the broker interface,
  the bar store, the cost model, the experiment manifest, an exception type), use it, and add what it lacks, rather
  than routing around it for your case. A workaround beside it is a second way that the next reader has to find, and
  that the next fix to the first way misses. If the path really can't be extended, say why in the commit.
- **Merge the near-duplicates you touch.** When two already exist and your change touches either, fold them into one
  in the same change.
- **Generalize for a real second use, not an imagined one.** A function with one caller stays specific: a parameter
  nobody passes, or a hook nobody calls, is one more thing to read. The second caller is the time to widen it (1.1).

```python
# Avoid: a second cost function that repeats the first with one condition changed
def trade_cost_usd(notional_usd: float, cost_bps: float) -> float: ...
def trade_cost_with_minimum_usd(notional_usd: float, cost_bps: float, minimum_usd: float) -> float: ...  # added later

# Prefer: one cost model that covers the minimum too, so a fix to it reaches every backtest
def trade_cost_usd(notional_usd: float, costs: CostModel) -> float: ...
```

```python
# Avoid: a retry loop of its own, beside the policy the broker adapter already uses
for attempt in range(3):
    try:
        return self._client.get_all_positions()
    except APIError:
        time.sleep(1)
raise BrokerUnavailable("could not read positions after 3 attempts")

# Prefer: the established policy; if it lacks a setting this call needs, add the setting there
return self._retry.run(self._client.get_all_positions)
```

The policy being in one place matters more for orders than for reads: retrying a read is safe, but resubmitting an
order is safe only with the same client order ID, and one policy is the place that knows the difference.

## 2. Callers and Callees

Make the wrong call hard to write, rather than relying on every caller to remember a check or an order of calls.

### 2.1 Parse, Don't Validate

Turn raw input into a structured value once, at the edge where it arrives, and have everything further in take that
value. Code past the edge never sees the raw rows, YAML, or SDK objects again. The edges here are the data providers,
the config files, and the broker.

When a guarantee matters ("these limits were checked", "these timestamps are UTC"), a `bool` returned by some
`is_valid()` is easy to forget. Prefer a type that can only exist once the check has passed: functions that need the
guarantee take that type, so skipping the check is visible in the signature.

- **Worth a type of its own** when many functions depend on the guarantee. A frozen dataclass that checks itself in
  `__post_init__` can't exist in a bad state.
- **For a single operation that can fail**, raise a specific exception. Return `None` only when absence is normal: no
  bar on a market holiday.
- **A failure says what would be right**: "max_position_weight must be in (0, 1], got 1.5", not "invalid config".

```python
# Avoid: raw YAML passed inward, checked (or not) by whoever reads it
limits = yaml.safe_load(path.read_text())
if limits["max_position_weight"] > 1: ...  # every reader repeats this, or forgets it

# Prefer: parsed once at the edge; everything after it takes `RiskLimits`
@dataclass(frozen=True)
class RiskLimits:
    max_position_weight: float  # fraction of equity
    max_gross_exposure: float  # multiple of equity
    max_daily_loss_usd: float

    def __post_init__(self) -> None:
        if not 0 < self.max_position_weight <= 1:
            raise ValueError(f"max_position_weight must be in (0, 1], got {self.max_position_weight}")
        if self.max_daily_loss_usd <= 0:
            raise ValueError(f"max_daily_loss_usd must be positive, got {self.max_daily_loss_usd}")


def load_risk_limits(path: Path) -> RiskLimits:
    return RiskLimits(**yaml.safe_load(path.read_text()))
```

```python
# The Alpaca adapter is the broker edge: it turns SDK objects into ours, and nothing further in imports alpaca
class AlpacaBroker(Broker):
    def positions(self) -> dict[str, Position]:
        return {raw.symbol: parse_position(raw) for raw in self._client.get_all_positions()}
```

### 2.2 Explicit State and Dependencies

Pass what a function needs as arguments. Don't add mutable module-level state, singletons, import-time side effects
(connecting to the broker, reading the environment), or orderings a caller has to know ("call `init()` before
`run()`").

Classes are fine: what an object holds in its attributes is passed state too. A function that needs many values can
take a dataclass, or become a method of the class that has them.

The clock matters most here. The same strategy code runs in a backtest, where "now" is a day in 2019, and in a paper
session, where it's today. Pass `as_of`; don't call `datetime.now()` or `pd.Timestamp.now()` below the entry point.

```python
# Avoid: the strategy reads the wall clock, so in a backtest it sees every bar up to today
class Momentum:
    def target_weights(self, closes: pd.DataFrame) -> pd.Series:
        history = closes.loc[: pd.Timestamp.now(tz="UTC")]
        ...

# Prefer: the decision time is an argument; backtests and paper sessions pass their own
class Momentum:
    def target_weights(self, closes: pd.DataFrame, as_of: pd.Timestamp) -> pd.Series:
        history = closes.loc[:as_of]
        ...
```

When something outside your control forces global state, confine it to one module and make the precondition visible:
a context manager that hands back a session object, and code that needs it takes the session.

### 2.3 Top-Down Files (The Stepdown Rule)

Order a file like a newspaper article: what the file is for comes first, then the steps it takes, then the small
helpers those use.

- **Inside a module:** public functions and classes at the top, then their private helpers (`_name`) in the order
  they're called. Python looks names up when the call runs, so nothing needs defining first. In a class, public
  methods come first.
- **Across modules:** when a component spans several modules, start the reader in the one that carries its name: the
  entry point, calling into the others for each stage.

```
strategies/momentum.py
│
├── Momentum.target_weights()   what the file is for
│    ├── trailing_returns()     the steps it calls
│    └── long_flat_weights()
│         └── _equal_weight()   small helpers last
```

### 2.4 Files Named for What They Do (No Generic Utils)

Grab-bag modules (`utils.py`, `helpers.py`, `common.py`) gather unrelated code and hide where it belongs.

- **Look for the type it's about.** A free function whose main parameter is a `Portfolio` might be `Portfolio`'s
  method. But a method can see private state: if the function needs only the public interface, a module named for its
  topic (`rebalancing.py`) keeps the class smaller.
- **Shared code gets its own module; local code stays local.** Something several modules call, and that makes sense
  on its own, deserves a module named after it. A helper built around one caller's assumptions stays in that caller's
  module, with a leading underscore, where nobody else picks it up by mistake.
- **Pick module names a reader could guess from the contents.**
- **Split a module when it holds two unrelated responsibilities**, not just because it's long.

```
# Avoid
quant/utils.py                    # the trading calendar, cost maths, the retry policy, plotting helpers

# Prefer
quant/data/calendar.py            # sessions, holidays, early closes
quant/backtest/costs.py
quant/execution/retry.py
quant/research/visualization.py
```

### 2.5 Package and Directory Structure

- **Give each area a package under `python/quant/`**; when adding one, start from a sibling's layout.
- **A leading underscore means private.** Nothing outside a module reaches for its `_names`.
- **A file holds one idea.** Two files with the same vague name in different packages hint that both names are too
  vague.
- **When a module has grown distinct stages**, make it a package, with a module per stage and the entry point in the
  one named after it.
- **Dependencies only point down, and the arrows never loop.** Code that seems to need an upward import is in the
  wrong package.

This repository's packages, the import rules its architecture depends on, and where tests go are in
[layout.md](layout.md).

## 3. Resources and Mutation

When it's unclear who closes a connection or who may change a frame, someone leaks it or changes it under someone
else.

### 3.1 Resources Close Themselves

- **Every resource opens in a `with` block**, or belongs to an object that is itself a context manager: files, DuckDB
  connections, HTTP sessions, and broker streams.
- **Never rely on each return path remembering a `close()`.**
- **Ownership stays with the code that opened it.** A function that's lent a connection uses it and doesn't close it.

```python
# Avoid: an exception before close() leaks the connection
connection = duckdb.connect(str(database_path))
bars = connection.execute(query).df()
connection.close()

# Prefer: the connection closes itself, whichever way the block ends
with duckdb.connect(str(database_path)) as connection:
    bars = connection.execute(query).df()
```

### 3.2 Don't Change What You Were Lent

- **A function given a DataFrame, Series, list, or dict doesn't modify it**; it returns a new one. Changing a caller's
  frame is a hidden command (1.4).
- **No mutable default arguments** (`symbols: list[str] = []`); use a tuple or `None`.
- **Values are frozen:** bars, fills, targets, limits, and settings are `@dataclass(frozen=True)`, so a value that was
  checked stays checked.

```python
# Avoid: the caller's frame quietly gains a column
def add_returns(bars: pd.DataFrame) -> None:
    bars["return"] = bars["close"].pct_change()

# Prefer: a new frame, and a name that says what's in it
def with_daily_returns(bars: pd.DataFrame) -> pd.DataFrame:
    return bars.assign(daily_return=bars["close"].pct_change())
```

## 4. Comments

Code says *what*; comments say *why*.

- **Delete comments that restate the code** (`# loop over the fills`).
- If a line needs explaining, **first try a better name or an extracted function**.
- **Keep comments for what the code can't say:** a rule from a specification or the broker's API, a constraint, a
  trade-off, a trap (`# shift first: a target known at the close can't trade at that close`), a local invariant, or a
  pointer to an outside source.
- **Inline comments are a line or two.**
- **Leave out the story of writing it.** "First we…, then we…", and how you checked it worked, go in the commit.
- **Docstrings carry the contract**, on a public function or class and at the top of a module: what it's for, what it
  expects and guarantees, units, when each input is known, cost, and the idea of the algorithm when it isn't obvious.

```python
# Avoid: every line translated into English
# loop over the fills
for fill in fills:
    # check whether it is a buy
    if fill.side is Side.BUY:
        # add it to the total
        bought_usd += fill.quantity * fill.price_usd
```

```python
# Prefer: a docstring for the contract and the timing; one inline comment for the trap
def held_weights(target_weights: pd.DataFrame) -> pd.DataFrame:
    """Weights actually held each day, given targets decided at each close.

    Row t of `target_weights` is decided after the close of day t, using nothing later. Row t of the result is what is
    held from the open of day t to the open of day t+1, as a fraction of equity. The first day holds nothing.
    """
    # a target known at Monday's close can only trade at Tuesday's open
    return target_weights.shift(1).fillna(0.0)
```

## 5. Names

- **Names say what a value is and why it exists:** `trailing_return`, `stale_orders`, `retry_delay`. Avoid `data`,
  `res`, `tmp`, `df2`, `obj`.
- **Name length grows with scope.** `i`, `x`, `row` are fine in a three-line loop or a small lambda. Attributes,
  module-level names, and functions are spelled out.
- **No type noise:** `orders`, not `order_list`; `closes`, not `closes_df`; `Fill`, not `FillClass`.
- **Units in the type, or else in the name:** `timeout: timedelta` beats `timeout_s: float`, which beats
  `timeout: float`. Money, quantities, and counts have no unit types here, so the name carries the unit:
  `notional_usd`, `quantity` (shares), `lookback_days` (trading days, not calendar days).
- **Fractions, not percents.** Returns and weights are fractions (`0.01` is 1%); costs are basis points and say so
  (`cost_bps`). Don't store a percent.
- **Use the domain's words** for domain things, the way the roadmap uses them: a *target* is a desired position, an
  *order* is an instruction to the broker, a *fill* is what the broker did, and a *bar* is one period's open, high,
  low, close, and volume for one symbol. Don't call a target an order.
- **Casing:** Python follows PEP 8: `snake_case` for functions, variables, and modules; `PascalCase` for classes;
  `UPPER_SNAKE_CASE` for constants; and a leading `_` for anything private. C++ follows [section 9](#9-hot-paths-and-c).

```python
# Avoid
tmp = load(path)
for x in tmp:
    s += x.q * x.p

# Prefer
fills = load_fills(path)
for fill in fills:
    traded_notional_usd += fill.quantity * fill.price_usd
```

## 6. Flat Control Flow

- **Handle bad input and edge cases first** with guard clauses, then return. The happy path runs unindented to the end.
- **Invert conditions to bail out early**, rather than wrapping the main path in `if … else`.
- **Aim for at most two levels of nesting** inside a function. Deeper usually means a function wants to come out.

```python
# Avoid
def order_for(target: Target, held: Position, price_usd: float | None) -> Order | None:
    if price_usd is not None:
        if price_usd > 0:
            if target.quantity != held.quantity:
                return Order.to_reach(target, held, price_usd)
    return None

# Prefer
def order_for(target: Target, held: Position, price_usd: float | None) -> Order | None:
    if price_usd is None or price_usd <= 0:
        return None  # fail closed: no usable price, no order
    if target.quantity == held.quantity:
        return None
    return Order.to_reach(target, held, price_usd)
```

## 7. Design Documentation

Code shows what was built, not what was decided or why. Write the decisions down next to the code, so the next person
(or agent) doesn't undo them by accident.

- **One module's design:** its docstring.
- **Ideas several modules share:** a short guide in `docs/`, linked from [AGENTS.md](../AGENTS.md) so agents find it.
- **Project-level decisions** (universe, data sources, execution timing, what's deferred) live in the roadmap's
  decision log; a change that settles or reverses one says so.
- **Keep them true.** They describe the design as it is now, with the numbers you watch (backtest run time, dataset
  size, memory) and their budgets, and the change that alters the behaviour updates them.

```python
"""Vectorized backtester: turns daily target weights into an equity curve.

Approach: targets decided at the close of day t fill at the open of day t+1 (`held_weights`), so a signal never
trades on the price it was computed from. Costs are charged on traded notional at the run's `cost_bps`.
Rejected: filling at the same close, which needs that close before it exists.
Always true: changing data after day t leaves every position up to day t unchanged; a test holds it to this.
"""
```

## 8. Time, Data, and Results

Most backtests that look too good are wrong in one of a few ways: they used information before it existed, they
charged no costs, or they report the best of many tries. Structure the code so those mistakes are hard to make.

- **Every value has a time it became known.** A function that decides at time t takes `as_of`, or data already cut
  at t, and uses nothing later. Decision time and execution time are separate and explicit; never "the same bar".
- **Timestamps are timezone-aware UTC inside the system.** Convert at the edge (ingestion, the broker adapter), and
  use the exchange calendar for sessions, holidays, and early closes. Naive timestamps don't get past the edge.
- **Test for lookahead directly:** change the data after t and check that everything up to t is unchanged. Every
  signal and backtest gets such a test.
- **Raw data is immutable.** Code reads `data/raw/` and writes `data/processed/`; a correction makes a new processed
  version, never an edit to the raw files.
- **Costs and timing are explicit arguments**, never defaults buried in a function (the `BacktestOptions` example in
  1.3).
- **Randomness is seeded and passed in:** take an `np.random.Generator`. Never call `np.random.seed()` or use the
  global generator.
- **A result is reproducible from its record.** Code that writes a report also writes its manifest: the dataset
  version, config, git commit, costs, parameters, and metrics, for every variant that was run, not only the best.

```python
def test_momentum_targets_ignore_later_prices(closes: pd.DataFrame) -> None:
    cutoff = closes.index[300]
    altered = closes.copy()
    altered.loc[altered.index > cutoff] *= 3.0  # any change after the cutoff will do

    original = momentum_targets(closes, lookback_days=60)
    with_altered_future = momentum_targets(altered, lookback_days=60)

    pd.testing.assert_frame_equal(original.loc[:cutoff], with_altered_future.loc[:cutoff])
```

## 9. Hot Paths and C++

Code that runs millions of times (a per-bar step over years of data, the inner loop of a parameter sweep) may trade
tidiness for speed: a flat loop over contiguous data can beat a neat abstraction. That's acceptable when:

- a comment says why, and
- a benchmark shows the gain, kept with the code so the next change can be measured too.

Everywhere else, readability wins. In this repository, speed comes in this order:

1. **Vectorize first.** A Python loop over every bar of every symbol is the first thing to fix, with NumPy or pandas.
2. **C++ only on evidence:** when a profile shows the hot spot and vectorizing didn't fix it.
3. **The Python version stays as the reference.** A test runs both on the same inputs and checks they agree.

### C++ in `cpp/`

- **C++17**, unless the project picks another.
- **Layout:** public headers in `cpp/include/<component>/`, implementation in `cpp/src/`, and the pybind11 bindings
  in `cpp/bindings/`. Nothing outside a component includes from its `src/`.
- **Bindings stay thin:** they convert types and call in, with no logic of their own, and the names they expose to
  Python are `snake_case`.
- **Clear owners, and RAII.** Ownership stays with the code that made the object. Return by value; return a
  `std::unique_ptr` when ownership really moves, and a `std::shared_ptr` only when it's really shared. Raw pointers
  and references only borrow. Every resource sits inside an object whose destructor releases it.
- **The rest of this guide applies as written:** an `enum class` instead of a `bool` flag (1.3), `const` queries
  (1.4), `std::optional` or `std::variant<Value, Error>` for an operation that can fail (2.1), and local helpers in
  an anonymous namespace (2.4).
- **Casing:** `PascalCase` for types, `camelCase` for functions and variables, a trailing `_` for private members, and
  `kPascalCase` for constants.

## 10. Writing

In docs, comments, reports, and plots:

- **Use the serial (Oxford) comma** in lists of three or more: "SPY, QQQ, and IWM", not "SPY, QQQ and IWM". The same
  goes for "or". Two items take no comma.
- **Plain words for readers.** Spell an abbreviation out the first time it appears: "compound annual growth rate
  (CAGR)", "basis points (bps)".
- **Labels readers see follow one capitalisation rule**, written down once and applied where the text is shown: report
  headings, plot titles, and table columns. Data keeps the case its source gave it, so tickers stay upper case.
