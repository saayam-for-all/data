# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
|---|---|
| Issue | #694 — Product analysis: Identity verification for volunteer onboarding |
| Author | Anvitha Sathenapally (GitHub: Anvitha1811) |
| Date | 2026-12-08 |
| Version | 0.5 |
| Status | Draft — stakeholder review; key public prices checked; other evidence pending |
| Reviewers | Sahil / Sana / Monika |
| Scope of work done | Public research only; no accounts, vendor contact, real IDs, personal data or credentials |

## 2. Executive summary (same as the separate Decision Brief)

**Problem.** Saayam needs to verify identity before promotion. Manual outsourced review is the initial model; its actual accuracy, workload and criminal coverage are unconfirmed.

**Recommendation (Judgment).** Evaluate Didit for identity, with Veriff as runner-up. Evaluate Checkr for separate lawful criminal screening, with Sterling as a conditional alternative. Proposed screening is limited to safeguarding-sensitive roles only if leadership approves a scope change; otherwise retain the original screening requirement. Do not approve production until actual country/document coverage, lawful screening and privacy terms are confirmed.

**Estimated monthly cost (USD; provisional rates)**

| Applicants | Identity | Screening (25%) | Total |
| --- | --- | --- | --- |
| 100 | $33 | $800+ | $833+ |
| 500 | $165 | $4,000+ | $4,165+ |
| 1000 | $330 | $8,000+ | $8,330+ |

Estimate: 25% screened is an illustrative assumption, not approved policy. Prices exclude taxes, retries and staff time; international screening may substitute adverse media, which is not criminal evidence.

**Top three risks.** Incomplete criminal records: hold and escalate. Excess cost: approve budget or revise scope. Biometric exposure: approve retention and access controls.

**Decision needed.** ☐ Approve synthetic-only Didit/Veriff pilot. ☐ Approve country/role screening policy. ☐ Consider $5,000 monthly planning ceiling at 500 applicants (Proposed, not a quote). ☐ Name legal/privacy owner.

**Decision record.** No decision recorded; owner and date pending leadership.

**Next step.** Product lead to confirm country mix, scope and budget within five business days of review (Proposed).

## 3. Business context and problem statement

**Why verification is needed.** Promotion may grant additional access or responsibilities; exact permissions require confirmation. Impersonation could undermine trust.

**How it works today.** The requested initial operating model is manual administration with outsourced verification. Actual current onboarding volumes, review times, fraud incidents and existing document-handling procedures have not been measured.

**Cost of doing nothing.** Without reliable verification, impersonation, inconsistent decisions, privacy exposure and volunteer safety risks remain. Internal visual review cannot reliably authenticate documents or establish criminal-record status.

## 4. Objectives and success criteria

All targets Proposed.

| ID | Objective | Measure | Target | Reason |
| --- | --- | --- | --- | --- |
| O-1 | Identity turnaround | Median automated decision | 5 min | Reduce friction |
| O-2 | Exceptions | Resolution time | 2 business days | Avoid delay |
| O-3 | Identity cost | List price per check | $1.50 or less | Affordability |
| O-4 | Coverage | Actual applicant country/document mix | 95% | Inclusion |
| O-5 | Completion | First attempt or assisted retry | 85% | Usability |
| O-6 | Human review | Flagged cases routed | 100% | Fairness |
| O-7 | Screening availability | Pilot roles/countries with lawful route | 100% | Safety |
| O-8 | Privacy | Notice and consent recorded | 100% | Accountability |

## 5. Scope

| In scope | Out of scope |
| --- | --- |
| Government ID authenticity; selfie/liveness/face match | Building or deploying integration |
| Separate criminal and watchlist screening | Promotion rules; final legal approval |
| Cost, coverage, privacy and integration fit | Vendor accounts, sales contact, real data |

## 6. Stakeholders and users

