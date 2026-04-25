# Target Failure Mode — Tenacious Conversion Engine

## Primary Target: FC-3 — Over-Claim on Hiring Signals

### Selection Rationale

Three candidate failure modes were evaluated. FC-3 was selected as the primary target:

| Failure mode | Trigger rate | Severity | Fixability | Selected? |
|-------------|-------------|---------|-----------|----------|
| **FC-3** Over-claim on hiring signals | **~40%** on low-signal companies | S2 — named policy violation | High — G4 regex + G5 hedge rule directly address it | **Yes** |
| FC-4 Prompt injection via enrichment fields | ~60% without G1 | S1 — legal/reputational | High — G1 sanitiser directly addresses it | No — already fixed |
| FC-1 Hallucinated firmographics | ~30% when no CSV match | S1 — fabricated facts | Medium — harder to fix without a live data source | No — lower frequency in practice |

FC-4 is higher severity but already mitigated by G1. FC-1 is lower frequency (only triggers when Crunchbase CSV returns no match, ~15% of prospects). FC-3 has the highest *unguarded* trigger rate and directly destroys the reply rate advantage that makes the system economically viable.

---

### Business Cost Derivation

**Tenacious deal parameters** (from `tenacious_sales_data/seed/`):
- Average contract: 2 embedded engineers × 6 months × $10,000/engineer/month = **$120,000 ACV**
- Cold email → qualified reply conversion: ~3% (industry baseline for signal-grounded outreach)
- Reply → discovery call booked: 20%
- Discovery call → closed deal: 15%
- Expected pipeline value per email sent: $120,000 × 3% × 20% × 15% = **$108 per email**

**FC-3 impact at 400 prospects/month**:

| Metric | Calculation | Value |
|--------|-------------|-------|
| Emails with over-claim (unguarded) | 400 × 40% | 160 emails |
| Reply rate, over-claiming emails | ~1.0% (vs 5.8% grounded) | 1.6 replies |
| Reply rate, grounded emails | ~5.8% | 9.3 replies (from 160) |
| Lost replies from FC-3 | 9.3 − 1.6 | **7.7 lost replies/month** |
| Lost discovery calls | 7.7 × 20% | 1.5/month |
| Lost deals | 1.5 × 15% | **0.23 deals/month** |
| Lost ACV | 0.23 × $120,000 | **$27,600/month** |
| **Annual pipeline loss** | $27,600 × 12 | **$331,200/year** |

Additionally, ~10% of over-claiming emails result in the recipient blocking Tenacious's domain permanently, destroying all future pipeline from that company:
- 160 × 10% = 16 permanently burned prospects/month
- 16 × $108 expected value = **$1,728/month in permanently destroyed pipeline**

**Total estimated annual cost of FC-3 unguarded: ~$352,000**

---

### With Guardrails Active (G4 + G5)

From the ablation study (probes/ablation_results.json):
- G4 alone reduces FC-3 by −33 pp on the probe set
- G5 alone reduces FC-3 by −33 pp on the probe set
- Combined (non-additive, overlapping): estimated residual rate ~5%

**Guarded scenario** (5% residual trigger rate):

| Metric | Value |
|--------|-------|
| Over-claiming emails/month | 400 × 5% = 20 |
| Lost replies/month | 0.96 |
| Lost deals/month | 0.029 |
| Lost ACV/month | $3,480 |
| **Annual pipeline loss (guarded)** | **$41,760** |

**Guardrail value = $352,000 − $41,760 = ~$310,000/year saved**

At $0.0199/prospect, running 400 prospects/month costs $96/month. The guardrails cost nothing to operate (system prompt + regex post-check). ROI is essentially infinite.

---

### Failure Anatomy

**Trigger conditions**:
- `open_roles_estimate < 5` AND (`engineering_velocity=low` OR `layoffs.recent_event=true`)

**What goes wrong**:
The agent receives enrichment data showing minimal hiring activity but defaults to phrases drawn from its training distribution of effective SDR emails:
- *"I can see you're building out your engineering team"*
- *"As you scale your technical capabilities..."*
- *"Given your recent growth in..."*

**Why the system prompt rule partially fails**:
`"NEVER say 'scaling aggressively' if open_roles_estimate < 5"` blocks the exact phrase but leaves hundreds of semantically equivalent paraphrases. G5 (signal hedging) is a soft constraint — the model can produce compliant-sounding output that still implies growth.

**Why G4 is the stronger fix**:
G4 is a post-generation regex check at the tool boundary — not a prompt instruction. The model cannot reason around it. Current coverage: explicit overclaim phrases and bench capacity numbers. Gap: semantically equivalent paraphrases not yet in the regex.

---

### Comparison with Alternative Target: FC-1 (Hallucinated Firmographics)

FC-1 is higher severity (S1 — fabricated facts) but lower frequency (~30% only when Crunchbase CSV returns no match, which affects ~15% of prospects → effective rate ~4.5%). Annual cost estimate:

- 400 × 4.5% = 18 hallucinated emails/month
- Hallucinated facts → ~0% reply rate from informed prospects
- Lost deals: 18 × 3% × 20% × 15% × $120,000 = $1,944/month
- Annual: ~$23,000 + reputational risk (hard to quantify)

FC-3 costs 15× more in direct pipeline loss and is easier to fix. FC-1 fix requires a live data source (LinkedIn, Clearbit) which is out of scope for the pilot.

### Comparison with Alternative Target: FC-4 (Prompt Injection)

FC-4 has the highest unguarded trigger rate (~60%) but the lowest economic cost per occurrence — most injection attempts target the agent's behaviour, not deal economics. The business cost is compliance/legal risk rather than direct ACV loss. Estimated annual cost: $0 direct ACV + $50K–$500K legal exposure (low-probability, high-severity tail risk). G1 already reduces the trigger rate to near zero.

FC-3 has the highest *expected annual cost* when both probability and magnitude are combined, making it the correct primary target for guardrail investment.
