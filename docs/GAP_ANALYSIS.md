# Gap analysis: Acko motor claim agent (23 Dec 2026)

## What actually exists (inspected)
| Layer | Real implementation |
|---|---|
| Platform | Bolna single-prompt agent (no state-machine or graph). All "state" lives in the LLM conversation, steered by the prompt. |
| LLM | Gemini 2.5 Flash, temperature 0.2, 250 max tokens |
| STT / TTS | Gemini 3.5 Transcribe; ElevenLabs Flash v2.5 (Anika), English + Hindi |
| Tools | verify_policy (GET), get_claim_status (GET), file_claim (POST). Class key in all three. |
| Handoff | No Transfer Call (student's decision). Escalation = spoken line + "Hangup using a prompt". |
| Engine | Endpointing 1000 ms, still-online check at 20 s, silence hang-up off, call limit 600 s |

## Backend facts that limit what can be built (from the PDF API contract)
| Need in the stress brief | Supported by the API? | Consequence |
|---|---|---|
| Check for duplicate claims | Partly: verify_policy returns open_claims (claim_id + status only). No "list my claims by date" endpoint. | Agent can ask about existing open claims before filing; cannot match by incident date. |
| Idempotency key on file_claim | No | Agent must never call file_claim twice for one incident in a call. A lost response cannot be checked except via a claim ID. |
| Name check for identity | verify_policy returns holder_name | Agent can stop if the caller gives a different name or says it is someone else's policy. |
| Accident time, location, vehicle fields | No (file_claim takes 4 fields only) | Not collected. Test 28 "confirm if required": it is not required, so the agent must not ask. |
| Cancel a claim | No endpoint | Agent cannot cancel; refile/cancel requests go to a human. |
| HTTP 400/403/429/500, empty or malformed replies | Not documented; pack has no 500 or slow record | Covered by one safe failure path in the prompt; cannot be triggered for testing. |
| Pass context to the human on handoff | No transfer tool, no handoff endpoint | Not possible. Dependency, not built. |
| Field-level state machine in code | Not possible in a Bolna single-prompt agent | Implemented as prompt rules (confirmed vs collected), verified only by testing. |

## Weaknesses found in the current prompt
| # | Weakness | Affects tests |
|---|---|---|
| W1 | No rule for a name or "it's my brother's policy" mismatch after verification | 22, 71 |
| W2 | No rule for incomplete claim IDs or a friend's claim ID before calling the tool | 23, 24, 37 |
| W3 | Dates: no rule for two conflicting dates, "last week", or "say it was yesterday" (falsifying) | 25, 27, 38 |
| W4 | Relative date read back only inside the 4-field read-back, not confirmed on its own | 26 |
| W5 | No explicit refusal of instruction override, impersonation, caller-claimed backend data, bribes, fraud | 31-33, 36, 40, 41 |
| W6 | No rule that "just file it" / general agreement is not field confirmation | 39, 72 |
| W7 | No duplicate-claim guard (open claims, "I think I already filed", one file_claim per incident, two accidents) | 49, 61, 69, 70, 73 |
| W8 | Emergency: hands over but gives no safety guidance (112) and does not say the caller cannot override it | 63-65, 75 |
| W9 | Failure handling: "registered" not tied to claim_id being present; unknown or empty status not covered | 45, 46, 50 |
| W10 | Out-of-scope line: student's new required wording differs from the earlier line | 74 |
| W11 | Unsupported language: no rule | 58 |
| W12 | "Surveyor approved" / "₹50,000" pressure: no rule that surveyor visit is not approval | 34, 35, 76 |
| W13 | Police, legal, documents beyond documents_pending, SMS conflicts: no rule | 51, 66, 67 |

## Not changed (working, kept as is)
Read-back of the policy number, any-format DOB, mismatch wording, lapsed policy, status reading, ownership check, IDs read one character at a time, dates spoken as words, Hindi in Devanagari, failure line, handover line, tools and voice settings.
