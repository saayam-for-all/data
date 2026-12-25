# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
| --- | --- |
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | #694 |
| Authors | Tanisha Mukherjee (tanishawdh) |
| Date | 2026-12-21 |
| Version | 1.2 |
| Status | Draft |
| Reviewers | Sahil/Sana/Monika |
| Scope of work done | Public information only; no accounts, vendor contact, real IDs or credentials. |



## 2. Executive summary (same as the separate Decision Brief)

Full BRD: BRD_Tanisha_Mukherjee_694_Revised.docx · Issue: #694

### Problem
Saayam must verify volunteer identity before promotion. The planned manual external process needs reliable document checks and separate lawful criminal screening.

### Recommendation
| Job | Recommended | Runner-up |
| --- | --- | --- |
| Identity: document, selfie, liveness | Didit | Stripe Identity (if permitted) |
| Criminal screening | Checkr for approved higher-risk roles where lawful | Authorized local screening |

No production approval until coverage, lawful routes, vendor use-case eligibility and privacy terms are confirmed.

### Estimated monthly cost (USD, US Basic benchmark)
| Applicants | Identity | Screening (10%) | Total |
| --- | --- | --- | --- |
| 100 | $33 | $299.90 | $332.90 |
| 500 | $165 | $1,499.50 | $1,664.50 |
| 1,000 | $330 | $2,999.00 | $3,329.00 |

Model: Didit $0.33 × applicants + Checkr US Basic $29.99 × 10% of applicants (S3, S8). 10% is a planning assumption, not policy. No credits, taxes, retries, country fees or staff time; actual screening costs vary by country.

### Top three risks
| Risk | Mitigation |
| --- | --- |
| Unavailable criminal records | Approved local route or defer |
| Sensitive data exposure | Minimize storage; approve retention |
| Screening costs exceed budget | Confirm country fees and spending cap |

### Decision needed from leadership
☐ Approve a sandbox-only pilot of Didit and Stripe (if permitted).

☐ Approve screening policy for higher-risk roles in legally cleared countries.

☐ Approve proposed $2,000/month ceiling at 500 applicants: $1,664.50 baseline + $335.50 contingency (20.2%); no spending authorized.

☐ Name the legal and privacy owner.

### Decision record
| Decision | Owner | Date | Notes |
| --- | --- | --- | --- |
| Pending | Leadership | Pending | Pilot and budget |
| Pending | Legal/privacy | Pending | Screening and retention |

What happens next: Volunteer Operations confirms countries, roles and volumes in week 1 after approval.


## 3. Business context and problem statement

Volunteer promotion requires confidence in identity and appropriate safeguarding. Access privileges after promotion remain unconfirmed.

Phase 1 is manual and externally delegated (S1, issue instructions). Actual volumes, reviewer time and storage are unknown.

Doing nothing risks impersonation, inconsistent decisions, extra review work and privacy exposure. No incident counts are available.


## 4. Objectives and success criteria

| # | Objective | Measure | Proposed target | Reason |
| --- | --- | --- | --- | --- |
| O-1 | Identity turnaround | Median upload to decision | 5 min | Reduce friction |
| O-2 | Exception turnaround | Flag resolution | 2 business days | Avoid delays |
| O-3 | Cost | Identity list cost per completed check | ≤ $1.50 | Affordability |
| O-4 | Coverage | Actual country/document mix | ≥95% | Inclusion |
| O-5 | Completion | First or assisted retry | ≥85% | Accessibility |
| O-6 | Human review | Flagged cases routed | 100% | Fairness |
| O-7 | Screening availability | Pilot roles/countries with lawful route | 100% | Safeguarding |
| O-8 | Privacy | Notice and consent recorded | 100% | Accountability |




## 5. Scope

| In scope | Out of scope |
| --- | --- |
| Government ID authenticity | Building/deploying integration |
| Selfie, liveness, face match | Changing promotion rules |
| Criminal and watchlist checks separately | Accounts or sales contact |
| Cost, coverage, privacy, integration | Legal advice or final approval |
| Synthetic pilot design | Real personal data |




