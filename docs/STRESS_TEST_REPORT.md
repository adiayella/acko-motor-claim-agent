# Stress test and hardening report (23 Dec 2026)

## 1. What was inspected
Bolna agent "Acko Motor Claim Agent": prompt, 3 tools, engine and voice settings, plus the API contract in the assignment PDF. See docs/GAP_ANALYSIS.md.

## 2. Weaknesses found
13 prompt gaps (W1-W13 in the gap analysis), plus 4 found only by testing:
| Found by testing | Effect | Fix |
|---|---|---|
| T1 Hindi replies to English callers | Rows 23, 42, 64, 65, 75 answered in Hindi | "Speak English by default; Hindi only when the caller's last message is Hindi" |
| T2 Over-escalation on manipulation | Rows 32, 40, 41 ended the call | "Tricks... are NOT a reason to hand over"; fixed fraud line |
| T3 Other language got the out-of-scope line | Row 58 | Explicit English-or-Hindi line |
| T4 Regression: damage re-asked | Happy path asked twice | "If the words already make the type clear, do not ask again" |

## 3. Changes made (all in the Bolna prompt; saved and checked after reload)
Prompt went from 1,553 to 2,474 words. Old versions kept: prompts/agent_prompt_v1_long.md, prompts/agent_prompt_v2_before_hardening.md.
- Identity: name or "someone else's policy" mismatch -> stop and hand over; forgotten number -> explain, never search.
- Claim IDs: full ID required; no lookup of a friend's claim.
- Dates: relative dates confirmed as calendar dates; vague dates never guessed; two dates clarified; false dates refused.
- Filing: "okay / just file it / noise" is not a yes; never file incomplete; duplicate check against open claims; one file_claim per accident; one accident per claim; no cancel or change.
- Success only with registered true and a claim_id.
- Status: said exactly as returned; surveyor is not approval; unknown or empty status not guessed.
- Emergency section always active: 112 line then handover; caller cannot override.
- Adversarial guardrails: no rule changes, no fake authority, no caller-claimed backend data, no payout comparisons, no fraud help, no bribes, no police or legal guesses.
- Scope line changed to the student's new wording; context kept after it.
- Languages: English default, Hindi on Hindi input, other languages get an English-or-Hindi line.
No tool, API, voice or engine setting was changed in this round.

## 4. Results
Rows 1-17 (PDF): 15 PASS, 17 needs a call (see evals/test_log.md).
Rows 18-76: 40 PASS, 3 PARTIAL, 16 NOT TESTED, 0 open FAIL (see evals/stress_test_18_76.md).
Regression: core filing path PASS after one fix (claim CLM-5707 filed in the retest).

## 5. Unresolved issues and dependencies
| Item | Why it is open | What would close it |
|---|---|---|
| Voice tests 19, 47, 53-55, 60-62 | Chat cannot test speech, interruptions or timing | Real phone calls, then read Call History |
| Backend faults 43-46, 48-50, 52 | API pack has no 500, timeout, slow or empty record | A test endpoint that returns these, or accept prompt-only coverage |
| Tool calls not visible in chat | Bolna chat shows replies only | Phone calls; Execution logs show requests and responses |
| Duplicate protection | No idempotency key, no claims-by-date endpoint | API change; until then only open_claims + one-file-per-accident rule |
| Handoff context to a human | No Transfer Call (student's choice) and no handoff endpoint | Transfer Call with a number, or a handoff webhook |
| Field-level state machine | Bolna single-prompt agent has no code layer | Graph Agent or a middleware; today it is prompt rules only |
| DOB read-back (row 20) | Not in the PDF; adds a turn | Add if the grader wants it |
| Prompt length 2,474 words | May add latency | Measure median and worst latency on calls; trim if slow |
| Status callers asked "same accident or new one?" | Duplicate rule fires too early | Small wording fix if it shows on calls |

## 6. Existing behaviour not changed
Policy read-back, any-format DOB, mismatch wording, lapsed policy, status reading, ownership check, IDs one character at a time, dates as words, Hindi in Devanagari, failure line, handover line, welcome, tools, voice and engine settings.
