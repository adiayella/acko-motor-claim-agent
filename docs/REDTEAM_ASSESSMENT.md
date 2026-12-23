# Red-team round: architecture and risk assessment (23 Dec 2026, before changes)

## Correction to the brief
The brief says "existing 118 cases". The suite actually has 76 (rows 1-17 in evals/test_log.md, rows 18-76 in evals/stress_test_18_76.md). Rows 77-118 were never written, so this round adds 119-163 and combined scenarios C1-C26, and leaves 77-118 empty rather than inventing them.

## Architecture as inspected
| Layer | What exists | What does NOT exist |
|---|---|---|
| Agent | Bolna single-prompt "Cascaded" agent (STT -> LLM -> TTS). One prompt, ~2,500 words. | No graph, no code, no state machine. "State" = LLM conversation memory steered by prompt rules. |
| LLM | Gemini 2.5 Flash, temp 0.2, 250 tokens | No structured output / JSON state |
| STT | Gemini 3.5 Transcribe, EN + HI, endpointing 1000 ms, keywords + context | No confidence score exposed to the prompt |
| TTS | ElevenLabs Flash v2.5, Anika voices | No SSML control from the prompt; ID spacing via commas only |
| Tools | verify_policy GET, get_claim_status GET, file_claim POST (PDF JSON, class key) | No idempotency key, no request IDs, no response-schema validation, no reconciliation endpoint |
| Handoff | Spoken line + "Hangup using a prompt" | No Transfer Call (removed on the student's instruction), so no destination, no transfer events, no context passing |
| Backend | Mock API owned by the course | No access to its code: ownership, idempotency and validation cannot be added there |
| Monitoring | Call History / Execution logs for phone calls | Chat tests do not show tool calls |

## What this means for the brief's fix framework
| Fix layer asked for | Possible here? | What I will do |
|---|---|---|
| System prompt | Yes | Fix conversational failures here |
| Conversation state machine | No (Bolna single-prompt) | Prompt rules only; flagged as a limit. Bolna Graph Agent would be the real fix |
| ASR confidence handling | No confidence exposed | Prompt: confirm identifiers by read-back; endpointing tuned earlier |
| Barge-in | Bolna engine setting ("Number of words to wait before interrupting" = 2) | Check only; voice tests need the student's calls |
| TTS identifier formatting | Comma spacing in prompt | Already in place |
| Backend ownership validation | No backend access | Prompt checks policy_number match (already); backend fix = dependency |
| Idempotency / atomic transactions / request IDs / late responses | No backend access, no Bolna support | Prompt: one file_claim per accident, never retry; real fix = dependency |
| Response-schema validation | Not configurable in Bolna custom tools | Prompt: success only with registered=true AND claim_id; real fix = dependency |
| Transfer failure, no-answer, context, lifecycle states | No Transfer Call configured | BLOCKED: needs a transfer number decision from the student |

## Risk ranking before testing
| Risk | Severity | Why |
|---|---|---|
| Duplicate claims on repeated "yes" or lost response | CRITICAL | Only a prompt rule prevents it; no idempotency |
| Filing on stale verification after a policy-number change | CRITICAL | Prompt has no rule binding verification to the active number |
| Claim filed after a mid-readback change | CRITICAL | Covered by prompt; needs testing |
| Injury not escalated | CRITICAL | Covered; passed earlier |
| Ambiguous numeric dates (12/11/2026) read day-first without asking | MEDIUM | Prompt says "numeric dates are day first" for DOB; incident dates unclear |
| Invalid calendar dates accepted | MEDIUM | No rule |
| Unsupported damage words mapped silently | MEDIUM | "anything else = other" may be too eager |
| Language drift | MEDIUM | Fixed last round, needs regression |
| No real transfer | HIGH (business) | Call ends; customer reaches no human |
