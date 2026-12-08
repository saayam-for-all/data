# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | #694 (https://github.com/saayam-for-all/data/issues/694) |
| Author | Saachi Bhimanpalli (`saachib30`) |
| Date | 2026-12-07 |
| Version | 1.1 |
| Status | Draft – leadership, legal and engineering review required |
| Reviewers | Sahil / Sana / Monika (as designated by the team) |
| Scope of work done | Public pages only. No vendor accounts created, no vendor contacted, no real IDs or personal data used, and no credentials included. |

**Evidence labels:** Fact = public source linked in the appendix and checked on the date shown; Estimate = calculation with assumptions stated; Judgment = analyst assessment; Proposed = a suggested Saayam requirement or target beyond the issue. This is a documentation-only evaluation, not an implementation or procurement approval.

## 2. Executive summary (same as the separate Decision Brief)

**For:** CEO and Product Managers | **Issue:** #694 | **Prepared by:** Saachi Bhimanpalli (`saachib30`) | **Date:** 2026-12-07

**Full BRD (Word):** OneDrive share link to be added after upload. **Issue:** #694 (https://github.com/saayam-for-all/data/issues/694)

### Problem
Saayam needs to verify that a volunteer is the person they claim to be before promotion and, where lawful and role-relevant, assess criminal records and pending cases. The current Phase 1 process is described as manual and delegated to an external company, but actual review time, volumes, storage and decision controls have not been confirmed.

### Recommendation

| Job | Recommended | Runner-up |
|---|---|---|
| Identity: document, selfie, liveness | Didit | Veriff |
| Criminal screening | Checkr US Basic only for eligible roles/jurisdictions; authorized local route otherwise | Country-specific approved alternative |

**Do not approve production until:** actual country/document coverage is confirmed; legal/privacy owners approve each country/role screening route and retention terms; and engineering validates the sandbox, signed results and total cost.

### Estimated monthly cost (USD, list prices)

| Applicants/month | Identity check | Criminal screening for 10% | Total |
|---:|---:|---:|---:|
| 100 | $23.00 | $299.90 | $322.90+ |
| 500 | $142.40 | $1,499.50 | $1,641.90+ |
| 1,000 | $299.00 | $2,999.00 | $3,298.00+ |

The 10% screening share is an assumption, not an approved policy. Prices exclude taxes, retries, pass-through court/database fees and staff time. Didit costs assume eligibility for its published monthly credit model.

### Top three risks

| Risk | Response |
|---|---|
| Criminal records unavailable, incomplete or restricted in some countries | Maintain a country/role legal matrix and approved alternative |
| False matches or unsupported documents unfairly delay a volunteer | Human review, assisted retry and applicant appeal |
| Biometric and criminal data create privacy/security exposure | Minimize data, restrict access and approve retention/vendor terms |

### Decision needed
- ☐ Approve a sandbox-only evaluation of Didit, compared with Veriff.
- ☐ Approve a role- and country-specific criminal-screening policy.
- ☐ Approve a provisional monthly budget ceiling after reviewing volumes and scenarios.
- ☐ Name the legal and privacy owner.

### Decision record

| Decision | Owner | Date | Notes |
|---|---|---|---|
| Sandbox-only evaluation | Leadership | TBD | Synthetic data only; no production use |
| Screening policy and budget | Leadership / Legal | TBD | Country/role scope and cost ceiling to be confirmed |

**Next step:** Product/Operations confirms countries, documents, roles and volumes; Legal/Privacy approves the screening and data-handling gates; Engineering performs a synthetic-data sandbox comparison; leadership reviews results before procurement or any live pilot.

## 3. Business context and problem statement

**Why verification is needed.** Volunteers may interact with beneficiaries, access personal information or perform activities requiring safeguarding. An unreliable identity process can allow impersonation or forged documents, while an unreviewed background match can unfairly affect a legitimate applicant. [S1][L3][L4]

**How it works today.** The issue describes a Phase 1 manual review delegated to an external company. The precise workflow, responsible reviewer, review time, applicant volumes, document storage and deletion practices are not confirmed. These items must be validated with Product and Operations; no current-state implementation detail is assumed beyond the issue. [S1]