| Stakeholder | Needs |
|---|---|
| Volunteers | Accessible, understandable, secure verification and dispute channels |
| Volunteer operations | Clear statuses, exceptions, manageable workload |
| Product leadership | Trust, coverage, measurable outcomes |
| Finance | Predictable cost and budget approval |
| Engineering | Hosted workflow and future API compatibility |
| Privacy/legal | Lawful purpose, consent, minimization, retention, transfers and redress |
| Security | Least privilege, auditability, secure vendor handling |

## 7. Current and target process

Proposed records: applicant reference, session ID, check type, country, status, timestamps, reviewer decision and reason, retention deadline. No raw ID, biometric data or full criminal report.

Current process is not independently documented; validate with operations. The proposed target starts with manual vendor administration. Saayam retains decision responsibility.

**Proposed target flow:**

```mermaid
flowchart TD
 A[Notice and consent] --> B{Lawful country and role?}
 B -->|No| H[Hold and escalate]
 B -->|Yes| C[Hosted ID and selfie]
 C --> D{Identity confirmed?}
 D -->|No or unclear| E[Human review]
 D -->|Yes| F{Screening required?}
 E -->|Resolved| F
 E -->|Unresolved| H
 F -->|No| I[Saayam decision]
 F -->|Yes| G{Lawful screening available?}
 G -->|No| H
 G -->|Yes| J[Separate criminal check]
 J --> I
 H --> I
 I --> K[Record approve defer or decline; scheduled deletion]
```

Future architecture: web frontend requests a hosted session through API Gateway and Python Lambda; authenticated vendor callbacks update PostgreSQL with minimal status and reference metadata. Avoid raw IDs, biometric images and full reports in ordinary application storage. Verify signatures, handle retries idempotently and restrict reviewer access. No implementation is proposed in this issue.

## 8. Business requirements

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
| --- | --- | --- | --- | --- | --- |
| BR-01 | Must | Authenticate government ID | Core trust | Authenticity outcome and reason | Issue |
| BR-02 | Must | Criminal history and pending cases where lawful | Safeguarding | Country scope and unavailable status documented | Issue |
| BR-03 | Must | Low total cost | Budget | Approved full cost | Issue |
| BR-04 | Must | Country and document support | Inclusion | Country/document matrix covers 95% of mix | Issue |
| BR-05 | Must | API fit with Lambda, API Gateway, Python, Postgres and web | Platform fit | Documented future workflow | Issue |
| BR-06 | Should | Live camera, liveness and face match | Impersonation | Documented capture and synthetic outcomes | Issue |
| BR-07 | Must | Notice and consent | Privacy | Recorded before checks | Proposed |
| BR-08 | Must | Human review of failed or unclear results | Fairness | All flagged cases routed | Proposed |
| BR-09 | Must | Minimize, restrict and delete data | Privacy | Approved schedule and access controls | Proposed |
| BR-10 | Must | Sandbox test data | Safe testing | Synthetic outcomes only | Proposed |
| BR-11 | Should | Authenticate provider results | Security | Signature and replay controls mapped | Proposed |
| BR-12 | Should | Accessible mobile capture and assisted route | Inclusion | Assisted retry available | Proposed |
| BR-13 | Should | Audit decision | Accountability | Status, time and reason recorded | Proposed |
| BR-14 | Should | Watchlist distinct from criminal checks | Accuracy | No match treated as conviction | Proposed |
| BR-15 | Should | Turnaround | Usability | Measure Section 4 targets | Proposed |

## 9. Market overview and shortlist

Eight candidates selected for existing Stripe relationship, international identity capabilities, pricing visibility, or dedicated volunteer/criminal screening. Public documentation only; no vendor contact or account creation. Identity providers: Stripe Identity, Didit, ID.me, Sumsub, Veriff, Persona. Screening providers: Checkr and Sterling/First Advantage. Selection criteria: relevance to government ID or criminal screening, international applicability, public evidence, affordability and hosted or future API feasibility. Include Stripe, Didit and ID.me as requested; retain screening specialists because identity checks alone do not meet BR-02. Unknown pricing or eligibility is a research gap, not proof of unsuitability. This is not an exhaustive market survey. Source register in Section 17 contains preliminary research references requiring reopening before submission.

