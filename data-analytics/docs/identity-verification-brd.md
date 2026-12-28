# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
|---|---|
| Issue | #694 — Product analysis: Identity verification for volunteer onboarding |
| Author | Anvitha Sathenapally (GitHub: Anvitha1811) |
| Date | 2026-12-27 |
| Version | 0.6 |
| Status | Draft — revised after reviewer feedback; dated public-source audit completed; contractual and pilot validation pending |
| Reviewers | Sahil / Sana / Monika |
| Scope of work done | Public research only; no accounts, vendor contact, real IDs, personal data or credentials |

## 2. Executive summary (same as the separate Decision Brief)

**Problem.** Saayam must verify volunteer identity before promotion. Manual outsourced review is the initial model; actual accuracy, workload and criminal-record coverage are unconfirmed.

**Recommendation.** Select Didit for identity verification and Checkr for separate criminal screening as the preferred combination for a synthetic-only pilot. Use Veriff as the identity backup and Sterling as a screening alternative if equivalent coverage and pricing are confirmed. Production requires approval of provider eligibility, country/document coverage, lawful screening and privacy terms.

**Estimated monthly vendor cost (USD; public list-price benchmark)**

| Applicants | Didit identity | Checkr screening (10%) | Total |
| --- | ---: | ---: | ---: |
| 100 | $33.00 | $299.90 | $332.90 |
| 500 | $165.00 | $1,499.50 | $1,664.50 |
| 1,000 | $330.00 | $2,999.00 | $3,329.00 |

Assumptions: $0.33 per identity check and $29.99 per Checkr US Basic report [DID-01, CHK-01]. The 10% share is a planning assumption, not approved policy. Screen only safeguarding-sensitive roles if leadership approves that change. Until then, screen every applicant required under the original policy where lawful; hold and escalate if screening is unavailable. US Basic excludes county searches; international packages and pending-case availability vary. Taxes, add-ons, retries and staff time are excluded.

**Top three risks.** Incomplete criminal records: hold and escalate. Excess cost: obtain budget approval or revise scope through leadership. Biometric exposure: approve retention and access controls.

**Decision needed.** Approve the synthetic-only Didit + Checkr pilot, confirm the country/role screening policy, name the legal/privacy owner, and consider a **$2,000 monthly vendor planning ceiling at 500 applicants**. The ceiling is the $1,664.50 benchmark plus $335.50 (~20.2%) contingency, not a quote or approved budget. If 100% must be screened, the US Basic benchmark rises to $15,160; seek a separate budget before rollout.

**Decision record.** No decision recorded; owner and date pending leadership.

**Next step.** Product lead to confirm country mix, scope and budget within five business days of review (proposed).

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

Eight candidates selected for existing Stripe relationship, international identity capabilities, pricing visibility, or dedicated volunteer/criminal screening. Public documentation only; no vendor contact or account creation. Identity providers: Stripe Identity, Didit, ID.me, Sumsub, Veriff, Persona. Screening providers: Checkr and Sterling/First Advantage. Selection criteria: relevance to government ID or criminal screening, international applicability, public evidence, affordability and hosted or future API feasibility. Include Stripe, Didit and ID.me as requested; retain screening specialists because identity checks alone do not meet BR-02. Unknown pricing or eligibility is a research gap, not proof of unsuitability. This is not an exhaustive market survey. Section 17 records each public source checked on 2026-12-27, its supported finding, and any access limitations or replacement references.

## 10. Vendor evaluation

Judgment: Didit leads the provisional ranking, followed by Veriff. Separate lawful criminal screening is needed.