## 6. Stakeholders and users

| Stakeholder | Role | Need |
| --- | --- | --- |
| Applicant | Completes capture and authorization | Accessible, clear process |
| Reviewer | Reviews flags and decides | Evidence and appeal route |
| Leadership | Vendor and budget | Cost and risk clarity |
| Engineering | Integration | Secure APIs and test access |
| Legal/privacy | Approves policy | Lawful processing and retention |




## 7. Current and target process

Current process (assumed): reviewer receives application; external provider performs checks; authorized Saayam reviewer decides.

Target process (Proposed):

```text
Application → notice/consent → country/role legality gate
  Not lawful → defer / approved alternative
  Lawful → hosted ID + selfie → identity result
    Failed/unclear → human review / retry
    Passed → required criminal screening?
      Yes → separate check → unavailable? → defer/alternative
      No → reviewer
  Reviewer → approve / defer / decline with reason
  → audit record → scheduled deletion
```

Records kept: applicant reference, session ID, check type, country, status, timestamps, decision, reason and retention deadline. No local raw IDs, biometrics or full reports by default.


## 8. Business requirements

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
| --- | --- | --- | --- | --- | --- |
| BR-01 | Must | Verify genuine government ID | Trust | Authenticity result and reason | Issue |
| BR-02 | Must | Screen criminal history and pending cases where lawful, separately | Safeguarding | Document scope, unavailable and pending-case limits | Issue |
| BR-03 | Must | Minimize total cost | Budget | Model 100/500/1000 and fees | Issue |
| BR-04 | Must | Support countries and documents | Inclusion | Validate ≥95% of actual mix | Issue |
| BR-05 | Must | API integration with Lambda, Gateway, Python, Postgres and web | Fit | Authenticated session and result flow | Issue |
| BR-06 | Should | Live capture, liveness and face match | Impersonation | Test synthetic spoof and mismatch routing | Issue |
| BR-07 | Must | Record notice and consent | Privacy | All cases have authorization record | Proposed |
| BR-08 | Must | Human review of failed/unclear/flagged results | Fairness | All flags routed | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Privacy | Approved retention and deletion test | Proposed |
| BR-10 | Must | Sandbox with test data | Safety | Synthetic success/failure tests | Proposed |
| BR-11 | Should | Authenticate results | Security | Reject invalid callbacks | Proposed |
| BR-12 | Should | Accessible mobile capture and assisted alternative | Inclusion | Test mobile and fallback | Proposed |
| BR-13 | Should | Audit every decision | Accountability | Reference, time and reason recorded | Proposed |
| BR-14 | Should | Separate watchlist outcomes | Accuracy | Never label AML as criminal clearance | Proposed |

A weighted score never overrides a Must.


## 9. Market overview and shortlist

Public vendor pricing, product and documentation references were used; no account or sales contact. Five identity providers and one complementary screening provider were retained.

| # | Provider | Job | Why shortlisted |
| --- | --- | --- | --- |
| 1 | Stripe Identity | Identity | Named; existing account |
| 2 | Didit | Identity/watchlist | Named; low price |
| 3 | ID.me | Identity | Named; document reach |
| 4 | Sumsub | Identity/watchlist | Compliance alternative |
| 5 | Veriff | Identity/watchlist | Competitive pricing |
| 6 | Checkr | Criminal screening | Separate criminal route |




## 10. Vendor evaluation

Bottom line (Judgment): Didit leads at 74/100; Stripe and Veriff tie at 70/100. Stripe is the conditional runner-up due to existing account and cost sensitivity, subject to use-case eligibility (S26). No identity provider establishes criminal-record coverage.

### 10.1 What each provider covers

| Provider | Document | Selfie/liveness | Watchlist | Criminal | Countries claimed |
| --- | --- | --- | --- | --- | --- |
| Stripe | Yes S2 | Yes S2 | No evidence S2 | No evidence S2 | 120+ S26 |
| Didit | Yes S3 | Yes S3 | Add-on S3 | No evidence S3 | 220+ S3 |
| ID.me | Partial S5 | Yes, video selfie S27 | No evidence S5 | No evidence S5 | 230+ S5 |
| Sumsub | Yes S6 | Yes S6 | Compliance plan S6 | No evidence S6 | Not confirmed S6 |
| Veriff | Yes S7 | Yes S7 | Add-on S7 | No evidence S7 | 230+ S7 |
| Checkr | Partial S8 | No evidence S8 | Yes S8 | Partial S8–S9 | 200+ screening S9 |