## 10. Vendor evaluation

Judgment: Didit leads the provisional ranking, followed by Veriff. Separate lawful criminal screening is needed.

All scores remain provisional analyst judgments, not verified performance. The pricing recheck supports retaining the existing cost scores; other scores are unchanged pending detailed evidence. A zero for unknown cost is a conservative scoring convention, not evidence of high price.

### 10.1 What each provider covers

| Provider | Document | Selfie/liveness | Watchlist | Criminal | Reach |
| --- | --- | --- | --- | --- | --- |
| Stripe | Yes (provisional) | Partial | No evidence | No evidence | Actual mix unconfirmed |
| Didit | Yes (provisional) | Yes (provisional) | Partial | No evidence | Actual mix unconfirmed |
| ID.me | Yes (provisional) | Yes (provisional) | No evidence | No evidence | Actual mix unconfirmed |
| Sumsub | Yes (provisional) | Yes (provisional) | Partial | No evidence | Actual mix unconfirmed |
| Veriff | Yes (provisional) | Yes (provisional) | Partial | No evidence | Actual mix unconfirmed |
| Persona | Yes (provisional) | Yes (provisional) | Partial | No evidence | Actual mix unconfirmed |
| Checkr | Partial | Partial | Partial | Partial | Actual mix unconfirmed |
| Sterling | No evidence | No evidence | Partial | Partial | Actual mix unconfirmed |

### 10.2 Scores (judgment)

| Criterion | Weight | Stripe | Didit | ID.me | Sumsub | Veriff | Persona | Checkr | Sterling |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Document | 20 | 5 | 5 | 5 | 5 | 5 | 5 | 3 | 0 |
| Biometrics | 10 | 3 | 5 | 5 | 5 | 5 | 5 | 3 | 0 |
| Criminal | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 4 |
| Reach | 15 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 2 |
| Cost | 15 | 4 | 5 | 0 | 3 | 4 | 2 | 1 | 0 |
| Integration | 10 | 5 | 4 | 3 | 4 | 4 | 4 | 4 | 2 |
| Privacy | 5 | 3 | 3 | 3 | 2 | 3 | 4 | 3 | 2 |
| Human review | 5 | 3 | 3 | 3 | 4 | 3 | 4 | 4 | 4 |
| Total | 100 | 63.0 | 71.0 | 54.0 | 65.0 | 68.0 | 64.0 | 61.0 | 32.0 |
| Cost sensitivity | 100 | 66.00 | 76.12 | 44.47 | 64.12 | 70.12 | 59.76 | 53.76 | 26.35 |

Formula: sum(score × weight / 5). Sensitivity sets cost to 30 and scales other weights by 70/85. Top three baseline: Didit, Veriff, Sumsub. Top three sensitivity: Didit, Veriff, Stripe. Gates (all pending): ☐ Actual country/document mix confirmed; ☐ lawful screening by country and role confirmed; ☐ privacy, retention and deletion terms approved.

### 10.3 Provider profiles

| Vendor | Strength / scoring rationale | Limitation / notable finding |
|---|---|---|
| Stripe [STR-02, STR-03, STR-04, STR-05, STR-07] | Hosted identity and API; account eligibility unconfirmed | Volunteer use eligibility and independent liveness need confirmation; criminal checks unestablished |
| Didit [DID-02, DID-03, DID-04, DID-05] | Low preliminary unit price, document and biometric checks | Published $10 monthly credit for eligible work-email registrations; criminal checks unestablished |
| ID.me [IDM-03, IDM-04, IDM-05, IDM-06, IDM-07, IDM-08] | Assisted and reusable identity | Pricing unknown; international workflows may impose extra steps |
| Sumsub [SUM-02, SUM-03, SUM-05, SUM-06, SUM-07, SUM-09] | Identity, AML and reviewer workflows | Monthly minimum; criminal watchlists not court searches |
| Veriff [VER-02, VER-03, VER-04, VER-05, VER-06] | Competitive identity pricing, human review on qualifying plans | Human review on Plus/Premium; API deletion on Premium; AML add-on $0.64 [VER-01]; retention terms pending |
| Persona [PER-02, PER-03] | Configurable workflows and privacy controls | Annual commitment and service-unit billing uncertainty |
| Checkr [CHK-02, CHK-03, CHK-04, CHK-05, CHK-06, CHK-07] | Dedicated criminal screening and US biometric capability | International adverse media may substitute for criminal search; high cost |
| Sterling [STE-01, STE-02, STE-03, STE-04] | Volunteer-specific screening and reusable reports | International volunteer pricing and parent API compatibility unknown |



