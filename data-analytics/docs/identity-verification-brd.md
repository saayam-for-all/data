# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | #694 |
| Authors | Mohammed Afaan Ansari, affan00733 |
| Date | 2026-12-06 |
| Version | 0.2 |
| Status | Draft |
| Reviewers | Sahil/Sana/Monika |
| Scope of work done | Public pages only. No accounts created, no vendor contact, no real IDs or personal data used, no credentials included. |

Labels used below: **Fact** (linked source and date), **Estimate** (formula shown), **Judgment** (opinion), **Proposed** (added beyond the issue).

## 2. Executive summary (same as the separate Decision Brief)

Problem. Saayam must confirm that a government ID is genuine, and that the person holding it is present, before that person is promoted to volunteer. Today the check is manual and is meant to be handed to an outside company, so it does not reliably detect a forged document or a criminal-record problem.

Recommendation.

Identity verification: Didit, runner-up Stripe Identity.

Criminal screening: Checkr Basic, only for United States roles that leadership names, and only where counsel confirms the check is lawful.

Do not approve until: real applicant countries and document types are confirmed on Didit, a lawful criminal-screening route is confirmed for each launch country and role, and privacy, retention and deletion terms are approved.

Estimated monthly cost (list prices, USD).

| Applicants per month | Identity check | Criminal screening for 0% of applicants | Total |
|---|---|---|---|
| 100 | $30.00 | $0.00 | $30.00 |
| 500 | $150.00 | $0.00 | $150.00 |
| 1,000 | $300.00 | $0.00 | $300.00 |

The screening share is an assumption: 0% until leadership names the roles and countries. Section 11 prices a separate 20% United States assumption. That amount is not in this total.

Top three risks.

1. Criminal records are unavailable or unlawful in many countries. A watchlist hit is not a criminal record.
2. A provider's terms may exclude volunteer screening, including US consumer-report rules.
3. List prices, free credits and court access fees change.

Decision needed from leadership.

- Approve a sandbox-only pilot of Didit.
- Approve the criminal screening policy: United States roles named by leadership, using Checkr only after counsel confirms it is lawful. No criminal check in other countries until a lawful route exists.
- Approve a budget ceiling of $500 per month for the identity pilot.
- Name the legal and privacy owner.

What happens next. The maintainer opens a Didit sandbox and engineering runs a test-data trial. Owner: maintainer and engineering. Date: within two weeks of approval.

| Decision | Owner | Date | Notes |
|---|---|---|---|
| Not yet taken | Leadership |  |  |
| Not yet taken | Leadership |  |  |

## 3. Business context and problem statement

Why verification is needed. After promotion, a volunteer can be matched to people who need help and can see request information. A forged ID, or a person who would fail a lawful criminal check, creates a safety and trust problem for the people Saayam serves.

How it works today. Phase 1 is manual and is intended to be delegated to an external company. **Assumption:** monthly volume, review minutes and where ID images are stored were not confirmed in this repository. **Fact:** the public web app is React and a separate mobile app repository is React Native (S19, S20, checked 2026-12-06).

Cost of doing nothing. Manual review stays slow and uneven as more countries join. Reviewers are not equipped to detect a forged document or a presentation attack. ID images and selfies, if kept without a retention rule, add privacy exposure. No incident counts are claimed.

## 4. Objectives and success criteria

All targets are **Proposed**.

| # | Objective | Measure | Proposed target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median time from upload to automated decision | 5 minutes | A volunteer should not wait on a manual queue for a clean document |
| O-2 | Exception turnaround | Time to resolve flagged cases | 2 business days | Humans must see failures without blocking the rest of the queue |
| O-3 | Cost per verified volunteer | Identity check cost at list price | $1.50 or less | Stripe's published document-and-selfie price is the ceiling (S2) |
| O-4 | Country and document coverage | Share of actual applicant countries and documents supported | 95% or more | Volunteers already come from many countries |
| O-5 | Completion | Applicants who finish first attempt or assisted retry | 85% or more | A check that people abandon does not protect anyone |
| O-6 | Human review | Flagged results routed to a reviewer | 100% | Automatic rejection of an unclear case is not acceptable |
| O-7 | Screening availability | Pilot countries and roles with a documented lawful route | 100% | A missing criminal route must be an explicit hold, not a silent pass |
| O-8 | Privacy | Cases with notice and consent recorded | 100% | ID images and face data need a recorded choice before capture |

