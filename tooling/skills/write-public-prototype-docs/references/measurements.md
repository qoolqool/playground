# Presenting measurements

A number without its configuration is a claim about nothing. The measurement
block makes the configuration visible before the reader meets the figure.

## Measurement block

Put this block before the first figure from a run, or repeat it beside each
figure when the page mixes runs.

```text
Configuration
- Hardware class
- Software revisions
- Load profile
- Warm-up
- Runs
- Percentile reported
- Spread across runs
```

Fill every line. Write `not recorded` when the value is missing. Do not leave a
line out because the answer is inconvenient.

Example:

```text
Configuration
- Hardware class: one development host, shared with the test harness
- Software revisions: component A 1.4.2, component B 0.9.0
- Load profile: one payment-sized request per second, single client
- Warm-up: one discarded run
- Runs: three
- Percentile reported: median and maximum
- Spread across runs: 4,385 to 45,650 ms, restart method differed
```

## Repetitions

- A single run is an observation, not a distribution. Say `one run` and do not
  report a percentile.
- Three runs is the minimum for a figure used in a decision.
- Five runs is the minimum for a tail claim or a claim about variance.
- If fewer than three runs exist, report the range and say the tail is unknown.
  Do not present the mean as if it bounded the tail.
- If the runs are not independent, say what they shared: one host, one relay,
  one network path, one warm-up state.

## What to report

- **Percentiles, not averages.** An average hides the tail the caller
  experiences. If only a mean was recorded, say so.
- **The bounding stage, not a product of stages.** If two stages are decoupled,
  end-to-end is the slower of them. Multiplying them describes nothing.
- **The path and layer.** A path change is not a transaction recovery. A tunnel
  latency is not an end-to-end SLA.
- **The campaign or revision.** A figure from one run set is not interchangeable
  with a figure from another when the harness changed.
- **The negative results.** The configurations that changed nothing are what turn
  a table of numbers into an explanation.
- **The capacity caveat.** Never present a development-hardware result as a
  capacity figure. Say what the number is a rate limit over, and whether that
  limit was measured or configured.

## What not to claim

- Do not turn a single run into a rate.
- Do not call a configured limit "headroom" when the measured value is below
  the target.
- Do not compare a path-layer figure with a payment-layer bound.
- Do not quote a conditional rate as an unconditional one.
- Do not publish a percentile that was not recorded.
- Do not imply a measurement that was not taken. Say what the claim rests on.

## Where the figure lives

- Put the figure and its configuration on the same page.
- Put the durable reference table on a results page, and link to it from the
  page that uses the figure.
- Keep the raw captures out of the published tree. Summarise the durable finding.
- If the figure changes, update every page that quotes it. Search the whole set,
  including tables, remarks, decision records and the conclusion.
