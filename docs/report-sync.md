# Report sync

Differences between the code and the report that the report needs to pick up.

## Schema: columns beyond Table 4.29

| Table | Column | Purpose | Added |
| --- | --- | --- | --- |
| signals | consecutive_errors | trailing incorrect attempts on the problem (override input) | before step 1 |
| signals | behaviour | Table 3.2 row the turn was classified as | before step 1 |
| signals | new_problem | first policy turn on a problem (level resets to guided) | before step 1 |
| signals | quality_source | how the reasoning level was obtained: `llm`, `heuristic` (LLM scoring failed, word-count fallback) or `none` (no explanation, level 1) | step 1 |
| decisions | suggested_level | level suggested by S before the two-turn rule | before step 1 |
| decisions | reason | `override`, `threshold`, `pending`, `fixed`, or `why_cap` | before step 1 (`why_cap` in step 1) |
| decisions | generation_issues | verifier issues per try, e.g. `try1: reveals the answer in ask mode` | before step 1 |
| webcam_windows | face_ratio | share of frames with a face in the 10 s window | before step 1 |

## Behaviour decisions made during the build

- **Why cap (step 1).** If `ask_why` was already asked on a problem, the turn's action is logged as `challenge` (ask mode) with `reason = why_cap`, and the learner moves to the next problem. The policy's original behaviour is still in `signals.behaviour`.
- **Skips (step 1).** A skip gets a fixed transition message, identical in all conditions. No policy decision row is written, so skips never enter the rating sample.
- **"Fine" check-ins (step 1).** Logged as a learner turn only. No signals, no decision, no reply.
- **Which turns count (step 1).** Attempts, replies and hint requests count for e, h, t and the check-in counter. Check-ins and skips do not. Counts include the current turn.
- **Reasoning scoring (step 1).** Attempts are scored (no explanation = level 1). A reply is scored only when it follows a correct attempt on the same problem, because that is the only case where the level changes the behaviour.
- **Transcript sent to the LLM (step 1).** Only turns on the current problem (last 8), plus the problem, reference, tests, hints and the learner's profile answers. No names, codes or webcam data.
- **Regeneration (step 1).** On a verifier failure the second try is told what was wrong. Tokens and latency are summed over both tries.
- **Prompt change (step 1).** The `challenge` action now says "if a NEXT PROBLEM is given", so the last problem does not invent a next one.