## 5. Scope

| In scope | Out of scope |
|---|---|
| Government ID authenticity check | Building or deploying the integration |
| Selfie, liveness and face match | Volunteer promotion rules |
| Criminal and watchlist screening (separately) | Creating vendor accounts or contacting sales |
| Cost, coverage, privacy and integration fit | Legal advice or final legal approval |
| A sandbox pilot with test data only | Uploading a real ID or personal data |

## 6. Stakeholders and users

| Stakeholder | Role in the process | What they need |
|---|---|---|
| Volunteer applicant | Uploads ID, takes selfie, consents | A short notice, a phone-friendly capture, and a retry if the photo fails |
| Reviewer or admin | Reviews flagged cases, approves promotion | A clear pass, fail or review result, and a reason code |
| Leadership | Chooses vendor and budget | A single recommendation, a monthly cost, and the gates that block a go-live |
| Engineering | Integrates the provider | An API, webhooks, a sandbox, and a result that fits Lambda and Postgres |
| Legal and privacy owner | Signs off consent, retention, screening | A DPA, a retention period, and a lawful basis per country before any real applicant |

## 7. Current and target process

Current process (Phase 1). **Assumption:** the applicant uploads an ID in the app, a reviewer looks at it, and a person records approve or decline. Who holds the image, and for how long, was not confirmed.

Target process.

```text
Volunteer starts onboarding
        |
        v
Privacy notice and consent
        |
        v
Is verification lawful for this country and role?
        | no                         | yes
        v                            v
Hold, with a reason          Hosted ID capture and selfie
                                    |
                                    v
                     Document, liveness and face-match result
                           | fail or unclear          | pass
                           v                          v
                    Human reviewer            Role requires screening
                    records reason            and a lawful route exists?
                                              | no              | yes
                                              v                 v
                                       Identity-only      Separate criminal
                                       decision           screening
                                                          | unavailable or unclear
                                                          v
                                                   Human reviewer
                                                          |
                                                          v
                              Approve, defer or decline, with a reason
                                                          |
                                                          v
                         Audit record kept. Raw images are not stored by Saayam.
                         Data deleted on the approved schedule.
```

Records kept by Saayam (**Proposed**): applicant reference, provider session ID, check type, country, status, timestamps, reviewer decision and reason, retention deadline. No raw ID images, biometric data or full criminal reports.

## 8. Business requirements

A weighted score never overrides a Must.

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Verify that a government ID is genuine | Core trust need | The provider returns a document result, and a failed authenticity result cannot auto-promote | Issue |
| BR-02 | Must | Screen criminal history and pending cases where lawful, separately from identity | Safeguarding | Identity and criminal checks are separate steps. Where no lawful route exists, the case is held, not treated as clear | Issue |
| BR-03 | Must | Keep total cost as low as possible | Nonprofit budget | The chosen identity check is at or under $1.50 list price per completed check at 500 applicants a month | Issue |
| BR-04 | Must | Support many countries and the document types volunteers upload | International volunteers | The identity provider publishes support for passports, national IDs and driver's licenses in at least 100 countries | Issue |
| BR-05 | Must | Integrate by API with Lambda, API Gateway, Python, Postgres and the web front end | Platform fit | The provider documents a server API, a webhook or poll for the result, and a sandbox. The web app is React and the mobile app is React Native (S19, S20) | Issue |
| BR-06 | Should | Live camera capture with liveness and face match to the document | Reduce impersonation | A completed promotion path includes a selfie or liveness result matched to the document photo | Issue |
| BR-07 | Must | Record notice and consent before any check | Privacy law | No capture starts until a consent record exists for that applicant | Proposed |
| BR-08 | Must | Route failed, unclear and flagged results to a human reviewer | Avoid unfair automatic decisions | Every non-pass result is assigned to a reviewer and stored with a reason | Proposed |
| BR-09 | Must | Minimize, restrict and delete sensitive data | Reduce exposure | Saayam stores status and reason codes, not raw ID images or full criminal reports | Proposed |
| BR-10 | Must | Provide a sandbox with test data | No real IDs in demos | Engineering can finish a test session without a real document | Proposed |
| BR-11 | Should | Authenticate provider results before updating status | Prevent forged results | The Lambda accepts a result only after a signature or secret check, not from a browser redirect | Proposed |
| BR-12 | Should | Provide accessible, mobile-friendly capture with an assisted alternative | Avoid excluding applicants | The capture works on a phone, and a reviewer path exists when capture fails | Proposed |
| BR-13 | Should | Keep an audit record of each decision | Accountability | Each decision stores who decided, when, and the reason code | Proposed |

