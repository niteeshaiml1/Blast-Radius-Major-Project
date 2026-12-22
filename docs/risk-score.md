# How the risk score works

The score is a number from **0 to 100**. It is a guide to *where to look*, not a probability that something breaks.
Every point is shown in the dashboard ("Why this score"), so you can always check it.

## Step 1: twelve signals

Each signal is a number between 0 (no worry) and 1 (big worry).

| Signal | Plain meaning | Weight |
| --- | --- | --- |
| `direct_ratio` | Share of files that use the changed code directly | 2.0 |
| `transitive_ratio` | Share of files reached by the whole ripple | 3.0 |
| `fan_in` | How many files import the changed file | 2.0 |
| `fan_out` | How many files the changed file imports | 0.5 |
| `depth` | Longest chain of affected files, compared with the deepest chain in the project | 1.0 |
| `centrality` | How connected the changed file is | 1.0 |
| `cycle` | The changed file is inside a circular dependency (1 or 0) | 1.5 |
| `symbol_ratio` | Share of functions affected (when we know which functions changed) | 3.0 |
| `criticality` | Critical code (auth, payment, ...) changed = 1, only affected = 0.6 | 3.0 |
| `broken_refs` | The change leaves an import pointing at something that no longer exists, or a syntax error | 4.0 |
| `untested` | No test file reaches the changed code | 1.5 |
| `churn` | The file was edited and bug-fixed often in the last 90 days (git history) | 1.0 |

The share-based signals go through a **square root**: the first few affected files matter most.
So 25% of the project affected counts as 0.5, not 0.25.

## Step 2: weighted average

```
score = 100 × (sum of weight × signal) / (sum of all weights)
```

Example: a change that reaches 25% of files (`transitive_ratio` = 0.5, weight 3) adds
`100 × 3 × 0.5 / 23 ≈ 6.5` points (23 is the sum of the default weights).

## Step 3: safety floors

Some things are serious no matter what the average says. These can only **raise** the level, and the dashboard lists them:

| When | The level is at least |
| --- | --- |
| A broken reference or syntax error is left behind | Critical |
| Critical code changed and about 25% or more of the project depends on it | Critical |
| Critical code changed and other code depends on it | High |
| Critical code changed | Moderate |

## Step 4: level

| Score | Level |
| --- | --- |
| 0 – 19 | Low |
| 20 – 39 | Moderate |
| 40 – 59 | High |
| 60 – 100 | Critical |

You can change every weight, every limit and the list of critical words in `blast.yml` or in Settings.
Setting a weight to 0 switches that signal off.

## "Possibly affected"

If code calls `obj.save()` and we cannot tell what `obj` is, every `save` method in the project *might* be the target.
Those files are shown in purple as **possibly affected**. They count half in `symbol_ratio` and are not counted in the
other signals, so a common method name does not blow up the score.
