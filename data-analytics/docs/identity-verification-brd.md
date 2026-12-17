# Identity verification for volunteer onboarding

Business requirements and vendor evaluation

## 1. Document control

| Field | Value |
| --- | --- |
| Title | Identity verification for volunteer onboarding |
| Issue | [Saayam for All #694](https://github.com/saayam-for-all/data/issues/694) |
| Author | Purnendu Kale (ipurnendu26) |
| Date | 16 December 2026 |
| Version | 0.3, revised after review of PR #775 |
| Status | Draft |
| Reviewers | Sahil, Sana and Monika |
| Scope of work done | Public documentation and pricing review only. No vendor contact, account creation, live checks, personal data, credentials or integration code. |

### What leadership needs to decide

**Proposed**  Authorize a synthetic test of two identity providers. Decide separately who needs a criminal search and what to do if a required record cannot be obtained. The first decision can proceed while the second is under legal review.

**Estimate**  At 500 applications, moving from 100 to 500 US screening reports raises the monthly starting cost from $6,164 to $30,160. Choosing which roles require screening has a larger budget effect than changing identity providers. Section 11 shows the calculation.

### How to read the evidence

| Label | Meaning |
| --- | --- |
| Fact | Public source or project requirement. Source IDs refer to dated links in section 17.1. Vendor claims still require testing. |
| Estimate | Calculation from the stated unit prices and assumptions. |
| Judgment | An assessment of evidence, fit or risk by the author. |
| Proposed | A target, policy or action that leadership has yet to approve. |

The decision brief appears in section 2. Section 10 compares vendors. Section 16 lists open decisions. The appendix includes the source register, glossary and requirement matrix.

## 2. Executive summary

### Problem

Saayam must verify identity before promoting a volunteer. Manual review can miss forged IDs and gaps in criminal records.

### Recommendation

| Job | Recommended | Runner-up |
| --- | --- | --- |
| ID, selfie and liveness | Didit | Stripe Identity, if Stripe permits this use |
| Criminal screening | Checkr Essential for US roles with unsupervised contact, where lawful | Approved local search or hold the case |

Didit has the lowest published ID cost. Before launch, confirm ID coverage, lawful screening by role and country, and privacy and deletion terms.

### Estimated monthly cost (USD, list prices)

| Monthly US scenario | 100 applicants | 500 applicants | 1,000 applicants |
| --- | --- | --- | --- |
| Didit only at $0.33 per applicant | $33 | $165 | $330 |
| Didit + Checkr Essential at $59.99 for 20% | $1,232.80 | $6,164 | $12,328 |
| Didit + Checkr US Basic+ at $29.99 for 10% | $332.90 | $1,664.50 | $3,329 |
| Didit + Checkr Essential at $59.99 for 100% | $6,032 | $30,160 | $60,320 |

We assume 20% need screening. The 10% comparison uses Checkr Basic (“Basic+” here), which omits unlimited county searches. These starting prices exclude Didit’s $10 monthly credit, fees, tax, retries and staff time.

**Proposed cap**  Round $6,164 up to the next $500, or $6,500. That leaves $336 (5.5%). Ten extra Essential reports raise the total to $6,763.90. Pause new orders before exceeding the cap and seek Finance approval.

### Top three risks

| Risk | What we do about it |
| --- | --- |
| A required record is unavailable | Hold the case for a lawful alternative. |
| The wrong person matches | Require human review and an appeal. |
| Sensitive files remain on record | Test deletion before any live check. |

### Decision needed

☐ Approve a sandbox pilot with synthetic data for both Didit and Stripe Identity.

☐ Decide which US roles require a criminal record search.

☐ Set the $6,500 monthly cap for 500 applicants and 100 Essential reports.

☐ Name a legal and privacy owner before any live checks.

### Decision record

| Decision | Owner | Date | Notes |
| --- | --- | --- | --- |
| Pilot and scope | Leadership | Pending | No live use approved |
| Spending limit | Finance lead | Pending | Confirm fees first |

**Next step**  By 22 December 2026, Volunteer Operations should confirm the country mix, roles and volumes.

## 3. Business context and problem statement

**Why verification matters**  A volunteer may communicate with people seeking help. If someone uses a stolen ID, that person could gain trust under a false identity. A genuine document alone cannot establish suitability for a role.

**Current process (S1)**  Saayam plans to delegate manual verification to an external company in phase one. The vendor, applicant mix, review time and storage arrangements remain unconfirmed.

**Cost of delay (judgment)**  Manual queues may grow and reviewers may apply different standards. Multiple copies of IDs increase privacy exposure. Saayam has no measured loss or incident baseline for this analysis.

## 4. Objectives and success criteria

**Proposed**  Report results by role, country and device. Separate identity turnaround from the time required to obtain records.

| ID | Objective | Measure | Target | Reason |
| --- | --- | --- | --- | --- |
| O-1 | Identity speed | Median upload to automated decision | ≤5 min | Finish in one visit |
| O-2 | Exceptions | Flagged cases resolved in two business days | ≥90% | Limit delays |
| O-3 | Identity cost | All ID fees including retries ÷ verified people | ≤$1.50 | Compare with Stripe (S5) |
| O-4 | Coverage | Share of actual country and ID pairs supported, by volume | ≥95% | Avoid broad exclusions |
| O-5 | Completion | Starts completed after at most one assisted retry | ≥85% | Expose capture friction |
| O-6 | Human review | Flagged results routed to a person | 100% | Prevent automatic refusals |
| O-7 | Screening | Launch roles and countries with a lawful route or hold rule | 100% | No silent gaps |
| O-8 | Privacy | Checks with recorded notice and required consent | 100% | Prove permission |

## 5. Scope

| In scope | Out of scope |
| --- | --- |
| Government ID authenticity | Building or deploying an integration |
| Selfie, liveness and face comparison | Changing volunteer promotion rules |
| Criminal records and separate watchlist signals | Opening accounts or contacting vendors |
| Cost, country reach, privacy and platform fit | Legal opinions or purchase approval |
| Proposed tests and escalation paths | Real applicants in demos or sandboxes |

## 6. Stakeholders and users

| Stakeholder | Role | What they need |
| --- | --- | --- |
| Applicant | Reads notice and submits evidence | Supported ID list, accessible capture, help and an appeal route |
| Reviewer or admin | Resolves exceptions and decides | Source, scope, reasons and an explicit unavailable status |
| Leadership | Sets risk and spending policy | Comparable prices and conditions for stopping |
| Engineering | Connects and operates services | Signed results, test cases and minimal storage |
| Legal and privacy owner | Approves the country and role policy | Lawful grounds, retention terms and proof of deletion |

## 7. Current and target process

**Current process (S1)**  In phase one, an external reviewer checks IDs manually. We assume the applicant sends the ID to the reviewer and a Saayam admin decides. Confirm who stores the ID.

**Proposed process**  Follow steps 1 to 4. Review failed matches manually. Hold cases with missing evidence.

```mermaid
flowchart TD
    accTitle: Volunteer identity and criminal screening
    accDescr: Verify consent and ID, review failures, check records if required and defer missing results before recording the decision.
    A["1. Consent and legal basis for this country and role?"]
    B["2. Is the ID genuine and does the live selfie match?"]
    E["Human review or assisted retry"]
    F["3. Does this role require a criminal search?"]
    G["Run the lawful criminal search"]
    H["Defer the case. Seek a lawful route."]
    I["4. Record the decision. Reviewer gives reasons to approve, defer or decline."]
    K["Delete records on schedule"]
    A -->|"Yes"| B
    A -->|"No"| H
    B -->|"Yes"| F
    B -->|"No or unclear"| E
    E -->|"Resolved"| F
    E -->|"Unresolved, defer"| I
    F -->|"Yes"| G
    F -->|"No"| I
    G -->|"Unavailable"| H
    G -->|"Result"| I
    H -->|"Defer only"| I
    I --> K
    classDef step fill:#E7F2FC,stroke:#5285A7,color:#133953
    classDef review fill:#FFF3D9,stroke:#B47A28,color:#67430A
    classDef hold fill:#FEECE6,stroke:#B96043,color:#7D3921
    classDef done fill:#E2F5EF,stroke:#36836B,color:#0F5744
    class A,B,F,G step
    class E review
    class H hold
    class I,K done
```

**Decision path**  Confirm consent and eligibility for the country and role before collecting an ID and live selfie. Review mismatches and defer unresolved cases. Run a separate criminal search when required. If records are unavailable, defer. A reviewer records the outcome and schedules deletion.

**Proposed record**  Store applicant and session references, check type, country, status, times, reason, reviewer and deletion date. Original evidence stays with the provider under approved retention terms.

## 8. Business requirements

BR-01 to BR-06 reflect issue #694 (S1). The remaining controls are proposed. A Must blocks approval until the combined workflow passes its acceptance test.

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
| --- | --- | --- | --- | --- | --- |
| BR-01 | Must | Authenticate a government ID | Prevent forgery | A valid test ID passes. An altered or expired one cannot pass automatically. | Issue |
| BR-02 | Must | Check criminal history and pending cases separately where lawful | Protect people receiving help | Record jurisdiction, source, period and pending-case scope. Hold every required gap for review. | Issue |
| BR-03 | Must | Minimize total cost | Protect the budget | Compare eligible routes at all three volumes with fees and retries. Require a quote within the cap. | Issue |
| BR-04 | Must | Support applicant countries and IDs | Avoid exclusions | Verify passports, licences and national IDs against the actual mix. Meet O-4 or obtain an approved alternative. | Issue |
| BR-05 | Must | Support web, Gateway, Python Lambda and Postgres | Fit Saayam’s stack | Demonstrate a test session, authenticated result and status update with no raw media stored. | Issue |
| BR-06 | Should | Match a live selfie to the ID | Reduce impersonation | Exercise a match, a mismatch and a replay. Route failures to review. | Issue |
| BR-07 | Must | Record notice and consent | Respect choice | Block capture without required consent. Record the notice version and time. | Proposed |
| BR-08 | Must | Review flags manually | Avoid unfair refusals | Every mismatch, unclear result or flag reaches an assigned reviewer with reasons. | Proposed |
| BR-09 | Must | Limit access and retention | Limit exposure | Deny unauthorized access. Verify deletion at both ends after the agreed deadline. | Proposed |
| BR-10 | Must | Provide test data and sandbox | Keep real IDs out | Simulate pass, review and fail without live credentials or personal data. | Proposed |
| BR-11 | Should | Authenticate results | Prevent false status | Reject a forged event. A duplicate cannot change an existing decision. | Proposed |
| BR-12 | Should | Offer assisted capture | Support more users | Test mobile, keyboard and camera refusal. Provide an accessible alternative. | Proposed |
| BR-13 | Should | Audit decisions | Explain outcomes | Reconstruct the actor, time, evidence type and policy version from a case ID. | Proposed |
| BR-14 | Must | Allow corrections and appeals | Resolve false matches | A dispute pauses action and a second reviewer records the resolution. | Proposed |
| BR-15 | Must | Separate watchlists from records | Avoid false clearance | A media or sanctions result cannot satisfy a required record search. | Proposed |
| BR-16 | Could | Report service quality | Detect gaps | Produce the eight measures by cohort with counts and missing values. | Proposed |

## 9. Market overview and shortlist

**Method**  I started with the three named candidates in S1, then compared public price pages, technical guides and country lists. I added two identity services with published rates and a separate record-search provider. I created no accounts and contacted no vendor.

| No. | Provider | Job | Reason for inclusion (judgment) |
| --- | --- | --- | --- |
| 1 | Stripe Identity | Identity | Existing Stripe relationship and hosted capture (S1, S8) |
| 2 | Didit | Identity and optional watchlists | Low public bundle price and mock testing (S13, S17, S20) |
| 3 | ID.me | Identity | Reusable wallet and assisted options (S24) |
| 4 | Veriff Premium | Identity and optional watchlists | Specialist review and deletion API (S28) |
| 5 | Sumsub Basic | Identity | Embeddable React flow and a published minimum (S32, S34) |
| 6 | Checkr | Criminal screening | US county search and country-specific limits (S38, S39) |

## 10. Vendor evaluation

**Judgment**  Didit leads for identity and Stripe ranks second. None of the reviewed packages establishes comprehensive criminal and pending-case coverage worldwide. Assess Checkr separately for each country and role.

### 10.1 What each provider covers

**Fact**  Yes means the feature is documented. Partial means an add-on, narrower check or unconfirmed scope. No evidence refers only to the cited material. Reach is the vendor’s stated footprint, including territories.

| Provider | ID check | Selfie and liveness | Watchlist | Criminal records | Reach |
| --- | --- | --- | --- | --- | --- |
| Stripe | Yes (S6) | Partial (S5, S7) | No evidence (S5) | No evidence (S5) | 100+ (S5) |
| Didit | Yes (S15) | Yes (S14) | Partial (S20) | No evidence (S20) | 220+ (S15) |
| ID.me | Partial (S21, S22) | Yes (S22, S23) | No evidence (S24) | No evidence (S24) | 200+ (S21) |
| Veriff | Yes (S28) | Yes (S28) | Partial (S28) | No evidence (S28) | 230+ (S29) |
| Sumsub | Yes (S33) | Yes (S32) | Partial (S32) | No evidence (S33) | 220+ (S33) |
| Checkr | Partial (S50) | Partial (S50) | Yes (S38) | Partial (S38, S39) | 200+ (S39) |

Stripe matches the selfie to an ID photo (S7). Confirm how it checks liveness. Checkr includes ID verification with Essential and offers it as an add-on to Basic (S38). Section 17.3 maps all 16 requirements.

### 10.2 Scores (judgment)

**Judgment**  The template gives 40 points to document and criminal checks because they answer separate trust questions. Reach and cost share 30. The other 30 cover live capture, integration, privacy and exception handling.

| Criterion | Weight | Stripe | Didit | ID.me | Veriff | Sumsub | Checkr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Document authenticity | 20 | 4 | 4 | 3 | 4 | 4 | 2 |
| Selfie, liveness and match | 10 | 4 | 5 | 4 | 5 | 5 | 2 |
| Criminal screening | 20 | 0 | 0 | 0 | 0 | 0 | 3 |
| Country and document reach | 15 | 4 | 5 | 4 | 5 | 5 | 3 |
| Cost and price clarity | 15 | 3 | 5 | 1 | 2 | 3 | 2 |
| API, webhooks and sandbox | 10 | 5 | 4 | 3 | 4 | 4 | 4 |
| Privacy and security controls | 5 | 5 | 4 | 3 | 4 | 3 | 2 |
| Review and exceptions | 5 | 5 | 3 | 5 | 5 | 2 | 3 |
| Total out of 100 | 100 | 65 | 71 | 49 | 64 | 63 | 52 |

**Method**  Rate each criterion from 0 (no evidence) through 3 (adequate) to 5 (strong). Add weight × rating ÷ 5. Ratings reflect documented fit. Actual accuracy is unknown.

**Checkr**  Document validation and a live selfie matched to the ID earn 2/5 each (S38, S50). Full credit requires evidence that these checks cover Saayam’s countries and ID types for volunteer screening.

**Sensitivity**  Doubling the cost weight from 15% to 30% moves Sumsub (62.5) ahead of Veriff (59.8) into third place. Didit (76.1) and Stripe (64.1) stay first and second. All other weights scale by 70/85.

**Required before selection**  ☐ Confirm the real ID mix.  ☐ Approve a lawful route per role and country.  ☐ Approve retention and deletion terms. No score overrides a Must.

### 10.3 Provider profiles

| Provider | Three strengths | Three limits or gaps | One surprise | Fit (judgment) |
| --- | --- | --- | --- | --- |
| Stripe | Hosted flow, manual review, retries (S6–S9) | Activation, use limits, liveness detail (S7, S8, S12) | Employment use restricted (S12) | Strong fallback if eligible. |
| Didit | Low cost, broad reach, mock cases (S13–S17) | Credit conditional, AML extra, deletion choices (S13, S19, S20) | Each completed feature bills (S14) | Test first for identity. |
| ID.me | Wallet, video help, wide ID list (S21, S24) | Quote, test access, biometric terms (S22, S24, S26) | Two test paths (S26) | Consider for assisted cases. |
| Veriff | Reach, specialists, deletion API (S28, S29) | Minimum, paid extras, simulated tests (S28, S30) | Retries included (S28) | Compare if queues grow. |
| Sumsub | React, test IDs, coverage (S33–S35) | Minimum, tiered AML, deletion access (S32, S37) | Low volume hits a floor (S32) | Consider for embedded capture. |
| Checkr | County, national, watchlist checks (S38) | Fees, access gaps, pending scope unclear (S38, S39) | Media can replace records (S39) | Use only for confirmed searches. |

## 11. Cost analysis

**Estimate**  For 500 applicants, $165 for Didit plus $5,999 for 100 US Essential reports totals **$6,164**. Multiply each rate by volume and apply monthly minimums. Exclude taxes, retries, staff, setup and court fees.

### 11.1 Identity check costs per month

| Provider and plan | Unit price | 100 | 500 | 1,000 | Billing detail |
| --- | --- | --- | --- | --- | --- |
| Didit Free | $0.33 (S13, S14) | $33 | $165 | $330 | ID, liveness, match and device. Excludes the $10 monthly credit. |
| Stripe Identity | $1.50 (S5) | $150 | $750 | $1,500 | First 50 free. Totals use list price. |
| ID.me | Contact sales (S24) | Quote | Quote | Quote | Assistance and minimum unknown |
| Veriff Premium | $1.89 (S28) | $209 | $945 | $1,890 | $209 minimum. Includes specialist review and a session deletion API. |
| Sumsub Basic | $1.35 (S32) | $149 | $675 | $1,350 | $149 minimum. AML costs extra. |

**Why Premium**  Veriff Essential costs $0.80 with a $49 monthly minimum (S28). I chose Premium so specialists can review uncertain matches and Saayam can delete sessions through the API.

### 11.2 Criminal screening costs per month

**Source**  Checkr, Pricing and Packages, [checkr.com/pricing](https://checkr.com/pricing), checked 16 December 2026 (S38). US Essential starts at $59.99 per report. Court and database fees may apply.

| Package | Starts at | Scope at 100% screening | 100 | 500 | 1,000 |
| --- | --- | --- | --- | --- | --- |
| US Basic | $29.99 (S38) | National search and watchlists | $2,999 | $14,995 | $29,990 |
| US Essential | $59.99 (S38) | Adds unlimited county searches. Confirm pending cases. | $5,999 | $29,995 | $59,990 |
| International Basic | $32 (S38, S39) | Records or media and watchlist. Contact sales by country. | $3,200 | $16,000 | $32,000 |

### 11.3 Total for the recommended option

| Monthly US scenario | 100 applicants | 500 applicants | 1,000 applicants |
| --- | --- | --- | --- |
| Didit only at $0.33 per applicant | $33 | $165 | $330 |
| Didit + Checkr Essential at $59.99 for 20% | $1,232.80 | $6,164 | $12,328 |
| Didit + Checkr US Basic+ at $29.99 for 10% | $332.90 | $1,664.50 | $3,329 |
| Didit + Checkr Essential at $59.99 for 100% | $6,032 | $30,160 | $60,320 |

**Assumptions**  Each applicant gets one Didit check. All totals exclude the $10 monthly work-email credit (S13). The 20% share is proposed. The 10% comparison calls Checkr Basic (S38) “Basic+” (S51). At 500 applicants, $165 + 50 × $29.99 = $1,664.50. Basic omits unlimited county searches.

### 11.4 What could raise the cost

**Proposed cap**  Round $6,164 up to the next $500 for a $6,500 cap. The $336 margin (5.5%) covers five extra Essential reports before fees. Ten add $599.90, bringing the total to $6,763.90. Pause new orders before exceeding the cap and seek Finance approval.

### 11.5 Manual review comparison

**Estimate**  At an assumed $25/hour for 10 minutes each, 100, 500 and 1,000 reviews cost $416.67, $2,083.33 and $4,166.67. ID, liveness and record checks still cost extra.

## 12. Integration and technical fit

**Fact**  The issue specifies API Gateway, Python Lambda, Postgres and an existing Stripe account (S1). The web repository lists React (S3). The mobile repo lists React Native and Expo (S4). Confirm which clients are deployed before choosing SDKs.

**Proposed**  Start with hosted capture or a vendor console where permitted. Later, a Lambda would create a session against an opaque applicant reference. A server-verified result would update the review queue. Only a reviewer could record the final decision.

| Provider | Capture | API and SDK | Result and authentication | Testing | Platform fit | Effort |
| --- | --- | --- | --- | --- | --- | --- |
| Stripe (S5, S8, S9, S11, S12) | Hosted redirect | Session API and SDKs | Verify Stripe signature and retrieve session | Preset test cases | Reuse account after activation | Low if use approved |
| Didit (S16–S18) | Hosted link or embedded | API, web and mobile SDKs | Check signed webhook against endpoint secret | Mock verdicts | React can open link | Medium for workflow setup |
| ID.me (S24–S27) | Hosted sign-in or guided flow | API, SDK and OIDC | Server exchanges code using client secret. Fetch claims. | Request ID sandbox | Map wallet to applicant | High for partner setup |
| Veriff (S28, S30, S31) | Web or mobile capture | Session API and SDKs | Verify webhook HMAC before updating case | Trigger test verdicts | Web flow fits React | Medium for event handling |
| Sumsub (S34–S36) | Embedded web capture | WebSDK and API token | Validate HMAC digest of raw body | Test templates | React wrapper available | Medium for token lifecycle |
| Checkr (S40–S42) | Hosted invitation | Report API. No SDK needed for polling. | Poll with server key. Partner hooks use HMAC. | Staging account | Separate tracking per report | High for country rules |

### Controls shared by all routes

**Proposed**  Keep keys in a secrets manager. Separate live and test environments. Reject invalid signatures and replayed events. Match the session to its applicant, apply each event once and reconcile out-of-order updates against provider status.

A browser redirect only resumes the interface. On timeout, leave the case pending and retry a status read before creating a second charge. Log opaque references and reason codes only.

### What engineering should prove

Run one successful case, one disputed match and one unavailable record end to end. Demonstrate that no raw evidence reaches Postgres, logs or analytics and that a delayed callback cannot reverse a reviewer’s hold.

## 13. Compliance, privacy and legal considerations

**Judgment**  Before real processing, counsel must approve the use case, legal basis, biometric alternative, screening scope, transfer terms, retention and dispute process for every launch jurisdiction. These are questions for counsel.

### 13.1 Rules and what Saayam must do

| Topic | Rule or evidence (fact) | Proposed action before launch | Owner |
| --- | --- | --- | --- |
| Selfie and face match | EU biometric identification requires an Article 9 condition as well as a lawful basis (S43). | Document both, offer a non-biometric path and assess high-risk processing. | Privacy |
| Criminal data in EU and UK | EU Article 10 limits processing. UK domestic authorization can require a Schedule 1 condition (S43, S44). | Record authority and safeguards separately per country. Consent alone may be insufficient. | Counsel |
| US consumer reports | FTC employment guidance covers permission and adverse-action steps (S45). | Determine whether FCRA applies to volunteers. Prepare notices, report access and dispute steps if required. | Counsel |
| Illinois biometrics | Where applicable, BIPA §15 requires written notice, release and published retention rules (S46). | Review face geometry, obtain release and enforce statutory destruction deadlines. | Privacy |
| England and Wales | DBS eligibility depends on duties, including volunteer work (S47). | Match each role to the permitted check level before requesting it. | Legal |
| France | Bulletin B3 is limited. The person or legal representative requests it (S48). | Confirm a lawful applicant-led route. Do not copy the certificate. | Legal |
| Canada | Vulnerable sector checks require qualifying duties and results go only to Canadian organizations (S49). | Confirm local eligibility and the receiving organization or hold the case. | Legal |
| Vendor terms | Stripe restricts employment and consumer-reporting uses (S12). | Confirm volunteer use, age and geography in writing for all services. | Legal |
| Unavailable checks | In restricted markets, Checkr may supply media results instead (S39). | Obtain country-level scope. Hold required gaps. Never infer clearance. | Ops |

### 13.2 Proposed data policy

**Proposed**  Counsel must approve these periods, processor contracts, transfers and legal holds. Periods start at final resolution. Provider time limits are requested terms, subject to written agreement (S10, S19, S22, S37, S43).

| Data | Saayam keeps | Provider target | Access | Delete after |
| --- | --- | --- | --- | --- |
| Status and reason | Yes | 30 days | Reviewers | 12 months |
| Session ID and times | Yes | 30 days | Restricted support | 90 days |
| Notice and consent | Yes | Contract term | Privacy lead | 24 months |
| ID, selfie and face template | No | ≤30 days | Provider only | Verify by day 30 |
| Criminal report | Status only | Legal minimum | Authorized reviewer | Verify at legal expiry |

## 14. Risks, assumptions, dependencies and constraints

**Judgment**  These ratings represent exposure before mitigation. They are planning assessments because no Saayam defect or incident history was available.

| ID | Risk | Likelihood | Impact | Proposed mitigation | Owner |
| --- | --- | --- | --- | --- | --- |
| R-1 | No records or incomplete search | High | High | Confirm jurisdiction, period and pending-case coverage. Hold missing results (S39). | Legal |
| R-2 | Provider terms exclude the role | Medium | High | Obtain approval for the intended use before testing live data (S12). | Legal |
| R-3 | Screening exceeds budget | High | High | Track fees weekly. Stop new orders at the approved cap (S38). | Finance |
| R-4 | False name or watchlist match | Medium | High | Verify identifiers and allow an appeal. Require a second reviewer. | Ops |
| R-5 | Unsupported country or ID | Medium | High | Test actual document pairs and offer a lawful alternative. | Product |
| R-6 | Prices or free tiers change | Medium | Medium | Use recurring rates without credits and refresh quotes quarterly. | Finance |
| R-7 | Biometrics outlive the case | Medium | High | Check deletion receipts for media and face templates separately (S19). | Privacy |
| R-8 | Delayed or duplicate events | Medium | High | Reconcile status and deduplicate charges before a retry. | Engineering |

**Assumptions**  Volumes, US mix, 20% and 10% screening shares, staffing rate and review time are assumptions. A real quote and measured baseline must replace them.

**Dependencies**  Operations must supply an aggregate mix. Leadership must set role policy and budget. Legal must sign off. Vendor contact and accounts require prior maintainer permission (S1).

**Constraints**  Use public information and synthetic test cases only. Exclude real IDs, personal data, credentials and implementation work from the evaluation (S1).

## 15. Recommendation

| Job | Recommended | Runner-up | Why (judgment) |
| --- | --- | --- | --- |
| Identity | Didit | Stripe Identity, if permitted (S12) | 71 vs 65. Didit saves $585 at 500 before screening. Stripe offers a familiar integration (S1, S5, S13). |
| Criminal screening | Checkr US Essential | Approved local authority route | Only for approved roles. Confirm county and pending-case scope. Hold unsupported cases (S38, S47–S49). |

**Choose differently**  Switch to Stripe if Didit misses coverage or deletion targets and Stripe permits this use. Revisit Veriff if human review capacity becomes decisive. Defer ID.me until a quote and the partner flow are available. Confirm all three gates in section 10.2 before an award.

## 16. Proposed next steps

**Proposed**  Leadership can authorize a synthetic comparison now. A live pilot requires a separate decision. The dates below are planning targets and move if approvals take longer.

| No. | Step | Owner | Due | Evidence for the decision |
| --- | --- | --- | --- | --- |
| 1 | Confirm country, ID and role mix, volumes and budget | Volunteer Operations | 22 Dec 2026 | Aggregate counts and approved scenarios |
| 2 | Review consent, vendor terms, screening law and retention | Legal and privacy | 8 Jan 2027 | Signed rules or holds per country and role |
| 3 | Test Didit and Stripe using approved synthetic fixtures only | Engineering and QA | 15 Jan 2027 | Outcomes, retries, exception handling and deletion evidence |
| 4 | If separately authorized, pilot with 30 consenting volunteers in eligible roles | Operations | 5 Feb 2027 | Observed completion, cost, time and disputes |
| 5 | Review section 4 targets and unresolved Musts | Leadership | 12 Feb 2027 | Proceed, switch providers, repeat the pilot or stop |

### How to evaluate the pilot

A sandbox tests workflow behavior. It cannot establish forgery detection rates or actual court access. Use provider test identities only after the maintainer approves access. If no identity sandbox is available, record BR-10 as unconfirmed.

| Synthetic case | Required result |
| --- | --- |
| Valid ID and selfie | One identity result. No automatic promotion. |
| Mismatch, expired ID or camera refusal | Route to a human or an approved alternative. |
| Pending court case or media-only match | Record the actual evidence and hold any required gap. |
| Duplicate callback or service outage | No duplicate billable session or premature approval. |
| Applicant disputes or requests deletion | Pause the decision and verify correction or deletion records. |

### Open questions for leadership

**Scope**  Must every applicant have a record check, or only defined roles? Does unsupervised contact include remote one-to-one communication? Which countries and document types launch first?

**Budget**  Will Finance allow a $6,500 vendor cap for the baseline month? Who handles court surcharges and the cost of an appeal?

**Authority**  Who owns legal sign-off, privacy requests and disputed cases? What evidence can replace an unavailable search? Keep a required check on hold until the answer is documented.

## 17. Appendix

### 17.1 Source register

**Fact**  Links open the sources checked on the dates shown. Vendor pages describe published features and prices. Saayam still needs to confirm performance, eligibility and country coverage.

| ID | Source name | URL | Date checked | Used for |
| --- | --- | --- | --- | --- |
| S1 | Saayam issue #694 | [Open](https://github.com/saayam-for-all/data/issues/694) | 2026-12-16 | Mandate and stack |
| S2 | Resubmission instructions | [Open](https://github.com/saayam-for-all/data/issues/694#issuecomment-7334062918) | 2026-12-16 | Templates and review |
| S3 | Saayam web manifest | [Open](https://github.com/saayam-for-all/webapp/blob/8d927903d5f1e70c22121b9cf73a3b16a708f53e/package.json) | 2026-12-16 | React dependency |
| S4 | Saayam mobile manifest | [Open](https://github.com/saayam-for-all/mobileapp/blob/e5de37c17f0edf8235153fbcee6cb681fd471086/package.json) | 2026-12-16 | React Native and Expo |
| S5 | Stripe Identity | [Open](https://stripe.com/identity) | 2026-12-16 | US price, reach and SDKs |
| S6 | Stripe document checks | [Open](https://docs.stripe.com/identity/verification-checks?type=document) | 2026-12-16 | Authenticity and review |
| S7 | Stripe selfie checks | [Open](https://docs.stripe.com/identity/verification-checks?type=selfie) | 2026-12-16 | Face comparison |
| S8 | Stripe hosted flow | [Open](https://docs.stripe.com/identity/verify-identity-documents?platform=web&type=redirect) | 2026-12-16 | Capture and test cases |
| S9 | Stripe outcomes | [Open](https://docs.stripe.com/identity/handle-verification-outcomes) | 2026-12-16 | Events and retries |
| S10 | Stripe redaction | [Open](https://docs.stripe.com/api/identity/verification_sessions/redact) | 2026-12-16 | Session erasure |
| S11 | Stripe webhook endpoints | [Open](https://docs.stripe.com/events/manage-webhook-endpoints) | 2026-12-16 | Signature verification |
| S12 | Stripe service terms | [Open](https://stripe.com/legal/ssa-service-terms) | 2026-12-16 | Stripe Identity, §2.2(h) |
| S13 | Didit pricing | [Open](https://didit.me/pricing/) | 2026-12-16 | Bundle and credit |
| S14 | Didit billing units | [Open](https://help.didit.me/billing-credits/what-counts-as-billable) | 2026-12-16 | Feature prices |
| S15 | Didit ID verification | [Open](https://didit.me/products/id-verification/) | 2026-12-16 | Documents and reach |
| S16 | Didit overview | [Open](https://help.didit.me/getting-started/what-is-didit) | 2026-12-16 | Hosted links and SDKs |
| S17 | Didit sandbox | [Open](https://help.didit.me/getting-started/sandbox-and-testing) | 2026-12-16 | Mock outcomes |
| S18 | Didit webhooks | [Open](https://help.didit.me/integration/webhooks-basics) | 2026-12-16 | Signatures |
| S19 | Didit data deletion | [Open](https://help.didit.me/data-privacy/delete-verification-data) | 2026-12-16 | Media and face template |
| S20 | Didit AML screening | [Open](https://didit.me/products/aml-screening/) | 2026-12-16 | Watchlist scope |
| S21 | ID.me accepted IDs | [Open](https://help.id.me/hc/en-us/articles/44484601223447-Accepted-IDs-by-country-and-ID-type) | 2026-12-16 | Countries and ID types |
| S22 | ID.me biometric consent | [Open](https://www.id.me/legal/biometric) | 2026-12-16 | Face use and retention |
| S23 | ID.me video selfie | [Open](https://help.id.me/hc/en-us/articles/360061369314-How-to-take-an-IDMe-video-selfie) | 2026-12-16 | Liveness flow |
| S24 | ID.me enterprise | [Open](https://www.id.me/enterprise) | 2026-12-16 | Wallet and assistance |
| S25 | ID.me developer guide | [Open](https://docs.id.me/home) | 2026-12-16 | API and SDK |

### 17.1 Source register (continued)

| ID | Source name | URL | Date checked | Used for |
| --- | --- | --- | --- | --- |
| S26 | ID.me test access | [Open](https://docs.id.me/integrations/deploy-and-monitor/launching-in-production) | 2026-12-16 | Sandbox and tokens |
| S27 | ID.me configuration | [Open](https://docs.id.me/guides/open-id-connect/configuration) | 2026-12-16 | Redirect and code exchange |
| S28 | Veriff plans | [Open](https://www.veriff.com/pricing) | 2026-12-16 | Fees, checks and deletion |
| S29 | Veriff document list | [Open](https://www.veriff.com/supported-countries) | 2026-12-16 | Country coverage |
| S30 | Veriff integrations | [Open](https://devdocs.veriff.com/docs/how-to-create-an-integration) | 2026-12-16 | Test decisions and HMAC |
| S31 | Veriff SDK guide | [Open](https://devdocs.veriff.com/docs/sdk-guide) | 2026-12-16 | Capture options |
| S32 | Sumsub pricing | [Open](https://sumsub.com/pricing/) | 2026-12-16 | Minimums and plan limits |
| S33 | Sumsub user verification | [Open](https://docs.sumsub.com/docs/user-verification) | 2026-12-16 | Checks and coverage |
| S34 | Sumsub WebSDK | [Open](https://docs.sumsub.com/docs/get-started-with-web-sdk) | 2026-12-16 | React and tokens |
| S35 | Sumsub sandbox | [Open](https://docs.sumsub.com/docs/test-in-sandbox) | 2026-12-16 | Test templates |
| S36 | Sumsub webhook manager | [Open](https://docs.sumsub.com/docs/webhook-manager) | 2026-12-16 | Digest verification |
| S37 | Sumsub August release | [Open](https://docs.sumsub.com/changelog/august-2026) | 2026-12-16 | Deletion requests |
| S38 | Checkr Pricing and Packages | [Open](https://checkr.com/pricing) | 2026-12-16 | US and global starting rates |
| S39 | Checkr global screening | [Open](https://checkr.com/international-background-checks) | 2026-12-16 | Record access and media |
| S40 | Checkr API quick start | [Open](https://docs.checkr.com/get-started/quick-start) | 2026-12-16 | Hosted flow and polling |
| S41 | Checkr integration guide | [Open](https://docs.checkr.com/apis/getting-started) | 2026-12-16 | Staging and consent |
| S42 | Checkr partner webhooks | [Open](https://docs.checkr.com/partners/webhooks) | 2026-12-16 | Signature scope |
| S43 | EU Regulation 2016/679 | [Open](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) | 2026-12-16 | Arts. 5, 6, 9, 10, 35 and 44 |
| S44 | UK ICO on offence data | [Open](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/) | 2026-12-16 | UK processing conditions |
| S45 | US FTC on reports | [Open](https://www.ftc.gov/business-guidance/resources/using-consumer-reports-what-employers-need-know) | 2026-12-16 | Employment process |
| S46 | US court on Illinois BIPA, p. 6 | [Open](https://www.govinfo.gov/content/pkg/USCOURTS-cand-5_25-cv-06911/pdf/USCOURTS-cand-5_25-cv-06911-1.pdf#page=6) | 2026-12-16 | §15(a) and (b), retention and release |
| S47 | UK DBS eligibility | [Open](https://www.gov.uk/guidance/dbs-check-requests-guidance-for-employers) | 2026-12-16 | England and Wales |
| S48 | France, Service Public | [Open](https://www.service-public.gouv.fr/particuliers/vosdroits/F14710) | 2026-12-16 | Access to bulletin B3 |
| S49 | Canada, RCMP | [Open](https://rcmp.ca/en/criminal-records/criminal-record-checks/vulnerable-sector-checks) | 2026-12-16 | Vulnerable sector checks |
| S50 | Checkr identity verification | [Open](https://checkr.com/background-check/identity-verification) | 2026-12-16 | Document and live selfie checks |
| S51 | Review of PR #775 | [Open](https://github.com/saayam-for-all/data/pull/775#issuecomment-7793235196) | 2026-12-16 | Basic+ comparison at 10% |

### 17.2 Glossary

| Term | Meaning |
| --- | --- |
| IDV or KYC | Identity verification or know your customer. Confirming that an ID is genuine and belongs to its presenter. |
| Liveness | Evidence that a live person is present during capture. |
| Face match | Comparison of a live face image with the ID photograph. |
| AML and PEP | Anti-money laundering and politically exposed person. Screening may flag risk for further review. |
| Adverse media | News or other reporting that may warrant inquiry. It cannot establish a criminal conviction. |
| FCRA and BIPA | US Fair Credit Reporting Act and Illinois Biometric Information Privacy Act. |
| DPA and DPIA | Data processing agreement and data protection impact assessment. |
| Webhook | A provider’s notification to Saayam about a change in status. |
| Sandbox | An isolated environment for simulated test cases. |
| HMAC and OIDC | A keyed message authentication code and OpenID Connect, an identity protocol. |
| API and SDK | Application programming interface and software development kit. |
| GDPR and DBS | General Data Protection Regulation and the UK Disclosure and Barring Service. |

### Reading a screening result

**Proposed**  Record exactly what the provider searched. An arrest, pending case, watchlist match or news item alone cannot establish a conviction. A reviewer must document relevance, check identity and offer a correction route.

| Status | What a reviewer should do |
| --- | --- |
| Complete within scope | Record the jurisdiction, search dates, record types and any exclusions. Continue under the role policy. |
| Flagged or disputed | Pause. Match identifiers, request correction and record the second review. |
| Unavailable or incomplete | Hold the case. Seek an authorized substitute or revise the role only under approved policy. |

### 17.3 Requirement coverage matrix

**Judgment**  D means a capability is documented for the stated scope. P means partial evidence, a plan restriction or a step Saayam must supply. U means the cited material does not establish coverage. No rating grants production approval.

| ID | Requirement | Stripe | Didit | ID.me | Veriff | Sumsub | Checkr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BR-01 | ID authenticity | D | D | P | D | D | P |
| BR-02 | Records and pending cases | U | U | U | U | U | P |
| BR-03 | Total cost | P | P | U | P | P | P |
| BR-04 | Country and ID mix | P | P | P | P | P | P |
| BR-05 | Platform API | D | D | D | D | D | D |
| BR-06 | Liveness and match | P | D | D | D | D | P |
| BR-07 | Notice and consent | P | P | P | P | P | P |
| BR-08 | Human review | P | P | P | P | P | P |
| BR-09 | Retention and deletion | P | P | P | P | P | U |
| BR-10 | Synthetic sandbox | D | D | P | D | D | D |
| BR-11 | Authenticated results | D | D | D | D | D | D |
| BR-12 | Accessible alternative | P | P | P | P | P | P |
| BR-13 | Audit record | P | P | P | P | P | P |
| BR-14 | Appeal and correction | U | U | U | U | U | U |
| BR-15 | Separate watchlist status | U | P | U | P | P | P |
| BR-16 | Quality reporting | P | P | P | P | P | P |

### Evidence by column

| Provider | Source IDs and limits on the comparison |
| --- | --- |
| Stripe Identity | S5–S12. Identity use restrictions still require a decision. |
| Didit | S13–S20. Verify the exact workflow and deletion settings. |
| ID.me | S21–S27. Verify partner access and obtain a price. |
| Veriff Premium | S28–S31. Confirm plan entitlements and live behavior. |
| Sumsub Basic | S32–S37. Verify conditional features and deletion rights. |
| Checkr | S38–S42 and S50. Confirm ID support and search scope for each role. |

A missing provider feature can be addressed through an approved Saayam process. For example, BR-14 still needs a named appeals owner even where a provider supports a retry. No provider received full credit for BR-02.
