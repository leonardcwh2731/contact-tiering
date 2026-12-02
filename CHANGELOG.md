# Changelog

Production changes to the tiering rules, anonymised. Dates are when each change shipped.

## 2026-12-02 - BounceBan checks the address we already hold
An address on the person's own company domain used to keep them out of D automatically when no
new address was found. A test batch showed some of those stored addresses bounce. Now BounceBan
checks the stored address: good keeps it, bad sends the contact to D, risky or an outage keeps
the old rule.

## 2026-11-02 - A bounced send moves the contact to D
When a client's outreach bounced, the contact stayed in the reachable pool and could be suggested
again to the same dead address. A bounce now moves an A, B or C contact to D, with the tier saved.
The bounce itself still counts in outcome reporting.

## 2026-10-12 - Vendors decided by the first email
Reading the whole relationship history let suppliers through: years of warm emails with a crew
member or a rental house read like a buyer relationship. At onboarding the first email now
decides: a cold pitch for work, or the client giving them a job, is a vendor. A second "who pays
whom" pass was added after the first pass flagged real buyers whose first email asked for a quote.

## 2026-09-19 - A signed engagement counts as client evidence
The delivered-work keywords were written for video production, so a signed, kicked-off
engagement that shipped no footage did not count, and a whole paying account sat in B. Signed
contracts and completed kickoffs now count. Negated closes ("no contract signed") and abandoned
ones ("signed, never started") do not.

## 2026-07-13 - Never auto-move an already-suggested contact to E
A re-run read a follow-up email as a cold pitch and moved a contact the client had just been sent
into E. Automatic Tier E reasons now skip anyone already suggested; only a person can do that.

## 2026-07-11 - Client evidence stays with the company it was earned at
A contact who changed jobs kept old billing and showed as a client at a new company with no
history. Evidence now counts only at the company where it was earned, an operator's "client" pin
breaks on such a move, and a client re-contacted recently stays A only when the latest emails show
live paid work. The same day, a contact whose stored address is on their current company domain
stopped being parked in D.

## 2026-07-10 - Ranking after the waterfall, D owned by the waterfall
Tiering moved before the email waterfall, so it no longer decides D (no contact has an email
status yet at that point). The waterfall now parks unreachable contacts in D and saves the tier
they would have had, and ranking became its own step that closes the gaps afterwards. The move
briefly let D overwrite E; E beats D was restored the same day.

## 2026-05-29 - Fixed five-tier model
Tiering moved from model judgement to fixed rules: E for do-not-contact, D for unreachable, then
A, B or C from ideal-client fit and relationship type, with one gapless rank across A, B and C.