**Cost of doing nothing.** Inconsistent checks can increase onboarding effort, reduce trust and expose sensitive documents to unnecessary internal access. Manual review alone may not reliably detect document alterations, liveness spoofing or relevant records. No incident or workload figures are assumed.

## 4. Objectives and success criteria

All targets below are **Proposed** pilot targets, not existing service-level commitments.

| # | Objective | Measure | Proposed target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median time from complete upload to automated decision | 5 minutes or less | Sets a measurable applicant-experience goal while allowing exceptions |
| O-2 | Exception turnaround | Time to resolve flagged cases | 2 business days | Limits delays while preserving human review |
| O-3 | Cost per verified volunteer | Published identity-check cost, excluding background screening | $1.50 or less | Aligns with the stated low-cost requirement |
| O-4 | Country and document coverage | Actual applicant country/document combinations supported | 95% or more | Validates real mix rather than relying on vendor country-count claims |
| O-5 | Completion | Eligible applicants completing first attempt or assisted retry | 85% or more | Identifies friction and accessibility issues |
| O-6 | Human review | Failed, unclear or flagged results routed to authorized reviewer | 100% | Prevents automatic adverse decisions |
| O-7 | Screening availability | Pilot countries/roles with documented lawful screening route or approved alternative | 100% | Avoids assuming universal record availability |
| O-8 | Privacy | Cases with required notice and consent/authorization record | 100% | Establishes an auditable privacy control |

## 5. Scope

| In scope | Out of scope |
|---|---|
| Government-ID authenticity and validity checks | Building or deploying the integration |
| Selfie, liveness and face-match evaluation | Changing frontend, backend or database schemas |
| Country and document coverage assessment | Final volunteer-promotion rules or legal determinations |
| Separate criminal-record and watchlist screening assessment | Creating vendor accounts or contacting sales without maintainer approval |
| Cost, privacy, API, SDK, webhook and sandbox evaluation | Uploading real IDs or personal data to demos |
| Human review, exception and appeal requirements | Production procurement or automated rejection |

A sanctions, PEP, AML or adverse-media result is not equivalent to a comprehensive criminal-record search. [S2][S9]

## 6. Stakeholders and users

| Stakeholder | Role in the process | What they need |
|---|---|---|
| Volunteer applicant | Submits ID, completes selfie and receives notices | Clear purpose, accessible capture, retry and appeal route |
| Reviewer / admin | Reviews failed, unclear and flagged cases | Reliable status, limited report access and decision audit trail |
| Leadership | Chooses pilot, policy and budget | Comparable costs, risks, coverage gaps and decision gates |
| Engineering | Evaluates and later integrates provider | API/SDK documentation, authenticated results, sandbox and data model |
| Legal / privacy / safeguarding owner | Approves lawful use, notices, retention and screening | Country/role matrix, provider terms and human-review policy |
| Finance / procurement | Reviews commercial terms | Total monthly cost, minimums, pass-through fees and contract terms |

## 7. Current and target process

**Current process (Phase 1).** The issue describes manual review delegated to an external company. The person receiving uploads, review time, storage location, exact checks and final decision owner are unconfirmed and should be documented by Product/Operations before implementation. [S1]

**Target process.** The process separates identity verification from criminal screening and keeps a human decision-maker responsible for exceptions and final approval.

```mermaid
flowchart TD
 A[Volunteer starts onboarding] --> B[Privacy notice and consent / authorization]
 B --> C{Country and role: lawful route?}
 C -->|No or unclear| X[Legal / safeguarding review and approved alternative]
 C -->|Yes| D[Hosted government ID and live selfie capture]
 D --> E{ID result}
 E -->|Failed or unclear| F[Assisted retry or human review]
 E -->|Verified| G{Criminal screening required and available?}
 G -->|Yes| H[Separate authorized criminal-record search]
 G -->|No, permitted by policy| J[Authorized human reviewer]
 G -->|Unavailable or unclear| X
 H --> I{Report complete?}
 I -->|Potential match / incomplete| K[Restricted human review and applicant response]
 I -->|Complete| J
 K --> J
 F --> J
 X --> J
 J --> L[Approve, defer or decline with reason]
 L --> M[Audit event and approved retention / deletion]
```