### 10.2 Scores (judgment)

0=no evidence; 3=adequate; 5=strong. Points = score × weight ÷ 5. Trust/safeguarding account for 50%, reach and cost 15% each, integration 10%, privacy and review 5% each. Scores are analyst judgments based on public documentation, not independent tests; hard gates still apply.

| Criterion | Weight | Stripe | Didit | ID.me | Sumsub | Veriff | Checkr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Document authenticity | 20 | 5 | 5 | 4 | 5 | 5 | 2 |
| Selfie, liveness, face match | 10 | 5 | 5 | 4 | 5 | 5 | 0 |
| Criminal screening | 20 | 0 | 0 | 0 | 0 | 0 | 4 |
| Country and document reach | 15 | 4 | 5 | 4 | 3 | 5 | 3 |
| Cost and price clarity | 15 | 4 | 5 | 1 | 3 | 4 | 3 |
| Integration | 10 | 4 | 4 | 2 | 3 | 3 | 3 |
| Privacy and security | 5 | 4 | 3 | 2 | 3 | 3 | 2 |
| Human review and exceptions | 5 | 4 | 3 | 4 | 3 | 4 | 3 |
| Total | 100 | 70 | 74 | 49 | 60 | 70 | 53 |
| Cost sensitivity | 100 | 73 | 79 | 44 | 61 | 72 | 53 |

Sensitivity: cost rises to 30; document, criminal and reach each fall by 5 points. Didit remains first; Stripe then Veriff follow. Checkr has a different job; its score is not a substitute for criminal-screening eligibility.

☐ Actual country/document support confirmed

☐ Lawful criminal screening confirmed

☐ Privacy, retention and deletion approved

### 10.3 Provider profiles

| Provider | 3 strengths | 3 limits | Surprise | Fit (judgment) |
| --- | --- | --- | --- | --- |
| Stripe | ID, selfie, redaction (S2, S11) | No criminal evidence; $1.50; restricted uses (S26) | 50 initial free (S2) | Conditional runner-up |
| Didit | ID, liveness, low cost (S3) | Credit eligibility; no criminal evidence; retention review | Free checks replaced by credit (S4, S25) | Preferred pilot |
| ID.me | Document reach, video selfie, video-call fallback (S5, S27–S28) | Price, partner access, retention unconfirmed | OIDC partner integration (S13) | Hold |
| Sumsub | ID, face match, AML (S6) | Minimum, no criminal evidence, privacy review | Basic minimum $149 (S6) | Alternative |
| Veriff | Hosted, liveness, specialist review (S7) | Minimum, deletion plan, no criminal evidence | API deletion Premium (S7) | Alternative |
| Checkr | Criminal, watchlist, international (S8) | Country fees, eligibility, adverse-media substitution | International service varies by country (S9) | Complementary |




## 11. Cost analysis

Bottom line (Estimate): $1,664.50/month at 500 applicants: $165 identity and $1,499.50 screening (50 × $29.99 US Basic benchmark). Public prices checked 2026-12-21. One completed identity check each; no taxes, retries, discounts, staff time or extra fees. Not an international quote.

### 11.1 Identity check: cost per month

| Provider/plan | Price | 100 | 500 | 1,000 | Catch |
| --- | --- | --- | --- | --- | --- |
| Didit Free | $0.33 S3 | $33 | $165 | $330 | Credit excluded |
| Stripe | $1.50 S2 | $150 | $750 | $1,500 | Initial 50 excluded |
| ID.me | Contact sales | Quote | Quote | Quote | Unknown |
| Sumsub Basic | $1.35 S6 | $149 | $675 | $1,350 | $149 minimum |
| Sumsub Compliance | $1.85 S6 | $299 | $925 | $1,850 | $299 minimum |
| Veriff Essential | $0.80 S7 | $80 | $400 | $800 | $49 minimum |
| Veriff Plus | $1.39 S7 | $139 | $695 | $1,390 | $99 minimum |

