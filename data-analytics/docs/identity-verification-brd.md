# Identity verification for volunteer onboarding

## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | [SAAYAM #694](https://github.com/saayam-for-all/data/issues/694) |
| Authors | Unmesh Achar (Unmesh30) |
| Date | 2026-12-16 |
| Version | 0.3 |
| Status | Draft for review |
| Reviewers | Sahil, Sana, Monika |
| Scope of work done | Public sources only. No vendor accounts, vendor contact, real IDs, personal data, or credentials used. |

**Reading guide.** Fact identifies sourced evidence (source IDs and access dates in §17.1). Estimate identifies a calculation. Judgment identifies an assessment. Proposed identifies a new requirement, policy, or target.

## 2. Executive summary (same as the separate Decision Brief)

### Problem

Saayam needs to confirm a volunteer’s identity before promotion. Manual review still needs a consistent way to verify IDs and refer eligible roles for lawful criminal screening.

### Recommendation

| Job | Recommended | Runner-up |
|---|---|---|
| Identity | Didit for ID, live selfie and face match | Veriff |
| Criminal screening | Checkr Essential for approved U.S. safeguarding roles | Authorized local provider |

Didit has the lowest modeled identity cost. Checkr Essential adds county searches for eligible roles.

**Before launch.** Confirm document coverage, approve the screening policy, and sign off privacy, retention and deletion.

### Estimated monthly cost (USD, list prices)

| Applicants | Identity | Criminal screening at 10% | Total |
|---|---|---|---|
| 100 | $33 | $599.90 | $632.90 |
| 500 | $165 | $2,999.50 | $3,164.50 |
| 1,000 | $330 | $5,999.00 | $6,329.00 |