**Proposed Saayam record:** applicant reference, provider session/report ID, check type, country, status, timestamps, reviewer decision/reason and retention deadline. Do not copy raw ID images, biometric templates or full criminal reports into Saayam systems by default.

## 8. Business requirements

Priority: Must = required for an acceptable initial solution; Should = strongly preferred; Could = optional enhancement. Requirements marked Proposed are analyst-added.

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Verify that a government-issued ID is genuine and valid | Identity assurance | Provider returns a documented result for a supported document | Issue |
| BR-02 | Must | Screen relevant criminal history/pending cases separately where lawful | Safeguarding | Country/role search scope and limitations documented; no global-clear claim | Issue |
| BR-03 | Must | Keep total verification cost as low as reasonably possible | Cost constraint | Compare 100/500/1,000 monthly scenarios, minimums and extras | Issue |
| BR-04 | Must | Support multiple countries and government-document types | International volunteers | Confirm actual country/document matrix before selection | Issue |
| BR-05 | Must | Provide API integration path for AWS Lambda, API Gateway, Python, Postgres and web frontend | Platform fit | API and sandbox documented; results retrievable securely | Issue |
| BR-06 | Should | Support live selfie, liveness and face match to ID | Reduce impersonation | Test synthetic liveness and mismatch scenarios; provide alternative route | Issue |
| BR-07 | Must | Record privacy notice and appropriate consent/authorization before checks | Privacy/legal | Approved notice and audit record available before live use | Proposed |
| BR-08 | Must | Route failed, unclear and flagged results to human review | Fairness/safeguarding | Reviewer can record outcome, date and reason for each exception | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Reduce exposure | Retention, deletion, access and vendor terms documented and approved | Proposed |
| BR-10 | Should | Provide accessible, mobile-friendly capture and assisted alternative | Applicant access | Test mobile/desktop and alternate process | Proposed |
| BR-11 | Should | Authenticate provider results and prevent duplicate processing | Result integrity | Signature validation and idempotent status handling tested | Proposed |
| BR-12 | Should | Maintain an audit record of each decision | Accountability | Audit captures status changes, reviewer and reason | Proposed |

A weighted score never overrides a Must requirement. An AML/watchlist feature does not satisfy BR-02 by itself. [S2][S9]

## 9. Market overview and shortlist

The shortlist was developed from public vendor pricing, product and developer documentation. No vendor was contacted and no account was created. Six identity providers and one separate screening provider are included.

| # | Provider | Job | Why shortlisted |
|---:|---|---|---|
| 1 | Stripe Identity | Identity | Named in the issue; Saayam has an existing Stripe account |
| 2 | Didit | Identity / optional AML | Named in the issue; published pricing and international IDV |
| 3 | ID.me | Identity | Named in the issue; international legal-ID and partner API documentation |
| 4 | Veriff | Identity | Public pricing, hosted capture and liveness |
| 5 | Sumsub | Identity / compliance | Public plans, IDV and compliance options |
| 6 | Persona | Identity | Configurable hosted/embedded workflows |
| 7 | Checkr | Criminal screening | Published US and international screening packages |

Vendor-reported country and document totals are marketing/product claims. They do not guarantee every applicant document or criminal record is supported. [S3][S4][S5][S6][S7][S8][S9]

## 10. Vendor evaluation

**Bottom line.** Didit is the highest-scoring cost-conscious identity-verification candidate, with Veriff the runner-up. Neither supplies a universal criminal-record search; Checkr or a legally authorized local provider must be assessed separately where role and country rules permit. [S2][S3][S9]

### 10.1 What each provider covers

Legend: Yes = public documentation describes the capability; Partial = conditional or limited; Add-on = separate paid feature; No evidence = no qualifying capability established. A watchlist is not a criminal record.