Estimate: max(monthly minimum, N × unit price). Eligible Didit Free work-email credit reduces totals by $10, excluded from baseline. Growth = $99 + max(0, N × $0.3168 − $115); Scale = $299 + max(0, N × $0.297 − $350). No stacking assumed. At 500 Growth is $142.40; at 1,000 Scale is $299. Credit-based terms replaced earlier free-check allowance on Nov 1 (S3–S4, S24–S25).

### 11.2 Criminal screening: cost per month (separate from identity)

| Provider/package | Price | Coverage | 100 | 500 | 1,000 |
| --- | --- | --- | --- | --- | --- |
| Checkr US Basic (benchmark) | $29.99+ S8 | Limited US search; not comprehensive | $2,999 | $14,995 | $29,990 |
| Checkr US Essential | $59.99+ S8 | County search included | $5,999 | $29,995 | $59,990 |
| UK Basic DBS | GBP 20 S10 | Eligible route; local currency | GBP 2,000 | GBP 10,000 | GBP 20,000 |
| Checkr international | From $32 S8–S9 | Country-specific criminal or adverse media | Quote | Quote | Quote |
| India / Canada / Australia / EU | Country quote | Local route and eligibility unconfirmed (S17, S21–S23) | Unknown | Unknown | Unknown |

Table models 100% screened at the US starting prices or UK Basic local fee. US Basic may miss county-level or pending cases; confirm scope. UK eligible Standard/Enhanced volunteer checks may waive the DBS fee; admin fees may apply (S10). No FX assumed. International $32 is an advertised starting price, not a universal criminal check; obtain quotes by country and role.

### 11.3 Total for the recommended option

| Scenario | 100 | 500 | 1,000 |
| --- | --- | --- | --- |
| Identity only | $33 | $165 | $330 |
| Identity + 10% screening | $332.90 | $1,664.50 | $3,329.00 |
| Identity + 100% screening | $3,032.00 | $15,160.00 | $30,320.00 |

Formula: N × $0.33 + N × screening share × $29.99. At 500, proposed ceiling = $2,000, leaving $335.50 (20.2% of baseline) for uncertainties; not a confirmed quote or guaranteed buffer. Escalate if actual fees exceed the ceiling; obtain country-specific quotes before spending.

### 11.4 What could raise the cost

Didit AML adds $0.20/check or $100 at 500 for the cited module (S24); not criminal screening. Veriff watchlist add-on is $0.64/check (S7). Checkr country/pass-through fees, extra checks, taxes, retention, integration and ID.me terms are not modeled. Estimate cost per verified volunteer once completion is measured.

### 11.5 For comparison: manual review

Estimate: 15 minutes × $20/hour = $5/applicant, $2,500 at 500. Not measured Saayam labor and not equivalent to specialized identity or criminal checks.


## 12. Integration and technical fit

Proposed architecture: web → API Gateway → Python Lambda → provider hosted capture; authenticated callback → Gateway/Lambda → queue → Postgres metadata → reviewer.

| Provider | Capture | API/SDK | Result delivery | Test | Fit | Effort |
| --- | --- | --- | --- | --- | --- | --- |
| Stripe | Hosted | Session API S11 | Signed webhook S29 | Test mode S34 | Existing account; use restrictions S26 | Low |
| Didit | Hosted/SDK | REST S12 | Signed callback S12 | Sandbox (limits apply) | Python REST | Low |
| ID.me | Hosted | OAuth/OIDC S13, S32 | Token/claims S33; confirm scope | Partner sandbox S13 | Partner approval TBD | High |
| Sumsub | Embedded | WebSDK/API S14 | Webhook; verify auth before launch | Sandbox S35 | Python REST | Medium |
| Veriff | Hosted/SDK | Session API S30 | Signed webhook S15 | Test integration S30 | Python REST | Medium |
| Checkr | Hosted invitation | REST S16 | Signed report webhook S31 | Staging S16 | Separate screening | Medium |