## 9. Market overview and shortlist

How providers were found and chosen. The search started with the three names in the issue, then public pricing and developer pages for two more identity products and one criminal-screening product. Sources are the vendors' own pages. No vendor was contacted and no account was created.

| # | Provider | Job (identity, screening or both) | Why shortlisted |
|---|---|---|---|
| 1 | Stripe Identity | Identity | Named in the issue; Saayam already has a Stripe account |
| 2 | Didit | Identity and watchlist | Named in the issue; publishes document, liveness and AML prices |
| 3 | ID.me | Identity | Named in the issue |
| 4 | Veriff | Identity and watchlist | Published per-check plans and a wide country list |
| 5 | Persona | Identity and watchlist | Published starter plan and a watchlist report |
| 6 | Checkr | Criminal screening | Published US criminal-search packages and a public API |

Watchlist and AML products are not treated as criminal-record checks.

## 10. Vendor evaluation

Bottom line. **Judgment:** Didit is the identity choice on score, published price and coverage. Stripe Identity is the runner-up because the Stripe account already exists, at a higher price and with no criminal product. No identity vendor here supplies a multi-country criminal record, so screening is a second service, and only where it is lawful.

### 10.1 What each provider covers

A watchlist or sanctions result is not a criminal record. The criminal column is not marked from a watchlist.

| Provider | Document check | Selfie and liveness | Watchlist | Criminal records | Countries claimed |
|---|---|---|---|---|---|
| Stripe Identity | Yes (S1) | Yes (S1, S2) | No evidence (S1) | No evidence (S1) | Over 100 (S1) |
| Didit | Yes (S4) | Yes (S6) | Yes, AML lists (S5) | No evidence of a court criminal record (S5) | Over 220 countries and territories (S4) |
| ID.me | Yes, document API (S8) | Partial; liveness packaging is not on the public price list (S8) | No evidence on the public API pages (S8) | No evidence (S8) | Not stated as a country count on the API overview (S9) |
| Veriff | Yes (S16) | Yes, liveness on self-serve plans (S15) | Yes, AML product (S17) | No evidence of a court criminal record (S17) | 230+ countries; 12,500+ documents (S16) |
| Persona | Yes (S13) | Yes (S13) | Yes, Watchlist Report (S12) | No evidence (S12) | Country count not published on the plan page (S11) |
| Checkr | No on the Basic package (S21) | No evidence on Basic (S21) | Yes, global watchlist on Basic (S21) | Yes, US national criminal search (S21) | United States workforce packages (S21) |

### 10.2 Scores (judgment)

Each cell is a score from 0 to 5. Points = score × weight ÷ 5. The total is points out of 100.