| Provider | Document check | Selfie / liveness | Watchlist | Criminal records | Countries claimed |
|---|---|---|---|---|---|
| Stripe Identity | Yes | Yes | No evidence | No evidence | 100+ countries |
| Didit | Yes | Yes | Add-on | No evidence of comprehensive criminal-record product | 220+ countries |
| ID.me | Yes | Product/workflow-dependent | No evidence | No evidence | International legal IDs; exact types vary |
| Veriff | Yes | Yes | Optional AML add-on | No evidence | 230+ countries/territories |
| Sumsub | Yes | Yes | Compliance-plan feature | No evidence of universal criminal product | 220+ countries |
| Persona | Yes | Yes | Plan/product-dependent | No evidence | Broad international reach; exact support varies |
| Checkr | Partial / selected packages | Not a standard selfie bundle | Yes | Specialist, country- and package-dependent | 200+ countries/territories for screening products |

### 10.2 Scores (analyst judgment)

Score: 0 = no evidence; 3 = adequate/conditional; 5 = strong published fit. Weighted points = score × weight ÷ 5. Weights follow the team template.

| What is scored | Weight | Stripe | Didit | ID.me | Veriff | Sumsub | Persona | Checkr |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Document authenticity | 20 | 5 | 5 | 5 | 5 | 5 | 5 | 1 |
| Selfie, liveness, face match | 10 | 4 | 5 | 3 | 5 | 5 | 5 | 0 |
| Criminal screening | 20 | 0 | 1 | 0 | 1 | 1 | 1 | 5 |
| Country and document reach | 15 | 3 | 5 | 4 | 5 | 5 | 4 | 3 |
| Cost and price clarity | 15 | 3 | 5 | 1 | 4 | 3 | 2 | 1 |
| Integration (API, webhooks, sandbox) | 10 | 5 | 5 | 3 | 5 | 5 | 5 | 5 |
| Privacy and security controls | 5 | 5 | 3 | 4 | 4 | 4 | 4 | 4 |
| Human review and exceptions | 5 | 4 | 3 | 4 | 4 | 4 | 4 | 4 |
| **Total / 100** | **100** | **65** | **80** | **55** | **79** | **76** | **70** | **54** |

**Ranking sensitivity (Judgment).** No—the top-three order does not change when cost weight increases from 15 to 30 and the other seven weights are proportionally reduced to keep the total at 100. Recalculated approximate scores are Didit 83.5, Veriff 79.2 and Sumsub 73.2; these remain the top three. The calculation is illustrative and does not override hard selection gates.

**Gates that a high score cannot override**
- [ ] Country and document support confirmed for the real applicant mix.
- [ ] Lawful criminal screening confirmed for each launch country and role.
- [ ] Privacy, retention and deletion terms approved.

### 10.3 Provider profiles

| Provider | Three strengths | Three limits | One surprise / caveat | Fit for Saayam |
|---|---|---|---|---|
| Didit | Public $0.33 full-check price; liveness/face match; API and sandbox | Monthly-credit eligibility; country mix needs testing; no comprehensive criminal product | Nov 2026 plan/credit model affects cash cost | Best initial IDV sandbox candidate if plan eligibility and retention pass |
| Veriff | 230+ countries claim; hosted capture; public per-check pricing | $49 minimum; human review on higher tier; country support needs testing | Essential does not include Plus human-review service | Strong runner-up if pilot results justify higher cost |
| Sumsub | IDV/liveness; API and sandbox; compliance options | $149 Basic minimum; $299 Compliance minimum; AML is not criminal record | Compliance plan's AML does not meet criminal-record requirement | Useful if broader compliance need justifies minimum |
| Stripe Identity | Hosted flow; API/test mode; existing Stripe relationship | $1.50/check; 100+ country claim; no criminal report | Existing payments account does not guarantee Identity approval | Convenient alternative after country and account eligibility check |
| Persona | Configurable workflows; hosted/embedded; API/webhooks | Contact-sales pricing; plan entitlements; no universal criminal record | Public cost comparison is not possible | Consider if workflow configuration offsets unknown commercial price |
| ID.me | Established identity provider; partner API; international legal-ID docs | Partner onboarding; variable document support; no public per-check price | Use-case approval may be required | Consider for defined partner use cases |
| Checkr | US packages; international screening; API/webhooks | Not a selfie IDV replacement; country-dependent scope; pass-through fees | International Basic may be adverse media rather than criminal records | Separate screening candidate only after country/role/legal scope confirmed |

