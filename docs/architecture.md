# Architecture

Tiering runs during onboarding, after relationship extraction and before the email waterfall,
and again whenever a contact changes job or the operator corrects their data. Precedence is
always E, then D, then A/B/C. The onboarding steps run in a slightly different order for one
reason: the waterfall needs the A/B/C verdict first, so it can save it before it moves an
unreachable contact to D.

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart TD
    X["Relationship<br/>history<br/>(Claude)"] --> E1["Do-not-<br/>contact<br/>check"]
    M["First email<br/>(Gmail)"] --> E2["Vendor check<br/>(Claude<br/>Sonnet)"]
    E1 -->|"left over"| E2
    E1 -->|"caught"| TE["Tier E"]
    E2 -->|"vendor"| TE
    E2 -->|"not a<br/>vendor"| ICP["Ideal client<br/>fit, current<br/>company"]
    ICP --> ABC["Tier A, B<br/>or C"]
    ABC --> WF["Email<br/>waterfall<br/>(BounceBan)"]
    WF -->|"none that<br/>works"| TD["Tier D,<br/>tier saved"]
    WF -->|"works"| RK["Rank A, then<br/>B, then C"]
    TD -->|"new email<br/>found later"| RC["Recover<br/>saved tier"]
    RC --> RK
    RK --> DB[("Save tiers<br/>(Supabase)")]
```

The do-not-contact check runs before anything else. Rules run first; Claude Haiku judges
only what they leave. At onboarding, the first email with each remaining person is read and a
two-pass vendor check runs (Claude Sonnet). The rest are split into A, B or C on ideal-client fit
and client evidence. The email waterfall then parks anyone unreachable in D, saving the tier it
replaced. Ranking closes the gaps. A separate recover step, run by the operator, puts a D
contact back in its saved tier once a new address is found; finding an address does not do
this on its own.

## Modules

| Module | Job |
|---|---|
| `models.py` | `Contact`, `ClientProfile`, `Project`, the sendable email statuses. |
| `tier_e.py` | The never-contact gate: rules in order, the real-relationship guard, eligibility (never an operator-locked or already-suggested contact), Claude on the leftovers, the first-email vendor check. |
| `evidence.py` | Client evidence (billing, revenue, delivered project), the delivered-versus-quoted reading, the company-move guard, account-wide client companies. |
| `strategies.py` | Per-client strategy registry: ideal-client verdict, competitor and vendor words, anti-ICP words. Two fictional archetypes plus the generic fallback. |
| `tiering.py` | `assign_tier` (E, then D, then A/B/C), the 183-day silence rule, operator pins. |
| `tier_d.py` | Applies a waterfall result: outage writes nothing, E wins over D, stored own-domain address checked by BounceBan, former-employer address, bounced send, recovery. |
| `ranking.py` | Gapless rank: tier, then important, then relationship quality, then latest interaction, then id. `compress` and `splice`. |
| `pipeline.py` | The onboarding run and the later re-tier. |
| `adapters/mock.py` | Rule-based stand-ins (default). |
| `adapters/claude.py` | Claude Haiku and Claude Sonnet through the Anthropic Messages API. Env: `ANTHROPIC_API_KEY`. |
| `adapters/gmail.py` | Reads the first message with a contact, read-only. Env: `GMAIL_ACCESS_TOKEN`. |
| `adapters/bounceban.py` | BounceBan through the Monid gateway. Env: `MONID_API_KEY`. |
| `adapters/supabase_store.py` | Paged reads and tier writes over Supabase PostgREST. Env: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. |

## Data flow for one contact

1. **E.** `do_not_contact` set by a person, or one of five automatic reasons: current coworker,
   cold outreach, newsletter, competitor, vendor. An automatic reason never applies to a contact
   already suggested to the client; an old automatic reason on such a contact is cleared.
2. **Ideal-client fit.** An operator pin wins, then the anti-ICP list, then account-wide client
   status (forces a fit), then the client's strategy. Any strategy error is a non-fit.
3. **A/B/C.** Not a fit is C. A fit with no client evidence is B. A fit with evidence is A if
   spoken to within 183 days and Claude reads live paid work, else B. A client can switch on
   "past clients stay A". An operator's relationship pin is honoured unless the contact is D or
   E, or a pinned client moved to a company with no evidence.
4. **D.** Outage: nothing changes. E stays E. A former-employer address with nothing new is D.
   A stored address on the current company domain is checked with BounceBan: good keeps it,
   bad is D, risky or an outage keeps it as "verified (manual)". Anything else is D. A later
   bounced send also moves A/B/C to D. The saved tier is never overwritten.
5. **Rank.** `compress` numbers A, B, C as 1..N and clears D and E. In production this is one
   atomic Postgres function, run after every demotion.