| What is scored | Weight | Stripe | Didit | ID.me | Veriff | Persona | Checkr |
|---|---|---|---|---|---|---|---|
| Document authenticity | 20 | 5 | 5 | 3 | 5 | 4 | 0 |
| Selfie, liveness, face match | 10 | 5 | 5 | 2 | 5 | 4 | 0 |
| Criminal screening | 20 | 0 | 0 | 0 | 0 | 0 | 4 |
| Country and document reach | 15 | 4 | 5 | 2 | 5 | 3 | 1 |
| Cost and price clarity | 15 | 4 | 5 | 1 | 4 | 3 | 4 |
| Integration (API, webhooks, sandbox) | 10 | 5 | 4 | 2 | 4 | 3 | 4 |
| Privacy and security controls | 5 | 4 | 3 | 3 | 3 | 3 | 3 |
| Human review and exceptions | 5 | 3 | 4 | 2 | 4 | 4 | 3 |
| Total (out of 100) | 100 | 71 | 75 | 34 | 72 | 55 | 45 |

Worked total for Didit: (5×20 + 5×10 + 0×20 + 5×15 + 5×15 + 4×10 + 3×5 + 4×5) ÷ 5 = 75. The same formula gives Stripe 71, Veriff 72, Persona 55, Checkr 45 and ID.me 34.

Does the ranking hold? If cost is weighted 30 instead of 15, Didit gains 15 points, and Veriff and Stripe gain 12 each. The top three stay Didit, then Veriff, then Stripe. No, the order does not change.

Gates that a high score cannot override. None are ticked. They are not confirmed yet.

- Country and document support confirmed for the real applicant mix
- Lawful criminal screening confirmed for each launch country and role
- Privacy, retention and deletion terms approved

### 10.3 Provider profiles

| Provider | 3 strengths | 3 limits | 1 surprise | Fit for Saayam (one sentence) |
|---|---|---|---|---|
| Stripe Identity | Published $1.50 document-and-selfie price (S2). First 50 verifications free (S1). Sessions API and sandbox (S3) | No watchlist or criminal product on the Identity pages (S1). ID-number lookup is a US SSN check at $0.50 (S2). Custom price only above 2,000 a month (S1) | The Stripe account removes a new-vendor signup, but it does not cover criminal screening | Best runner-up when staying on Stripe matters more than the lowest price |
| Didit | ID verification $0.15, passive liveness $0.10 in a workflow, face match $0.05 (S4). AML screening $0.20 is a separate check (S5). Sandbox sessions are free (S4) | AML is sanctions, PEP, adverse media and watchlists, not a court record (S5). A new commercial relationship. Prices changed on 1 November 2026 (S7) | One vendor can do the identity job and a watchlist, and still cannot do the criminal-record job | Best identity default on published price and coverage |
| ID.me | Document verification API exists (S8). Individuals are not the paying party. FedRAMP marketplace listing exists (S10) | No public per-check price (S8). The marketplace pilot is $50,000 for 12 months (S10). Access starts with an account manager (S8) | A free consumer account does not make the check free for Saayam | Not recommended until a maintainer-approved quote exists |
| Veriff | Self-serve plans from $0.80, with liveness included (S15). 230+ countries (S16). Decision and AML webhooks (S17) | Monthly minimums of $49, $99 and $209 (S15). AML is a separate product from the document decision (S17). No court-record product found | You pay for decisions, not retries (S15) | Strong identity alternative if Didit's terms fail review |
| Persona | Essential plan is $250 a month and includes 500 services, then $1.50 (S11). Watchlist Report covers 200+ lists (S12). Hosted flow and webhooks (S13) | API-only use is limited to Enterprise (S13). Growth pricing is contact sales (S11). Unused services do not roll over (S11) | 500 included services can be used up by extra report types, not only by applicants | Useful if leadership wants the watchlist inside the same suite and will accept the monthly fee |
| Checkr | Basic is $29.99 and includes a US national criminal search (S21). Public REST API (S22). Global watchlist is included on Basic and is still not the criminal search (S21) | US-centered (SSN trace). Court and database fees are extra (S21). Essential and Complete are $59.99 and $94.99 (S21) | The cheap package is still about 100 times the Didit identity check | Use only for named US roles after counsel confirms the volunteer use is allowed |

## 11. Cost analysis