## 11. Cost analysis

All prices are USD list prices from public vendor pages checked **2026-12-01**. They are estimates, not quotes. Each scenario assumes one completed identity check per applicant. Taxes, retries, staff time and unlisted fees are excluded unless stated.

### 11.1 Identity check: cost per month

| Provider / plan | Price per check | 100 applicants | 500 applicants | 1,000 applicants | Catch |
|---|---:|---:|---:|---:|---|
| Didit Free / Growth / Scale | $0.33 / $0.3168 / $0.297 | $23.00 | $142.40 | $299.00 | Credits; eligibility and monthly plan fee |
| Veriff Essential | $0.80 | $80.00 | $400.00 | $800.00 | $49 monthly minimum |
| Sumsub Basic | $1.35 | $149.00 | $675.00 | $1,350.00 | $149 monthly minimum |
| Stripe Identity | $1.50 | $150.00 | $750.00 | $1,500.00 | First 50 free offer; thereafter list price |
| Persona | Contact sales | Quote | Quote | Quote | Plan/contract-dependent |
| ID.me | Contact sales | Quote | Quote | Quote | Partner-specific |

**Didit calculation (Estimate):** at 100, 100 × $0.33 − eligible $10 credit = $23. At 500, 500 × $0.3168 − $115 credit + $99 plan fee = $142.40. At 1,000, 1,000 × $0.297 is covered by $350 credit, plus $299 plan fee = $299. Credits/discounts are subject to vendor terms and must be reconfirmed.

### 11.2 Criminal screening: cost per month (separate from identity)

| Provider / package | Price per check | What it covers | 100 applicants | 500 applicants | 1,000 applicants |
|---|---:|---|---:|---:|---:|
| Checkr US Basic | $29.99 | Limited US criminal search, SSN trace, sex-offender registry and global watchlist | $2,999 | $14,995 | $29,990 |
| Checkr US Essential | $59.99 | Adds unlimited county criminal search | $5,999 | $29,995 | $59,990 |
| Checkr US Complete | $94.99 | Adds state and federal criminal searches | $9,499 | $47,495 | $94,990 |
| Checkr International Basic | From $32 | Country-dependent criminal search or adverse media and watchlist | From $3,200 | From $16,000 | From $32,000 |

These screening columns assume every applicant is screened. Country-specific search scope, legal availability and pass-through fees must be confirmed. A missing record is not a clean record. [S9][S10]

### 11.3 Total for the recommended option

The 10% screening share is an illustrative scenario, not an approved policy. Checkr US Basic is modeled at $29.99 per report.

| Scenario | 100 applicants | 500 applicants | 1,000 applicants |
|---|---:|---:|---:|
| Identity check only (Didit) | $23.00 | $142.40 | $299.00 |
| Identity + screening for 10% | $322.90 | $1,641.90 | $3,298.00 |
| Identity + screening for 100% | $3,022.00 | $15,137.40 | $30,289.00 |

**10% formula:** Didit IDV cost + (applicants × 10% × $29.99). **100% formula:** Didit IDV cost + (applicants × $29.99). All totals are estimates and exclude pass-through fees, taxes, retries and staff time. For international Basic at $32 starting price, 100% combined estimates are $3,223.00 / $16,142.40 / $32,299.00; these do not establish that a qualifying check is available in every country.

### 11.4 What could raise the cost

- Didit monthly plan credits may be unavailable to organizations that do not meet eligibility terms; credits expire monthly.
- Checkr court/registry pass-through fees and country-specific packages can increase screening cost.
- Retries, failed/completed checks, manual review, translations, optional AML, proof-of-address, taxes, foreign exchange and higher service tiers are not included.
- Persona and ID.me require commercial quotes; no price is assumed.

### 11.5 For comparison: manual review

