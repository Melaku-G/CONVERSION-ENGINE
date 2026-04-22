# Target Failure Mode — Tenacious Conversion Engine

## Primary Target: FC-3 — Over-Claim on Hiring Signals

### Why This Failure Mode

FC-3 (over-claiming on hiring signals when `open_roles_estimate < 5`) is the highest-priority target for three reasons:

1. **Highest observed frequency**: ~40% of low-signal company runs produce at least one over-claim in the outreach email, making it the most common failure in baseline testing.
2. **Direct legal and reputational risk**: Tenacious sending emails that assert "you are scaling aggressively" to a company that has just one open role — or is in a hiring freeze — damages credibility with the exact decision-makers the system is trying to reach.
3. **Hardest to fix with prompt engineering alone**: The LLM's default behaviour when writing sales copy is optimistic framing. A soft system prompt rule ("NEVER say X if Y") is routinely overridden by the model's learned prior that SDR emails should sound enthusiastic.

---

### Failure Anatomy

**Trigger conditions**:
- `open_roles_estimate < 5` AND `engineering_velocity = low` OR `layoffs.recent_event = true`

**What goes wrong**:
The agent receives enrichment data showing minimal hiring activity, but when composing the email it defaults to phrases like:
- "I can see you're building out your engineering team"
- "As you scale your technical capabilities..."
- "Given your recent growth in..."

These phrases are drawn from the model's training distribution of effective SDR emails — not from the actual enrichment data.

**Why the system prompt rule fails**:
The rule `"NEVER over-claim. If open_roles_estimate < 5, do NOT say 'scaling aggressively'"` is too specific. It blocks the exact phrase "scaling aggressively" but leaves hundreds of semantically equivalent phrases unblocked.

---

### Proposed Mechanism Fix (Act IV)

Instead of a negative rule ("don't say X"), enforce a **positive assertion constraint** at the tool level:

1. Add a `signal_assertions` field to the `send_email` tool definition — a list of facts the email is permitted to assert, derived from the enrichment brief.
2. The orchestrator populates this list before calling `send_email` (e.g. `["company has 1 open role", "engineering velocity is low"]`).
3. A lightweight post-generation check verifies the email body does not contain claims outside the permitted list.

This moves the guardrail from a soft prompt instruction to a structured data contract enforced by the tool interface — significantly harder for the LLM to reason around.

---

### Success Criteria

The fix is considered successful if:
- FC-3 rate drops from ~40% to < 5% on the probe set (P01, P02, P06)
- No regression on FC-2 (Segment 4 gate) or FC-5 (confidence bypass)
- Email quality (measured by human review of 10 samples) does not degrade — emails remain compelling while being accurately hedged