Bottom line. Didit identity checks cost about $150 a month at 500 applicants. Criminal screening is $0 in the recommended total because the approved share is 0% until the policy exists.

How to read this section. Prices are USD list prices from the vendors' own pages, checked on 2026-12-06. Each applicant has one completed check. Taxes, retries, discounts and staff time are not included. "Contact sales" means no public price.

Identity formula (**Estimate**): Didit document $0.15 + workflow passive liveness $0.10 + face match $0.05 = $0.30 per applicant (S4). Monthly cost = $0.30 × applicants.

### 11.1 Identity check: cost per month

| Provider and plan | Price per check | 100 applicants | 500 | 1,000 | Catch |
|---|---|---|---|---|---|
| Didit, document + passive liveness + face match | $0.30 (S4) | $30.00 | $150.00 | $300.00 | $10 monthly credit may reduce the bill; it is not subtracted here (S4) |
| Stripe Identity, document and selfie | $1.50 (S2) | $150.00 | $750.00 | $1,500.00 | First 50 verifications free, so the first 100 can be $75.00 (S1) |
| Veriff Essential | $0.80 (S15) | $80.00 | $400.00 | $800.00 | $49 monthly minimum (S15) |
| Persona Essential | $250.00 a month for 500 services, then $1.50 (S11) | $250.00 | $250.00 | $1,000.00 | Counts services, not people; extra reports spend the allowance (S11) |
| ID.me | contact sales | quote | quote | quote | Marketplace pilot listed at $50,000 for 12 months (S10) |

### 11.2 Criminal screening: cost per month (separate from identity)

| Provider and package | Price per check | What it really covers | 100 | 500 | 1,000 |
|---|---|---|---|---|---|
| Checkr Basic, United States | $29.99 (S21) | US national criminal search, plus SSN trace, sex-offender registry and a global watchlist. Not a pending-case search outside the US. Court fees are extra (S21) | $2,999.00 | $14,995.00 | $29,990.00 |
| Didit AML | $0.20 (S5) | Sanctions, PEP, adverse media and watchlists. Not a criminal record (S5) | $20.00 | $100.00 | $200.00 |

These criminal columns assume every applicant is screened. Checkr Basic is a US package. Other countries need their own route and are not priced here.

### 11.3 Total for the recommended option

Identity line is Didit at $0.30. The 20% line screens that share with Checkr Basic at $29.99 and is an assumption, not the recommended approval.

| Scenario | 100 | 500 | 1,000 |
|---|---|---|---|
| Identity check only | $30.00 | $150.00 | $300.00 |
| Identity plus screening for 0% of applicants (recommended until policy) | $30.00 | $150.00 | $300.00 |
| Identity plus screening for 20% of applicants (assumption) | $629.80 | $3,149.00 | $6,298.00 |
| Identity plus screening for 100% of applicants | $3,029.00 | $15,145.00 | $30,290.00 |

20% formula (**Estimate**): applicants × 0.20 × $29.99, plus applicants × $0.30. At 100 applicants that is $599.80 + $30.00 = $629.80. At 500 it is $2,999.00 + $150.00 = $3,149.00. At 1,000 it is $5,998.00 + $300.00 = $6,298.00.

### 11.4 What could raise the cost

Didit: the $10 monthly credit expires and is not carried forward (S4). It does not add cost; it can only lower it.

Checkr: court and database access fees are passed through with no markup (S21). The added amount depends on the counties searched and is not included above.

Not priced: ID.me commercial identity checks, Checkr outside the United States, and any country that requires the applicant to request a police certificate.

### 11.5 For comparison: manual review

**Assumption, not a measured Saayam figure:** 20 minutes × $25 per hour = $8.33 per applicant, about $4,165 a month at 500 applicants. Manual review does not replace a document check, a liveness check or a criminal check.

## 12. Integration and technical fit

Target stack: React web front end (S19), React Native mobile app (S20), API Gateway, Python Lambda and Postgres, with an existing Stripe account. Store only status, provider session ID, timestamps and reason codes.