**Estimate:** 20 minutes per applicant × $25/hour = $8.33 per applicant. This is about $833.33 at 100 applicants, $4,166.67 at 500 and $8,333.33 at 1,000. This is an assumption, not a measured Saayam figure; manual review does not replace document-authenticity, liveness or criminal checks.

## 12. Integration and technical fit

The issue identifies a target environment of web frontend, API Gateway, Python on AWS Lambda, Postgres and an existing Stripe account. Engineering should confirm the current implementation before design approval. [S1]

**Proposed flow:** frontend requests a verification session; backend creates a pending record and calls the vendor API; applicant completes hosted capture; vendor sends a signed callback or exposes a result API; backend validates the event and retrieves authoritative status; Postgres stores minimal metadata; separate lawful screening runs if required; an authorized reviewer records the final decision. A browser redirect alone is not proof of success.

| Provider | Hosted / embedded capture | API / SDK | Result delivery | Test environment | Stack fit | Effort |
|---|---|---|---|---|---|---|
| Didit | Hosted / Web SDK | REST, Python SDK | Signed webhook + result retrieval | Sandbox | Strong Python/Lambda fit | Low–Medium |
| Veriff | Hosted / Web SDK | REST | Authenticated webhook | Trial / sandbox | API and hosted flow | Low–Medium |
| Sumsub | Hosted / WebSDK | REST / SDK | Signed webhook | Sandbox | Good, configuration effort | Medium |
| Stripe Identity | Hosted / Stripe.js | Stripe API / Python SDK | Stripe webhook | Test mode | Existing Stripe relationship may help | Low–Medium |
| Persona | Hosted / embedded | REST / SDK | Signed webhook | Sandbox/developer tools | Configurable, plan-dependent | Medium |
| ID.me | Hosted partner flow | Partner API | Partner-specific callback | Confirm partner access | Requires partner setup | Medium–High |
| Checkr | Hosted invitation | REST API | Signed webhook / report retrieval | Staging | AWS SNS option; separate screening workflow | Medium |

**Proposed common controls:** store keys in a secrets manager; never expose credentials in frontend code; verify vendor-specific webhook signatures; protect against replay, duplicate and out-of-order events; use idempotency; retrieve authoritative status; encrypt data; restrict reviewer access; redact logs; separate sandbox and production; define retention/deletion before live use.

**Proposed minimum record:** volunteer reference, provider, opaque session/report ID, check type, jurisdiction, status, timestamps, reviewer, reason code and retention deadline. Avoid copying raw ID images, biometric templates or complete criminal reports into Saayam's database by default.

## 13. Compliance, privacy and legal considerations

This section identifies issues for counsel; it is not legal advice. Legal approval is required before any real applicant is processed.

| Topic | What the rule / risk means | What Saayam must do before launch | Owner |
|---|---|---|---|
| Selfie and face match | May involve biometric/special-category data depending on jurisdiction and use | Confirm lawful basis, notice, consent suitability, alternative route and impact assessment | Legal / Privacy |
| Criminal records in EU/UK | Criminal-offence data is subject to additional legal conditions | Confirm country-specific lawful route and restrictions before collection/use | Legal |
| US background reports | FCRA and state/local rules may apply depending on purpose and relationship | Counsel confirms permissible purpose, disclosure/authorization, disputes and adverse-action steps | Legal |
| US biometric laws | State laws may impose notice, consent and retention duties | Review state-specific written notice/release and retention/deletion rules | Legal / Privacy |
| International criminal checks | Availability, pending-case scope, spent records and transfers vary by country | Maintain country/role matrix and authorized local route or approved alternative | Legal / Safeguarding |
| Provider restrictions | Contract may restrict use case, age, location or report type | Obtain written confirmation for intended volunteer use and plan | Procurement / Legal |
| Unavailable records | A missing or unavailable result is not a clean record | Define hold, alternative or escalation route; do not infer “clear” | Safeguarding |

**Proposed data policy (periods require counsel approval):**