[Checkr U.S.](https://checkr.com/pricing) lists Essential from $59.99 per report (Dec 16, 2026). Pending-case coverage is unconfirmed. At 500 applicants and 10% screened, the Basic+ comparison totals $1,664.50 using Checkr Basic at $29.99. All totals exclude fees and [Didit’s $10 monthly credit](https://didit.me/pricing/).

At 500 applicants, the $3,500 ceiling leaves $335.50 (10.6%) at 10% screened. Above 10%, Finance should revise the forecast and seek approval before exceeding the ceiling.

### Top three risks

| Risk | Mitigation |
|---|---|
| Records unavailable or incomplete | Approve sources by country and role. |
| Sensitive identity data retained too long | Set limits and test deletion. |
| False match or excluded applicant | Offer assisted review and correction. |

### Decision needed

- ☐ Approve a Didit sandbox pilot using synthetic data.
- ☐ Send the U.S. safeguarding screening proposal to counsel for review.
- ☐ Review a proposed $3,500 monthly vendor ceiling at 500 applicants.
- ☐ Name the legal and privacy owner.

### Decision record

| Decision | Owner | Date | Notes |
|---|---|---|---|
| Pending | Leadership | TBD | Sandbox scope and budget |

**Next step.** Product confirms the country and role mix within one week of approval.

## 3. Business context and problem statement

**Why verification is needed.** Saayam matches people seeking help with volunteers. The issue calls for identity assurance before promotion. Product should confirm which requester details and actions each volunteer role can access. (S1, S2)

**Phase 1.** The issue describes a manual first phase and delegation to an external company. The present intake channel, completed volume, review time, storage and decision ownership are unconfirmed. This analysis uses planning scenarios. (S1)

**Cost of doing nothing (Judgment).** Inconsistent review makes impersonation harder to detect. Handling documents manually adds work and can expand access to sensitive data. Applying criminal checks without a defined policy also creates inconsistent eligibility decisions.

## 4. Objectives and success criteria

Targets are **Proposed**. Measure on approved pilot data and report denominators and exceptions.

| # | Objective | Measure | Target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median upload to automated result | ≤5 min | Reduce waiting |
| O-2 | Exception turnaround | Flagged cases resolved within two business days | ≥90% | Keep queue manageable |
| O-3 | Identity cost | Vendor spend per completed identity check, including billed retries | ≤$1.50 | Protect budget |
| O-4 | Coverage | Prior-year applications represented by confirmed country/document pairs | ≥95% | Prioritize real demand |
| O-5 | Completion | Started cases finished on first attempt or assisted retry | ≥85% | Surface accessibility gaps |
| O-6 | Human review | Failed, unclear or flagged results referred | 100% | Keep decisions accountable |
| O-7 | Screening availability | Enabled role/country pairs with a documented lawful source | 100% | Block unauthorized searches |
| O-8 | Privacy | Cases with versioned notice and required permissions recorded | 100% | Substantiate lawful use |

## 5. Scope

| In scope | Out of scope |
|---|---|
| Government ID authenticity, live selfie, liveness and face match | Building or deploying the integration |
| Separate watchlist and criminal-screening assessment | Defining final volunteer promotion or disqualification rules |
| Coverage, costs, integration fit, privacy and pilot criteria | Vendor accounts, sales contact or real ID testing |
| Assisted review and data lifecycle requirements | Legal advice or production authorization |

## 6. Stakeholders and users

| Stakeholder | Role in the process | What they need |
|---|---|---|
| Volunteer applicant | Provides ID or uses assisted path | Clear notice, accessible capture, status and correction |
| Reviewer or admin | Resolves flags and records decisions | Minimal evidence, policy, escalation and audit history |
| Leadership | Approves provider, policy and budget | Tradeoffs, costs and a go/no-go decision |
| Engineering | Validates the proposed design | Documented APIs, sandbox and verifiable results |
| Legal and privacy owner | Approves basis, contracts and retention | Role/country rules, data flows and deletion evidence |

## 7. Current and target process

**Current process (Assumption).** An applicant supplies an ID. A reviewer or external processor inspects it. A Saayam admin applies the promotion policy. Ownership and handoffs need confirmation. (S1)

**Target process (Proposed).**

```text
Start → Notice and permission → Hosted ID upload / optional live selfie
  ↓
Authenticated identity result
  ├─ Failed, unclear or inaccessible → Assisted review → Retry or defer
  │                                        └─ Resolved → Continue
  └─ Clear → Continue
               ↓
          Role and country screening gate
               ├─ Not required → Record not required
               ├─ Required and lawful → Separate permission → Search
               └─ Required but unavailable → Approved alternative or defer
               ↓
          Human review → Approve, defer or decline with a reason
               ↓
          Notify applicant → Correction path → Scheduled deletion
```

Store an opaque applicant reference, check type, country, status, vendor reference, timestamps, policy and reviewer decision. Use separate statuses for identity, watchlist and criminal results. Saayam’s proposed record excludes raw ID images, biometric data and full criminal reports.

## 8. Business requirements

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Verify government ID authenticity | Identity assurance | Synthetic valid and invalid samples produce distinct outcome/reason codes. | Issue |
| BR-02 | Must | Screen criminal history and pending cases where lawful, separately from identity | Safeguarding | Enabled pairs name the source and scope, track conviction and unresolved case separately where reportable, and distinguish unavailable from clear. | Issue |
| BR-03 | Must | Keep total cost as low as possible | Nonprofit budget | Reproduce the 100/500/1,000 estimates with billable units, minimums, retries and pass-through fees. | Issue |
| BR-04 | Must | Support actual countries and uploaded document types | Access | Confirm country × document pairs for ≥95% of applicant volume before rollout. | Issue |
| BR-05 | Must | Fit API Gateway, Python Lambda, Postgres and web/mobile | Platform fit | Sandbox proves session initiation, trusted result and one minimal state write. | Issue |
| BR-06 | Should | Match a live selfie to the document with liveness | Impersonation risk | Run presence and face-match checks in the proposed flow and route failures to assisted review. | Issue |
| BR-07 | Must | Record notice and required permission before checks | Privacy | Save notice version, purpose and timestamp before initiation; obtain separate screening authorization where required. | Proposed |
| BR-08 | Must | Route failed, unclear and flagged results to humans | Fair review | Review queue and correction path tested; flags cannot automatically decline promotion. | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Limit exposure | Review DPA, regions, access and backups; verify deletion and zero raw capture in Saayam storage and logs. | Proposed |
| BR-10 | Must | Provide a test environment with synthetic data | Safe testing | Exercise pass/fail/review without live billing or real applicant data. | Proposed |
| BR-11 | Should | Authenticate results before updating status | Trusted state | Reject unauthenticated results and handle duplicate and out-of-order delivery. | Proposed |
| BR-12 | Should | Provide mobile-friendly and assisted capture | Accessibility | Test keyboard/device use and alternative path, measure completion against O-5. | Proposed |
| BR-13 | Should | Keep an audit record of each decision | Accountability | Reviewer, reason, source and policy version are attributable for each disposition. | Proposed |
| BR-14 | Should | Separate watchlists from criminal sources | Interpretable outcomes | Enable watchlists only for a documented purpose and label matches as separate, reviewable signals. | Proposed |

## 9. Market overview and shortlist

**Method.** Reviewed first-party product, coverage, price, integration and privacy sources. Inclusion required either an issue-named provider, a documented global identity offering, or a distinct criminal-record route. No vendor contact or accounts. (S1, S4–S29)

| # | Provider | Job | Why shortlisted |
|---|---|---|---|
| 1 | Stripe Identity | Identity | Issue-named and existing Stripe account (S1, S4) |
| 2 | Didit | Identity and optional watchlist | Issue-named, modular pricing and broad coverage (S7–S10) |
| 3 | ID.me | Identity | Issue-named, country/document catalog and mobile SDK (S12–S14) |
| 4 | Veriff | Identity and optional watchlist | Published self-serve prices and country catalog (S15, S16) |
| 5 | Persona | Identity and watchlist reports | Flexible workflows and public entry plan (S18–S20) |
| 6 | Sumsub | Identity and watchlist | Public compliance package and API/SDK (S23, S24) |
| 7 | Checkr | Criminal screening and watchlist | Published U.S. packages and volunteer use case (S26, S27) |

## 10. Vendor evaluation

**Judgment.** Didit leads the identity shortlist on modeled cost and fit, with Veriff one point behind. Checkr is evaluated as a separate criminal screening component. Use §10.2’s gates before choosing any provider.

### 10.1 What each provider covers

| Provider | ID check | Live selfie + match | Watchlist | Criminal records | Claimed country reach |
|---|---|---|---|---|---|
| Stripe | Yes | Yes | No evidence | No evidence | 100+ (S4–S6) |
| Didit | Yes | Yes | Add-on | No evidence | 220+ (S7–S10) |
| ID.me | Yes | Yes | No evidence | No evidence | U.S. and 230 other countries/territories for legal IDs (S12–S14) |
| Veriff | Yes | Yes | Add-on | No evidence | 230+ (S15–S17) |
| Persona | Yes | Yes | Plan/report dependent | No evidence | 200+ (S18–S22) |
| Sumsub | Yes | Yes | Compliance plan | No evidence | 220+ (S23–S25) |
| Checkr | Limited by package | No evidence for comparable live capture | Included in U.S. tier | Partial, scope varies | 200+ markets for international offerings; criminal sources vary (S26–S29) |

**Requirement coverage matrix (Judgment from public evidence).** Y = documented capability. P = partial, paid option, or local validation pending. V = acceptance depends on Saayam workflow or contract verification. U = no evidence or price unknown. “Y” describes a feature, and final acceptance remains a pilot/contract decision. Source bundle applies to all cells in its row.

| Provider / sources | BR-01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Stripe S4–S6, S32–S34 | Y | U | P | P | Y | Y | V | V | V | Y | Y | V | V | U |
| Didit S7–S11, S31 | Y | U | Y | P | Y | Y | V | V | P | Y | Y | V | V | P |
| ID.me S12–S14, S35 | Y | U | U | P | P | Y | V | V | V | Y | P | V | V | U |
| Veriff S15–S17 | Y | U | Y | P | Y | Y | V | V | P | Y | Y | V | V | P |
| Persona S18–S22 | Y | U | P | P | Y | Y | V | V | P | Y | Y | V | V | P |
| Sumsub S23–S25, S36 | Y | U | P | P | Y | Y | V | V | P | Y | Y | V | V | P |
| Checkr S26–S29, S37 | P | P | P | P | P | U | V | V | V | Y | Y | V | V | P |

### 10.2 Scores (judgment)

Template weights place 20 points each on document and criminal assurance because they address different trust needs. Coverage and cost each count 15. Presence and integration each count 10. Privacy and human review each count 5 because they also have separate launch gates. Scores are from 0 (no evidence) to 5 (strong documented fit); 3 is adequate. Points = score × weight ÷ 5. Scores judge public capabilities and operating fit. Accuracy, false matches and actual country coverage require validation.

| What is scored | Wt. | Stripe | Didit | ID.me | Veriff | Persona | Sumsub | Checkr |
|---|---|---|---|---|---|---|---|---|
| Document authenticity | 20 | 4 | 4 | 4 | 4 | 4 | 4 | 2 |
| Selfie, liveness, face match | 10 | 4 | 4 | 4 | 5 | 4 | 4 | 0 |
| Criminal screening | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| Country/document reach | 15 | 3 | 5 | 5 | 5 | 4 | 5 | 3 |
| Cost and price clarity | 15 | 4 | 5 | 1 | 4 | 2 | 3 | 2 |
| API, callbacks and sandbox | 10 | 5 | 5 | 3 | 5 | 5 | 4 | 4 |
| Privacy/security controls | 5 | 4 | 4 | 3 | 4 | 5 | 4 | 3 |
| Human review/exceptions | 5 | 3 | 4 | 4 | 4 | 5 | 4 | 4 |
| **Total / 100** | **100** | **62** | **72** | **55** | **71** | **62** | **64** | **54** |

**Scoring rationale.** The stronger presence score reflects Veriff’s published presence documentation. Persona scores well on review and privacy for documented workflows and redaction. Didit scores best on cost and published pricing. Checkr alone receives criminal-screening points, with a deduction for jurisdiction and package gaps. A high identity score leaves the criminal requirement to a separate authorized route. (S7, S10–S11, S15, S17, S20–S22, S26–S29)

**Sensitivity.** Increasing cost weight to 30 and scaling other weights by 70/85 keeps Didit (76.9) and Veriff (72.6) first and second. Stripe (65.2) moves ahead of Sumsub (63.3) into third.

**Open launch gates.** ☐ Confirm actual country/document mix. ☐ Approve each role/country criminal route. ☐ Approve privacy, retention and deletion.

### 10.3 Provider profiles

| Provider | Strengths | Limits | Surprise and Saayam fit |
|---|---|---|---|
| Stripe | Hosted capture, test mode, public price (S4–S6) | Narrower reach, no records evidence, contract restriction (S4, S33) | Existing Stripe account helps engineering. Terms restrict employment eligibility use; require written confirmation for volunteer promotion (S1, S33). |
| Didit | Broad documents, modular pricing, configurable retention (S7–S11) | No criminal sources found, credit conditional, paid optional modules (S7, S10) | The prior free-check model was replaced with $10 monthly credit. Best sandbox candidate (S7). |
| ID.me | Legal ID catalog, hosted flow, mobile SDK (S12–S14) | No public quote, production activation, no reviewed criminal module (S12–S14) | ID coverage is broader than a U.S.-only assumption. Validate contracted flow and consent (S12–S14, S35). |
| Veriff | Broad reach, published plan, documented signing (S15–S17) | Monthly minimum, watchlists extra, no criminal sources found (S15–S17) | Essential lists three-month retention and excludes API session deletion. Confirm a contractual deletion route (S15). |
| Persona | Hosted/embedded/mobile, workflows, redaction (S18–S22) | Annual commitment, per-service overage, report packaging (S18–S20) | One applicant can consume several billable services. Strong alternative if case workflow is a priority (S18–S22). |
| Sumsub | Global ID, liveness, signed callbacks (S23–S25, S36) | Monthly minimum, more configuration, AML costs more (S23–S25) | Compliance tier includes ongoing monitoring. Confirm whether Saayam needs it (S23). |
| Checkr | U.S. county search, volunteer offering, API (S26–S29) | Pass-through fees, local gaps, credentialing (S26–S29, S37) | Basic is a limited national search. Consider Essential only for approved U.S. roles (S26, S27). |

## 11. Cost analysis

**Estimate.** [Checkr’s U.S. pricing page](https://checkr.com/pricing) lists Essential from $59.99 per report (S26, checked Dec 7 and Dec 16, 2026). At 500 applicants, Didit costs $165 and 50 Essential reports cost $2,999.50, for a total of $3,164.50 before court and database fees, tax, retries and staff time. Confirm the package and local fees before committing funds. (S7, S26)

### 11.1 Identity check: cost per month

| Provider/plan | Price and unit | 100 | 500 | 1,000 | Cost drivers |
|---|---|---|---|---|---|
| Didit Free | $0.33 per core flow (S7) | $33 | $165 | $330 | Gross before conditional $10 credit. Four modules. |
| Veriff Essential | $0.80 per verification (S15) | $80 | $400 | $800 | $49 monthly minimum. |
| Stripe Identity | $1.50 per completed flow (S4) | $150 | $750 | $1,500 | Excludes introductory first 50; account terms apply. |
| Sumsub Basic | $1.35 per verification (S23) | $149 | $675 | $1,350 | $149 monthly minimum. |
| Persona Essential | $250/month; 500 services included, $1.50 per extra (S18) | $250 | $1,000 | $2,500 | Estimate assumes two services per applicant; annual term. |
| ID.me business | Contact sales (S13) | Quote | Quote | Quote | Confirm minimums, rates and launch terms. |

Formulas: Didit/Stripe = volume × unit price. Veriff/Sumsub = greater of monthly minimum and volume × unit price. Persona = $250 + $1.50 × max(0, 2 × volume − 500). Costs at 100/500/1,000 exclude trials. “Quote” means no public business estimate identified.

### 11.2 Criminal screening: cost per month (separate from identity)

| Country, route | Price per check | What it covers | 100 | 500 | 1,000 |
|---|---|---|---|---|---|
| U.S., Checkr Basic | From $29.99 (S26) | Limited national search and registries | $2,999 | $14,995 | $29,990 |
| U.S., Checkr Essential | From $59.99 (S26) | Adds county search; verify case scope and fees | $5,999 | $29,995 | $59,990 |
| England/Wales, DBS | Basic £20; eligible Standard/Enhanced volunteers £0 DBS fee (S41, S42) | Estimates use Basic. Disclosure level and admin fees vary. | £2,000 | £10,000 | £20,000 |
| Canada, local police/BC route | Local fees vary (S43) | Vulnerable sector eligibility depends on role | Quote | Quote | Quote |
| Other countries | Contact sales/local authority (S28) | Document scope, source and legal permission | Quote | Quote | Quote |

The country rows illustrate different routes. Saayam’s leading applicant countries are unknown. Pending-case coverage is unconfirmed for Checkr Essential in the jurisdictions Saayam would use. Confirm the package’s sources, case types and local reporting limits before ordering. Record when pending cases were outside the search scope. (S26, S28, S44)

### 11.3 Total for the recommended option

| Scenario | 100 | 500 | 1,000 |
|---|---|---|---|
| Didit identity only | $33 | $165 | $330 |
| Checkr U.S. Essential only (10% screened) | $599.90 | $2,999.50 | $5,999.00 |
| Didit + Checkr U.S. Essential (10% screened) | **$632.90** | **$3,164.50** | **$6,329.00** |
| Didit + Checkr U.S. Basic+ (10% screened) | $332.90 | $1,664.50 | $3,329.00 |
| Didit + Checkr Essential (100% screened, sensitivity only) | $6,032.00 | $30,160.00 | $60,320.00 |

**Comparison.** Budget $0.33 per applicant for Didit and $59.99 per person screened with Essential. The “Basic+” comparison uses Checkr’s U.S. Basic package at $29.99 per report. Basic omits Essential’s county searches. Totals exclude fees and Didit’s conditional $10 monthly credit. (S7, S26, S31)

**Budget.** At 500 applicants, the $3,500 ceiling holds only if the Essential screening share stays near 10%. Rounding $3,164.50 up to $3,500 leaves $335.50 (10.6%) for fees and other costs. At 56 reports (11.2%), the total reaches $3,524.44 before fees. If the share rises, Finance should update the forecast and seek leadership approval before exceeding the ceiling.

### 11.4 What could raise the cost

- **Didit.** Completed retries and optional modules are billed. Adding watchlists for all applicants adds $20/$100/$200 at the three volumes. Default proposal excludes that add-on pending a documented use case. Eligible organizations may receive $10 monthly credit. (S7, S9, S10)
- **Alternatives.** Veriff watchlists add $0.64/check, or $64/$320/$640, and extended retention costs another $0.30/check if chosen. Sumsub Compliance is $1.85/check with $299 monthly minimum, or $299/$925/$1,850 at modeled volumes. Persona reports can consume additional services. (S15, S18, S23)
- **Unpriced.** Court access, international packages, support labor, local accommodation, taxes and exchange rates. Confirm fees and any nonprofit discount after maintainer authorization. (S26, S28)

### 11.5 For comparison: manual review

**Estimate.** 30 minutes × $30/hour = $15 per applicant, or $1,500/$7,500/$15,000 at 100/500/1,000. This assumes staff time, excludes court costs and secure storage, and measures review effort. Official records and liveness need separate capabilities.

## 12. Integration and technical fit

Saayam’s repository documents React web/mobile clients, API Gateway, Python Lambda and Postgres. The issue says Saayam already has a Stripe account. A Lambda can start hosted capture, verify the provider’s result, and update minimal Postgres state. (S1, S3)

| Provider | Capture / API and SDK | Result and authentication | Test | Fit / effort (Judgment) |
|---|---|---|---|---|
| Stripe (S4–S6, S34) | Hosted session; web/mobile support | Identity events; Stripe signature and API retrieval | Test mode | Low. Existing account reduces setup if terms allow. |
| Didit (S8, S11) | Hosted link or SDK/API session | Signed webhook or authenticated retrieval | Sandbox | Low. Small hosted integration and vendor adapter. |
| ID.me (S12–S14) | Hosted OAuth/OIDC; mobile SDK | Server token exchange and protected data retrieval; confirm optional events | Sandbox | High. Policy mapping and production activation. |
| Veriff (S15–S17) | Hosted page / web and mobile SDK; session API | Decision callback with HMAC | Sandbox | Low. Direct fit with provider session model. |
| Persona (S18–S22) | Hosted, embedded or mobile SDK with inquiry API | Signed inquiry webhooks and API | Sandbox | Medium. Template, reports and routing setup. |
| Sumsub (S23–S25, S36) | Web/mobile SDK and applicant API | Signed review callback and API | Sandbox | Medium. Applicant levels and result mapping. |
| Checkr (S26–S29, S37) | Separate candidate invitation and API | Signed report webhooks and authenticated retrieval | Staging | High. Credentialing, adjudication and role rules. |

**Common controls (Proposed).** Keep keys server-side and separate environments. Validate signatures, deduplicate events, reconcile delayed results and restrict logs. Use the provider’s authenticated status rather than a browser redirect to update the record. Log state transitions without storing raw identity evidence.

## 13. Compliance, privacy and legal considerations

**Before any real applicant.** Counsel approves role/country scope, vendor terms, lawful basis, notices, transfers, access, deletion and dispute handling. An unresolved case or name match has different evidentiary weight from a conviction. Adjudication stays with trained reviewers.

### 13.1 Rules and what Saayam must do

| Topic | Rule or evidence (Fact) | Launch control (Proposed) |
|---|---|---|
| EU/UK biometrics | Unique identification engages special-category rules. Establish lawful basis and applicable condition; assess DPIA (S38, S39). | Counsel approves necessity and an accessible alternative. |
| EU/UK criminal data | Article 10 requires official control or applicable legal authorization and safeguards (S38, S39). | Counsel records each country’s route and limits. |
| U.S. third-party reports | FTC employment guidance describes notice, authorization and adverse-action rules for covered reports. EEOC guidance addresses discriminatory exclusion (S40, S45). | Counsel classifies volunteer roles and applicable federal/state/local duties. Provide correction and appeal. |
| Illinois biometrics | BIPA §15 prescribes notice, release and retention/destruction requirements when applicable (S46). | Confirm applicability; obtain release and publish policy where required. |
| England and Wales | DBS Standard/Enhanced checks require qualifying roles; Basic has a separate route (S41, S42). | Use a permitted route for each role and check provider/admin fees. |
| Canada | Vulnerable sector checks require a qualifying position of trust or authority (S43). | Validate local police or BC route. |
| Use-case restrictions | Stripe terms restrict eligibility use for employment and covered consumer reporting (S33). | Require written use-case clearance before production with any vendor. |
| Unavailable sources | International access varies. In France, a B3 extract is requested by the individual or eligible legal representative (S28, S47). | Record unavailable, use authorized fallback or defer when the role requires the check. |

### 13.2 Proposed data policy

| Data | Saayam keeps it? | Provider / access | Proposed deletion |
|---|---|---|---|
| Status, reason, session ID and timestamps | Yes | Limited reviewers; role-based access | 90 days after decision or appeal closure |
| Notice, required permission and review audit | Yes | Privacy owner and approved auditors | 12 months after decision or appeal closure |
| Raw ID images and biometric artifacts | No | Contracted provider; verify access and backups | One month at Didit, sooner by deletion request where feasible |
| Criminal report | Status only | Provider portal; designated reviewers only | Set per jurisdiction and dispute obligations before enabling |

Didit documents EU default processing, configurable retention from one month and individual deletion. Confirm backup treatment, subprocessors, permitted data use and opt-out settings in the contract. Obtain deletion evidence and confirm how correction, access and withdrawal requests propagate. Any legally required hold or different retention needs written approval. (S10, S38, S39)

## 14. Risks, assumptions, dependencies and constraints

| # | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal records unavailable or incomplete | High | High | Require role/country source map | Legal |
| R-2 | Provider terms exclude use | Medium | High | Document permitted eligibility purpose | Legal |
| R-3 | Screening blows through budget | Medium | High | Cap orders and reconcile fees | Finance |
| R-4 | False watchlist or criminal match | Medium | High | Verify identity and allow correction | Ops |
| R-5 | Countries/documents unsupported | Medium | High | Verify actual mix and assist | Product |
| R-6 | Prices or credits change | Medium | Medium | Refresh prices before approval | Finance |
| R-7 | Sensitive artifacts retained too long | Medium | High | Test deletion, limits and backups | Privacy |
| R-8 | Valid applicant cannot complete capture | Medium | High | Accessibility and assisted route | Ops |
| R-9 | Lost or duplicated status update | Medium | Medium | Handle duplicates and reconcile results | Engineering |

**Assumptions.** Volumes, 10% U.S. screening, rate and manual timing are scenarios. No confirmed demand mix or observed baseline.

**Dependencies.** Role and country mix, legal and privacy sign-off, budget, contract review, and maintainer approval before accounts or outreach.

**Constraints.** Public information and authorized synthetic sandboxes. No real IDs, personal data, credentials or integration code in this deliverable.

## 15. Recommendation

| Job | Recommended | Runner-up | Why |
|---|---|---|---|
| Document, liveness, face match | Didit sandbox | Veriff sandbox | Didit has lowest modeled gross cost. Veriff is within one point and has clear plan details. |
| Criminal screening | Checkr Essential for counsel-approved U.S. safeguarding roles | Authorized country/local route | County search supports a more targeted U.S. approach; role and country determine the route. |

**Choose differently if** Didit misses coverage, deletion, commercial or usability gates. Test Veriff next. Consider Stripe only with documented use-case clearance and adequate country/document coverage. A proposed safeguarding scope for counsel to review is unsupervised work with minors or vulnerable adults. Defer any required screening where lawful coverage is unresolved. Before award, close all three gates in §10.2.

## 16. Proposed next steps

The sandbox checks process behavior with synthetic data. Measure real-world accuracy and accessibility in a separately approved live pilot.

| # | Step | Owner | When | Result |
|---|---|---|---|---|
| 1 | Confirm country, role, document mix and budget | Product / Finance | Week 1 after approval | Demand and budget baseline |
| 2 | Review use case, notice, retention and criminal sources | Legal / Privacy | Before live data | Written scope and gates |
| 3 | Test Didit and Veriff with synthetic pass/fail, callback and deletion cases | Engineering | After sandbox authorization | Evidence of workflow and costs |
| 4 | Run up to 50 consenting volunteers if separately approved | Product / Ops | After legal and privacy sign-off | Completion, review and appeal data |
| 5 | Compare with §4, then select, switch or stop | Leadership | After pilot | Documented decision |

## 17. Appendix

### 17.1 Source register

| ID | Source | URL | Date checked | Used for |
|---|---|---|---|---|
| S1 | Saayam issue | [Issue #694](https://github.com/saayam-for-all/data/issues/694) | 2026-12-16 | Scope |
| S2 | Saayam README | [Repo README](https://github.com/saayam-for-all/data/blob/test/README.md) | 2026-12-16 | Platform purpose |
| S3 | Saayam knowledge transfer | [Architecture](https://github.com/saayam-for-all/data/blob/test/data-engineering/KNOWLEDGE_TRANSFER.md) | 2026-12-16 | Stack |
| S4 | Stripe Identity | [Product and price](https://stripe.com/identity) | 2026-12-16 | Features and pricing |
| S5 | Stripe Identity integration | [Verification flow](https://docs.stripe.com/identity/verify-identity-documents) | 2026-12-16 | API and capture |
| S6 | Stripe Identity | [Verification Session and test mode](https://docs.stripe.com/api/identity/verification_sessions/create) | 2026-12-16 | Sandbox |
| S7 | Didit Free | [Price and credit](https://help.didit.me/getting-started/free-plan) | 2026-12-16 | Price and tiers |
| S8 | Didit documentation | [Product overview](https://help.didit.me/getting-started/what-is-didit) | 2026-12-16 | Features and integration |
| S9 | Didit documentation | [Coverage](https://help.didit.me/documents-coverage/supported-documents-and-countries) | 2026-12-16 | Countries and IDs |
| S10 | Didit privacy/billing | [Data controls](https://help.didit.me/data-privacy/how-didit-protects-data), [Billable events](https://help.didit.me/billing-credits/what-counts-as-billable), [AML](https://help.didit.me/aml-screening/how-aml-screening-works) | 2026-12-16 | Retention, price, watchlists |
| S11 | Didit integration | [Webhooks](https://help.didit.me/integration/webhooks-basics) | 2026-12-16 | Signed results |
| S12 | ID.me developer docs | [Legal IDs](https://docs.id.me/guides/learn-more/supported-legal-ids), [Mobile SDK](https://docs.id.me/guides/mobile-sdk/overview) | 2026-12-16 | Reach and mobile |
| S13 | ID.me business | [Identity platform](https://www.id.me/platform) | 2026-12-16 | Commercial offering |
| S14 | ID.me integration | [OAuth](https://docs.id.me/guides/o-auth-2-0/integration), [Production activation](https://docs.id.me/integrations/deploy-and-monitor/launching-in-production) | 2026-12-16 | Results and sandbox |
| S15 | Veriff | [Plans and pricing](https://www.veriff.com/pricing) | 2026-12-16 | Tier, retention and cost |
| S16 | Veriff | [Country list](https://www.veriff.com/supported-countries) | 2026-12-16 | Coverage |
| S17 | Veriff developer docs | [Presence](https://devdocs.veriff.com/docs/presence-verification), [Webhooks](https://devdocs.veriff.com/docs/webhooks-guide) | 2026-12-16 | Liveness and authentication |
| S18 | Persona plan | [Billing details](https://help.withpersona.com/articles/6oZbzp7jb7AWGClF5vpY3K/) | 2026-12-16 | Units, minimum and test |
| S19 | Persona help | [Country coverage](https://help.withpersona.com/articles/5vXD7S7pQCq8Q9Z4RztxLw/), [Identity and screening](https://help.withpersona.com/articles/2zTxJpHEHx8vc0WSf9H5DA/) | 2026-12-16 | Coverage and reports |
| S20 | Persona developer docs | [Inquiries](https://docs.withpersona.com/2026-09-29/inquiries), [Workflows](https://docs.withpersona.com/2026-09-29/workflows) | 2026-12-16 | Hosted, mobile and decisions |
| S21 | Persona developer docs | [Webhooks](https://docs.withpersona.com/quickstart-webhooks) | 2026-12-16 | Signed results |
| S22 | Persona developer docs | [Redact an Inquiry](https://docs.withpersona.com/2026-09-29/api-reference/inquiries/redact-an-inquiry) | 2026-12-16 | Privacy controls |
| S23 | Sumsub | [Plans and pricing](https://sumsub.com/pricing/) | 2026-12-16 | Basic, AML, minimum |
| S24 | Sumsub docs | [Identity verification](https://docs.sumsub.com/docs/identity-verification) | 2026-12-16 | Documents, liveness, SDK |
| S25 | Sumsub docs | [Result and deletion events](https://docs.sumsub.com/docs/user-verification-webhooks) | 2026-12-16 | Status and audit |
| S26 | Checkr | [U.S. pricing and packages](https://checkr.com/pricing) | 2026-12-16 | Basic and Essential |
| S27 | Checkr | [Volunteer screening](https://checkr.com/use-cases/volunteers) | 2026-12-16 | Use case |
| S28 | Checkr | [International](https://checkr.com/legal/international), [Coverage and limits](https://checkr.com/international-background-checks) | 2026-12-16 | Regional limits |
| S29 | Checkr API | [Getting started](https://docs.checkr.com/apis/getting-started) | 2026-12-16 | Staging and credentials |
| S30 | Maintainer | [Submission instructions and templates](https://github.com/saayam-for-all/data/issues/694#issuecomment-7334062918) | 2026-12-16 | Document structure |
| S31 | Didit | [Plan pricing](https://didit.me/pricing/) | 2026-12-16 | Eligibility and optional pricing |
| S32 | Stripe | [Identity data handling FAQ](https://support.stripe.com/questions/stripe-identity-faq) | 2026-12-16 | Consent and biometric handling |
| S33 | Stripe | [Identity service terms](https://stripe.com/legal/ssa-service-terms) | 2026-12-16 | Use-case restriction |
| S34 | Stripe developer docs | [Webhook signatures](https://docs.stripe.com/events/set-up-events#signature-checking) | 2026-12-16 | Callback authenticity |
| S35 | ID.me | [Biometric policy](https://www.id.me/legal/biometric) | 2026-12-16 | Data terms |
| S36 | Sumsub docs | [Webhook signature](https://docs.sumsub.com/docs/webhook-manager) | 2026-12-16 | Callback authenticity |
| S37 | Checkr API | [Webhook signature](https://docs.checkr.com/apis/webhooks) | 2026-12-16 | Callback authenticity |
| S38 | EUR-Lex | [GDPR Articles 6, 9, 10 and 35](https://eur-lex.europa.eu/eli/reg/2016/679/) | 2026-12-16 | EU legal framework |
| S39 | ICO | [Biometrics](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/biometric-recognition/), [Criminal data](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/) | 2026-12-16 | UK legal framework |
| S40 | FTC | [Employer background checks](https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know) | 2026-12-16 | FCRA duties |
| S41 | UK DBS | [Volunteer fees](https://www.gov.uk/government/publications/dbs-check-application-process-for-volunteers/disclosure-application-process-for-volunteers) | 2026-12-16 | Basic price |
| S42 | UK DBS | [Eligibility and charges](https://www.gov.uk/guidance/dbs-check-requests-guidance-for-employers) | 2026-12-16 | Role thresholds |
| S43 | RCMP | [Vulnerable sector checks](https://rcmp.ca/en/criminal-records/criminal-record-checks/vulnerable-sector-checks) | 2026-12-16 | Canadian route |
| S44 | Checkr | [State criminal search](https://checkr.com/resources/articles/state-background-checks) | 2026-12-16 | Pending-case limits |
| S45 | EEOC | [Arrest and conviction guidance](https://www.eeoc.gov/laws/guidance/questions-and-answers-about-eeocs-enforcement-guidance-consideration-arrest-and) | 2026-12-16 | Fair review |
| S46 | Illinois BIPA (Justia) | [740 ILCS 14/15](https://law.justia.com/codes/illinois/chapter-740/act-740-ilcs-14/) | 2026-12-16 | Illinois biometrics |
| S47 | France Service Public | [Criminal record access](https://www.service-public.gouv.fr/particuliers/vosdroits/F14710?lang=en) | 2026-12-16 | Limits on third-party access |

### 17.2 Glossary

| Term | Meaning |
|---|---|
| IDV/KYC | Identity verification / know your customer; “core KYC” is Didit’s label for the modeled identity flow. |
| Liveness | A check that the camera is capturing a live person. |
| Face match | Comparison of the live capture and document portrait. |
| AML / PEP | Anti-money laundering / politically exposed person. |
| Adverse media | Public-source reporting used as a risk signal. |
| Criminal record | Result from an authorized criminal source, within its reported scope. |
| Pending case | A filed case without a final disposition. |
| FCRA | U.S. Fair Credit Reporting Act. |
| DPA / DPIA | Data processing agreement / data protection impact assessment. |
| Webhook | A provider event sent to Saayam. |
| Sandbox | A test environment for synthetic/non-production data. |
| Pass-through fee | A third-party registry or court fee added to the vendor charge. |

### 17.3 Open questions for leadership

- Which duties qualify as safeguarding roles, and in which countries can Saayam justify screening?
- What are actual monthly applicants, country/document pairs, exemptions, and current review times?
- Which roles need watchlist screening, if any, and who adjudicates possible matches?
- Who owns appeals, approves the data schedule and can authorize vendor outreach and acceptance of terms?
- Can the budget support an approved country-specific package and a reliable assisted path?
