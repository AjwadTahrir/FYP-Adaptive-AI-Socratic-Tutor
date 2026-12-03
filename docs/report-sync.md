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

## Learner API additions and choices (step 2)

Endpoints beyond Table 4.30:

- `POST /participants/check-code`: checks the study code on the Join screen, before consent.
- `POST /sessions/{id}/webcam/off`: the one-click off switch. Turns after it have no webcam signal (`c` missing).

Other choices:

- **Stages** (`GET /participants/me`): pretest → session → posttest → survey → waiting → delayed → done.
- **When the delayed test opens:** `DELAYED_DAYS` after session 1 is completed (the questionnaire is submitted, `participants.session1_completed_at`).
- **Resuming:** `POST /sessions` resumes the open session after a page reload. Only one tutoring session per participant.
- **Leaving early:** a session left open past `SESSION_MINUTES` is closed the next time the participant's stage is checked.
- **Feedback on tests:** the learner never sees their test score or their condition. The pre-test response only says it was submitted.
- **Assignment:** stratum = `low` if pre-test score ≤ `PRETEST_CUT`, else `high`. Within a stratum, the participant gets the condition with the fewest participants so far (ties broken at random).
- **Test answers:** each test attempt stores, per item, the answer and whether it was correct, in `test_attempts.answers`.
- **Questionnaire:** all SUS, UES-SF and trust/privacy items are required (1–5). Open questions are optional; blank answers are not stored.
- **Withdrawal:** the learner withdraws with their own code, or the researcher removes a participant with a login. A collaborator cannot.
- **Participant codes:** 8 characters from an alphabet without 0/O and 1/I.
- **Webcam windows:** at most 60 s long. Refused if the participant did not consent or switched the webcam off.