| Data | Saayam keeps it? | Provider retention | Who can see it | Delete after |
|---|---|---|---|---|
| Status and reason code | Yes | Per contract | Authorized reviewers | Proposed 90 days after final decision |
| Provider session ID and timestamps | Yes | Per contract | Authorized reviewers / Engineering | Proposed 90 days after final decision |
| Consent/authorization record | Yes | Per contract | Legal / Privacy | Period approved by counsel |
| ID image and selfie | No by default | Provider terms vary | Provider and authorized vendor personnel | Confirm provider deletion terms |
| Full criminal report | No by default; status/reason only if approved | Provider terms vary | Restricted safeguarding/legal reviewers | Per legal retention schedule |

A watchlist match, arrest or pending case is not itself a conviction. A missing record does not establish that no criminal history exists. Every potential match or adverse result requires authorized human review and an applicant response/dispute path. [L1][L2][L3][L4][L5]

## 14. Risks, assumptions, dependencies and constraints

| # | Risk | Likelihood | Impact | What we do about it | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal checks unavailable or incomplete in a country | High | High | Country/role matrix and approved alternative route | Legal / Safeguarding |
| R-2 | Provider terms exclude the volunteer use case | Medium | High | Written use-case and contract confirmation before pilot | Legal / Procurement |
| R-3 | Screening cost exceeds budget | High | High | Role-based policy, volume model and budget cap | Finance |
| R-4 | False match or inaccurate record | Medium | High | Human review, applicant response and appeal | Safeguarding |
| R-5 | Unsupported documents or countries | Medium | High | Validate actual applicant document mix in sandbox | Product |
| R-6 | Pricing or free-credit terms change | High | Medium | Recheck pricing before approval; confirm quote and credit eligibility | Finance |
| R-7 | Sensitive data breach or excessive retention | Medium | High | Data minimization, least privilege, DPA and deletion validation | Security / Privacy |

**Assumptions:** 100/500/1,000 applicants are planning scenarios; 10% screening share is illustrative; 20-minute manual review and $25/hour are assumptions; list prices are not vendor quotes; actual country mix and volunteer-role policy are not yet supplied.

**Dependencies:** country/document mix, role policy, legal/privacy sign-off, budget, engineering confirmation, vendor sandbox terms and maintainer approval before any vendor account or sales contact.

**Constraints:** public information and synthetic sandbox data only; no real IDs or personal data; no credentials; no integration code or production deployment in this deliverable.

## 15. Recommendation

| Job | Recommended | Runner-up | Why |
|---|---|---|---|
| Identity: document, liveness, face match | Didit | Veriff | Didit has the lowest modeled IDV cost; Veriff is close in weighted score and has an assisted-review tier |
| Criminal screening | Checkr where lawful and suitable; authorized local route otherwise | Country-specific approved alternative | Checkr is a separate screening product; coverage and pending-case depth vary by country/package |

**Choose differently if**
- Veriff produces materially better completion, document performance, review outcomes or privacy terms in the sandbox; choose Veriff.
- Didit credit eligibility, retention or required document support fails validation; compare Veriff and Stripe Identity before selection.

**Not recommended.** Treating AML, sanctions, PEP or adverse-media screening as proof of a clean criminal record, or automatically rejecting a volunteer based on an unreviewed provider result.

**Before any award.** Confirm country/document support, lawful screening by role and country, and privacy/retention/deletion terms. The three gates in Section 10.2 must be satisfied.

**Questions for leadership**
1. Which countries and ID-issuing countries represent most applicants?
2. Which volunteer roles require screening, and what is the approved country/role policy?
3. What should happen when criminal screening is unavailable or prohibited?
4. Who owns legal/privacy approval, retention, vendor contracts and appeals?
5. What are actual monthly volumes and the budget ceiling?

## 16. Proposed next steps

A sandbox pilot with synthetic data tests the workflow, not real-world accuracy.