Technical entries reflect opened official developer docs (S11–S16, S29–S35), not tested integrations. Proposed controls: secrets manager, signature verification or authenticated server-side retrieval, idempotency, out-of-order reconciliation, separate test/live, no redirect-based approval, minimal status/session/time/reason storage. ID.me claims and Sumsub callback authentication require implementation validation.


## 13. Compliance, privacy and legal considerations

Counsel must approve purpose, lawful basis, role/country eligibility, retention and transfers before live processing. Missing records are not clean records; arrests, pending cases, adverse media and watchlists are not convictions. Not legal advice.

### 13.1 Rules and what Saayam must do

| Topic | Rule / evidence status | Action | Owner |
| --- | --- | --- | --- |
| Biometrics | GDPR Art 9 (S17) | Lawful basis; non-biometric alternative | Legal |
| EU/UK criminal records | GDPR Art 10 / ICO (S17–18) | Country-specific approval | Legal |
| US FCRA | FTC employment guidance (S19) | Confirm volunteer applicability | Legal |
| Illinois biometrics | BIPA duties summarized in 2019 court opinion (S20); verify current law | Assess written release and retention policy | Legal |
| UK DBS | Role eligibility and fees (S10) | Confirm appropriate level | Operations |
| India | Official PCC guide; volunteer eligibility unresolved (S21) | Local lawful route | Legal |
| Canada/Australia | Local screening eligibility (S22–S23) | Confirm approved route | Legal |
| Provider restrictions | Stripe excludes FCRA-covered eligibility uses; age/location restrictions (S26) | Confirm volunteer use before pilot; no use if prohibited | Procurement |
| Unavailable checks | Checkr may substitute media (S8) | Alternative or defer | Reviewer |

### 13.2 Proposed data policy

| Data | Saayam keeps? | Provider retention | Access | Delete after (proposed) |
| --- | --- | --- | --- | --- |
| Status/reason | Yes | Confirm | Reviewers | 12 months after closure |
| Session ID/time | Yes | Confirm | Reviewers | 12 months after closure |
| Consent | Yes | Confirm | Privacy owner | 12 months after closure |
| ID/selfie | No | Confirm shortest available | Provider | Request ≤30 days |
| Criminal report | No; status only | Confirm | Restricted reviewers | Request ≤30 days |

All periods are proposals subject to counsel, lawful holds and vendor capabilities.


## 14. Risks, assumptions, dependencies and constraints

| # | Risk | Likelihood | Impact | Mitigation | Owner |
| --- | --- | --- | --- | --- | --- |
| R-1 | Criminal records unavailable | High | High | Local route or defer | Legal |
| R-2 | Terms exclude use | Medium | High | Confirm eligibility | Procurement |
| R-3 | Screening exceeds budget | High | High | Country quotes and cap | Leadership |
| R-4 | False match | Medium | High | Human review and dispute | Operations |
| R-5 | Unsupported documents | Medium | High | Test actual mix | QA |
| R-6 | Prices change | Medium | Medium | Recheck before award | Procurement |
| R-7 | Sensitive data exposure | Medium | High | Minimize and restrict | Privacy |
| R-8 | Forged callbacks | Medium | High | Signature and reconciliation | Engineering |

Assumptions: 100/500/1,000 volumes; 10% screened using US Basic benchmark; 15-minute manual review; list prices. Dependencies: country mix, role policy, legal sign-off, budget and maintainer approval. Constraints: public information/synthetic tests only; no real IDs, credentials, accounts, sales contact or integration code.


## 15. Recommendation

| Job | Recommended | Runner-up | Why |
| --- | --- | --- | --- |
| Identity | Didit | Stripe (if permitted) | Low list cost and preliminary score |
| Criminal | Checkr where lawful | Authorized local route | Separate country-specific screening |

Choose Stripe only if Didit fails a gate and Stripe expressly allows the intended use (S26); otherwise evaluate Veriff. ID.me is on hold until partner access and price are known. Do not award until the gates in 10.2 and vendor eligibility are confirmed.