All scores remain provisional analyst judgments, not verified performance. The public-source recheck supports retaining the provisional scores; actual outcomes, applicant coverage, contract eligibility and integration effort remain untested. A zero for unknown cost is a conservative scoring convention, not evidence of high price.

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
| Didit [DID-01, DID-02, DID-03, DID-04, DID-05] | Low public unit price, document and biometric checks | Eligible work-email registrations may receive monthly credit; criminal checks unestablished |
| ID.me [IDM-03, IDM-04, IDM-05, IDM-06, IDM-07, IDM-08] | Assisted and reusable identity | Pricing unknown; international workflows may impose extra steps |
| Sumsub [SUM-01, SUM-03, SUM-04, SUM-05, SUM-06, SUM-07, SUM-09] | Identity, AML and reviewer workflows | Monthly minimum; criminal watchlists not court searches |
| Veriff [VER-02, VER-03, VER-04, VER-05, VER-06] | Competitive identity pricing, human review on qualifying plans | Human review on Plus/Premium; API deletion on Premium; AML add-on $0.64 [VER-01]; retention terms pending |
| Persona [PER-02, PER-03, PER-04, PER-05, PER-06] | Configurable workflows and privacy controls | Annual commitment and service-unit billing uncertainty |
| Checkr [CHK-02, CHK-03, CHK-04, CHK-05, CHK-06, CHK-07] | Dedicated criminal screening and US biometric capability | US Basic excludes county searches; international adverse media may substitute for criminal search |
| Sterling [STE-01, STE-03, STE-04, STE-05] | Volunteer-specific screening and reusable reports | International volunteer pricing and parent API compatibility unknown |



## 11. Cost analysis

Benchmark: at 500 applicants, $165.00 identity + $1,499.50 screening (10%) = $1,664.50 monthly. One completed identity check per applicant; one Checkr US Basic report per screened applicant. The actual country mix and package requirements are unknown.

### 11.1 Identity check: cost per month

USD, preliminary research estimates, not quotations. Public provider pricing pages were rechecked on 2026-12-27; actual invoices, eligibility and other rates remain unconfirmed. Monthly minimum model: max(minimum, volume × unit rate), where applicable. Exclude taxes, retries, optional checks, setup, court fees and internal labor.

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
| Sterling [STE-01, STE-05] | Quote required | Unknown | Unknown | Unknown |

These rows assume all applicants receive a report; Section 11.3 applies the 10% planning share. US Basic includes SSN trace, sex-offender search, global watchlist and national criminal search; county searches and other add-ons cost extra. International Basic starts at $32 and can substitute adverse media; pending-case coverage is not established [CHK-01, CHK-02, CHK-11]. Sterling advertises variable volunteer packages, but comparable scope and pricing are not established, so no Sterling unit price is assumed. Country-specific quotes remain pending.

### 11.3 Total for recommended option

| Scenario | 100 | 500 | 1,000 |
| --- | ---: | ---: | ---: |
| Identity only | $33.00 | $165.00 | $330.00 |
| Identity + 10% screening | $332.90 | $1,664.50 | $3,329.00 |
| Identity + 100% screening | $3,032.00 | $15,160.00 | $30,320.00 |

Formula: N × $0.33 + N × screening share × $29.99 [DID-01, CHK-01]. The US Basic rate is a shared comparison benchmark, not a worldwide quote or evidence that Basic meets every required criminal check.

**Proposed ceiling at 500 applicants:** $2,000/month in vendor charges = $1,664.50 benchmark + $335.50 contingency (~20.2%). The buffer may cover limited variation, not all add-ons, taxes, international costs or staffing. Finance must approve the ceiling and reforecast the actual country/package mix. If leadership does not approve screening only safeguarding-sensitive roles, the original requirement remains: screen every applicant required under the existing policy where lawful; defer and escalate unavailable checks. At 100% the benchmark is $15,160/month; a separate budget is required. Do not reduce mandatory screening to meet the ceiling.

### 11.4 What could raise the cost

 document retries, manual reviews, watchlist add-ons, monitoring, storage/deletion upgrades, SMS, court/repository fees, international surcharges, contract minimums, integration and dispute handling. Contact-sales items remain unresolved; no outreach authorized.


### 11.5 For comparison: manual review

Manual comparison (illustrative): 15 minutes per applicant at $20/hour = $5 economic labor cost per applicant. Didit at $0.33 plus 10% exceptions requiring 10 minutes at $20/hour = approximately $0.663 per applicant. At 500 applicants: $2,500 and 125 hours manual versus $331.67 and 8.33 exception hours vendor-assisted. Estimated difference $2,168.33, excluding routine review, administration, criminal screening and setup. This is an exception-only scenario, not a measured initial manual hosted workflow; routine case handling must be timed separately. Volunteer time may not be cash expenditure; verification quality is not equivalent. Validate assumptions with operations.

## 12. Integration and technical fit