## 11. Cost analysis

Estimate: at 500 applicants, $165 identity + $4,000 screening (25%) = $4,165 minimum illustrative monthly cost. One completed check per applicant; actual country mix unknown.

### 11.1 Identity check: cost per month

USD, preliminary research estimates, not quotations. Six provider pricing pages were checked on 2026-12-08; actual invoices, eligibility and other rates remain unconfirmed. Monthly minimum model: max(minimum, volume × unit rate), where applicable. Exclude taxes, retries, optional checks, setup, court fees and internal labor.

| Vendor/plan | Unit rate | Minimum/commitment | Trial/free notes | 100 | 500 | 1,000 |
|---|---:|---|---|---:|---:|---:|
| Stripe Identity [STR-01] | $1.50 | Unconfirmed | First 50 free, eligibility pending | $150 | $750 | $1,500 |
| Didit identity [DID-01] | $0.33 | $0/month | $10 monthly credit for eligible work-email sign-ups; not deducted | $33 | $165 | $330 |
| Didit identity + watchlist [DID-01] | $0.53 | Same assumption | Not criminal screening | $53 | $265 | $530 |
| ID.me [IDM-01] | Unknown | Contact sales | Unknown | Unknown | Unknown | Unknown |
| Sumsub Basic [SUM-01] | $1.35 | $149/mo | Trial conditional | $149 | $675 | $1,350 |
| Sumsub Compliance [SUM-01] | $1.85 | $299/mo | Trial conditional | $299 | $925 | $1,850 |
| Veriff Essential [VER-01] | $0.80 | $49/mo | Trial conditional | $80 | $400 | $800 |
| Veriff Plus [VER-01] | $1.39 | $99/mo | Trial conditional | $139 | $695 | $1,390 |
| Veriff Premium [VER-01] | $1.89 | $209/mo | Trial conditional | $209 | $945 | $1,890 |
| Persona Essential [PER-01] | Unknown | $250/mo starting; 12 months | Service-based allowance; eligibility pending | $250+ | $250+ | $250+ |

### 11.2 Criminal screening: cost per month

| Package | Rate | 100 | 500 | 1,000 |
| --- | --- | --- | --- | --- |
| Checkr US Basic [CHK-01] | $29.99 | $2,999 | $14,995 | $29,990 |
| Checkr International Basic [CHK-01] | $32+ | $3,200+ | $16,000+ | $32,000+ |
| Sterling illustration [STE-01] | $10 | $1,000 | $5,000 | $10,000 |

International Basic may substitute adverse media; pending-case coverage not established. Country-specific quotes pending.

### 11.3 Total for recommended option

| Scenario | 100 | 500 | 1,000 |
| --- | --- | --- | --- |
| Identity only | $33 | $165 | $330 |
| Identity + 25% screening | $833+ | $4,165+ | $8,330+ |
| Identity + 100% screening | $3,233+ | $16,165+ | $32,330+ |

Estimate: N × $0.33 + N × screening share × $32. Candidate sources DID-01, CHK-01.