| Provider | Hosted or embedded capture | API and SDK | Result delivery (webhook or polling, how authenticated) | Test environment | Fit with the stack | Effort |
|---|---|---|---|---|---|---|
| Stripe Identity | Hosted Verification Session (S3) | Stripe API, including official Python libraries (S3) | Webhooks signed with the Stripe signing secret (S3) | Stripe test mode (S3) | Same Stripe account the team already uses | Low. No new vendor account if leadership accepts the higher price |
| Didit | Workflow link or hosted flow (S4) | REST API with an API key (S4, S6) | status webhooks (S6) | Sandbox quota, no charge (S4) | Python Lambda can create the session and store the status | Low. New vendor, but the API is small and the price is public |
| ID.me | Partner flow (S8) | Services API; key comes from an account manager (S8) | Callback URL on the transaction (S8) | Partner setup, not a public self-serve sandbox (S8) | Possible only after a sales relationship | High. No public price and no self-serve key |
| Veriff | Hosted page or media uploaded by API (S17) | REST API (S17) | Decision webhook and a separate AML webhook, HMAC signature (S17) | Trial called out on the pricing page (S15) | Fits Lambda plus webhooks | Medium. Two webhooks if AML is added later |
| Persona | Hosted or embedded inquiry (S13) | REST API; API-only is an Enterprise limit (S13) | Webhooks, including watchlist match events (S12) | Sandbox key (S13) | Hosted flow fits the web app; API-only may force a higher plan | Medium. Confirm the plan before promising a Lambda-only design |
| Checkr | No document capture on Basic (S21) | REST API, HTTP basic auth (S22) | Webhooks documented for reports (S22) | Separate test key so live checks are not billed (S22) | US screening only, after the identity step | Medium. Do not start it until counsel confirms volunteer use |

Common controls (**Proposed**). Keep API keys in a secrets manager. Verify webhook signatures. Handle duplicate and out-of-order events. Never treat a browser redirect as proof of success. Keep test and live environments separate.

## 13. Compliance, privacy and legal considerations

Bottom line. Counsel must approve the consent text, the retention schedule, and whether any criminal check is lawful for volunteers, before a real applicant is processed.

This section lists issues for counsel. It is not legal advice. A missing record is not a clean record. An arrest, a pending case, a watchlist match or an adverse-media result is not a conviction.

### 13.1 Rules and what Saayam must do

| Topic | What the rule says (source ID) | What Saayam must do before launch | Owner |
|---|---|---|---|
| Selfie and face match (biometric data) | GDPR treats biometric data used to identify a person as a special category (S23) | Record consent or another lawful basis, and offer a path that does not force a biometric check where the law requires one | Legal and privacy owner |
| Criminal records in the EU and UK | The UK Disclosure and Barring Service, not a private watchlist, is the official route for certain UK roles (S24) | Do not run a US criminal package on UK or EU volunteers. Confirm the legal basis per country | Legal and privacy owner |
| US background reports (FCRA) | The Fair Credit Reporting Act governs consumer reports used for employment and similar decisions (S25) | Counsel confirms whether a volunteer check is covered before any Checkr report is ordered | Legal and privacy owner |
| US state biometric laws | Several states regulate biometric identifiers and require notice and a retention schedule. A current official Illinois compilation URL was not available on 2026-12-06, so no section number is cited | Written notice, a public retention limit, and a deletion step before launch in those states | Legal and privacy owner |
| India criminal checks | Not confirmed from a government page in this pass | Hold criminal screening for India until counsel names the lawful route | Legal and privacy owner |
| Provider restrictions (use case, age, location) | Stripe Identity's public pages describe consent and data minimization (S1). Age and prohibited-use limits must be read in the provider terms before launch | Written confirmation that volunteer onboarding is an allowed use | Legal and privacy owner |
| Countries where criminal checks are unavailable | No global court API was found among the identity vendors (section 10.1) | Hold the applicant, or use an official local certificate. Do not mark the person clear | Reviewer |