| Vendor | Hosted / embedded / SDK | API / callbacks / sandbox | Effort and rationale |
|---|---|---|---|
| Stripe [STR-02, STR-03, STR-04, STR-05, STR-07] | Hosted, modal, mobile SDK | REST, webhooks, test mode | Low relative effort if existing account eligible |
| Didit [DID-02, DID-03, DID-04, DID-05] | Hosted/no-code; SDK availability by plan to confirm | API and webhooks advertised; sandbox access to confirm | Medium: new workflow and vendor |
| ID.me [IDM-03, IDM-04, IDM-05, IDM-06, IDM-07, IDM-08] | Hosted/pop-up, SDK unverified | REST/OIDC, callbacks, sandbox; full webhook scope unknown | Medium: token and policy configuration |
| Sumsub [SUM-01, SUM-03, SUM-04, SUM-05, SUM-06, SUM-07, SUM-09] | Hosted links, WebSDK, mobile SDK | REST, webhooks, sandbox | Medium: signed requests and workflow configuration |
| Veriff [VER-02, VER-03, VER-04, VER-05, VER-06] | Hosted, web/mobile SDK | REST, webhooks, test integration | Medium: session and decision mapping |
| Persona [PER-02, PER-03, PER-04, PER-05, PER-06] | Hosted, iframe/modal, mobile SDK | REST and webhooks; integration testing documented; direct ID API and sandbox access by plan to confirm | Medium: inquiry templates and plan constraints |
| Checkr [CHK-02, CHK-03, CHK-04, CHK-05, CHK-06, CHK-07] | Hosted candidate flow; US embedded options | REST, webhooks, staging access conditional | Medium hosted; high self-hosted compliance effort |
| Sterling [STE-01, STE-03, STE-04, STE-05] | Hosted volunteer portal; SDK unverified | First Advantage API/sandbox advertised; volunteer product callbacks unverified | High future integration uncertainty; manual phase simpler |

All REST-based integrations are conceptually compatible with Python Lambda/API Gateway and PostgreSQL status storage; no integration has been tested. Existing Stripe account is a potential advantage only for Stripe. Manual phase requires confirmation that authorized dashboard users can initiate hosted checks without engineering work. Sandbox simulations cannot prove real-world accuracy.

## 13. Compliance, privacy and legal considerations

Counsel must approve lawful processing, screening eligibility and retention before real applicants are processed. This is not legal advice.

### 13.1 Rules and what Saayam must do

Require lawful purpose and jurisdiction-specific legal basis before collecting IDs or criminal information. Consent alone may not authorize criminal-record processing (including GDPR Article 10 restrictions). Review US FCRA applicability, disclosures, authorization, dispute and adverse-action obligations with counsel. Provide biometric notice and applicable consent, accessible alternatives, data subject rights and cross-border safeguards. Do not equate arrests, pending cases, adverse media or watchlist matches with guilt. Do not infer a clean record from missing coverage.

Vendor due diligence (questions to confirm, not established contractual terms): Stripe use-case restrictions and retention; Didit plan-specific retention/deletion; ID.me wallet and biometric retention; Sumsub DPA and residency; Veriff archival retention and secondary use; Persona configured deletion and service tiers; Checkr report retention and consumer rights; Sterling volunteer-product DPA and international transfers. All require contractual confirmation. Public-policy due diligence should explicitly confirm controller/processor roles, biometric deletion triggers, archival retention, secondary use, subprocessors, residency and applicant dispute rights. Do not assume deletion on account closure or a universal retention period. Public privacy references: IDM-09, IDM-10, VER-07, VER-08, VER-09 and PER-05. Public policies do not establish Saayam-specific terms; other vendor retention and transfer evidence remains outstanding. Store minimum necessary status metadata, enforce role-based access, encryption and audit logs; define deletion and incident response procedures before production.

| Issue | Public legal source | Action / owner |
|---|---|---|
| EU biometric processing | GDPR Art. 9 (LEG-05) | Confirm lawful basis / privacy counsel |
| EU criminal records | GDPR Art. 10 (LEG-05) | Confirm national authorization / counsel |
| UK criminal records | UK DPA 2018 (LEG-03) | Confirm applicable condition / counsel |
| US consumer reports | FTC guidance (LEG-02) | Determine volunteer applicability / counsel |
| Illinois biometrics | BIPA (LEG-06; direct access limited) | Confirm notice, consent and retention / counsel |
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