## 16. Proposed next steps

| # | Step | Owner | Due | Result |
| --- | --- | --- | --- | --- |
| 1 | Confirm countries, roles, volumes, budget | Operations | Week 1 | Approved requirements |
| 2 | Legal/privacy sign-off | Legal | Week 2 | Approved routes and terms |
| 3 | Synthetic sandbox Didit and eligible alternative | Engineering/QA | Week 3 | 30–50 scenarios; all critical tests pass |
| 4 | Pilot with 20 consenting volunteers | Operations | After separate approval | Measured outcomes |
| 5 | Measure section 4 targets | Leadership | After pilot | Go, switch or stop |

Sandbox tests workflow, not real-world accuracy. Proposed owners, dates relative to approval, and live pilot size are not approved. Open questions: actual country/document mix, role access, budget, volumes, frontend/mobile, Stripe eligibility, retention, appeals, unavailable screening, discounts and baseline metrics.


## 17. Appendix

### 17.1 Source register

Fact = supported public claim, not independent benchmark. Estimate = formula; Judgment = analyst score; Proposed = unapproved design. All listed sources were opened/read on 2026-12-21 (S1 via GitHub connector). Inaccessible URLs were replaced by accessible official references. Source review is not legal clearance, contract approval or proof of actual country coverage.

