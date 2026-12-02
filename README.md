# Contact Tiering: every contact sorted into A to E, with a written reason, before anyone picks who to email

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

## The problem

An agency founder's inbox holds thousands of people: past clients, prospects, collaborators, suppliers, rival studios, newsletters, cold pitches and the founder's own colleagues. Before a daily digest can suggest anyone, each person needs a clear status. Who must never be suggested, who cannot be reached today, and who is a client, a prospect or a useful connector. A wrong status is visible to the client: a supplier pitched as a buyer, a lapsed client called "current", a person suggested after the client said "do not contact".

## What this does

- **Removes** everyone who must never be suggested (Tier E) first, and lets that decision win over every other rule.
- **Parks** everyone with no working email in Tier D, and saves the tier they would have had so they come back when an address is found.
- **Splits** the rest into active clients (A), prospects and past clients (B) and connectors (C), using ideal-client fit plus hard client evidence: billing, revenue or a delivered project.
- **Ranks** A, then B, then C as one gapless list, so a demotion never leaves a hole. D and E carry no rank.
- **Explains** every tier in a sentence, so the operator can check any contact without opening the inbox.

## How it works

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart TD
    IN["Every<br/>contact"] --> Q1{"Client said<br/>do not<br/>contact?"}
    Q1 -->|"yes"| E["Tier E<br/>never<br/>suggest"]
    Q1 -->|"no"| G["Check rules,<br/>then Claude"]
    G -->|"not a<br/>buyer"| E
    G -->|"real<br/>relationship"| F{"Ideal<br/>client fit?"}
    F -->|"no"| C["Tier C<br/>connector"]
    F -->|"yes"| P{"Has their<br/>company paid<br/>the client?"}
    P -->|"no"| B["Tier B<br/>prospect or<br/>past client"]
    P -->|"yes"| R{"Spoke in the<br/>last 183<br/>days?"}
    R -->|"no"| B
    R -->|"yes"| L{"Paid work<br/>still live?<br/>(Claude)"}
    L -->|"no"| B
    L -->|"yes"| A["Tier A<br/>active<br/>client"]
    A --> W{"Working<br/>email?<br/>(BounceBan)"}
    B --> W
    C --> W
    W -->|"no"| D["Tier D<br/>tier saved"]
    W -->|"yes"| K["Rank A, then<br/>B, then C"]