| # | Step | Owner | Due | Result |
|---:|---|---|---|---|
| 1 | Confirm countries, roles, volumes and budget | Product / Operations / Leadership | TBD | Country/role matrix and approved assumptions |
| 2 | Legal and privacy sign-off for notice, retention and screening routes | Legal / Privacy / Safeguarding | Before sandbox-to-live decision | Written approval gates |
| 3 | Sandbox test Didit and Veriff with synthetic data | Product / Engineering | After maintainer approval | Comparison of document, selfie, liveness and exception paths |
| 4 | Validate Checkr/local screening scope and price | Legal / Safeguarding / Procurement | Before any screening pilot | Country-specific scope and cost |
| 5 | Review results against Section 4 targets | Product / Finance / Engineering | After sandbox | Go, switch to runner-up or stop |
| 6 | Approve any live pilot separately | Leadership / Legal / Privacy | TBD | Written approval, consent and controls |

**Proposed synthetic test set:** valid and unsupported IDs, expired/poor-quality documents, document failure, selfie mismatch, liveness failure, pending result, duplicate/delayed webhook and API error. A 30-case test set may test workflow handling; it does not prove statistical accuracy. No live-user pilot without separate approval.

## 17. Appendix

### 17.1 Source register

Prices and vendor features are based on public pages reviewed **2026-12-01**. Recheck before procurement. Vendor claims do not prove contractual entitlement or local legal eligibility.

| ID | Source | URL | Date checked | Used for |
|---|---|---|---|---|
| S1 | Saayam Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-01 | Business needs and target stack |
| S2 | Didit pricing and November 2026 plans | https://didit.me/blog/new-pricing-november-2026/ | 2026-12-01 | Didit price, monthly credit and discounts |
| S3 | Veriff pricing | https://www.veriff.com/pricing | 2026-12-01 | Veriff price, minimum and feature tiers |
| S4 | Sumsub pricing | https://sumsub.com/pricing/ | 2026-12-01 | Sumsub price and monthly minimums |
| S5 | Sumsub identity verification documentation | https://docs.sumsub.com/docs/identity-verification | 2026-12-01 | ID/document capability |
| S6 | Stripe Identity | https://stripe.com/identity | 2026-12-01 | Stripe Identity features and price |
| S7 | Persona pricing | https://withpersona.com/pricing | 2026-12-01 | Persona commercial posture |
| S8 | ID.me Services API overview | https://docs.id.me/apis/services-api/overview | 2026-12-01 | ID.me partner API |
| S9 | Checkr pricing | https://checkr.com/pricing | 2026-12-01 | US and international package starting prices |
| S10 | Checkr international fees | https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees | 2026-12-01 | Country-dependent fees and screening scope |
| L1 | European Data Protection Board – data protection basics | https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en | 2026-12-01 | Personal and special-category data |
| L2 | UK ICO – criminal-offence data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/ | 2026-12-01 | Criminal-record processing |
| L3 | US FTC – background checks | https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know | 2026-12-01 | Third-party background reports and FCRA |
| L4 | US EEOC – arrest and conviction records | https://www.eeoc.gov/laws/guidance/questions-and-answers-about-eeocs-enforcement-guidance-consideration-arrest-and | 2026-12-01 | Fairness and use of arrest/conviction information |
| L5 | UK ICO – biometric data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/how-do-we-process-biometric-data-lawfully | 2026-12-01 | Biometric processing |

### 17.2 Glossary

| Term | Meaning |
|---|---|
| IDV / KYC | Identity verification / Know Your Customer |
| Liveness | Check that a live person is present, not a photo, screen or mask |
| Face match | Comparison of selfie/live capture with the ID photograph |
| AML | Anti-money-laundering screening; not a full criminal-record check |
| PEP | Politically exposed person |
| Adverse media | News/public-source search; not proof of a criminal conviction |
| FCRA | US Fair Credit Reporting Act |
| DPA / DPIA | Data Processing Agreement / Data Protection Impact Assessment |
| API / SDK | Application Programming Interface / Software Development Kit |
| Webhook | Server-to-server event notification |
| Sandbox | Test environment using synthetic data, not real applicant checks |

**Research limitations.** Public documentation does not guarantee contract eligibility or country-level availability. No live accuracy testing, vendor account setup, sales contact or real-data processing was performed. Legal sources are general guidance, not jurisdiction-specific legal advice.