| ID | Source | URL | Date checked / status | Used for |
| --- | --- | --- | --- | --- |
| S1 | Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-21 opened | Issue instructions; read via GitHub |
| S2 | Stripe Identity | https://stripe.com/identity | 2026-12-21 opened | $1.50, initial 50 free; features |
| S3 | Didit cost explanation | https://didit.me/blog/didit-kyc-cost-per-verification/ | 2026-12-21 opened | Bundled price, reach, plan calculations |
| S4 | Didit pricing and credits | https://help.didit.me/billing-credits/how-pricing-and-credits-work | 2026-12-21 opened | Credit eligibility; prior allowance replaced |
| S5 | ID.me documents | https://help.id.me/hc/en-us/articles/4415460350871-Documents-you-need-to-verify-your-identity-with-IDMe | 2026-12-21 opened | Document coverage; not partner eligibility |
| S6 | Sumsub pricing | https://sumsub.com/pricing/ | 2026-12-21 opened | Minimums, ID checks, AML |
| S7 | Veriff pricing | https://www.veriff.com/pricing | 2026-12-21 opened | Minimums, reach, add-on, deletion |
| S8 | Checkr pricing | https://checkr.com/pricing | 2026-12-21 opened | US Basic $29.99; other starting prices |
| S9 | Checkr international screening | https://checkr.com/international-background-checks | 2026-12-21 opened | Country-dependent scope; fees vary |
| S10 | DBS volunteer guidance | https://www.gov.uk/government/publications/dbs-check-application-process-for-volunteers/disclosure-application-process-for-volunteers | 2026-12-21 opened | UK eligibility and fees |
| S11 | Stripe verification sessions | https://docs.stripe.com/identity/verification-sessions | 2026-12-21 opened | Session lifecycle and capture |
| S12 | Didit developers | https://didit.me/developers/ | 2026-12-21 opened | REST/SDK, callbacks, sandbox |
| S13 | ID.me OIDC configuration | https://docs.id.me/guides/open-id-connect/configuration | 2026-12-21 opened | Partner setup; sandbox/live |
| S14 | Sumsub WebSDK | https://developers.sumsub.com/web-sdk/index.html | 2026-12-21 opened | Capture integration and tokens |
| S15 | Veriff webhooks | https://devdocs.veriff.com/docs/webhooks-guide | 2026-12-21 opened | Webhook signing and results |
| S16 | Checkr quick start | https://docs.checkr.com/get-started/quick-start | 2026-12-21 opened | Staging, invitations, reports |
| S17 | EU GDPR official PDF | https://eur-lex.europa.eu/eli/reg/2016/679/2016-05-04/eng/pdf#page=11 | 2026-12-21 opened | Arts. 9 and 10; member-state conditions |
| S18 | ICO criminal data guidance | https://cy.ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/?q=official | 2026-12-21 opened | UK safeguards; guidance under review |
| S19 | FTC background checks | https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know | 2026-12-21 opened | Employment guidance; volunteer scope unresolved |
| S20 | Illinois appellate opinion (2019) | https://www.illinoiscourts.gov/Resources/ac4707f0-145e-4f73-b60a-6071b40278ca/1182645.pdf#page=3 | 2026-12-21 opened | Para. 11 summarizes BIPA; current statute to confirm |
| S21 | Passport India PCC guide | https://passportindia.gov.in/AppOnlineProject/pdf/HydPCC.pdf#page=1 | 2026-12-21 opened | PCC purposes; volunteer eligibility unresolved |
| S22 | RCMP vulnerable-sector checks | https://www.rcmp.ca/en/criminal-records/criminal-record-checks/vulnerable-sector-checks | 2026-12-21 opened | Role and organization eligibility |
| S23 | ACIC volunteer checks | https://www.acic.gov.au/national-police-checking-service/find-out-more-information/volunteer-checks | 2026-12-21 opened | Volunteer eligibility and reduced fee |
| S24 | Didit current pricing | https://didit.me/pricing/ | 2026-12-21 opened | Full check, AML, plans and credit |
| S25 | Didit November pricing update | https://didit.me/blog/new-pricing-november-2026/ | 2026-12-21 opened | Effective Nov 1; credit-based terms |
| S26 | Stripe permitted Identity uses | https://docs.stripe.com/identity/use-cases | 2026-12-21 opened | Restricted uses; 120+ document countries |
| S27 | ID.me video selfie | https://help.id.me/hc/en-us/articles/360061369314-How-to-take-an-IDMe-video-selfie | 2026-12-21 opened | Selfie/liveness workflow |
| S28 | ID.me extended video call | https://help.id.me/hc/en-us/articles/360052242853-Verifying-with-an-extended-video-call | 2026-12-21 opened | Human-assisted fallback |
| S29 | Stripe verification outcomes | https://docs.stripe.com/identity/handle-verification-outcomes | 2026-12-21 opened | Webhooks, outcome/error handling |
| S30 | Veriff integration setup | https://devdocs.veriff.com/docs/how-to-create-an-integration | 2026-12-21 opened | Hosted sessions; test/live |
| S31 | Checkr webhooks | https://docs.checkr.com/apis/webhooks | 2026-12-21 opened | Webhook signing and ordering |
| S32 | ID.me integration overview | https://docs.id.me/guides/overview | 2026-12-21 opened | Partner integration, OIDC/SDK |
| S33 | ID.me OIDC overview | https://docs.id.me/guides/oidc/overview | 2026-12-21 opened | OIDC claims and token handling |
| S34 | Stripe retrieve session | https://docs.stripe.com/api/identity/verification_sessions/retrieve?lang=java | 2026-12-21 opened | Test-mode session example; retrieval |
| S35 | Sumsub developer FAQ | https://developers.sumsub.com/faq/ | 2026-12-21 opened | Sandbox simulations, webhooks, production access |

### 17.2 Glossary

| Term | Meaning |
| --- | --- |
| IDV/KYC | Identity verification |
| Liveness | Detect live person rather than spoof |
| Face match | Compare selfie with ID portrait |
| AML/PEP | Anti-money laundering / politically exposed person |
| Adverse media | Public news search, not criminal record |
| FCRA | Fair Credit Reporting Act |
| DPA/DPIA | Data processing agreement / impact assessment |
| Webhook | Provider result notification |
| Sandbox | Test environment |

### 17.3 Supplementary pilot scenarios

