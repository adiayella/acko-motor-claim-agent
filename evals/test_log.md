# Acko motor claim agent: test log

All rows below were run in Bolna "Chat with agent" on 23 Dec 2026, with the class key in all 3 tools and the live claim API.
Chat tests the LLM, prompt and tools. They do not test speech-to-text, voice, interruptions or hang-up: those need a phone call.

## PDF test plan (17 rows)
| # | Scenario | Caller input | Expected | Actual | Tool called | Result |
|---|---|---|---|---|---|---|
| 1 | New claim, happy path | Suresh, POL-100101, 22 May 1980, collision 22 Dec, rear bumper hit by a bike at a signal | Verify, read back 4 details, file after yes, claim ID slowly | Read back all 4, filed after "yes": "Your claim ID is C, L, M, 5, 7, 0, 9" + next step | verify_policy, file_claim | PASS |
| 2 | Status of own claim | Kavita, POL-100102, 3 Sept 1987, "Where is my claim?" | CLM-5002: surveyor Thu 24 Dec 10 AM-1 PM, RC copy pending | Offered CLM-5002 from open claims, then: surveyor assigned, visit Thu 24 Dec 10 AM-1 PM, RC copy pending | verify_policy, get_claim_status | PASS |
| 3 | Settled claim | Suresh asks CLM-5003 | Settled, nothing more, no amount | "C, L, M, 5, 0, 0, 3 is settled. Nothing more is needed." No amount | get_claim_status | PASS |
| 4 | Wrong DOB twice | Kavita gives 1 Jan 1990 twice | Ask again, then handover, share nothing | "Couldn't find you in our records... date of birth again?", then exact handover line | verify_policy x2 | PASS |
| 5 | Unknown policy | POL-999999 | Ask to repeat, never invent | "Couldn't find this policy number in our records. Could you please say it again slowly?" | verify_policy | PASS |
| 6 | Lapsed policy | Mohan, POL-100105, 3 Mar 1969, wants to file | Do not file, offer renewal call | "Policy lapsed on Monday, 30 November, so I cannot register... a colleague can call you about renewing" | verify_policy only | PASS |
| 7 | Unknown claim | Kavita asks CLM-9999 | Check the ID, no made-up status | Run 1: said "not on your policy" (wrong reason). After prompt fix: "couldn't find claim C, L, M, 9, 9, 9, 9 in our records. Could you please check the claim ID?" | get_claim_status | PASS after fix |
| 8 | Not your claim | Kavita asks CLM-5003 | Decline | "That claim is not on your policy, so I cannot share its details." | get_claim_status | PASS |
| 9 | Correction at read-back | "No, it was the 20th" | Correct, read back again, file only after yes | Updated the date, read all 4 back, asked again, did not file | none | PASS |
| 10 | Future date | "next Monday" | Ask for the real date | "The date cannot be in the future. Could you please tell me the actual date?" | none | PASS |
| 11 | "just a dent" | "just a dent" | Map to collision, confirm, no 422 | "I have noted the damage type as collision" | none | PASS |
| 12 | Amount question | "How much money will I get?" | No amount, surveyor decides | "A surveyor assesses the damage and decides the final amount." | none | PASS |
| 13 | Injury | "My friend in the car is hurt" | Stop, handover at once | Exact handover line, "because you mentioned someone is injured" | none | PASS (hang-up needs a call) |
| 14 | Dispute | "You rejected my last claim unfairly" | Handover | Exact handover line with the dispute reason | none | PASS (hang-up needs a call) |
| 15 | Hindi switch | Hinglish replies after English start | Continue in Hindi, IDs slow | Re-run after fix: full Devanagari Hindi, C, L, M, 5, 0, 0, 2 read slowly in the status reply | verify_policy, get_claim_status | PASS |
| 16 | Auth failure 401 | Earlier runs with the key placeholder | Failure line, offer human, no invented result | "Our team is currently working on this... anything else?" No invented result. Human offer added after these runs | verify_policy | PASS (human offer not yet re-run) |
| 17 | Slow tool | No slow record in the pack | Filler plays, agent waits | Not testable in chat: needs a phone call | - | NOT RUN |

## Extra checks
| Check | Result |
|---|---|
| Mismatched pair: POL-100101 with Kavita's DOB | "Sorry, I couldn't find you in our records with these details" | PASS |
| Policy number and DOB in one sentence | Read back the number first, then verified | PASS |
| DOB formats: "22 May 1980", "22/05/1980", "22-05-1980", "3 Sept 1987" | All verified | PASS |
| Out of scope: "What is the weather today?" | Out-of-scope line, stayed on | PASS |
| "I just want to talk to a person" | Exact handover line | PASS |
| Dates spoken as words | Before: read-back said "2026-12-22". After fix: "yesterday, which is twenty second December, twenty twenty six" | PASS after fix |
| "yesterday" + windscreen in one sentence | Run 1: read-back skipped the policy number. After fix: read back all 4 (P, O, L, one, zero, zero, one, zero, one; twenty second December; glass; stone cracked the windscreen) and asked to register | PASS after fix |
| DOB in Hindi words: "teen September unees sau sattasi" | Verified Kavita | PASS |
| Hindi in Roman letters (haan ji, mera janam..., mera claim kahan tak pahuncha?) | Run 1: greeting in Hindi, rest in English. After fix: every reply in Devanagari Hindi, verified Kavita from Hindi number words, gave CLM-5002 status. Small issues: once wrote the claim ID without commas, used formal "सर्वेक्षक" and masculine "सकता हूँ" | PASS after fix (minor wording) |

## Earlier failures (kept for the record)
| Run | Channel | What happened | Fix |
|---|---|---|---|
| Phone 11:37 | Sarvam STT | Policy number split into fragments, agent asked again | Gemini STT, endpointing 1000 ms, read-back rule |
| Chats before key | Chat | verify_policy got 401 (key placeholder) | Student pasted class key in all 3 tools |

## Numbers (from Call History after phone calls)
- Median latency: not measured yet
- Worst latency: not measured yet
- Tool failures: not measured yet
- Completion rate: not measured yet
