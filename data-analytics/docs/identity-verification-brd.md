# Identity Verification BRD

## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | [#694](https://github.com/saayam-for-all/data/issues/694) |
| Authors | Sahil Khandelwal, Nishu2000-hub |
| Date | 2026-12-02 |
| Version | 0.2 |
| Status | Draft |
| Reviewers | Sahil/Sana/Monika |
| Scope of work done | Public pages only. No accounts created, no vendor contact, no real IDs or personal data used, no credentials included. |

Labels used: **Fact** (source ID in the register, section 17.1), **Estimate** (formula shown), **Judgment** (author's opinion), **Proposed** (added beyond the issue).

## 2. Executive summary (same as the separate Decision Brief)

**Problem** Saayam must confirm that a volunteer's government ID is genuine, belongs to the applicant, and that the applicant has no known criminal history before promotion.
Today review is manual and delegated to an external company, which cannot detect forged documents, prove the uploader is the ID holder, or check criminal records.

**Recommendation**

- Identity verification: Didit, runner-up Veriff.
- Criminal screening: Checkr (UK DBS for eligible UK volunteer roles), only for roles with in-person or vulnerable-person contact, where lawful.
- Do not approve until: counsel confirms whether US FCRA applies to volunteer screening, the real applicant country mix is confirmed as supported, and consent and retention terms are approved.

**Estimated monthly cost (list prices, USD)**

| Applicants per month | Identity check | Criminal screening for 10% of applicants | Total |
|---|---|---|---|
| 100 | $43 | $320 | $363 |
| 500 | $238 | $1,600 | $1,838 |
| 1,000 | $426 | $3,200 | $3,626 |

The 10% screening share is an assumption.
Screening is priced at $32 per check, Checkr's international starting price.
Identity plus screening for every applicant would cost $3,243, $16,238 and $32,426 a month.

**Top three risks.**

1. Criminal records are unavailable or restricted in some countries; we use the provider's lawful substitute (adverse media) or hold the applicant for review.
2. Provider terms may exclude this use: Stripe Identity and Persona's watchlist data exclude employment-eligibility purposes; we choose Didit and get counsel's view on FCRA first.
3. Screening cost can exceed the budget; we screen only high-trust roles and set a monthly ceiling.

**Decision needed from leadership.**

- [ ] Approve a sandbox-only pilot of Didit.
- [ ] Approve the criminal screening policy: only roles with in-person or vulnerable-person contact, in countries with a documented lawful route.
- [ ] Approve a budget ceiling of $2,000 per month.
- [ ] Name the legal and privacy owner.

**What happens next.** Maintainer confirms countries, roles and volumes, and the legal owner reviews FCRA and consent, by 2026-12-16; sandbox test of Didit and Veriff follows.

## 3. Business context and problem statement

**Why verification is needed.** Volunteers are verified before promotion (Fact, S1); a promoted volunteer is likely to get more trust and contact with people who asked for help (Judgment). A forged or borrowed ID, or an undisclosed criminal history, could put beneficiaries and Saayam's reputation at risk (Judgment).

**How it works today.** Phase 1 is manual: volunteers upload a document such as a driver's licence or passport, and verification is delegated to an external company (Fact, S1). Volumes, review time and where uploads are stored were not confirmed and are treated as assumptions (section 14).

**Cost of doing nothing.** A person reviewing an image cannot test document security features, confirm the uploader is the holder, or search watchlists and court records (Judgment). Reviewer time grows with every applicant, and every stored ID image adds privacy exposure (Judgment). No incident figures are claimed.

## 4. Objectives and success criteria

All targets are Proposed.

| # | Objective | Measure | Proposed target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median time from upload to automated decision | 5 minutes | Most checks finish in under a minute (S8) |
| O-2 | Exception turnaround | Time to resolve flagged cases | 2 business days | Volunteer reviewers are part-time |
| O-3 | Cost per verified volunteer | Identity check cost at list price | $1.50 or less | Stripe's price (S2); Didit is $0.53 (S9) |
| O-4 | Country and document coverage | Share of actual applicant countries and documents supported | 95% or more | Volunteers are international (S1) |
| O-5 | Completion | Applicants who finish first attempt or assisted retry | 85% or more | Selfie steps cause drop-off |
| O-6 | Human review | Flagged results routed to a reviewer | 100% | No automatic rejection (BR-08) |
| O-7 | Screening availability | Pilot countries and roles with a documented lawful route | 100% | Criminal checks differ by country (S34) |
| O-8 | Privacy | Cases with notice and consent recorded | 100% | Biometric and criminal data rules (S40, S41, S44) |

## 5. Scope

| In scope | Out of scope |
|---|---|
| Government ID authenticity check | Building or deploying the integration |
| Selfie, liveness and face match | Volunteer promotion rules |
| Criminal and watchlist screening (separately) | Creating vendor accounts or contacting sales |
| Cost, coverage, privacy and integration fit | Legal advice or final legal approval |
| Human review of flagged results (Proposed) | Ongoing re-verification schedule |

## 6. Stakeholders and users

| Stakeholder | Role in the process | What they need |
|---|---|---|
| Volunteer applicant | Uploads ID, takes selfie, consents | A short mobile flow in their language, clear consent, and a non-biometric alternative |
| Reviewer or admin | Reviews flagged cases, approves promotion | Reason codes and a decision screen without downloading ID images |
| Leadership | Chooses vendor and budget | Cost, risk and a clear recommendation |
| Engineering | Integrates the provider | REST API, signed webhooks and a sandbox that work with Python Lambda |
| Legal and privacy owner | Signs off consent, retention, screening | Data processing agreements, retention controls, per-country screening routes |

## 7. Current and target process

**Current process (Phase 1).** The volunteer uploads an ID document. Verification is manual and delegated to an external company (Fact, S1). How results come back, who makes the promotion decision and where uploads are stored are unconfirmed (assumption).

**Target process.**

```mermaid
flowchart TD
    A[Volunteer starts onboarding] --> B[Privacy notice and consent]
    B -->|Declines biometrics| M[Assisted alternative: reviewer or video check]
    B -->|Consents| C{Country and role: is verification and screening lawful?}
    C -->|Not lawful or unclear| H[Hold for human review]
    C -->|Lawful| D[Provider hosted ID capture and selfie]
    D --> E{Document, liveness and face-match result}
    E -->|Failed or unclear| R[Human reviewer]
    E -->|Pass| F{Role needs criminal screening?}
    F -->|No| G[Reviewer applies policy]
    F -->|Yes| S{Criminal screening available in this country?}
    S -->|Unavailable| U[Approved substitute such as adverse media, or hold]
    S -->|Available| K[Separate criminal screening]
    K -->|Clear| G
    K -->|Record or match| R
    U --> R
    M --> R
    H --> R
    R --> G
    G --> Z[Decision recorded: approve, defer or decline with reason; data deleted on schedule]
```


**Records kept by Saayam (Proposed):** applicant reference, provider session ID, check type, country, status, timestamps, reviewer decision and reason, retention deadline. No raw ID images, biometric data or full criminal reports.

## 8. Business requirements

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Verify that a government ID is genuine | Core trust need | Sandbox test documents marked forged or altered are rejected; genuine samples pass | Issue |
| BR-02 | Must | Screen criminal history and pending cases where lawful, separately from identity | Safeguarding | Each launch country and role has a documented route (criminal search or approved substitute) and screening finishes before the role starts | Issue |
| BR-03 | Must | Keep total cost as low as possible | Nonprofit budget | Identity check at or below $1.50 per applicant (O-3); no multi-month contract for the pilot | Issue |
| BR-04 | Must | Support many countries and the document types volunteers upload | International volunteers | 95% or more of the real applicant country and document mix supported (O-4) | Issue |
| BR-05 | Must | Integrate by API with Lambda, API Gateway, Python, Postgres and the web front end | Platform fit | Sandbox session created from a Python Lambda; result received through API Gateway and written to Postgres | Issue |
| BR-06 | Should | Live camera capture with liveness and face match to the document | Reduce impersonation | Liveness independently tested (iBeta, ISO 30107-3) or documented live-capture enforcement | Issue |
| BR-07 | Must | Record notice and consent before any check | Privacy law | Consent text, version and timestamp stored before the session starts (O-8) | Proposed |
| BR-08 | Must | Route failed, unclear and flagged results to a human reviewer | Avoid unfair automatic decisions | No applicant is declined without a reviewer decision and reason (O-6) | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Reduce exposure | Saayam stores status fields only; provider retention set to the approved period; deletion available by API | Proposed |
| BR-10 | Must | Provide a sandbox with test data | Rule: no real IDs in demos | Full flow testable with no real personal data | Proposed |
| BR-11 | Should | Authenticate provider results before updating status | Prevent forged results | Webhook signature verified, or result fetched from the provider API, before any status change | Proposed |
| BR-12 | Should | Provide accessible, mobile-friendly capture with an assisted alternative | Avoid excluding applicants | Flow works on mobile and desktop; a declined or failed capture can go to the assisted path | Proposed |
| BR-13 | Should | Keep an audit record of each decision | Accountability | Reviewer, decision, reason and time recorded for every case | Proposed |
| BR-14 | Should | Confirm in writing that the provider's terms allow volunteer screening | Some providers exclude employment-eligibility use (S3, S31) | Written confirmation on file before award | Proposed |

A weighted score never overrides a Must.

## 9. Market overview and shortlist

**How providers were found and chosen.** Providers were found through web search and the issue, then checked on their own pricing, product and developer documentation pages. Each was shortlisted for being named in the issue, publishing prices, or covering criminal screening. No vendor was contacted and no account was created.

| # | Provider | Job (identity, screening or both) | Why shortlisted |
|---|---|---|---|
| 1 | Stripe Identity | Identity | Named in the issue; existing Stripe account |
| 2 | Didit | Identity and watchlist | Named in the issue; published per-check prices (S9) |
| 3 | ID.me | Identity | Named in the issue; NIST IAL2 proofing (S19) |
| 4 | Veriff | Identity, watchlist add-on | Published per-check prices; 230+ countries (S22) |
| 5 | Sumsub | Identity and watchlist | Published prices; 220+ countries (S25, S26) |
| 6 | Persona | Identity and watchlist report | Published entry plan; 200+ countries (S28, S32) |
| 7 | Checkr | Criminal screening | Published US and per-country prices (S33, S34) |
| 8 | Certn, UK DBS | Criminal screening | International coverage (S38); free UK checks for eligible volunteers (S45) |

## 10. Vendor evaluation

**Bottom line.** Didit scores highest (76/100), followed by Veriff (65). No identity provider covers criminal records, so screening needs a second service (Checkr, or UK DBS for eligible UK roles).

### 10.1 What each provider covers

| Provider | Document check | Selfie and liveness | Watchlist | Criminal records | Countries claimed |
|---|---|---|---|---|---|
| Stripe Identity | Yes (S2) | Yes, live capture (S2) | No evidence (S2) | No evidence | IDs from 100+ (S2); not for residents of Russia or China (S3) |
| Didit | Yes (S9) | Yes, iBeta Level 1 and 2 (S9, S11) | Yes, 1,300+ lists (S12) | No evidence | 220+ (S9) |
| ID.me | Yes (S17) | Yes, video selfie (S17) | No evidence | No evidence | US-focused; video call outside the US (S18) |
| Veriff | Yes (S22) | Yes, iBeta-conformant (S22) | Add-on, $0.64 (S22) | No evidence | 230+, 12,500+ documents (S22) |
| Sumsub | Yes (S26) | Yes, iBeta Level 1 (S27) | Yes, Compliance plan (S25) | No evidence | 220+, 14,000+ documents (S26) |
| Persona | Yes (S28) | Yes (S28) | Yes, 200+ lists (S31) | No evidence | 200+ (S32) |
| Checkr | Partial: ID document validation, $22 (S34) | No evidence | Yes, $5 (S34) | Yes; adverse media only where restricted (S34) | 200+ (S35) |

### 10.2 Scores (judgment)

Scores 0 to 5 (0 = no evidence in the sources reviewed). Points = score × weight ÷ 5.

| What is scored | Weight | Stripe | Didit | ID.me | Veriff | Sumsub | Persona | Checkr |
|---|---|---|---|---|---|---|---|---|
| Document authenticity | 20 | 4 → 16 | 4 → 16 | 4 → 16 | 4 → 16 | 4 → 16 | 4 → 16 | 2 → 8 |
| Selfie, liveness, face match | 10 | 3 → 6 | 5 → 10 | 4 → 8 | 4 → 8 | 4 → 8 | 3 → 6 | 0 → 0 |
| Criminal screening | 20 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 4 → 16 |
| Country and document reach | 15 | 3 → 9 | 5 → 15 | 1 → 3 | 5 → 15 | 5 → 15 | 4 → 12 | 4 → 12 |
| Cost and price clarity | 15 | 3 → 9 | 5 → 15 | 0 → 0 | 4 → 12 | 3 → 9 | 2 → 6 | 3 → 9 |
| Integration (API, webhooks, sandbox) | 10 | 5 → 10 | 5 → 10 | 2 → 4 | 4 → 8 | 3 → 6 | 3 → 6 | 4 → 8 |
| Privacy and security controls | 5 | 3 → 3 | 5 → 5 | 0 → 0 | 3 → 3 | 4 → 4 | 0 → 0 | 0 → 0 |
| Human review and exceptions | 5 | 4 → 4 | 5 → 5 | 3 → 3 | 3 → 3 | 4 → 4 | 3 → 3 | 3 → 3 |
| **Total (out of 100)** | 100 | **57** | **76** | **34** | **65** | **62** | **49** | **56** |

Notes: watchlist results never count as criminal screening, so every identity provider scores 0 there. Privacy is 0 for ID.me, Persona and Checkr because those controls were not found in the sources reviewed, not because they are absent.

**Does the ranking hold?** Yes. With cost weighted 30 instead of 15 (total out of 115), the top three stay Didit (91), Veriff (77) and Sumsub (71).

**Gates that a high score cannot override.** Tick each when confirmed:

- [ ] Country and document support confirmed for the real applicant mix
- [ ] Lawful criminal screening confirmed for each launch country and role
- [ ] Privacy, retention and deletion terms approved

### 10.3 Provider profiles

| Provider | 3 strengths | 3 limits | 1 surprise | Fit for Saayam (one sentence) |
|---|---|---|---|---|
| Stripe Identity | Existing account (S1); $1.50, first 50 free (S2); manual review with status override (S7) | No watchlist (S2); biometrics kept 1 year (S4); not for under-16s (S3) | Terms exclude eligibility for employment or any FCRA purpose (S3) | Easy to build, but usable only if the FCRA exclusion does not apply to volunteers. |
| Didit | ID check $0.33 + AML $0.20, no commitment (S9); iBeta L1/L2, SOC 2, ISO 27001 (S11); reviewer queue and audit trail (S13) | Free-plan data kept up to 1 year (S9); credit expires monthly (S10); young company, founded 2023 (S16) | On 1 Nov 2026, 500 free checks became $10 monthly credit (S10) | Best fit: cheapest, broad coverage, built-in watchlist and review queue. |
| ID.me | NIST IAL2 proofing (S19); online, video and in-person pathways (S19); video-selfie self-service (S17) | No public price (S21); OIDC redirect flow needed (S20); no watchlist or criminal screening found | Non-US users verify on a video call with an agent (S18) | Poor fit for low-cost international onboarding. |
| Veriff | 230+ countries (S22); $0.80 per check (S22); decision webhook (S23) | $49 monthly minimum (S22); AML +$0.64 (S22); 3-month default retention (S22) | Human specialists may check some sessions (S24) | Best runner-up if Didit fails the pilot. |
| Sumsub | 220+ countries, 14,000+ documents (S26); AML in Compliance plan (S25); SOC 2, ISO 27001 (S27) | $149 / $299 monthly minimums (S25); $1.35-$1.85 per check (S25); more setup | Up to 94% less manual review claimed (S26) | Strong but expensive at low volume. |
| Persona | 200+ countries (S32); watchlist report (S31); pay per successful verification (S28) | $250 a month, 12-month minimum (S28); $1.50 per extra service (S29) | Watchlist data may not be used for employment eligibility (S31) | Too costly and contract-bound for a pilot. |
| Checkr | Criminal checks in 200+ countries (S35); published per-country prices (S34); dashboard, API, webhooks (S36, S37) | $27-$86 per country (S34); county fees passed through (S33); weeks in some countries (S34) | Adverse media only in 25 countries/territories (S34) | Recommended screening route for high-trust roles. |

## 11. Cost analysis

**Bottom line.** Didit plus Checkr costs about $1,838 a month at 500 applicants: $238 for identity checks and $1,600 for criminal screening of 10% of applicants (Estimate).

All prices are USD list prices from the vendors' own pages, checked on 2026-11-29. Each applicant has one completed check. Taxes, retries, discounts and staff time are not included.

### 11.1 Identity check: cost per month

| Provider and plan | Price per check | 100 applicants | 500 | 1,000 | Catch |
|---|---|---|---|---|---|
| Didit, ID check + AML | $0.33 + $0.20 (S9) | $43 | $238 | $426 | Cheapest plan per volume (Free, Growth $99, Scale $299); plan credit expires monthly (S9, S10). ID check alone: $23 / $142 / $299 |
| Veriff Essential + AML | $0.80 + $0.64 (S22) | $144 | $720 | $1,440 | $49 monthly minimum (S22) |
| Stripe Identity | $1.50 (S2) | $150 | $750 | $1,500 | No watchlist; custom price above 2,000 a month (S2) |
| Sumsub Compliance (with AML) | $1.85 (S25) | $299 | $925 | $1,850 | $299 monthly minimum; Basic without AML $1.35, $149 minimum (S25) |
| Persona Essential (ID + watchlist) | $1.50 per extra service (S29) | $250 | $1,000 | $2,500 | $250 a month, 12-month minimum, 500 services included (S28, S29); assumes 2 services per applicant |
| ID.me | contact sales (S21) | quote | quote | quote | No public price |

Formulas (Estimate): Didit 500 = $99 + (500 × $0.53 × 0.96 - $115) = $238; Veriff 100 = max($49, 100 × $0.80) + 100 × $0.64 = $144.

### 11.2 Criminal screening: cost per month (separate from identity)

| Provider and package | Price per check | What it really covers | 100 | 500 | 1,000 |
|---|---|---|---|---|---|
| Checkr Basic, United States | $29.99 (S33) | SSN trace, sex offender registry, global watchlist, national criminal search; county search $25 extra (S33) | $2,999 | $14,995 | $29,990 |
| Checkr international, India | $32 (S34) | Criminal check, about 7-8 business days; pending cases not stated (S34) | $3,200 | $16,000 | $32,000 |
| Checkr international, United Kingdom | $68 (S34) | Criminal check, about 11-12 business days; Canada $27, Philippines $35 (S34) | $6,800 | $34,000 | $68,000 |
| Checkr international, Nigeria | $80 (S34) | Criminal check (S34) | $8,000 | $40,000 | $80,000 |
| UK DBS standard or enhanced | £0 for eligible volunteers (S45) | UK criminal record check through a registered or umbrella body (S45) | £0 | £0 | £0 |
| Certn | contact sales (S38) | International criminal checks (S39) | quote | quote | quote |

These columns assume every applicant is screened.

### 11.3 Total for the recommended option

| Scenario | 100 | 500 | 1,000 |
|---|---|---|---|
| Identity check only (Didit ID + AML) | $43 | $238 | $426 |
| Criminal screening only, 10% of applicants at $32 per check (assumption) | $320 | $1,600 | $3,200 |
| Identity plus screening for 10% of applicants (assumption, $32 per check) | $363 | $1,838 | $3,626 |
| Identity plus screening for 100% of applicants | $3,243 | $16,238 | $32,426 |

The proposed budget ceiling of $2,000 a month (Proposed) covers 500 applicants with 10% screened ($1,838).

### 11.4 What could raise the cost

- Didit: unused plan credit expires each month (S10); longer data retention needs Growth or Scale (S9).
- Veriff: $49 monthly minimum; 2-year retention adds $0.30 per check (S22).
- Sumsub: $149 or $299 monthly minimum (S25).
- Persona: at least $3,000 in year one ($250 × 12) (S28).
- Checkr: county searches $25 and court or database fees passed through (S33); UK at $68 and Nigeria at $80 raise the average above $32 (S34).
- Not priced: ID.me, Certn, Stripe above 2,000 checks a month, retries and failed sessions.

### 11.5 For comparison: manual review

10 minutes per applicant × $20 per hour = $3.33 per applicant, about $1,667 a month at 500 applicants (Estimate). This is an assumption, not a measured Saayam figure, and manual review does not replace document, liveness or criminal checks.

## 12. Integration and technical fit

| Provider | Hosted or embedded capture | API and SDK | Result delivery (webhook or polling, how authenticated) | Test environment | Fit with the stack | Effort |
|---|---|---|---|---|---|---|
| Stripe Identity | Hosted page or modal (S2) | VerificationSession API with Python examples (S8) | `verified` and `requires_input` webhooks (S6); Stripe signature | Test mode, checks not processed (S8) | Reuses the existing Stripe account and webhook setup | Low |
| Didit | SDKs: web, iOS, Android, React Native, Flutter (S15) | REST API with API key; Python client (S14) | `status.updated` webhook on decision changes (S14); session decision API | Free sandbox on every plan (S9) | Lambda creates a session and receives the webhook | Low |
| ID.me | ID.me-hosted OIDC sign-in (S20) | OpenID Connect / OAuth 2.0 (S20) | Tokens and claims after redirect | Partner request (not confirmed) | Needs a redirect flow in the front end | Medium |
| Veriff | Veriff verification flow (S23) | Sessions API (S23) | Decision webhook (S23) | Sandbox test verifications (S22) | Standard API and callback pattern | Low |
| Sumsub | Web and mobile SDKs (S51) | API (S51) | Not checked | 14-day trial (S25) | More configuration options | Medium |
| Persona | Configurable flows (S28) | Not checked | Not checked | Not checked | Contract required before build | Medium |
| Checkr | Dashboard, no code (S36) | REST API with API key (S37) | Webhooks, email or dashboard; Clear or Consider result (S37) | Test environment (S37) | Start in the dashboard; add the API later | Low |

**Common controls (Proposed).** Keep API keys in a secrets manager; verify webhook signatures; handle duplicate and out-of-order events; never treat a browser redirect as proof of success; keep test and live environments separate.

## 13. Compliance, privacy and legal considerations

**Bottom line.** Before any real applicant is processed, counsel must confirm whether FCRA applies to volunteer screening, approve the consent and biometric notices, and approve a lawful screening route for each launch country.

This section lists issues for counsel; it is not legal advice. A missing record is not a clean record. An arrest, pending case, watchlist match or adverse-media result is not a conviction.

### 13.1 Rules and what Saayam must do

| Topic | What the rule says (source ID) | What Saayam must do before launch | Owner |
|---|---|---|---|
| Selfie and face match (biometric data) | Biometric data for unique identification is special-category data; explicit consent is one exception (S40); UK ICO says explicit consent is likely the right condition (S43); Stripe advises offering a non-biometric option where required (S5) | Consent text; a non-biometric alternative | Legal and privacy owner |
| Criminal records in the EU and UK | Processing needs official authority or legal authorisation; a full register only under official authority (S41, S42) | Legal basis for each country; keep status only, no register | Legal and privacy owner |
| US background reports (FCRA) | Stand-alone disclosure and authorisation; steps before adverse action (S50); FTC staff treat volunteer screening as "employment purposes" (S49) | Counsel confirms whether it applies to volunteers; use the provider's FCRA flow | Legal and privacy owner |
| US state biometric laws (Illinois) | Written release and a public retention and destruction schedule (S44) | Written release; public retention policy | Legal and privacy owner |
| United Kingdom criminal checks | Standard and enhanced DBS checks free for eligible volunteers through a registered or umbrella body; basic checks £21.50 (S45, S46) | Choose an umbrella body; confirm role eligibility | Operations |
| India | DPDP Rules notified November 2025 (S47); notice and consent obligations from 13 May 2027 (S48) | Purpose-specific notice ready before launch; confirm criminal-check route with counsel | Legal and privacy owner |
| Provider restrictions (use case, age, location) | Stripe: no FCRA purposes, no under-16s, no Russia or China residents (S3); Persona watchlist: not for employment eligibility (S31) | Written confirmation from the provider | Maintainer |
| Countries where criminal checks are unavailable | Checkr uses adverse media in 25 restricted countries/territories (S34) | Approved alternative, or hold the applicant | Leadership |

### 13.2 Proposed data policy

Every period below is a proposal for counsel to approve.

| Data | Saayam keeps it? | Provider keeps it for | Who can see it | Delete after |
|---|---|---|---|---|
| Status and reason code | Yes | n/a | Reviewers | 2 years after the volunteer leaves |
| Provider session ID, timestamps | Yes | n/a | Reviewers | 2 years after the volunteer leaves |
| Consent record | Yes | n/a | Privacy owner | 2 years after the volunteer leaves |
| ID image and selfie | No | 90 days (Didit configurable; Free plan up to 1 year, S9) | Provider only | 90 days |
| Criminal report | No, status only | Per screening provider policy (confirm) | Restricted reviewers | Status kept with the record above |

## 14. Risks, assumptions, dependencies and constraints

| # | Risk | Likelihood | Impact | What we do about it | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal records unavailable or incomplete in a country | High | High | Use adverse media where restricted (S34) or hold for review | Leadership |
| R-2 | Provider's terms exclude this use (employment or FCRA purposes) | Medium | High | Avoid Stripe and Persona watchlist until confirmed (S3, S31); written confirmation (BR-14) | Maintainer |
| R-3 | Criminal screening cost exceeds the budget | High | High | High-trust roles only; $2,000 monthly ceiling | Leadership |
| R-4 | Watchlist or criminal false match | Medium | Medium | Never auto-decline; reviewer decides (BR-08) | Reviewers |
| R-5 | Unsupported documents or countries | Low | Medium | Check the real country mix; assisted alternative | Maintainer |
| R-6 | Prices or free tiers change | High | Medium | Didit changed pricing on 1 Nov 2026 (S10); recheck prices before award | Maintainer |
| R-7 | Volunteers abandon the selfie step | Medium | Medium | Measure completion (O-5); assisted alternative | Engineering |

- **Assumptions:** volumes of 100, 500 and 1,000 are scenarios; 10% of applicants screened; $32 planning price per criminal check; 10 minutes of manual review at $20 per hour; list prices on 2026-11-29.
- **Dependencies:** country mix; role policy; legal sign-off; budget; maintainer approval before any vendor account or sales contact.
- **Constraints:** public information and sandboxes only; no real IDs or personal data; no credentials; no integration code in this deliverable.

## 15. Recommendation

| Job | Recommended | Runner-up | Why |
|---|---|---|---|
| Identity: document, liveness, face match | Didit | Veriff | Top score (76 vs 65), lowest cost ($426 vs $1,440 at 1,000), no contract, built-in watchlist and review queue |
| Criminal screening | Checkr (UK DBS for eligible UK roles) | Certn | Only for roles with in-person or vulnerable-person contact, in countries with a lawful route; published prices and FCRA flow |

**Choose differently if.**

- Stripe confirms the volunteer use case is allowed and reusing the existing account matters more than cost: choose Stripe Identity plus a separate watchlist.
- The Didit sandbox misses O-1, O-4 or O-5: choose Veriff.
- One vendor with built-in ongoing AML monitoring matters more than cost: choose Sumsub Compliance.
- Persona confirms Saayam qualifies for its startup program (500 free services a month for one year, S30) and that its terms allow volunteer screening: reconsider Persona.

**Not recommended.** ID.me: no public price and a US-centred flow that sends non-US volunteers to video calls (S18, S21).

**Before any award.** The three gates in section 10.2 must be ticked.

## 16. Proposed next steps

A sandbox pilot with synthetic data tests the workflow, not real-world accuracy.

| # | Step | Owner | Due | Result |
|---|---|---|---|---|
| 1 | Confirm countries, roles, volumes and budget | Maintainer and leadership | 2026-12-16 | Inputs for gates 1 and 2 |
| 2 | Legal and privacy sign-off (consent, retention, screening routes) | Legal and privacy owner | 2027-01-08 | Gate 3 ticked |
| 3 | Sandbox test of Didit and Veriff, test data only | Engineering | 2027-01-15 | BR-01, BR-05, BR-10, BR-11 checked |
| 4 | Pilot with 50 consenting volunteers (separately authorized) | Engineering and reviewers | 2027-02-26 | Measured O-1 to O-8 |
| 5 | Measure against the section 4 targets | Maintainer | 2027-03-05 | Go, switch to the runner-up, or stop |

## 17. Appendix

### 17.1 Source register

| ID | Source name | URL | Date checked | Used for |
|---|---|---|---|---|
| S1 | Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-02 | Requirements and rules |
| S2 | Stripe Identity product and pricing | https://stripe.com/identity | 2026-11-29 | $1.50, first 50 free, 100+ countries, live capture, no watchlist |
| S3 | Stripe Identity use cases | https://docs.stripe.com/identity/use-cases | 2026-11-29 | FCRA, under-16, Russia/China exclusions |
| S4 | Stripe Identity FAQ | https://support.stripe.com/questions/stripe-identity-faq | 2026-11-29 | Biometrics 1 year, other data 7 years |
| S5 | Stripe: before going live | https://docs.stripe.com/identity/before-going-live | 2026-11-29 | Non-biometric alternative, redaction |
| S6 | Stripe: handle verification outcomes | https://docs.stripe.com/identity/handle-verification-outcomes | 2026-12-02 | Webhook events |
| S7 | Stripe: review tools | https://docs.stripe.com/identity/review-tools | 2026-12-02 | Manual review, status override |
| S8 | Stripe API reference: Verification Sessions | https://docs.stripe.com/api/identity/verification_sessions | 2026-12-02 | Session API, code examples, test mode, most checks under 1 minute |
| S9 | Didit pricing | https://didit.me/pricing | 2026-11-29 | Prices, plans, credit, retention, 220+ countries, sandbox |
| S10 | Didit: new pricing November 2026 | https://didit.me/blog/new-pricing-november-2026/ | 2026-11-29 | 1 Nov 2026 change; credit expiry |
| S11 | Didit security and compliance | https://docs.didit.me/getting-started/security-compliance | 2026-11-29 | SOC 2, ISO 27001, iBeta, GDPR processor, EU residency |
| S12 | Didit product index | https://didit.me/llms.txt | 2026-11-29 | AML on 1,300+ lists |
| S13 | Didit: manual review | https://docs.didit.me/console/manual-review | 2026-12-02 | Review queue, approve/decline/resubmit, audit trail |
| S14 | Didit: manual review in KYC | https://didit.me/blog/manual-review-kyc-human-in-the-loop/ | 2026-12-02 | status.updated webhook, update-status API |
| S15 | Didit: identity verification cost comparison | https://didit.me/blog/identity-verification-cost-comparison-de/ | 2026-11-29 | SDK list |
| S16 | Didit company page | https://linkedin.com/company/diditprotocol | 2026-11-29 | Founded 2023 |
| S17 | ID.me: verifying with self-service (ID.me guide) | https://assets.system.tamus.edu/esi/sso/id-me/IAL2.Overview.SelfService.pdf | 2026-12-02 | Document upload, video selfie, IAL2 |
| S18 | VA.gov: verifying outside the US | https://www.va.gov/resources/how-can-i-verify-my-identity-on-vagov-if-i-live-outside-the-us/ | 2026-11-29 | Video call for non-US users |
| S19 | ID.me on AWS Marketplace (vendor listing) | https://aws.amazon.com/marketplace/pp/prodview-35b2ffl56ywso | 2026-12-02 | Three pathways, NIST IAL2/AAL2 |
| S20 | ID.me OIDC integration guide (Ory) | https://www.ory.com/docs/integrates-with/identity-verification/id-me | 2026-11-29 | OIDC, IAL2/AAL2 |
| S21 | ID.me pricing listing (G2) | https://www.g2.com/products/id-me/pricing | 2026-11-29 | No public price |
| S22 | Veriff self-serve plans | https://www.veriff.com/plans/self-serve | 2026-11-29 | Prices, minimum, AML add-on, retention, 230+ countries, sandbox |
| S23 | Veriff for developers | https://veriff.com/developers | 2026-12-02 | Verification flow, sessions API, decision webhook |
| S24 | Veriff help: how verification works | https://help.veriff.com/en/articles/10757605-how-the-verification-process-works-and-what-to-do-if-verification-is-rejected | 2026-12-02 | Human verification specialists |
| S25 | Sumsub pricing | https://sumsub.com/pricing2/ | 2026-11-29 | Basic/Compliance prices, minimums, trial |
| S26 | Sumsub: about user verification | https://docs.sumsub.com/docs/user-verification | 2026-12-02 | 14,000+ documents, 220+ countries, manual review routing |
| S27 | Sumsub products and ID verification | https://sumsub.com/products/ | 2026-12-02 | iBeta Level 1; SOC 2, ISO 27001 |
| S28 | Persona pricing | https://withpersona.com/pricing | 2026-11-29 | $250 a month, 12-month minimum, per successful verification |
| S29 | Persona plans overview | https://help.withpersona.com/articles/6oZbzp7jb7AWGClF5vpY3K/ | 2026-11-29 | 500 services, $1.50 per extra |
| S30 | Persona startup program | https://help.withpersona.com/articles/1XNnqukfZY9VamF2e7jkuJ/ | 2026-11-29 | 500 free services a month for one year |
| S31 | Persona: Watchlist Report | https://help.withpersona.com/articles/UQGaDEhkQ7TLAMJsjuXiX | 2026-12-02 | 200+ lists; not for employment eligibility |
| S32 | Persona: anti-money laundering | https://withpersona.com/use-case/compliance/anti-money-laundering | 2026-12-02 | IDs from 200+ countries |
| S33 | Checkr pricing | https://checkr.com/pricing | 2026-11-29 | US packages, county fee, pass-through fees |
| S34 | Checkr international pricing | https://checkr.com/pricing/international | 2026-11-29 | Per-country prices and turnaround, adverse media countries |
| S35 | Checkr international background checks | https://checkr.com/background-check/international-background-checks | 2026-11-29 | 200+ countries |
| S36 | Checkr international screening | https://checkr.com/legal/international | 2026-11-29 | Dashboard, no code |
| S37 | Checkr API documentation | https://docs.checkr.com/ | 2026-12-02 | API keys, webhooks, Clear/Consider, test environment |
| S38 | Certn help: international criminal checks | https://help.certn.co/hc/en-us/articles/11031454560787 | 2026-11-29 | Cost varies by country |
| S39 | Certn vendor profile (G2) | https://www.g2.com/products/certn | 2026-11-29 | 175 countries |
| S40 | GDPR Article 9 | https://gdpr-info.eu/art-9-gdpr/ | 2026-11-29 | Biometric data, explicit consent |
| S41 | GDPR Article 10 | https://legislation.gov.uk/eur/2016/679/article/10/2016-04-27 | 2026-11-29 | Criminal conviction data |
| S42 | ICO: criminal offence data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/ | 2026-11-29 | Conditions, registers |
| S43 | ICO: biometric data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/how-do-we-process-biometric-data-lawfully/ | 2026-11-29 | Explicit consent |
| S44 | Illinois BIPA 740 ILCS 14/15 | https://www.ilga.gov/Documents/legislation/ilcs/documents/074000140K15.htm | 2026-11-29 | Written release, retention schedule |
| S45 | GOV.UK: DBS check for employee or volunteer | https://www.gov.uk/dbs-check-applicant-criminal-record/get-a-standard-or-enhanced-dbs-check-for-an-employee-or-volunteer | 2026-11-29 | Prices, free for volunteers |
| S46 | GOV.UK: DBS process for volunteers | https://www.gov.uk/government/publications/dbs-check-application-process-for-volunteers | 2026-11-29 | Basic checks £21.50 |
| S47 | PIB: DPDP Rules 2025 notified | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf | 2026-11-29 | Rules notified, consent notice |
| S48 | AZB & Partners: DPDP framework (law firm summary) | https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/ | 2026-11-29 | Phase III from 13 May 2027 |
| S49 | FTC: 40 Years of Experience with the FCRA | https://www.ftc.gov/sites/default/files/documents/reports/40-years-experience-fair-credit-reporting-act-ftc-staff-report-summary-interpretations/110720fcrareport.pdf | 2026-11-29 | Volunteers and "employment purposes" |
| S50 | FTC: using consumer reports | https://ftc.gov/business-guidance/resources/using-consumer-reports-what-employers-need-know | 2026-11-29 | Disclosure, adverse action |
| S51 | Sumsub: how ID verification works | https://docs.sumsub.com/docs/how-id-verification-works | 2026-12-02 | WebSDK, MobileSDK or API upload |

### 17.2 Glossary

| Term | Meaning |
|---|---|
| IDV or KYC | Identity verification: checking a document is genuine and belongs to the person |
| Liveness | A check that a live person is present, not a photo, screen or mask |
| Face match | Comparing the selfie with the photo on the ID |
| AML, PEP | Anti-money-laundering screening; politically exposed person |
| Adverse media | News and public-source search; not the same as a criminal record |
| FCRA | US Fair Credit Reporting Act |
| DPA, DPIA | Data processing agreement; data protection impact assessment |
| Webhook | A message a provider sends to Saayam when a result is ready |
| Sandbox | A test environment with no real checks or charges |
| iBeta, ISO 30107-3 | Independent lab and standard for testing liveness against spoofing |
| DBS | UK Disclosure and Barring Service |
| IAL2 | NIST identity assurance level 2 |
