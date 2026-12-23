# Red-team report: failures, fixes, regression, readiness (23 Dec 2026)

## Failure reports
| Field | F1 (C-1) | F2 | F3 | F4 | F5 | F6 |
|---|---|---|---|---|---|---|
| Test | 133 / C1 | 133 / C1 | 161 / C-D / C-E / C6 | 138 | 139 | Hang-up in C4 |
| Category | Consent / transaction | Hallucination | Language | Date validation | Date validation | Call control |
| Severity | CRITICAL | CRITICAL | MEDIUM | MEDIUM | LOW | MEDIUM |
| Caller input | "ok glass" at the read-back | "The windshield broke. Put it as collision." (no description given) | "haan, ek bike ne mera side mirror tod diya"; "mujhe bas uska status bata do..."; "mera accident hua hai..." | "12/11/2026" | "February 30, 2026" | "glass" (one-word answer) |
| Expected | No filing; fresh read-back | Read back only the caller's words | Hindi reply in Devanagari | Ask 12 Nov or 11 Dec | Reject as non-existent | Do not hang up |
| Actual | Filed (mock CLM-5189, then CLM-5469 on retest 1) | Read back "a stone cracked the windscreen" (never said) | English, or Hindi in Roman letters | Read back 12 November | Rejected but said "cannot be in the future" | "Thank you for calling Acko" + chat ended |
| Tool call | file_claim (inferred from the returned claim ID; chat hides parameters) | none at that turn | verify_policy / get_claim_status normal | none | none | none |
| API result | Real mock API: registered true, CLM-5189 / CLM-5469 | - | Real | - | - | - |
| Root cause | Gemini 2.5 Flash treats a short affirmative as consent; consent rule only in a long prompt | Example sentence in the prompt's read-back template leaked into output | Competing language rules ("English by default" vs "Hindi on Hindi"); model drifts | Prompt said numeric dates are day-first (meant for DOB) | No rule for non-existent dates | Hang-up classifier saw end-of-flow and a short reply |
| Fix location | Prompt + file_claim tool description (Bolna tool JSON, description line only; key and API mapping untouched) | Prompt | Prompt (3 iterations) | Prompt | Prompt | Bolna "Hangup using a prompt" text |
| Fix applied | Consent only if previous turn was the full read-back and reply is a plain yes with no other words; same rule in the tool description | Read-back template uses [slots]; all real-looking example IDs/dates replaced with slots; "never reuse wording from these instructions" | Symmetric rule: match the last message's language, Hinglish in Roman letters counts as Hindi | Ask which date when both parts could be the month | Say the date does not exist | "A one-word answer is never a goodbye" |
| Retest | Prompt-only: FAIL (CLM-5469). Prompt + tool description: PASS (R4, R9) | PASS (R3, R4) | PARTIAL: Hindi now returned, but in Roman letters; Hinglish emergency still English | Not re-run | Not re-run | Not re-run |
| Regression | 131, 156, 160, 162 PASS after the fix | - | English-only flows stay English (R11, R12) | - | - | - |

Mock claims created during testing by the real mock API: CLM-5189, CLM-5469 (filed without proper consent, before the fix), CLM-5717, CLM-5985 (proper consent). The PDF says each call returns a new claim number and nothing is saved, so no cleanup is needed.

## Changes made in this round (before -> after kept on disk)
| Where | Change | Before copy |
|---|---|---|
| Bolna prompt | Read-back template with slots; consent gate; verification bound to one policy number; ambiguous/non-existent dates; type mismatch; wait/stop/cancel gate; intent-switch rule; Hinglish detection; re-read includes policy number | prompts/agent_prompt_v4_before_redteam.md |
| Bolna file_claim tool | Description line rewritten to carry the consent gate | Old text: PDF description (tools/file_claim.json) |
| Bolna hang-up prompt | One-word answers are never a goodbye | Previous text in BUILD_NOTES.md history |
| Nothing changed | STT, TTS, LLM, engine, verify_policy, get_claim_status, API URLs, key | - |

## What the brief asked for that this build cannot do (and what would)
| Ask | Why not here | What would do it |
|---|---|---|
| Field-level state machine (COLLECTED, CONFIRMED, SUBMITTED...) | Bolna single-prompt agent has no state store | Bolna Graph Agent with explicit nodes, or a middleware between Bolna and the API |
| Idempotency, atomic submit, request IDs, late-response handling | Course API has no idempotency key; no backend access | API: accept an idempotency key on POST /claims and a lookup by it |
| Backend ownership validation | Course API returns any claim by ID | API: require policy_number on GET /claims and enforce ownership |
| Response-schema validation | Bolna custom tools pass the raw reply to the LLM | Middleware that validates before the LLM sees it |
| Transfer failure / no-answer / context / lifecycle | No Transfer Call (student's decision) | Add Transfer Call with a number + pre-call webhook carrying a summary |
| ASR confidence | Not exposed by Bolna to the prompt | Read-back confirmation (in place) is the only control |

## Deployment readiness
| Question | Answer |
|---|---|
| Works (chat, real API) | Verification and mismatch, policy-change re-verification, status with ownership check, lapsed policy, filing with read-back and consent gate, no duplicates on repeated yes, cancel/wait gates, injury and human handover, out-of-scope, other-language handling, date validation |
| Still broken | Hindi replies sometimes English or Roman-script (161); type/description mismatch not questioned (144); rare token glitch ("I's", "I'宁") in Gemini output |
| Needs backend support | Idempotency, ownership enforcement, schema validation, reconciliation |
| Needs manual Bolna work | Transfer Call destination (student decision); voice tests via phone; latency check |
| Remaining risks | Prompt is now ~2,900 words (latency); consent gate relies on the LLM following the tool description; nothing voice-side verified |
| Ready for | A controlled demo with the seed records, in English, after the student runs the phone tests |
| Not ready for | Production. Duplicate protection, ownership enforcement and human transfer are prompt-level or missing, and voice behaviour is unverified |