### 11.4 What could raise the cost

 document retries, manual reviews, watchlist add-ons, monitoring, storage/deletion upgrades, SMS, court/repository fees, international surcharges, contract minimums, integration and dispute handling. Contact-sales items remain unresolved; no outreach authorized.


### 11.5 For comparison: manual review

Manual comparison (illustrative): 15 minutes per applicant at $20/hour = $5 economic labor cost per applicant. Didit at $0.33 plus 10% exceptions requiring 10 minutes at $20/hour = approximately $0.663 per applicant. At 500 applicants: $2,500 and 125 hours manual versus $331.67 and 8.33 exception hours vendor-assisted. Estimated difference $2,168.33, excluding routine review, administration, criminal screening and setup. This is an exception-only scenario, not a measured initial manual hosted workflow; routine case handling must be timed separately. Volunteer time may not be cash expenditure; verification quality is not equivalent. Validate assumptions with operations.

## 12. Integration and technical fit

| Vendor | Hosted / embedded / SDK | API / callbacks / sandbox | Effort and rationale |
|---|---|---|---|
| Stripe [STR-02, STR-03, STR-04, STR-05, STR-07] | Hosted, modal, mobile SDK | REST, webhooks, test mode | Low relative effort if existing account eligible |
| Didit [DID-02, DID-03, DID-04, DID-05] | Hosted/no-code, SDK | REST, webhooks, sandbox | Medium: new workflow and vendor |
| ID.me [IDM-03, IDM-04, IDM-05, IDM-06, IDM-07, IDM-08] | Hosted/pop-up, SDK unverified | REST/OIDC, callbacks, sandbox; full webhook scope unknown | Medium: token and policy configuration |
| Sumsub [SUM-02, SUM-03, SUM-05, SUM-06, SUM-07, SUM-09] | Hosted links, WebSDK, mobile SDK | REST, webhooks, sandbox | Medium: signed requests and workflow configuration |
| Veriff [VER-02, VER-03, VER-04, VER-05, VER-06] | Hosted, web/mobile SDK | REST, webhooks, test integration | Medium: session and decision mapping |
| Persona [PER-02, PER-03] | Hosted, iframe/modal, mobile SDK | REST, webhooks, sandbox; direct ID API tier-dependent | Medium: inquiry templates and plan constraints |
| Checkr [CHK-02, CHK-03, CHK-04, CHK-05, CHK-06, CHK-07] | Hosted candidate flow; US embedded options | REST, webhooks, staging access conditional | Medium hosted; high self-hosted compliance effort |
| Sterling [STE-01, STE-02, STE-03, STE-04] | Hosted volunteer portal; SDK unverified | Parent API/sandbox; volunteer callbacks unverified | High future integration uncertainty; manual phase simpler |

All REST-based integrations are conceptually compatible with Python Lambda/API Gateway and PostgreSQL status storage; no integration has been tested. Existing Stripe account is a potential advantage only for Stripe. Manual phase requires confirmation that authorized dashboard users can initiate hosted checks without engineering work. Sandbox simulations cannot prove real-world accuracy.

## 13. Compliance, privacy and legal considerations

Counsel must approve lawful processing, screening eligibility and retention before real applicants are processed. This is not legal advice.

### 13.1 Rules and what Saayam must do

Require lawful purpose and jurisdiction-specific legal basis before collecting IDs or criminal information. Consent alone may not authorize criminal-record processing (including GDPR Article 10 restrictions). Review US FCRA applicability, disclosures, authorization, dispute and adverse-action obligations with counsel. Provide biometric notice and applicable consent, accessible alternatives, data subject rights and cross-border safeguards. Do not equate arrests, pending cases, adverse media or watchlist matches with guilt. Do not infer a clean record from missing coverage.