Select Didit + Checkr as the preferred combination for a synthetic-only pilot, subject to leadership authorization. At 500 applicants, Didit identity pricing (one $0.33 check per applicant) costs $235 less than Veriff Essential at $0.80 per check; both would use the same separate Checkr screening assumption. Veriff is the identity backup if plan-specific review, privacy or coverage needs outweigh that price difference. Sterling is the screening alternative only after equivalent country-specific scope and a comparable quote are confirmed. Stripe + Checkr remains an option if account eligibility and reduced effort justify its cost.

The recommendation is for a pilot, not a production purchase. Checkr US Basic is the common cost benchmark, not a guarantee of complete criminal or pending-case coverage. Confirm the lawful report package for each country and role. Only leadership may narrow screening to safeguarding-sensitive roles; until then retain the original requirement for all applicants covered under current policy, hold and escalate unavailable checks, and secure an appropriate budget. Section 11.3 explains the proposed $2,000 ceiling and the 100% scenario. The $10 combined target is not demonstrated. No production rollout is justified without coverage, privacy, legal and financial approval.


## 16. Proposed next steps

Public sources have been reviewed; next validate country distribution, legal authority, vendor eligibility, contract and budget. Obtain separate authorization before any account or real-data activity. Proposed initial pilot: 20–30 synthetic scenarios, including supported/unsupported documents, failure, abandonment, disputed match, unavailable criminal screening, consent and deletion. Measure simulated workflow completion, status correctness and exception routing; require 100% correct audit and consent handling. Simulate criminal screening outcomes locally or through authorized test fixtures; do not order real criminal searches. Synthetic tests cannot measure actual fraud accuracy, criminal-source completeness or real turnaround. A later separately authorized real-world pilot should measure Section 4 targets and actual costs. Product, operations, privacy/legal and finance jointly decide go/no-go; mandatory gaps block rollout.

| Owner | Proposed due | Result |
|---|---|---|
| Product / operations | 5 business days after review | Country, role, volume and budget inputs |
| Legal / privacy | Before pilot authorization | Lawful routes and data policy |
| Engineering | After authorization | Synthetic sandbox results for preferred and runner-up |
| Product / operations | After separate real-pilot approval | Measured objectives and costs |
| Leadership | After pilot review | Go, switch or stop decision |

## 17. Appendix

### 17.1 Source register

All original links were opened or attempted on 2026-12-27. Each entry records the public evidence actually accessible; redirects, incomplete pages and failed access are explicitly identified. Added official alternatives are marked by their own IDs. Findings describe published claims, not independently tested performance or legal approval. The 10% and US Basic benchmark are reviewer-aligned planning assumptions. No accounts, vendor contact, live checks or applicant data were used.

