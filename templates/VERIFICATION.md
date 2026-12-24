Read rules vN, commit abc1234

# Verification · <wave>

Fresh context. I did not read the builders' briefs or conversations. Base commit: `<sha>`.
How to redo all of this: `<one command>` (raw output: `LOG.md`).

## Decision first
- **Do not apply (n):** <session: one-line reason>
- **Can be applied now:** <sessions>
- **No delivery:** <sessions>

## Per session
| Session | Tests re-run | Output matches their sample run | Rules | Claims re-derived | Verdict |
|---|---|---|---|---|---|
| <builder> | ✓ 28 | ✓ identical | ✓ | 10 of 10 | APPLY |
| <builder> | ✓ 17 | ✓ with their 30 samples | ✗ RULE-ID | — | DO NOT APPLY |

## Do not apply
1. **<artifact>**
   - Reason: <rule ID and what it protects>
   - Evidence: <command → observed result, at real volume>
   - Way out: <the smallest fix, tried on a copy if possible>

## Checks that I showed can fail
<for each check: the input that made it go red>

## NOT VERIFIED
<what you could not check and why>

STATUS: DONE