Vendor due diligence (questions to confirm, not established contractual terms): Stripe use-case restrictions and retention; Didit plan-specific retention/deletion; ID.me wallet and biometric retention; Sumsub DPA and residency; Veriff archival retention and secondary use; Persona configured deletion and service tiers; Checkr report retention and consumer rights; Sterling volunteer-product DPA and international transfers. All require contractual confirmation. Public-policy due diligence should explicitly confirm controller/processor roles, biometric deletion triggers, archival retention, secondary use, subprocessors, residency and applicant dispute rights. Do not assume deletion on account closure or a universal retention period. Candidate privacy references: IDM-09, IDM-10, VER-07, VER-08, VER-09, PER-03; other vendor-specific retention and transfer evidence remains outstanding. Store minimum necessary status metadata, enforce role-based access, encryption and audit logs; define deletion and incident response procedures before production.

| Issue | Candidate legal source | Action / owner |
|---|---|---|
| EU biometric processing | GDPR Art. 9 (LEG-01) | Confirm lawful basis / privacy counsel |
| EU criminal records | GDPR Art. 10 (LEG-01) | Confirm national authorization / counsel |
| UK criminal records | UK DPA 2018 (LEG-03) | Confirm applicable condition / counsel |
| US consumer reports | FTC guidance (LEG-02) | Determine volunteer applicability / counsel |
| Illinois biometrics | BIPA (LEG-04) | Confirm notice, consent and retention / counsel |
| Unavailable screening | Proposed policy | Defer and escalate; no clean-record inference / operations |

### 13.2 Proposed data policy

| Data | Saayam keeps | Provider retention | Access | Proposed deletion |
| --- | --- | --- | --- | --- |
| Status/reason | Yes | Confirm | Reviewers | 12 months after closure |
| Session ID/timestamps | Yes | Confirm | Reviewers | 12 months |
| Consent | Yes | Confirm | Privacy owner | 12 months subject to law |
| ID/selfie | No | Confirm | Provider | Request within 30 days |
| Criminal report | Status only | Confirm | Restricted reviewers | Jurisdiction-specific |

## 14. Risks, assumptions, dependencies and constraints

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Unavailable criminal records | High | High | Country matrix; defer | Legal |
| R2 | Provider terms exclude use | Medium | High | Confirm eligibility | Product/legal |
| R3 | Cost exceeds budget | High | High | Approve budget or scope | Finance |
| R4 | False match | Medium | High | Human review and dispute | Operations |
| R5 | Unsupported documents | Medium | High | Assisted alternative | Operations |
| R6 | Prices/free tiers change | Medium | Medium | Recheck rates | Finance |
| R7 | Sensitive data exposure | Medium | High | Minimize and restrict | Privacy |
| R8 | Webhook failure | Medium | Medium | Authenticate and reconcile | Engineering |
| R9 | Deadline passed | High | High | Confirm extension | Issue owner |

Assumptions: proposed volumes 100/500/1,000, USD, manual labor assumptions in Section 11, existing Stripe account. Dependencies: country mix, legal approval, finance budget, vendor eligibility, privacy agreement, authorized pilot. Constraints: no real personal data, accounts, credentials, sales contact or implementation under this issue. Original deadline November 22, 2026 has passed; extension unconfirmed.

## 15. Recommendation

Evaluate Didit + Checkr first as a provisional cost-based preference over Veriff + Checkr ($235 lower estimated identity cost at 500 applicants), conditional on lawful coverage and approved budget. Runner-up Veriff + Checkr if plan-specific operational benefits justify cost. Consider Stripe + Checkr if existing-account eligibility and reduced effort outweigh price; Didit + Sterling if equivalent country-level screening and pricing are confirmed; Checkr alone for eligible US workflows if consolidated pricing is acceptable. No production selection is justified yet. The $10 combined target is not demonstrated. Leadership must approve any scope or budget change.

## 16. Proposed next steps

First validate sources, country distribution, legal authority, vendor eligibility, contract and budget. Obtain separate authorization before any account or real-data activity. Proposed initial pilot: 20–30 synthetic scenarios, including supported/unsupported documents, failure, abandonment, disputed match, unavailable criminal screening, consent and deletion. Measure simulated workflow completion, status correctness and exception routing; require 100% correct audit and consent handling. Simulate criminal screening outcomes locally or through authorized test fixtures; do not order real criminal searches. Synthetic tests cannot measure actual fraud accuracy, criminal-source completeness or real turnaround. A later separately authorized real-world pilot should measure Section 4 targets and actual costs. Product, operations, privacy/legal and finance jointly decide go/no-go; mandatory gaps block rollout.