```

1. **Client said do not contact?** A person the client reported as a bad contact, tapped "do not contact" on in a digest, or flagged as a wrong LinkedIn match with no replacement, goes straight to E. So does anyone the operator moved to E by hand.
2. **Check rules, then Claude.** Fixed rules catch the client's own coworkers, one-sided cold threads, contacts with no history at all, newsletters, and competitors or suppliers named in the client's own rules. Claude Haiku judges only what the rules leave. At onboarding a stricter vendor check reads the first email with each remaining person (Claude Sonnet, two passes). Anyone with a real reply, a project, billing, or a seat on a project thread is never called cold. Anyone already suggested to the client is never moved to E automatically.
3. **Ideal client fit?** Judged on the person's current company and role, by the client's own strategy. Anyone now at a company that has paid the client counts as a fit. A kind of company the client deliberately does not sell to is never a fit, even one that once paid.
4. **Has their company paid the client?** Billing, revenue, or a project that was delivered (a quote or a pitch does not count). If anyone at a company has paid, everyone now at that company counts as a client. Evidence earned at a company the person has since left does not count.
5. **Spoke in the last 183 days?** A paying contact silent for longer is a past client and drops to B. A paying contact spoken to recently stays A only if Claude reads live paid work in the latest emails, not a follow-up to win them back.
6. **Working email?** The email waterfall in [email-enrichment-waterfall](https://github.com/leonardcwh2731/email-enrichment-waterfall) decides D. An address on the person's current company domain is checked with BounceBan before anyone is parked.
7. **Rank A, then B, then C.** The [contact-selection-agent](https://github.com/leonardcwh2731/contact-selection-agent) then scores and orders the reachable pool within these tiers.

### Who lands in each tier

| Tier | Who lands there | Why |
|---|---|---|
| **E** never suggest | The client reported them as a bad contact or tapped "do not contact" in a digest | The client's word is final; E wins over every other rule |
| | Flagged as a wrong LinkedIn match, no replacement found | We cannot be sure who the person is |
| | Moved to E by the operator | A human decision outranks the rules |
| | Works at the client's own company (email on the client's domain) | A current coworker is not a reconnection |
| | One-sided cold thread, a thread with no real exchange, or no history at all | There is no relationship to reactivate |
| | Only ever sent a newsletter or mass mailing | A broadcast is not a conversation |
| | Sells what the client sells | A competitor, however friendly |
| | A supplier the client pays (rules, Claude, or the first-email check) | They sell to the client, not the other way round |
| **D** unreachable | No deliverable email after the waterfall | We cannot email them today |
| | The stored address is at a former employer and no current one was found | The old address reaches the wrong company |
| | The stored address is on their company domain but BounceBan says it bounces | Proven undeliverable |
| | The client's outreach to them bounced | The address is dead |
| **A** active client | Ideal-client fit, their company has paid the client, spoken to within 183 days, live paid work | A current client worth staying close to |
| **B** prospect or past client | Ideal-client fit with no client evidence yet | A prospect |
| | Ideal-client fit with client evidence, silent more than 183 days, or recent emails are only a win-back | A past client to reactivate |
| | Evidence was earned at a company they have since left | They are a fresh buyer at the new company |
| **C** connector | Not an ideal-client fit, including past clients now at a non-fit company | Can still introduce or refer, but is not a buyer |
| | At a kind of company the client never sells to (anti-ICP), even if it once paid | The client's own exclusion list wins |

Where tiering simplifies production in this repo:

- **Inputs are given, not extracted.** Engagement shape, narrative, replies, billing and projects arrive as fixture fields. In production Claude Haiku extracts them from Gmail and Google Calendar in an earlier step.
- **Strategies are fictional.** Production keeps a bespoke strategy for some clients and a generic fallback for the rest. The two archetypes here (a studio that sells to consumer brands, a production company that sells to agencies) show the mechanism only.
- **Some production details are left out:** the sub-type labels inside each tier (for example former coworker or adjacent partner for connectors), the three-stage relationship history, the review tags Claude adds for people it does not put in E, and a few client-specific rules. Claude's role is played by keyword mocks in the demo and tests.

## Results in production

- Every client roster is tiered by these rules at onboarding and re-tiered when a contact changes job or the operator corrects their data. Only Tier A, B and C contacts can reach a digest, and 5,500+ contacts have been delivered across 500+ daily digests.
- Each rule above exists because its opposite was seen in production: a lapsed client shown as current, a supplier with years of warm emails tiered as a buyer, a do-not-contact contact moved into D by a later step, and a contact we had just pitched moved to E by a re-run. The changelog lists them, anonymised.

## Run it in 2 minutes

```bash
pip install -e . && python examples/run_demo.py
```

Real output from the synthetic roster (58 contacts, three fictional clients):

```
====================================================================================================
Lumen Reel Studio (fictional)  ·  strategy 'brand_side'
  Tiers: A=3  B=14  C=11  D=4  E=14   ·   gapless rank: yes
  rank  tier  scenario                                       reason
     1   A    Active client                                  active client: client evidence, last spoke 40 days ago
     2   A    Delivered project, recent                      active client: client evidence, last spoke 20 days ago
     3   A    Colleague at a company that paid the client    active client: client evidence, last spoke 50 days ago
     4   B    Only a quoted project (pre-sale)               prospect: ideal-client fit, no client evidence yet
     5   B    Operator pinned 'prospect'                     operator pinned relationship type 'prospect'
   ...
     -   D    Active client, no deliverable email            no deliverable email after the waterfall [saved tier A]
     -   D    Address at a former employer, none found       address belongs to a former employer and no current one was found [saved tier B]
     -   D    Own-domain address, BounceBan bad              no new address and BounceBan says the stored address bounces [saved tier B]
     -   D    Client's outreach bounced after onboarding     the client's outreach email bounced [saved tier B]
     -   E    Client reported a bad contact                  the client said do not contact
     -   E    Wrong LinkedIn match, no replacement           wrong LinkedIn match flagged, no replacement found
     -   E    Operator set Tier E by hand                    do not contact, set by the operator
     -   E    Current coworker at the client                 works at the client's own company
     -   E    One-sided cold thread                          cold outreach: no real two-way history
   ...
