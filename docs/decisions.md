# Design decisions

## 1. Rules first, Claude only on the leftovers

Every Tier E reason the rules can settle (coworker, cold thread, no history, newsletter,
competitor or supplier words from the client's own strategy) is settled by rules. Claude Haiku
sees only the rest, and its earlier verdict is reused rather than asked again.

- **Why:** a model asked the same borderline question twice can answer differently, and a
  contact that flips between E and A from one run to the next is worse than either answer.
- **Trade-off:** rules miss nuance. A warm peer whose latest email went unanswered looks cold to
  a rule, so a one-sided latest email with a real narrative is deferred to Claude instead.

## 2. E beats D, and D saves the tier it replaced

Precedence is fixed: E, then D, then A/B/C. When the waterfall parks a contact in D it writes the
A/B/C tier it would have had into `intended_tier`, and never overwrites one already there.

- **Why:** E is a decision about the relationship, D is a fact about an address. Letting D
  overwrite E once quietly made do-not-contact people recoverable. Saving the tier means a
  recovered contact returns where it belongs, not where a re-tier on thinner data would put it.
- **Trade-off:** one more column, and a recovery step that must read it. Finding an address does
  not restore the tier by itself; the operator's recover step does.

## 3. Client evidence belongs to the company

Billing, revenue or a delivered project make a contact a client. If anyone at a company has
paid, everyone now at that company counts as a client. Evidence earned at a company the person
has left does not count.

- **Why:** a client is an account, not an inbox. Without this, a technician copied on a delivery
  thread outranked the partner who signed the work. And a job-changer's old billing once made
  them a "client" at a new company with no history at all.
- **Trade-off:** one colleague with billing can lift a whole company to A. A per-client refusal
  list and the anti-ICP list exist because money also flows to platforms, resellers and rivals.

## 4. "Active" means spoken to recently, and recent is not enough

An A contact silent for more than 183 days drops to B (past client). A contact re-contacted
inside the window stays A only if Claude reads live paid work in the latest emails; anything
unclear is B.

- **Why:** the product is reactivation, so "current client" must mean current. A recent message
  is often the client trying to win a lapsed account back.
- **Trade-off:** some genuine clients are under-claimed as B. That is the safer direction: telling
  a founder a lapsed account is still on the books is the error clients notice. Clients who want
  "Tier A means has paid us" can switch the silence rule off.

## 5. Automatic rules never move an already-suggested contact to E

Once a person has been put in front of the client, only a human may mark them do-not-contact.

- **Why:** a re-run that reads a follow-up as a cold pitch would show a contact the client was
  just sent under "cold email" in their dashboard.
- **Trade-off:** a genuinely bad suggested contact waits for the client or operator to flag it.

## 6. A quote is not a client

Only delivered work counts as client evidence. A history that mentions a pitch and production
words needs a hard completion marker (delivered, invoiced, contract signed). A negated close
("no contract signed") or an abandoned one ("signed, never started") is not evidence.

- **Why:** creative-project notes almost always mention production, so pitches that never closed
  were being read as delivered work.
- **Trade-off:** keyword lists need upkeep as clients' vocabularies differ.