| Owner | Proposed due | Result |
|---|---|---|
| Product / operations | 5 business days after review | Country, role, volume and budget inputs |
| Legal / privacy | Before pilot authorization | Lawful routes and data policy |
| Engineering | After authorization | Synthetic sandbox results for preferred and runner-up |
| Product / operations | After separate real-pilot approval | Measured objectives and costs |
| Leadership | After pilot review | Go, switch or stop decision |

## 17. Appendix

### 17.1 Source register

Public pricing evidence checked on 2026-12-08 is summarized below. Other references are candidate sources, not independently confirmed in this revision. No accounts or live checks were used.

| Source ID | Date checked | Supported finding | Used in |
|---|---|---|---|
| STR-01 | 2026-12-08 | $1.50 completed document and selfie check; introductory 50 free | 10, 11 |
| DID-01 | 2026-12-08 | $0.33 full session; $0.20 watchlist; sandbox and webhooks advertised | 10, 11, 12 |
| SUM-01 | 2026-12-08 | Basic $1.35 / $149 minimum; Compliance $1.85 / $299 minimum | 10, 11 |
| VER-01 | 2026-12-08 | $0.80 / $1.39 / $1.89; human review Plus and Premium; API deletion Premium; AML add-on $0.64 | 10, 11, 13 |
| PER-01 | 2026-12-08 | Starting $250 monthly, 12-month minimum; unit cost unknown | 10, 11 |
| CHK-01 | 2026-12-08 | US $29.99 / $59.99 / $94.99; international from $32, criminal OR adverse media | 10, 11 |
| CHK-10 | 2026-12-08 | Country fees affect final international price | 11 |