| Source | Date checked | Supported finding or access limitation |
|---|---|---|
| [STR-01](https://stripe.com/identity) | 2026-12-27 | Document plus selfie $1.50 per completed check; first 50 free advertised. |
| [STR-02](https://docs.stripe.com/identity) | 2026-12-27 | Document and selfie checks; coverage varies by issuing country. |
| [STR-03](https://docs.stripe.com/identity/verification-checks?type=document) | 2026-12-27 | Document authenticity and supported-document constraints. |
| [STR-04](https://docs.stripe.com/identity/verification-checks?type=selfie) | 2026-12-27 | Selfie comparison to ID portrait; this does not establish independent liveness for Saayam's use. |
| [STR-05](https://docs.stripe.com/identity/use-cases) | 2026-12-27 | Use restrictions include employment/FCRA purposes and some jurisdictions; confirm volunteer eligibility. |
| [STR-06](https://docs.stripe.com/identity/verify-identity-documents) | 2026-12-27 | Document verification setup and available integration routes. |
| [STR-07](https://docs.stripe.com/identity/handle-verification-outcomes) | 2026-12-27 | Verification result events and webhook handling. |
| [DID-01](https://didit.me/pricing/) | 2026-12-27 | Identity $0.33; watchlist $0.20; eligible work-email monthly credit; plan limits and retention vary. |
| [DID-02](https://didit.me/supported-documents/) | 2026-12-27 | Country/document lookup; 220+ countries and territories advertised. |
| [DID-03](https://didit.me/solutions/full-kyc-onboarding/) | 2026-12-27 | Hosted identity workflow, live selfie and signed event notifications. |
| [DID-04](https://docs.didit.me/core-technology/aml-screening/warnings-aml-screening) | 2026-12-27 | AML possible matches and incomplete coverage require review. |
| [DID-05](https://docs.didit.me/core-technology/reusable-kyc/overview) | 2026-12-27 | Reusable identity sharing documented with user consent. |
| [IDM-01](https://www.id.me/business/identity-verification) | 2026-12-27 | Redirects to ID.me platform; sales contact, no public unit rate established. |
| [IDM-02](https://www.id.me/platform/identity-proofing) | 2026-12-27 | Self-service, video and in-person proofing options. |
| [IDM-03](https://docs.id.me/guides/learn-more/supported-legal-ids) | 2026-12-27 | Accepted identity documents listed by country. |
| [IDM-04](https://help.id.me/hc/en-us/articles/26952364097559-Verify-with-IDMe-using-a-non-U-S-passport) | 2026-12-27 | Non-US passport process can require supporting address evidence and video. |
| [IDM-05](https://docs.id.me/guides/oidc/overview) | 2026-12-27 | OIDC authentication and authorization flow. |
| [IDM-06](https://docs.id.me/guides/open-id-connect/integration) | 2026-12-27 | Integration and environment configuration. |
| [IDM-07](https://docs.id.me/apis/services-api/documents) | 2026-12-27 | Document API and callback documentation. |
| [IDM-08](https://docs.id.me/integrations/deploy-and-monitor/launching-in-production) | 2026-12-27 | Sandbox and production launch steps. |
| [IDM-09](https://www.id.me/legal/biometric) | 2026-12-27 | Biometric collection consent and policy; secondary use needs assessment. |
| [IDM-10](https://www.id.me/legal/privacy) | 2026-12-27 | Privacy policies and user rights; contract restrictions need confirmation. |
| [SUM-01](https://sumsub.com/pricing/) | 2026-12-27 | Basic $1.35/$149 monthly minimum; Compliance $1.85/$299 minimum. |
| [SUM-02](https://docs.sumsub.com/docs/supported-documents-and-countries) | 2026-12-27 | Opened; country/document list did not render in accessible content. Coverage remains unconfirmed; see SUM-03 for workflow. |
| [SUM-03](https://docs.sumsub.com/docs/conduct-id-verification) | 2026-12-27 | ID verification, supported document types and capture methods. |
| [SUM-04](https://docs.sumsub.com/docs/user-verification-check-results) | 2026-12-27 | Verification outcomes and review results. |
| [SUM-05](https://docs.sumsub.com/reference/about-sumsub-api) | 2026-12-27 | REST API and authentication. |
| [SUM-06](https://docs.sumsub.com/docs/user-verification-webhooks) | 2026-12-27 | Verification lifecycle webhook events. |
| [SUM-07](https://docs.sumsub.com/docs/test-in-sandbox) | 2026-12-27 | Sandbox testing and simulated outcomes. |
| [SUM-08](https://docs.sumsub.com/docs/self-service) | 2026-12-27 | Self-service setup and trial conditions. |
| [SUM-09](https://docs.sumsub.com/docs/verification-links) | 2026-12-27 | Hosted verification links. |
| [VER-01](https://www.veriff.com/pricing) | 2026-12-27 | Essential $0.80/$49, Plus $1.39/$99, Premium $1.89/$209; AML +$0.64; plan-specific review and deletion. |
| [VER-02](https://www.veriff.com/plans/self-serve) | 2026-12-27 | Redirects to current VER-01 pricing; same plan comparison. |
| [VER-03](https://www.veriff.com/supported-countries) | 2026-12-27 | Country/document lookup; 230+ countries and territories advertised. |
| [VER-04](https://devdocs.veriff.com/docs) | 2026-12-27 | API and integration documentation. |
| [VER-05](https://devdocs.veriff.com/docs/decision-webhook) | 2026-12-27 | Decision webhook payloads. |
| [VER-06](https://devdocs.veriff.com/docs/how-to-create-an-integration) | 2026-12-27 | Test and live integration setup. |
| [VER-07](https://www.veriff.com/privacy-notice) | 2026-12-27 | Privacy notice discusses processor/controller roles. |
| [VER-08](https://www.veriff.com/data-retention/ver-vdr-2301) | 2026-12-27 | Enterprise retention terms differ from self-serve plans; verify selected contract. |
| [VER-09](https://www.veriff.com/data-processing-addendum/ver-dpa-2304) | 2026-12-27 | Data processing terms, transfers and retention obligations. |
| [PER-01](https://withpersona.com/pricing) | 2026-12-27 | Essential starts $250/month with 12-month commitment; unit price not established. |
| [PER-02](https://docs.withpersona.com/) | 2026-12-27 | Redirects to getting-started docs; integration index, see PER-04 and PER-06. |
| [PER-03](https://withpersona.com/) | 2026-12-27 | Product homepage opened; see PER-05 for actual privacy policy. |
| [PER-04](https://docs.withpersona.com/inquiries) | 2026-12-27 | Inquiry workflows: hosted, embedded and mobile options; integration testing references. |
| [PER-05](https://withpersona.com/legal/privacy-policy) | 2026-12-27 | Processor privacy policy describes identity data and biometric consent. |
| [PER-06](https://docs.withpersona.com/webhooks) | 2026-12-27 | Webhook events and dashboard configuration. |
| [CHK-01](https://checkr.com/pricing) | 2026-12-27 | US Basic $29.99, Essential $59.99, Complete $94.99; international from $32, criminal or adverse media. |
| [CHK-02](https://checkr.com/background-check/criminal-background-checks) | 2026-12-27 | National and county searches differ; state/federal checks may be separate. |
| [CHK-03](https://checkr.com/use-cases/volunteers) | 2026-12-27 | Volunteer/nonprofit screening offering. |
| [CHK-04](https://checkr.com/background-check/identity-verification) | 2026-12-27 | Identity document verification and biometric checks. |
| [CHK-05](https://docs.checkr.com/apis/openapi) | 2026-12-27 | API reference and integration environments. |
| [CHK-06](https://docs.checkr.com/apis/webhooks) | 2026-12-27 | Webhooks, signatures and delivery/retry behavior. |
| [CHK-07](https://docs.checkr.com/partners/requesting-background-checks) | 2026-12-27 | Hosted invitation and consent flow. |
| [CHK-08](https://docs-classic.checkr.com/) | 2026-12-27 | Redirects to workforce API overview. |
| [CHK-10](https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees) | 2026-12-27 | Help-center page did not load substantive content; use CHK-11 instead. |
| [CHK-11](https://checkr.com/pricing/international) | 2026-12-27 | Country-specific international criminal/adverse-media type, charges and expected turnaround. |
| [STE-01](https://www.sterlingvolunteers.com/about/faqs/) | 2026-12-27 | Volunteer screening FAQ; variable package rates, not a comparable quote. |
| [STE-02](https://app.sterlingvolunteers.com/en/signup/onboarding/) | 2026-12-27 | Signup page opens; no account created, product behavior not verified. |
| [STE-03](https://www.sterlingcheck.com/services/api/) | 2026-12-27 | Redirects to First Advantage REST screening API; sandbox advertised, volunteer API eligibility unconfirmed. |
| [STE-04](https://www.sterlingvolunteers.com/volunteers/) | 2026-12-27 | Volunteer portal and report sharing described. |
| [STE-05](https://www.sterlingvolunteers.com/resources/galaxy-digital-faqs/) | 2026-12-27 | Galaxy Digital partner FAQ; integration context and variable package pricing. |
| [LEG-01](https://eur-lex.europa.eu/eli/reg/2016/679/) | 2026-12-27 | Access challenge; official alternative LEG-05 opened. |
| [LEG-02](https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know) | 2026-12-27 | FTC guidance for employment background checks; counsel must determine volunteer applicability. |
| [LEG-03](https://www.legislation.gov.uk/ukpga/2018/12/contents) | 2026-12-27 | UK DPA 2018 includes criminal-data and special-category processing conditions. |
| [LEG-04](https://www.ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004) | 2026-12-27 | Original link inaccessible; updated statutory reference LEG-06 located. |
| [LEG-05](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) | 2026-12-27 | Official GDPR text: Articles 9 and 10 restrict biometric and criminal-record processing. |
| [LEG-06](https://www.ilga.gov/documents/legislation/ilcs/documents/074000140K15.htm) | 2026-12-27 | Official BIPA §15 search extract supports notice, release and retention rules; direct page inaccessible. Counsel to recheck text. |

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