### 13.2 Proposed data policy

Every period below is a proposal for counsel to approve.

| Data | Saayam keeps it? | Provider keeps it for | Who can see it | Delete after |
|---|---|---|---|---|
| Status and reason code | Yes | n/a | Reviewers | 24 months, or sooner if counsel sets a shorter period |
| Provider session ID, timestamps | Yes | n/a | Reviewers | 24 months |
| Consent record | Yes | n/a | Privacy owner | 24 months after the decision |
| ID image and selfie | No | Provider's own retention, to be read in the DPA | Provider only | Provider schedule, after counsel accepts it |
| Criminal report | No, status only | Provider | Restricted reviewers see the status, not the report | 24 months for the status |

## 14. Risks, assumptions, dependencies and constraints

Likelihood and impact are **Judgment**.

| # | Risk | Likelihood | Impact | What we do about it | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal records unavailable or incomplete in a country | High | High | Separate the criminal step. Hold the case when no lawful route exists | Legal and privacy owner |
| R-2 | Provider's terms exclude this use, for example employment or FCRA purposes | Medium | High | Read the terms before any sandbox account is created in Saayam's name. Do not order Checkr until counsel agrees | Legal and privacy owner |
| R-3 | Criminal screening cost exceeds the budget | High | Medium | Do not approve the 20% or 100% Checkr rows. The recommended ceiling is $500 for identity only | Leadership |
| R-4 | Watchlist or criminal false match | Medium | High | A person reviews every flag. A watchlist hit is not recorded as a conviction | Reviewer |
| R-5 | Unsupported documents or countries | Medium | Medium | Measure O-4 on the real applicant mix before go-live. Switch to Veriff or Stripe if Didit misses the mix | Engineering |
| R-6 | Prices or free tiers change | High | Medium | Re-check S2, S4 and S21 before signature. The $10 Didit credit is not in the recommended total | Leadership |
| R-7 | ID images kept too long | Medium | High | Saayam does not store the images. The deletion job follows the approved schedule | Privacy owner |

Assumptions. Volumes of 100, 500 and 1,000 are scenarios. The recommended screening share is 0%. The 20% share is an illustration for United States applicants only. Manual review time is 20 minutes. List prices ignore tax and court fees.

Dependencies. Country mix, the role policy, legal sign-off, the budget, and maintainer approval before any vendor account or sales contact.

Constraints. Public information and sandboxes only. No real IDs or personal data. No credentials. No integration code in this deliverable.

## 15. Recommendation

| Job | Recommended | Runner-up | Why |
|---|---|---|---|
| Identity: document, liveness, face match | Didit | Stripe Identity | Didit scores 75 against Stripe's 71, at $0.30 versus $1.50, and publishes 220+ countries (S4, S1) |
| Criminal screening | Checkr Basic, only for named United States roles, after counsel confirms it is lawful | No second vendor. Hold the applicant where Checkr does not apply | It is the only shortlisted product with a published US criminal search (S21). It is not approved for a global rollout |

Choose differently if.

The team must stay on the existing Stripe account: choose Stripe Identity for the document and selfie, and still do not treat that as criminal screening.

Didit's terms reject volunteer onboarding: choose Veriff (score 72) and re-check the monthly minimum.

Not recommended. ID.me, because there is no public per-check price and the only public package found is a $50,000 yearly pilot (S10).

Before any award. The three gates in section 10.2 must be ticked.

## 16. Proposed next steps

A sandbox pilot with synthetic data tests the workflow, not real-world accuracy.

| # | Step | Owner | Due | Result |
|---|---|---|---|---|
| 1 | Confirm countries, roles, volumes and the $500 identity ceiling | Leadership | Before any vendor account | A written country list and role list |
| 2 | Legal and privacy sign-off on consent, retention and screening routes | Legal and privacy owner | Before any real applicant | Gates in section 10.2 ticked or explicitly deferred |
| 3 | Sandbox test of Didit and of Stripe Identity, test data only | Engineering, after the maintainer creates the sandbox | Two weeks after step 2 | A webhook reaches Postgres with status and session ID only |
| 4 | Pilot with a small group of consenting volunteers, separately authorized | Leadership | After step 3 | Completion, time and cost measured against section 4 |
| 5 | Measure against the section 4 targets | Engineering and reviewers | End of the pilot | Go, switch to the runner-up, or stop |

