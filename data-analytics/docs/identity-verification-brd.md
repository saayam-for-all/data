## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | [#694](https://github.com/saayam-for-all/data/issues/694) |
| Authors | Shirsendu Maiti (shendu-95); co-assignee Gyashaswi |
| Date | 2026-12-08 |
| Version | 0.2 |
| Status | Draft |
| Reviewers | Sahil/Sana/Monika |
| Scope of work done | Public pages only. No accounts created, no vendor contact, no real IDs or personal data used, no credentials included. |

Labels used: **Fact** (linked source and date), **Estimate** (formula shown), **Judgment** (author's opinion), **Proposed** (added beyond the issue).

## 2. Executive summary (same as the separate Decision Brief)

**Problem** Saayam must confirm who a volunteer is before the volunteer is promoted to a role with more trust.
Today the review is manual and handled by an external company.
Its cost, speed and accuracy are not known.

**Recommendation**

- Identity verification: Didit, runner-up Veriff.
- Criminal screening: Checkr, only for roles that need it, where lawful. Runner-up: Sterling Volunteers (needs a quote).
- Stripe Identity: not yet. Its terms exclude employment-eligibility use, so Stripe must confirm in writing that volunteer checks are allowed.
- Do not approve until: (1) country and document support is confirmed for the real volunteer mix, (2) lawful criminal screening is confirmed for each launch country and role, (3) privacy, retention and deletion terms are approved.

**Estimated monthly cost (list prices, USD)**

| Applicants per month | Identity check | Criminal screening for 10% of applicants | Total |
|---|---|---|---|
| 100 | \$23 | \$300 | \$323 |
| 500 | \$155 | \$1,500 | \$1,655 |
| 1,000 | \$320 | \$2,999 | \$3,319 |

The 10% screening share is an assumption, priced at the US rate of \$29.99 per check. Identity cost is after Didit's \$10 monthly credit. Prices exclude taxes, retries and staff time.

**Top three risks.**

1. Criminal records are unavailable or restricted in some countries. We use a lawful alternative for each country, or hold the applicant.
2. US background-report law (FCRA) may apply to volunteer screening. Counsel reviews before launch.
3. Criminal screening costs far more than identity checks. We screen only roles that need it and set a budget ceiling.

**Decision needed from leadership.**

- [ ] Approve a sandbox-only pilot of Didit.
- [ ] Approve the criminal screening policy: roles and countries to be set by leadership.
- [ ] Approve a budget ceiling of \$____ per month (the table above is the basis).
- [ ] Name the legal and privacy owner.

**What happens next.** Ask the maintainer to approve sandbox accounts for Didit and Checkr. Owner: the authors. Date: to be set by the maintainer.

## 3. Business context and problem statement

**Why verification is needed.** Saayam promotes volunteers into roles that carry more trust (S1). If a person uses a false identity or has a history that makes the role unsafe, the people Saayam serves and Saayam's reputation could be harmed (Judgment).

**How it works today.** Phase 1 is manual and delegated to an external company (S1). Volumes, review time, cost and where documents are stored are not confirmed (Assumption). See the open questions in section 16.

**Cost of doing nothing.** Manual review does not scale as volunteers grow, reviewers see raw ID images, and there is no consistent record of why a volunteer was approved (Judgment).

## 4. Objectives and success criteria

All targets are Proposed.

| # | Objective | Measure | Proposed target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median time from upload to automated decision | 5 minutes | Verification should not delay promotion. |
| O-2 | Exception turnaround | Time to resolve flagged cases | 2 business days | Volunteers should not wait weeks. |
| O-3 | Cost per verified volunteer | Identity check cost at list price | \$1.50 or less | Matches Stripe's price (S2); Didit is \$0.33 (S7). |
| O-4 | Country and document coverage | Share of actual applicant countries and documents supported | 95% or more | Volunteers upload varied IDs. |
| O-5 | Completion | Applicants who finish first attempt or assisted retry | 85% or more | Low completion means lost volunteers. |
| O-6 | Human review | Flagged results routed to a reviewer | 100% | Avoids unfair automatic decisions. |
| O-7 | Screening availability | Pilot countries and roles with a documented lawful route | 100% | Screening is restricted in some countries. |
| O-8 | Privacy | Cases with notice and consent recorded | 100% | Privacy law requires it. |

## 5. Scope

| In scope | Out of scope |
|---|---|
| Government ID authenticity check | Building or deploying the integration |
| Selfie, liveness and face match | Volunteer promotion rules |
| Criminal and watchlist screening (separately) | Creating vendor accounts or contacting sales |
| Cost, coverage, privacy and integration fit | Legal advice or final legal approval |
| Business requirements and vendor evaluation | Payment or contract with a vendor |

## 6. Stakeholders and users

| Stakeholder | Role in the process | What they need |
|---|---|---|
| Volunteer applicant | Uploads ID, takes selfie, consents | A short mobile flow, clear consent, support for their ID type and language. |
| Reviewer or admin | Reviews flagged cases, approves promotion | A clear decision with a reason code, and no need to handle raw ID images. |
| Leadership | Chooses vendor and budget | Low, predictable cost and defensible trust decisions. |
| Engineering | Integrates the provider | Documented API, webhooks and a test environment for Lambda, API Gateway, Python and Postgres (S1). |
| Legal and privacy owner | Signs off consent, retention, screening | Clear data flows and written provider terms. |

## 7. Current and target process

**Current process (Phase 1).** An external company reviews volunteer identity manually (S1). Who receives the upload, who reviews it and who decides are not confirmed (Assumption).

**Target process (Judgment).**

```mermaid
flowchart TD
    A[Volunteer starts onboarding; sees privacy notice and consents] --> B{Lawful for country and role?}
    B -->|No| X[Approved alternative, or hold the applicant]
    B -->|Yes| C[Provider-hosted ID capture, selfie and checks]
    C --> E{Clear pass?}
    E -->|Failed or unclear| F[Human reviewer]
    E -->|Pass| G{Role needs criminal screening?}
    F --> G
    G -->|No| J
    G -->|Yes| H[Separate criminal screening]
    H -->|Unavailable| X
    H -->|Result| J[Reviewer decides: approve, defer or decline with reason; audit record kept, data deleted on schedule]
    X --> J
```

**Records kept by Saayam (Proposed):** applicant reference, provider session ID, check type, country, status, timestamps, reviewer decision and reason, retention deadline. No raw ID images, biometric data or full criminal reports.

## 8. Business requirements

Priority: Must, Should or Could. A score never overrides a Must.

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Verify that a government ID is genuine | Core trust need | Provider returns pass, fail or review with a reason code for each sandbox test session. | Issue |
| BR-02 | Must | Screen criminal history and pending cases where lawful, separately from identity | Safeguarding | One provider returns a criminal-record result for a test case; unavailable countries are listed. | Issue |
| BR-03 | Must | Keep total cost as low as possible | Nonprofit budget | Identity check at \$1.50 or less at list price (O-3). | Issue |
| BR-04 | Must | Support many countries and the document types volunteers upload | International volunteers | Provider publishes supported countries and ID types; pilot result meets O-4. | Issue |
| BR-05 | Must | Integrate by API with Lambda, API Gateway, Python, Postgres and the web front end | Platform fit | REST API, signed webhooks and a test environment exist; a Lambda can receive a signed webhook. | Issue |
| BR-06 | Should | Live camera capture with liveness and face match to the document | Reduce impersonation | Selfie, liveness and face-match results are in the decision payload. | Issue |
| BR-07 | Must | Record notice and consent before any check | Privacy law | Consent shown and recorded before every check (O-8). | Proposed |
| BR-08 | Must | Route failed, unclear and flagged results to a human reviewer | Avoid unfair automatic decisions | Reviewer records approve, defer or decline with a reason (O-6). | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Reduce exposure | No raw images stored by Saayam; deletion or redaction by API; provider holds SOC 2 Type 2 or ISO 27001. | Proposed |
| BR-10 | Must | Provide a sandbox with test data | Rule: no real IDs in demos | Free sandbox with scripted outcomes. | Proposed |
| BR-11 | Should | Authenticate provider results before updating status | Prevent forged results | Webhook signature verified; status changes only after that. | Proposed |
| BR-12 | Should | Provide accessible, mobile-friendly capture with an assisted alternative | Avoid excluding applicants | Capture works on a phone; a manual review route exists. | Proposed |
| BR-13 | Should | Keep an audit record of each decision | Accountability | Decision, reason code, time and provider session ID stored in Postgres. | Proposed |
| BR-14 | Should | Screen sanctions, PEP and adverse-media lists in the same flow | The issue mentions watchlist screening | Same API, or an add-on with a public price. | Proposed |
| BR-15 | Should | Use a provider-hosted capture page | Keeps raw ID images out of Saayam systems | Raw images are not returned to Saayam by default. | Proposed |
| BR-16 | Should | No long-term contract for the pilot | Volume is uncertain | Pay per use or monthly plan, no minimum term. | Proposed |

## 9. Market overview and shortlist

**How providers were found and chosen.** I started with the three named in the issue (S1), then added Persona, Veriff and Sumsub because they publish prices and developer documents. For screening I added Checkr (has an API) and Sterling Volunteers (built for volunteer groups). Facts come from each vendor's own pages; no vendor was contacted and no account was created.

| # | Provider | Job (identity, screening or both) | Why shortlisted |
|---|---|---|---|
| 1 | Stripe Identity | Identity | Named in the issue; existing Stripe account |
| 2 | Didit | Identity and watchlist | Named in the issue; public per-check prices (S7) |
| 3 | ID.me | Identity | Named in the issue |
| 4 | Persona | Identity and watchlist reports | Broad check library; sandbox (S14, S17) |
| 5 | Veriff | Identity and sanctions add-on | Public prices; trial (S22) |
| 6 | Sumsub | Identity and AML in a higher plan | Public prices (S29) |
| 7 | Checkr | Criminal screening and watchlist | API, staging, public international prices (S37, S38) |
| 8 | Sterling Volunteers | Criminal screening | Built for volunteer programs (S43) |

Not reviewed: Onfido (Entrust), Jumio, iDenfy, AU10TIX. Six identity providers already exceed the minimum of five.

## 10. Vendor evaluation

**Bottom line.** Didit and Veriff tie at the top for identity (67 of 100); Persona is one point behind. Didit is recommended for its lowest price and full API; Veriff is the runner-up. No identity provider offers criminal-record checks in the sources reviewed, so screening needs a second service: Checkr or Sterling Volunteers.

### 10.1 What each provider covers

Fact, sources checked 2026-11-23 or 2026-12-08 as listed in the appendix. A watchlist result is not a criminal record.

| Provider | Document check | Selfie and liveness | Watchlist | Criminal records | Countries claimed |
|---|---|---|---|---|---|
| Stripe Identity | Yes (S3) | Partial: selfie match, liveness not named (S2) | No evidence (S2) | No evidence (S2) | About 179 listed (author's count, S3) |
| Didit | Yes (S7) | Yes: passive and active (S7) | Yes (S7) | No evidence (S7) | 220+ countries (S7) |
| ID.me | Yes, US-focused (S35) | Partial: video selfie; video call for non-US (S34) | No evidence | No evidence | US-focused (S35) |
| Persona | Yes (S14) | Yes (S14) | Partial: report types exist, plan unclear (S14) | No evidence | Not stated on pricing page (S14) |
| Veriff | Yes (S22) | Yes (S22) | Partial: add-on +\$0.64 (S22) | No evidence | 230+ countries, 12,500+ documents (S23) |
| Sumsub | Yes (S29) | Yes (S29) | Partial: Compliance plan only (S29) | No evidence | Not stated on pricing page (S29) |
| Checkr | Partial: ID validation in international checks (S38) | No evidence | Yes (S37, S38) | Yes (S37, S38) | 200+ for criminal checks (S40); 24 locations adverse media only (S38) |
| Sterling Volunteers | Not confirmed | Not confirmed | Not confirmed | Yes: criminal locator searches (S42) | Not captured |

### 10.2 Scores (judgment)

Score 0 to 5: 0 = no evidence, 3 = adequate, 5 = strong. Points = score × weight ÷ 5, so the total is out of 100. Weights are the template's. Identity providers score 0 on criminal screening because no evidence was found. Checkr and Sterling Volunteers should be compared with each other, not with identity providers.

| What is scored | Weight | Stripe | Didit | ID.me | Persona | Veriff | Sumsub | Checkr | Sterling |
|---|---|---|---|---|---|---|---|---|---|
| Document authenticity | 20 | 4 | 4 | 4 | 5 | 4 | 4 | 2 | 0 |
| Selfie, liveness, face match | 10 | 3 | 5 | 4 | 5 | 5 | 5 | 0 | 0 |
| Criminal screening | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 3 |
| Country and document reach | 15 | 3 | 4 | 2 | 4 | 4 | 3 | 4 | 3 |
| Cost and price clarity | 15 | 3 | 5 | 1 | 3 | 4 | 3 | 3 | 3 |
| Integration (API, webhooks, sandbox) | 10 | 5 | 4 | 2 | 4 | 4 | 4 | 5 | 2 |
| Privacy and security controls | 5 | 4 | 4 | 2 | 5 | 5 | 4 | 4 | 2 |
| Human review and exceptions | 5 | 1 | 2 | 4 | 2 | 4 | 2 | 2 | 2 |
| **Total (out of 100)** | 100 | **55** | **67** | **43** | **66** | **67** | **58** | **61** | **38** |

Cost scale at 500 checks a month: 5 = \$200 or less, 4 = \$201 to \$450, 3 = \$451 to \$800 or a plan floor with no public per-check price, 1 = no public price. The human-review row is low confidence because the pages reviewed say little about it.

**Does the ranking hold?** Yes. If cost is weighted 30 instead of 15 and the other weights are scaled down, the top three stay Didit (73), Veriff (69) and Persona (65), and Didit pulls ahead.

**Gates that a high score cannot override.** Tick each when confirmed:

- [ ] Country and document support confirmed for the real applicant mix
- [ ] Lawful criminal screening confirmed for each launch country and role
- [ ] Privacy, retention and deletion terms approved

### 10.3 Provider profiles

Fact, with source IDs. Judgment in the last column.

| Provider | 3 strengths | 3 limits | 1 surprise | Fit for Saayam |
|---|---|---|---|---|
| Stripe Identity | \$1.50 per check, first 50 free (S2); same Stripe account and API style (S5); webhooks and redaction by API (S5) | Terms exclude employment and FCRA eligibility use (S4); no watchlist or criminal checks (S2); no field extraction for several scripts, such as Arabic (S3) | Stripe keeps a data copy (S6); redaction takes up to 7 days (S5) | Easiest to build; wait for Stripe's written confirmation. |
| Didit | \$0.33 full check, watchlist add-on \$0.20 (S8); free sandbox, hosted link, webhooks (S8, S11); SOC 2 Type 2 and ISO 27001 (S9, S10) | \$10 monthly credit, about 30 checks, no rollover (S8); free API limit 10 requests a minute (S12); no criminal-record lists shown (S7) | Pricing changed 2026-11-01; an older blog still says core KYC is free (S8, S13) | Lowest cost, full API. Pilot first: young vendor, SOC 2 report from July 2026. |
| ID.me | High-assurance identity network used by government (S35); agent video-call route for non-US users (S34); none found | Price on request (S36); partner onboarding, sandbox by email (S32, S33); weak international coverage per a third-party review (S35) | No criminal screening found | Not suitable: partner access, no public price. |
| Persona | Broad checks including watchlist and adverse media (S14); sandbox with forced pass or fail (S17); hosted flow and webhooks (S18, S19) | Essential from \$250 a month with a 12-month term (S14); per-check price not public (S14); API on a paid plan (S16) | Free plan page may be out of date (S15); biometric retention up to 3 years (S21) | Strong checks; the floor and term do not suit a pilot. |
| Veriff | Public prices \$0.80 to \$1.89 (S22); 15-day trial with 50 free verifications (S22); SOC 2 Type II, ISO 27001:2022, iBeta Level 2 listed (S27) | \$49 monthly minimum on Essential (S22); human review starts at the Plus plan (S22); test sessions are not verified (S25) | Extra fields and 2-year retention add \$0.30 each (S22, S24) | Best fallback; in the top two in both weight sets tested. |
| Sumsub | Public plans, 14-day trial with 50 checks, successful checks only (S29); SOC 2 Type 2, ISO 27001, iBeta Level 2 listed (S30); sandbox and webhooks (S31) | Basic \$1.35 with \$149 monthly minimum (S29); AML only in the \$1.85 plan with \$299 minimum (S29); coverage counts not stated (S29) | Costs more than Didit and Veriff at every tested volume (S29) | Workable, but costs more. |
| Checkr | REST API, webhooks, free staging (S39); criminal checks in 200+ countries (S40); public prices, ISO 27001 and SOC reports (S37, S41) | US from \$29.99 plus \$15 county fee and pass-through fees (S37); self-serve only under 300 checks a year (S37); production needs account approval (S58, third party) | Adverse media only in 24 locations (S38) | Best-documented screening route; use only where needed. |
| Sterling Volunteers | Built for volunteer programs (S43); volunteers can share or pay the cost (S44); links to volunteer tools (S45, S46) | Only public price is a university list, \$19 and \$39 (S42); level contents and international coverage unconfirmed; direct API not confirmed (S45, S46) | Price is a university's, not a Saayam quote (S42) | Possibly cheaper; needs a quote. |

## 11. Cost analysis

**Bottom line.** Didit for identity plus Checkr for screening costs about \$1,655 a month at 500 applicants: \$155 for identity checks and \$1,500 for criminal screening of 10% of applicants (Estimate).

All prices are USD list prices from the vendors' own pages, checked on 2026-11-23 or 2026-12-08. Each applicant has one completed check. Taxes, retries, discounts and staff time are excluded. Cost is the larger of any monthly minimum and volume × price.

### 11.1 Identity check: cost per month

| Provider and plan | Price per check | 100 applicants | 500 | 1,000 | Catch |
|---|---|---|---|---|---|
| Didit, pay as you go | \$0.33 (S7) | \$23 | \$155 | \$320 | \$10 monthly credit already subtracted; credit does not roll over (S8) |
| Veriff Essential | \$0.80 (S22) | \$80 | \$400 | \$800 | \$49 monthly minimum (S22) |
| Stripe Identity | \$1.50 (S2) | \$150 | \$750 | \$1,500 | First 50 free (about \$75 off month 1); use-case limit (S4) |
| Sumsub Basic | \$1.35 (S29) | \$149 | \$675 | \$1,350 | \$149 monthly minimum (S29) |
| Persona Essential | Not public (S14) | at least \$250 | at least \$250 | at least \$250 | \$250 plan floor, 12-month term (S14) |
| ID.me | Contact sales (S36) | quote | quote | quote | No public price |

### 11.2 Criminal screening: cost per month (separate from identity)

| Provider and package | Price per check | What it really covers | 100 | 500 | 1,000 |
|---|---|---|---|---|---|
| Checkr US Basic+ | \$29.99 (S37) | US criminal records; county search adds \$15 when needed (S37) | \$2,999 | \$14,995 | \$29,990 |
| Checkr, India | \$32 (S38) | Criminal records, country rules vary | \$3,200 | \$16,000 | \$32,000 |
| Checkr, UK | \$68 (S38) | Criminal records, country rules vary | \$6,800 | \$34,000 | \$68,000 |
| Sterling Level 2 | \$19 (S42) | Contents and countries not confirmed; university price | \$1,900 | \$9,500 | \$19,000 |
| Sterling Level 3 | \$39 (S42) | Contents and countries not confirmed; university price | \$3,900 | \$19,500 | \$39,000 |

These columns assume every applicant is screened. The country mix is not known, so India and the UK are examples only. Canada (\$27) and Australia (\$81) are also listed (S38).

### 11.3 Total for the recommended option

| Scenario | 100 | 500 | 1,000 |
|---|---|---|---|
| Identity check only (Didit) | \$23 | \$155 | \$320 |
| Identity plus US screening for 10% of applicants (assumption) | \$323 | \$1,655 | \$3,319 |
| Identity plus US screening for 100% of applicants | \$3,022 | \$15,150 | \$30,310 |

### 11.4 What could raise the cost

- Didit: the \$10 credit covers about 30 full checks and resets monthly (S8). A watchlist add-on costs \$0.20 per check, about \$100 a month at 500 (S8).
- Veriff: extra data fields and 2-year retention each add \$0.30 per check (S22, S24).
- Checkr: \$15 county searches and pass-through fees (S37); production access needs approval (S58).
- Not priced: ID.me, Persona per-check price, Sterling for Saayam, engineering and legal time.

### 11.5 For comparison: manual review

10 minutes × \$25 per hour = \$4.17 per applicant, about \$2,083 a month at 500 applicants. This is an assumption, not a Saayam figure, and manual review does not replace document, liveness or criminal checks.

## 12. Integration and technical fit

Target stack: web front end, API Gateway, Python Lambda and Postgres, with an existing Stripe account (S1). Effort is a judgment.

| Provider | Hosted or embedded capture | API and SDK | Result delivery (webhook or polling, how authenticated) | Test environment | Fit with the stack | Effort |
|---|---|---|---|---|---|---|
| Stripe Identity | Hosted page or front-end modal (S5) | VerificationSession API, server SDKs (S5) | Webhook for session events (S5) | Demo and sample project (S55) | Same Stripe account | Low |
| Didit | Hosted URL, SDKs, redirect or iframe (S12) | REST API (S11) | Webhook (S11) | Free sandbox with scripted outcomes (S8, S11) | New account; free API limit 10 per minute (S12) | Low to medium |
| ID.me | OAuth/OIDC redirect (S32) | Services API (S32) | Callbacks per partner setup (S32) | Sandbox on request (S33) | Partner onboarding | High |
| Persona | Hosted, embedded, mobile SDK (S18) | REST API; paid plan (S16) | Webhook (S19) | Sandbox, no charges (S17) | New vendor; paid plan | Medium |
| Veriff | Hosted page, SDKs (S22, S25) | REST API (S25) | Webhook signed with HMAC (S26) | Test integration, manual decisions (S25) | New vendor | Medium |
| Sumsub | Web SDK (S56) | REST API (S31) | Webhook (S31, S56) | Sandbox (S31) | New vendor | Medium |
| Checkr | Candidate portal or API (S57) | REST API (S39) | Webhook (S39) | Staging (S39) | New vendor; consent flow needed | Medium |
| Sterling Volunteers | Link-based orders, partner integrations (S45) | Direct API not confirmed (S45, S46) | Callbacks via account manager (S45) | Unknown | New vendor | Medium to high |

**Common controls (Proposed).** Keep API keys in a secrets manager; verify webhook signatures; handle duplicate and out-of-order events; never treat a browser redirect as proof of success; keep test and live environments separate. Use one Lambda to create the session, a second for the signed webhook, and a thin adapter layer so the provider can change (Judgment).

## 13. Compliance, privacy and legal considerations

**Bottom line.** Counsel must approve consent, retention and the criminal-screening route for each country and role before any real applicant is processed. This section is not legal advice. A missing record is not a clean record, and an arrest, pending case, watchlist match or adverse-media result is not a conviction.

### 13.1 Rules and what Saayam must do

| Topic | What the rule says (source ID) | What Saayam must do before launch | Owner |
|---|---|---|---|
| Selfie and face match (biometric data) | Illinois law covers face-geometry scans and requires informed written consent and a public retention policy (S50, S51) | Consent text; a non-biometric alternative | Counsel |
| Criminal records in the EU and UK | Criminal-offence data may be processed only under official authority or where law authorises it, with safeguards (S52) | Legal basis for each country | Counsel |
| US background reports (FCRA) | An FTC staff report is cited as treating screening for some nonprofits as employment purposes (S59 via S47); SHRM says it is unsettled (S48). Exact wording in S59 not confirmed. | Counsel confirms whether it applies; plan disclosure, authorization and adverse-action steps | Counsel |
| US state biometric laws (for example Illinois) | Written release before collection; public retention and destruction schedule (S51) | Written release; public retention policy | Counsel |
| Other launch countries | Not reviewed. Checkr prices exist for Canada, India, the UK and Australia (S38); local rules were not reviewed. | Counsel reviews each launch country | Counsel |
| Provider restrictions (use case, age, location) | Stripe bars employment and FCRA eligibility decisions, people under 16 and listed jurisdictions (S4) | Written confirmation from the provider | Product |
| Countries where criminal checks are unavailable | Checkr offers adverse-media screening only in 24 locations (S38) | Approved alternative, or hold the applicant | Product and counsel |

### 13.2 Proposed data policy

Every period below is a proposal for counsel to approve.

| Data | Saayam keeps it? | Provider keeps it for | Who can see it | Delete after |
|---|---|---|---|---|
| Status and reason code | Yes | n/a | Reviewers | 3 years after last volunteer activity |
| Provider session ID, timestamps | Yes | n/a | Reviewers | 3 years after last volunteer activity |
| Consent record | Yes | n/a | Privacy owner | 3 years after last volunteer activity |
| ID image and selfie | No | Shortest setting: Stripe redaction up to 7 days (S5); Didit default indefinite unless set (S9, S10); Persona maximum 3 years (S21) | Provider only | 30 days after the decision |
| Criminal report | No, status only | Not reviewed per provider | Restricted reviewers | 30 days after the decision |

## 14. Risks, assumptions, dependencies and constraints

Likelihood and impact are judgments.

| # | Risk | Likelihood | Impact | What we do about it | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal records unavailable or incomplete in a country (S38, S52) | High | Medium | Use alternative controls (references, video interview, adverse media) or hold the applicant | Product |
| R-2 | Provider's terms exclude this use (S4) | Medium | High | Get written confirmation before choosing; keep Veriff as fallback | Product |
| R-3 | Criminal screening cost exceeds the budget | High | High | Screen only roles that need it; set a ceiling; ask Sterling for a quote; volunteer cost share if policy allows (S44) | Leadership |
| R-4 | Watchlist or criminal false match | Medium | High | Human review of every flag; never decline on a match alone | Reviewer |
| R-5 | Unsupported documents or countries | Medium | Medium | Test across volunteer countries in an authorized pilot; manual fallback | Product |
| R-6 | Prices or free tiers change (Didit changed on 2026-11-01, S8) | High | Low to medium | Re-check before signing; no long contract; adapter layer | Product |
| R-7 | Leak of ID data | Low | High | Hosted provider page; store only status; ask for the SOC 2 report | Engineering |
| R-8 | Biometric consent or retention failure | Low to medium | High | Explicit consent screen; written retention policy | Counsel |
| R-9 | Many comparison pages are written by vendors | Medium | Medium | Facts only from each vendor's own pages; unverified claims marked | Authors |

- **Assumptions:** volumes of 100, 500 and 1,000; 10% screened; manual review 10 minutes at \$25 an hour; list prices; Saayam is a US business for Stripe's location rule (S4, not confirmed).
- **Dependencies:** country list; role policy; legal sign-off; budget; maintainer approval before any vendor account or contact (S1); Stripe's written answer; Sterling and Persona quotes.
- **Constraints:** public information and sandboxes only; no real IDs, personal data or credentials; no integration code.

## 15. Recommendation

| Job | Recommended | Runner-up | Why |
|---|---|---|---|
| Identity: document, liveness, face match | Didit, after a sandbox pilot | Veriff | Tied for the top score (67), lowest cost (\$0.33 a check), full API and free sandbox (S7, S8, S11). |
| Criminal screening | Checkr, only for roles that need it and where lawful | Sterling Volunteers (needs a quote) | Documented API, staging and public international prices (S37 to S39); Sterling may cost less and allows cost sharing (S42, S44). |

**Choose differently if.**

- Stripe confirms in writing that volunteer checks are allowed: choose Stripe Identity for simplicity (\$1.50 a check, no watchlist).
- Trust matters far more than cost, or Didit's reports raise concerns: choose Veriff or Persona (Persona needs \$250 a month for 12 months, S14).
- Leadership wants volunteers to share screening cost, or few roles need screening: choose Sterling Volunteers (S44), or skip screening and use only the identity check.

**Not recommended.** ID.me: partner access, no public price, lowest score (S32, S34, S36).

**Before any award.** The three gates in section 10.2 must be ticked.

## 16. Proposed next steps

A sandbox pilot with synthetic data tests the workflow, not real-world accuracy.

| # | Step | Owner | Due | Result |
|---|---|---|---|---|
| 1 | Confirm countries, roles, volumes and budget | Leadership | Week 1 | Inputs for sizing |
| 2 | Legal and privacy sign-off (consent, retention, screening routes) | Counsel | Weeks 1 to 3 | Approved policy |
| 3 | Sandbox test of Didit and Veriff, and of Checkr, test data only, after the maintainer approves accounts | Engineering | Weeks 2 to 4 | Workflow confirmed |
| 4 | Pilot with a set number of consenting volunteers (separately authorized) | Product | After steps 1 to 3 | Pass rate, time and cost measured |
| 5 | Measure against the section 4 targets | Authors | After the pilot | Go, switch to the runner-up, or stop |

**Open questions.** What does the manual process cost? Which countries and ID types do volunteers use, and are any under 18 (S4)? Which roles need criminal screening, who pays, and what is the budget? Where must data be stored (S53, S54)? Does Stripe allow volunteer use (S4)?

## 17. Appendix

### 17.1 Source register

Prices and features come from the vendor's own pages; legal points from government or regulator pages where possible. Pages marked "third party" are not vendor or government pages.

| ID | Source name | URL | Date checked | Used for |
|---|---|---|---|---|
| S1 | Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-11-23 | Requirements and rules |
| S2 | Stripe Identity product and pricing | https://stripe.com/identity | 2026-11-23 | Stripe price and features |
| S3 | Stripe: document checks and availability | https://docs.stripe.com/identity/verification-checks.md?type=document | 2026-12-08 | Stripe document checks, country list, scripts |
| S4 | Stripe: supported use cases and locations | https://docs.stripe.com/identity/use-cases.md | 2026-11-23 | Stripe use-case and location limits |
| S5 | Stripe: Verification Sessions API | https://docs.stripe.com/identity/verification-sessions | 2026-11-23 | Stripe API, webhooks, redaction |
| S6 | Stripe: before going live | https://docs.stripe.com/identity/before-going-live | 2026-11-23 | Stripe data copy |
| S7 | Didit pricing | https://didit.me/pricing | 2026-12-08 | Didit price, features, 220+ countries |
| S8 | Didit: pricing from 1 Nov 2026 | https://didit.me/blog/new-pricing-november-2026/ | 2026-11-23 | Didit credit and price change |
| S9 | Didit docs: security and compliance | https://docs.didit.me/getting-started/security-compliance | 2026-11-23 | Didit certifications, consent, retention |
| S10 | Didit: information security terms | https://didit.me/terms/information-security | 2026-11-23 | Didit security terms |
| S11 | Didit docs: API full flow | https://docs.didit.me/integration/api-full-flow | 2026-11-23 | Didit API and webhooks |
| S12 | Didit docs: API overview and rate limits | https://docs.didit.me/api-reference/overview.md | 2026-11-23 | Didit hosted session, rate limit |
| S13 | Didit blog (13 Mar 2026): KYC costs | https://didit.me/blog/how-much-does-kyc-cost-pricing-models-hidden-fees-explained/ | 2026-11-23 | Older Didit pricing statement |
| S14 | Persona pricing | https://withpersona.com/pricing | 2026-12-08 | Persona price, plans, checks |
| S15 | Persona: free verification plan | https://withpersona.com/blog/free-identity-verification | 2026-11-23 | Persona free plan |
| S16 | Persona: startup program and Essential plan | https://withpersona.com/startups | 2026-11-23 | Persona API access by plan |
| S17 | Persona docs: environments | https://docs.withpersona.com/docs/environments | 2026-11-23 | Persona sandbox |
| S18 | Persona docs: hosted flow | https://docs.withpersona.com/hosted-flow | 2026-11-23 | Persona hosted flow |
| S19 | Persona docs: webhooks | https://docs.withpersona.com/webhooks | 2026-11-23 | Persona webhooks |
| S20 | Persona security | https://withpersona.com/security | 2026-11-23 | Persona certifications |
| S21 | Persona: independent code review of data practices | https://withpersona.com/blog/independent-code-review-persona-data-practices | 2026-11-23 | Persona retention maximum |
| S22 | Veriff pricing | https://www.veriff.com/pricing | 2026-11-23 | Veriff prices, trial, human review |
| S23 | Veriff plans | https://veriff.com/plans | 2026-11-23 | Veriff coverage numbers |
| S24 | Veriff demo page (extras) | https://www.veriff.com/demo | 2026-11-23 | Veriff extra fees |
| S25 | Veriff docs: create an integration | https://devdocs.veriff.com/docs/how-to-create-an-integration | 2026-11-23 | Veriff API and test mode |
| S26 | Veriff docs: webhooks guide | https://devdocs.veriff.com/docs/webhooks-guide | 2026-11-23 | Veriff webhook signing |
| S27 | Veriff trust center | https://veriff.com/trust-center | 2026-11-23 | Veriff certifications |
| S28 | Veriff data retention | https://www.veriff.com/data-retention/ver-vdr-2301 | 2026-11-23 | Veriff retention schedule |
| S29 | Sumsub pricing | https://sumsub.com/pricing/ | 2026-12-08 | Sumsub plans and prices |
| S30 | Sumsub trust center | https://sumsub.com/sumsub-trust-center | 2026-11-23 | Sumsub certifications |
| S31 | Sumsub docs: FAQ | https://docs.sumsub.com/page/faq | 2026-11-23 | Sumsub API, sandbox, webhooks |
| S32 | ID.me API catalog (APIs.io), third party | https://apis.io/providers/idme/ | 2026-11-23 | ID.me API access |
| S33 | ID.me integration readme (ForgeRock), third party | https://github.com/ForgeRock/ID.Me-Auth-Tree-Nodes | 2026-11-23 | ID.me sandbox and integration |
| S34 | US VA: verify with ID.me outside the US | https://www.va.gov/resources/how-can-i-verify-my-identity-on-vagov-if-i-live-outside-the-us/ | 2026-11-23 | ID.me non-US verification |
| S35 | Start with Identity: ID.me profile, third party | https://startwithidentity.com/vendors/identity-verification/id-me.md | 2026-11-23 | ID.me assurance and coverage |
| S36 | Capterra: ID.me pricing, third party | https://www.capterra.ca/software/201087/id-me | 2026-11-23 | ID.me price on request |
| S37 | Checkr pricing | https://checkr.com/pricing | 2026-11-23 | Checkr US prices and limits |
| S38 | Checkr international pricing | https://checkr.com/pricing/international | 2026-11-23 | Checkr international prices, restricted locations |
| S39 | Checkr API documentation | https://docs.checkr.com/ | 2026-11-23 | Checkr API, staging, webhooks |
| S40 | Checkr international background checks | https://checkr.com/international-background-checks | 2026-11-23 | Checkr 200+ countries |
| S41 | Checkr trust and security | https://engineering.checkr.com/trust-and-security | 2026-11-23 | Checkr security |
| S42 | VCU: Sterling Volunteers levels and prices, third party | https://equity.vcu.edu/protection-of-minors/background-check-platform/ | 2026-11-23 | Sterling price list |
| S43 | Sterling: nonprofit and volunteer screening | https://www.sterlingcheck.com/industries/nonprofit/ | 2026-11-23 | Sterling volunteer offer |
| S44 | VSys One: Sterling Volunteers integration, third party | https://vsysone.com/pages/sterling | 2026-11-23 | Sterling volunteer-paid option |
| S45 | Rosterfy: Sterling Volunteers integration, third party | https://www.rosterfy.com/knowledge/integrating-with-sterling-volunteers | 2026-11-23 | Sterling integration |
| S46 | Virtuous Volunteer: Sterling API credentials, third party | https://support.vomo.org/hc/en-us/articles/5410006903181 | 2026-11-23 | Sterling API credentials |
| S47 | BackgroundChecks.com: FTC view of volunteer screening, third party | https://backgroundchecks.com/blog/ftc-says-screening-of-volunteers-is-for-employment-purposes-under-the-fcra | 2026-11-23 | FCRA and volunteers (secondary) |
| S48 | SHRM: FCRA and independent contractors, third party | https://www.shrm.org/topics-tools/news/talent-acquisition/fcra-apply-to-background-checks-independent-contractors | 2026-11-23 | FCRA area unsettled |
| S49 | GCheck: volunteer vs employee checks, third party | https://gcheck.com/?p=14655 | 2026-11-23 | FCRA advice for volunteers |
| S50 | Illinois BIPA (740 ILCS 14), definitions, third party | https://law.justia.com/codes/illinois/2022/chapter-740/act-740-ilcs-14/?current=1 | 2026-11-23 | Biometric definitions |
| S51 | Illinois BIPA, Section 15 (Illinois General Assembly) | https://ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004 | 2026-11-23 | Written release and retention policy |
| S52 | UK ICO: criminal offence data rules | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/ | 2026-11-23 | Criminal-offence data in UK and EU |
| S53 | Persona privacy (US or EU data center) | https://withpersona.com/privacy?facet2=pdf | 2026-11-23 | Persona data location |
| S54 | Didit docs: certifications and data residency | https://docs.didit.me/getting-started/certifications | 2026-11-23 | Didit data residency |
| S55 | Stripe Identity docs overview | https://docs.stripe.com/identity | 2026-11-23 | Stripe demo and sample project |
| S56 | Sumsub docs: WebSDK and webhooks | https://docs.sumsub.com/docs/gs-kyb-start | 2026-11-23 | Sumsub SDK |
| S57 | Checkr docs: partner integration, candidate portal | https://docs.checkr.com/partners/ | 2026-11-23 | Checkr candidate portal |
| S58 | StackOne: Checkr staging and production, third party | https://docs.stackone.com/connectors/checkr/guides/connector-profile/api-key | 2026-11-23 | Checkr production approval |
| S59 | FTC: 40 Years of Experience with the FCRA (staff report, 2011) | https://www.ftc.gov/sites/default/files/documents/reports/40-years-experience-fair-credit-reporting-act-ftc-staff-report-summary-interpretations/110720fcrareport.pdf | 2026-12-08 | FCRA scope (cited by S47; wording not confirmed) |
| S60 | Issue #694 comment by roymonika, 2026-12-02 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-08 | Format rules for this document |

### 17.2 Glossary

| Term | Meaning |
|---|---|
| IDV or KYC | Identity verification: checking a document is genuine and belongs to the person |
| Liveness | A check that a live person is present, not a photo, screen or mask |
| Face match | Comparing the selfie with the photo on the ID |
| AML, PEP | Anti-money-laundering screening; politically exposed person |
| Adverse media | News and public-source search; not the same as a criminal record |
| FCRA | US Fair Credit Reporting Act |
| BIPA | Illinois Biometric Information Privacy Act |
| iBeta, SOC 2, ISO 27001 | Independent presentation-attack test; security audit report; security management standard |
| DPA, DPIA | Data processing agreement; data protection impact assessment |
| Webhook | A message a provider sends to Saayam when a result is ready |
| Sandbox | A test environment with no real checks or charges |