Northgate Productions (fictional)  ·  strategy 'agency_side'
  Tiers: A=2  B=1  C=1  D=1  E=3   ·   gapless rank: yes
  rank  tier  scenario                                       reason
     1   A    Past client silent 900 days, kept in A         client evidence; this client keeps past clients in Tier A
     2   A    Active agency client                           client evidence; this client keeps past clients in Tier A
     3   B    Agency producer, no evidence yet               prospect: ideal-client fit, no client evidence yet
     4   C    Brand marketer: not this client's buyer        connector, not an ideal-client fit: not an agency
     -   D    Agency client with no deliverable email        no deliverable email after the waterfall [saved tier B]
     -   E    Competitor production company                  competitor: sells what the client sells
     -   E    Vendor: camera rental                          vendor: a supplier the client pays
     -   E    Current coworker                               works at the client's own company
====================================================================================================
Fieldnote Research (fictional)  ·  strategy 'generic'
  Tiers: A=0  B=3  C=1  D=0  E=0   ·   gapless rank: yes
  rank  tier  scenario                                       reason
     1   B    Generic: role and company match                prospect: ideal-client fit, no client evidence yet
     2   B    Generic: past client silent 300 days           past client: silent 300 days (more than 183)
     3   B    Generic: company matches only                  prospect: ideal-client fit, no client evidence yet
     4   C    Generic: neither matches                       connector, not an ideal-client fit: no match with the client pr...
====================================================================================================
58/58 contacts landed in the tier the production rules give them.
```

All names come from `scripts/make_sample_data.py` (Faker, fixed seed). The last line checks every contact against the tier the production rules should give it.

## Design decisions

- **Rules first, Claude second.** Fixed rules settle every case they can, so a borderline contact gets the same tier every run. Claude only sees the leftovers. Trade-off: rules miss nuance, so a few real relationships need the operator's pin. See [decisions.md](docs/decisions.md#1-rules-first-claude-only-on-the-leftovers).
- **E wins, and D keeps a memory.** Precedence is E, then D, then A/B/C, and D saves the tier it replaced. Trade-off: one more column to keep honest, in exchange for a contact coming back to the right tier when an address turns up. See [decisions.md](docs/decisions.md#2-e-beats-d-and-d-saves-the-tier-it-replaced).
- **Evidence belongs to the company.** A client is a company, not an inbox, and evidence does not follow a person who moves. Trade-off: one colleague with billing can lift a whole company to A. See [decisions.md](docs/decisions.md#3-client-evidence-belongs-to-the-company).

## What I'd do next

- Store why each contact left E or D (who reversed it and when), not only why it went in, so reversals can be audited.
- Replace the keyword list that tells delivered work from quoted work with a small labelled set and a measured classifier, and keep the keywords as the fallback.
- Show the saved tier and its age on the operator's card, so a long-parked D contact is easy to spot and recover.

## Stack

Python 3.9+ (standard library only at runtime). Claude Haiku for the Tier E leftovers and the re-contacted client check, Claude Sonnet for the first-email vendor check (`adapters/claude.py`, Anthropic Messages API). Gmail API, read-only, for the first email (`adapters/gmail.py`). BounceBan through the Monid gateway for the stored-address check (`adapters/bounceban.py`). Supabase Postgres in production (`adapters/supabase_store.py`). pytest, ruff, Faker for fixtures. Mocks are the default; real adapters read keys from env (`.env.example`).