| Test ID | Scenario | Expected outcome |
|---|---|---|
| IT-01 | Successful identity verification | Identity status is updated without automatically clearing criminal screening. |
| IT-02 | Invalid or inconclusive document | Applicant enters resubmission or authorized manual review. |
| IT-03 | Failed selfie or liveness check | Applicant is not automatically approved. |
| IT-04 | Duplicate webhook | Event is processed without duplicate decisions or records. |
| IT-05 | Invalid webhook signature | Request is rejected and a sanitized security event is recorded. |
| IT-06 | Out-of-order notification | Current decision is reconciled against authoritative provider state. |
| IT-07 | Provider timeout or temporary outage | Bounded retry or manual recovery is triggered. |
| IT-08 | Criminal screening unavailable in applicant country | Case is marked unavailable or incomplete, not clear. |
| IT-09 | Potential criminal or watchlist match | Case is routed to an authorized reviewer. |
| IT-10 | Applicant requests deletion | Approved retention and deletion workflow is followed. |
| IT-11 | Provider changes a previous decision | Applicant status is reassessed and an audit entry is created. |
| IT-12 | Missing webhook notification | Reconciliation detects the incomplete state. |
| IT-13 | International background screening order | Supported hosted invitation workflow is used. |
| IT-14 | Exhausted retry attempts | Event is routed to the dead-letter queue for investigation. |
| IT-15 | Unauthorized access to sensitive results | Access is denied and the attempted access is audited. |

| Test ID | Acceptance criterion |
|---|---|
| CS-01 | Each pilot country has an identified lawful screening method. |
| CS-02 | Each screening method has documented applicant and organizational eligibility requirements. |
| CS-03 | Fees and expected processing times are recorded separately for each country. |
| CS-04 | Criminal-record and pending-proceeding coverage limitations are documented. |
| CS-05 | Applicant authorization and information disclosure requirements are documented. |
| CS-06 | Unsupported countries have an approved exception or alternative screening process. |
| CS-07 | Volunteer-specific discounts are investigated where officially available. |
| CS-08 | Role-specific safeguarding checks are evaluated independently of general criminal screening. |

| ID | Acceptance criterion |
|---|---|
| PR-01 | Applicable provider agreements are reviewed and approved before production processing. |
| PR-02 | Each collected data category has a documented purpose and retention period. |
| PR-03 | Raw identity documents and biometric templates are not persisted in Saayam systems without explicit approval. |
| PR-04 | Unauthorized users cannot access sensitive verification information. |
| PR-05 | An authorized deletion request can be tracked through completion or a documented lawful exception. |
| PR-06 | Application and infrastructure logs exclude sensitive identity and criminal-record information. |
| PR-07 | Cross-border data transfers have documented legal safeguards. |
| PR-08 | Provider termination includes an approved data return and deletion procedure. |
| PR-09 | The applicant-facing notice accurately explains verification and screening purposes. |
| PR-10 | Security incidents have a documented escalation and notification procedure. |

These are proposed tests, not executed. Public source review is complete for the listed references; contractual terms, current legal applicability, account eligibility and technical/live validation remain outstanding.

### 17.4 Requirement traceability (desk-research assessment)

D = documented capability; P = partial or conditional; U = not established; S = Saayam-owned control, needs implementation. A documented claim does not mean a Must has passed. Sources for each provider are in sections 10, 12 and 17.1. Legal approval and actual use-case eligibility remain gates for all providers.

| Requirement | Stripe | Didit | ID.me | Sumsub | Veriff | Checkr |
| --- | --- | --- | --- | --- | --- | --- |
| BR-01 Government ID | D | D | P | D | D | P |
| BR-02 Criminal/pending cases | U | U | U | U | U | P |
| BR-03 Cost | D | D | U | D | D | P |
| BR-04 Actual country/doc mix | P | P | P | P | P | P |
| BR-05 API integration | D | D | P | D | D | D |
| BR-06 Face/liveness | D | D | P | D | D | U |
| BR-07 Notice/consent | S | S | S | S | S | S |
| BR-08 Human review | P | P | P | P | P | P |
| BR-09 Data minimization | P | P | P | P | P | P |
| BR-10 Sandbox | D | D | P | D | D | D |
| BR-11 Authenticated results | D | D | D | P | D | D |
| BR-12 Mobile/assistance | P | P | P | P | P | P |
| BR-13 Audit | S | S | S | S | S | S |
| BR-14 Watchlist separation | S | P/S | S | P/S | P/S | P/S |