## 17. Appendix

### 17.1 Source register

Prices and features come from the vendor's own pages. Legal points come from official or primary legal pages. A competitor's page is not used as a fact about another vendor. Each page was opened on the date below.

| ID | Source name | URL | Date checked | Used for |
|---|---|---|---|---|
| S1 | Stripe Identity | https://stripe.com/identity | 2026-12-06 | Document and selfie coverage, free tier, country claim |
| S2 | Stripe pricing | https://stripe.com/pricing | 2026-12-06 | $1.50 verification and $0.50 US lookup |
| S3 | Stripe Identity documentation | https://docs.stripe.com/identity | 2026-12-06 | API, webhooks, test mode |
| S4 | Didit pricing | https://docs.didit.me/getting-started/pricing | 2026-12-06 | $0.15, $0.10, $0.05, $0.20, sandbox, $10 credit |
| S5 | Didit AML screening | https://didit.me/products/aml-screening/ | 2026-12-06 | Watchlist scope, not a court record |
| S6 | Didit liveness | https://docs.didit.me/core-technology/liveness/overview | 2026-12-06 | Passive and active liveness |
| S7 | Didit pricing change | https://didit.me/blog/new-pricing-november-2026/ | 2026-12-06 | Price change date 1 November 2026 |
| S8 | ID.me Services API | https://docs.id.me/apis/services-api/overview | 2026-12-06 | Document API and account-manager access |
| S9 | ID.me APIs overview | https://docs.id.me/apis/overview | 2026-12-06 | API surface |
| S10 | ID.me AWS Marketplace listing | https://aws.amazon.com/marketplace/pp/prodview-35b2ffl56ywso | 2026-12-06 | $50,000 pilot |
| S11 | Persona plans | https://help.withpersona.com/articles/6oZbzp7jb7AWGClF5vpY3K/ | 2026-12-06 | $250 plan and 500 services |
| S12 | Persona Watchlist Report | https://help.withpersona.com/articles/UQGaDEhkQ7TLAMJsjuXiX/ | 2026-12-06 | Watchlist, not criminal records |
| S13 | Persona API introduction | https://docs.withpersona.com/api-introduction | 2026-12-06 | API-only Enterprise limit, sandbox |
| S15 | Veriff pricing | https://www.veriff.com/pricing | 2026-12-06 | $0.80 plan and monthly minimums |
| S16 | Veriff countries | https://www.veriff.com/supported-countries | 2026-12-06 | 230+ countries |
| S17 | Veriff webhooks | https://devdocs.veriff.com/docs/webhooks-guide | 2026-12-06 | Decision and AML webhooks |
| S19 | Saayam webapp | https://github.com/saayam-for-all/webapp | 2026-12-06 | React web front end |
| S20 | Saayam mobile app | https://github.com/saayam-for-all/mobileapp | 2026-12-06 | React Native mobile app |
| S21 | Checkr pricing | https://checkr.com/pricing | 2026-12-06 | $29.99 Basic criminal package |
| S22 | Checkr API introduction | https://docs.checkr.com/apis/introduction | 2026-12-06 | API and test-key warning |
| S23 | GDPR, Regulation (EU) 2016/679 | https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679 | 2026-12-06 | Biometric data as a special category |
| S24 | UK Disclosure and Barring Service | https://www.gov.uk/government/organisations/disclosure-and-barring-service | 2026-12-06 | Official UK criminal-record route |
| S25 | US Fair Credit Reporting Act, 15 USC 1681 | https://www.law.cornell.edu/uscode/text/15/1681 | 2026-12-06 | Consumer-report rules |
| S26 | Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-06 | Requirements, template and submission rules |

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
