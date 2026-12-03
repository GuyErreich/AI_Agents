# PR Clearance Scoring Model and Manual Fallback

Mirror of the `pr-clearance` scoring rules (default budget: **1500** points; `.github/pr-clearance.yml` overrides when present).

## Weights

| File or hunk category | Points | Notes |
|---|---|---|
| Deleted file | `5` flat | Regardless of line count; reviewer checks only that nothing still uses it |
| Pure rename (no content diff) | `1` | Detected via `git diff -M` |
| Binary file | `5` | Flat per file |
| Generated, lock, or vendored file | `0` | Listed separately; default globs: `*.lock`, `package-lock.json`, `uv.lock`, `dist/**`, `*.min.*`, snapshots |
| Touched file context switch | `+5` | Added once per non-deleted, non-rename, non-binary, non-excluded file |
| One-liner hunk (`added + removed <= 2`) | `2` | Flat per small hunk |
| Standard hunk (`added + removed > 2`) | `added + 0.5 * removed` | Summed across standard hunks in the file |
| Test files | `0.75x` | Multiplier applied to test files |

## Tiers and labels

| Points | Label | Meaning |
|---|---|---|
| `0 – 400` | `clearance/easy` | Quick single-pass review |
| `401 – 1000` | `clearance/moderate` | Normal focused review |
| `1001 – 1500` | `clearance/heavy` | Large but within single-PR budget |
| `> 1500` | `clearance/split` | Over budget; split into a stack |

## Calibration edge cases

| Scenario | Math | Result |
|---|---|---|
| One 1400-line file | `5 + 1400 = 1405` | Pass (`clearance/heavy`) |
| 40 one-liners (40 files) + 10 deleted files + one 1000-line file | `40*(5+2) + 10*5 + (5+1000) = 280 + 50 + 1005 = 1335` | Pass (`clearance/heavy`) |
| 4 medium files (~300 added lines each) | `4*(5+300) = 1220` | Pass (`clearance/heavy`) |
| One raw 2000-line change | `5 + 2000 = 2005` | Fail (`clearance/split`) |

## Manual estimate fallback

Use only when `uvx --from git+https://github.com/GuyErreich/PR-Clearance@v0 pr-clearance score ...` cannot run:

1. Compute the merge base:

```bash
MERGE_BASE="$(git merge-base HEAD <base>)"
```

2. Classify files (deletions, pure renames, binaries, generated/lock globs):

```bash
git diff -M --summary "$MERGE_BASE...HEAD"
git diff -M --numstat "$MERGE_BASE...HEAD"
```

3. Inspect hunks per remaining modified/added file with zero context:

```bash
git diff -M -U0 "$MERGE_BASE...HEAD"
```

4. Score each file using the weights table above (remember test files carry a `0.75` multiplier and deleted/rename/binary files take flat weights without the `+5` context-switch addition).
5. Group remaining files into units (source file + matching test file + package directory) and bin-pack in dependency order up to `1500` points per layer. Mark the estimate clearly as **manual estimate** in the report.