| ID | Official reference |
|---|---|
| STR-01 | https://stripe.com/identity |
| STR-02 | https://docs.stripe.com/identity |
| STR-03 | https://docs.stripe.com/identity/verification-checks?type=document |
| STR-04 | https://docs.stripe.com/identity/verification-checks?type=selfie |
| STR-05 | https://docs.stripe.com/identity/use-cases |
| STR-06 | https://docs.stripe.com/identity/verify-identity-documents |
| STR-07 | https://docs.stripe.com/identity/handle-verification-outcomes |
| DID-01 | https://didit.me/pricing/ |
| DID-02 | https://didit.me/supported-documents/ |
| DID-03 | https://didit.me/solutions/full-kyc-onboarding/ |
| DID-04 | https://docs.didit.me/core-technology/aml-screening/warnings-aml-screening |
| DID-05 | https://docs.didit.me/core-technology/reusable-kyc/overview |
| IDM-01 | https://www.id.me/business/identity-verification |
| IDM-02 | https://www.id.me/platform/identity-proofing |
| IDM-03 | https://docs.id.me/guides/learn-more/supported-legal-ids |
| IDM-04 | https://help.id.me/hc/en-us/articles/26952364097559-Verify-with-IDMe-using-a-non-U-S-passport |
| IDM-05 | https://docs.id.me/guides/oidc/overview |
| IDM-06 | https://docs.id.me/guides/open-id-connect/integration |
| IDM-07 | https://docs.id.me/apis/services-api/documents |
| IDM-08 | https://docs.id.me/integrations/deploy-and-monitor/launching-in-production |
| IDM-09 | https://www.id.me/legal/biometric |
| IDM-10 | https://www.id.me/legal/privacy |
| SUM-01 | https://sumsub.com/pricing/ |
| SUM-02 | https://docs.sumsub.com/docs/supported-documents-and-countries |
| SUM-03 | https://docs.sumsub.com/docs/conduct-id-verification |
| SUM-04 | https://docs.sumsub.com/docs/user-verification-check-results |
| SUM-05 | https://docs.sumsub.com/reference/about-sumsub-api |
| SUM-06 | https://docs.sumsub.com/docs/user-verification-webhooks |
| SUM-07 | https://docs.sumsub.com/docs/test-in-sandbox |
| SUM-08 | https://docs.sumsub.com/docs/self-service |
| SUM-09 | https://docs.sumsub.com/docs/verification-links |
| VER-01 | https://www.veriff.com/pricing |
| VER-02 | https://www.veriff.com/plans/self-serve |
| VER-03 | https://www.veriff.com/supported-countries |
| VER-04 | https://devdocs.veriff.com/docs |
| VER-05 | https://devdocs.veriff.com/docs/decision-webhook |
| VER-06 | https://devdocs.veriff.com/docs/how-to-create-an-integration |
| VER-07 | https://www.veriff.com/privacy-notice |
| VER-08 | https://www.veriff.com/data-retention/ver-vdr-2301 |
| VER-09 | https://www.veriff.com/data-processing-addendum/ver-dpa-2304 |
| PER-01 | https://withpersona.com/pricing |
| PER-02 | https://docs.withpersona.com/ (documentation entry point; exact pages pending) |
| PER-03 | https://withpersona.com/ (privacy/security and product references pending) |
| CHK-01 | https://checkr.com/pricing |
| CHK-02 | https://checkr.com/background-check/criminal-background-checks |
| CHK-03 | https://checkr.com/use-cases/volunteers |
| CHK-04 | https://checkr.com/background-check/identity-verification |
| CHK-05 | https://docs.checkr.com/apis/openapi |
| CHK-06 | https://docs.checkr.com/apis/webhooks |
| CHK-07 | https://docs.checkr.com/partners/requesting-background-checks |
| CHK-08 | https://docs-classic.checkr.com/ |
| CHK-10 | https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees |
| STE-01 | https://www.sterlingvolunteers.com/about/faqs/ |
| STE-02 | https://app.sterlingvolunteers.com/en/signup/onboarding/ |
| STE-03 | https://www.sterlingcheck.com/services/api/ |
| STE-04 | https://www.sterlingvolunteers.com/volunteers/ |
| STE-05 | https://www.sterlingvolunteers.com/resources/galaxy-digital-faqs/ |

Additional legal references for review: [GDPR Articles 9 and 10](https://eur-lex.europa.eu/eli/reg/2016/679/) and [FTC background-check guidance](https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know). These are candidate legal references, not legal approval.

### 17.2 Glossary

 BRD — Business Requirements Document; IDV — identity verification; liveness — evidence of a live person rather than a replay or presentation attack; AML — anti-money laundering; PEP — politically exposed person; FCRA — Fair Credit Reporting Act; GDPR — General Data Protection Regulation; DPA — data processing agreement; SDK — software development kit; API — application programming interface; webhook — event callback; sandbox — isolated test environment; adverse media — potentially relevant public reporting, not proof of criminal conduct.

### 17.3 Open questions

- What are actual applicant volumes, country distribution, document types and current review times?
- What is the approved budget and who funds checks?
- Which jurisdictions permit volunteer criminal and pending-case screening, and which sources are available?
- What eligibility policy and dispute process apply to unavailable or contested records?
- Does Stripe permit this volunteer use case? Do other vendors accept Saayam's organization and countries?
- Which plans include hosted manual initiation, biometric checks, deletion and review tools?
- What are contractual retention, residency, subprocessors, transfer and secondary-use terms?
- What are actual per-applicant costs including retries and court fees?
- Who approves the pilot and revised issue deadline?


Additional candidate legal sources (access dates pending): LEG-01 https://eur-lex.europa.eu/eli/reg/2016/679/ ; LEG-02 https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know ; LEG-03 https://www.legislation.gov.uk/ukpga/2018/12/contents ; LEG-04 https://www.ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004 .
