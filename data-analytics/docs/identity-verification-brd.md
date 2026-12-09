# Identity verification for volunteer onboarding: BRD and vendor evaluation

## 1. Document control

| Field | Value |
|---|---|
| Title | Identity verification for volunteer onboarding: BRD and vendor evaluation |
| Issue | [#694](https://github.com/saayam-for-all/data/issues/694) |
| Authors | Yashaswi Gurram (GitHub: `Gyashaswi`) |
| Date | 2026-12-08 |
| Version | 0.5  aligned with official BRD and Decision Brief templates |
| Status | **Draft**  for leadership and legal review |
| Reviewers | Sahil / Sana / Monika (as listed in the official template) |
| Scope of work done | Public documentation only; no vendor accounts, sales contacts, real IDs, personal data or credentials. |

**Evidence labels:** **Fact** = cited external or repository information; **Estimate** = a calculation with its formula; **Judgment** = an analyst score or recommendation; **Proposed** = a new Saayam requirement or pilot target. Original source review: 2026-11-25; selected pricing spot-checked 2026-12-07. Facts must be reconfirmed before purchase.


## 2. Executive summary (same as the separate Decision Brief)

**Problem.** Saayam must verify a volunteer's identity before promotion and decide whether legally available criminal-record screening is required for their role. The first phase is planned as manual review by an external provider, without a confirmed uniform document/liveness and criminal-screening workflow.

**Recommendation.**

- **Identity verification:** Didit for ID authenticity, selfie match and liveness; runner-up Veriff.
- **Criminal screening:** Checkr or an authorized local records route only for designated high-trust roles, in countries where the check is legal and has adequate coverage.
- **Do not approve production use until:** real country/document support is validated, lawful country-by-role screening is confirmed, and privacy/retention/deletion terms are approved.

**Estimated monthly cost (USD, published list rates).**

| Applicants per month | Identity check (Didit) | Criminal screening for **10%** (Checkr US Basic) | Total |
|---:|---:|---:|---:|
| 100 | $23.00 | $299.90+ | **$322.90+** |
| 500 | $142.40 | $1,499.50+ | **$1,641.90+** |
| 1,000 | $299.00 | $2,999.00+ | **$3,298.00+** |

The 10% screening share is a **model assumption, not an approved Saayam policy**. Costs use the cheapest modeled monthly Didit plan and Checkr's $29.99 US Basic entry rate; totals exclude court/registry pass-through fees, taxes, retries and staff time. US Basic has limited criminal-search coverage; a deeper package may be needed.

**Top three risks.**

1. Some countries restrict or lack accessible criminal records; define approved alternatives or defer the application.
2. Face, ID or name-matching errors can disadvantage applicants; provide assisted retry, manual review and an appeal route.
3. Biometric and criminal data create privacy obligations; approve legal basis, vendor terms, access and retention before a live pilot.

**Decision needed from leadership.**

- ☐ Approve a **sandbox-only** comparison of Didit and Veriff using synthetic test data.
- ☐ Approve which **roles and countries** need criminal screening, and permissible alternatives.
- ☐ Approve a **proposed $2,000/month initial planning ceiling at 500 applicants** (based on 10% US Basic screening; change this if projected roles differ).
- ☐ Name the legal/privacy owner responsible for consent, vendor terms and retention.

**What happens next.** Operations identifies the top applicant countries and high-trust roles; legal/safeguarding reviews screening eligibility; engineering evaluates approved sandboxes with synthetic data. No procurement, vendor contact or live IDs are authorized by this draft.

## 3. Business context and problem statement

**Why verification is needed (Fact / issue):** Volunteers may interact with beneficiaries and access sensitive interactions after promotion. A forged/stolen ID or an incomplete safeguarding check could expose beneficiaries and damage trust. [R01]

**How it works today (Fact and assumption):** The issue describes a manual first phase delegated to an external company. **Assumption:** staff receive and visually inspect applicants' uploaded IDs before an authorized Saayam reviewer decides promotion; actual storage, volumes, handling time, and existing checks are **not confirmed**. [R01]

**Cost of doing nothing (Judgment):** Unstandardized checks create inconsistent review, more rework, longer onboarding and unnecessary exposure of ID images. An identity pass alone never establishes a clean criminal history; sensitive cases need a legally justified, separate screening process. [S07] [L03]


## 4. Objectives and success criteria

All targets below are **Proposed**, not vendor service-level guarantees.

| # | Objective | Measure | Proposed target | Reason |
|---|---|---|---|---|
| O-1 | Identity turnaround | Median upload-to-automated IDV decision | ≤5 minutes | Limits applicant wait; check time stamps |
| O-2 | Exception turnaround | Time to resolve flagged identity cases | ≤2 business days | Avoids indefinite pending status |
| O-3 | Cost per verified volunteer | Identity-only list-price cost per completed check | ≤$1.50 | Fits nonprofit budget before background reports |
| O-4 | Country/document coverage | Supported share of **actual** applicant country-ID combinations | ≥95% | Marketing country counts do not prove local-ID acceptance |
| O-5 | Completion | Complete on first attempt or assisted retry | ≥85% | Monitors camera/device accessibility |
| O-6 | Human review | Failed, unclear, watchlist and criminal matches sent to reviewer | 100% | Prevents unsupported automatic decisions |
| O-7 | Screening availability | Pilot countries and roles mapped to permitted check or alternative | 100% | No false claim of global criminal clearance |
| O-8 | Privacy | Notice and relevant consent/authorization recorded | 100% | Accountability for sensitive data processing |


## 5. Scope

| In scope | Out of scope |
|---|---|
| Government ID authenticity and document coverage | Building or deploying production integration |
| Selfie, liveness and facial match | Final volunteer promotion rules or automated approval |
| Separate criminal-history and optional watchlist-screening assessment | Vendor account creation or contacting sales without permission |
| Cost, coverage, privacy, compliance and technical-fit review | Legal advice or final counsel approval |
| Sandbox-only test plan and human-review workflow | Processing real IDs or applicant data in this task |


## 6. Stakeholders and users

| Stakeholder | Role in process | What they need |
|---|---|---|
| Volunteer applicant | Consents and completes ID/selfie checks | Simple mobile capture, accepted local documents, privacy details and assisted retry |
| Reviewer or admin | Resolves flags and makes promotion decision | Clear statuses/reasons, access restrictions, audit and appeal workflow |
| Leadership | Selects provider and budget | Reliable cost scenarios, coverage gaps, hard gates and pilot outcome |
| Engineering | Designs future integration | Hosted capture, Python/REST, signed webhooks, sandbox and minimal Postgres metadata |
| Legal and privacy owner | Approves sensitive-data processing | Country-by-role legality, notice/authorization, DPA, retention and deletion |


## 7. Current and target process

**Current process (Phase 1):** The issue proposes manual checks delegated externally. The exact recipient of uploads, reviewing contractor, storage system and final approval owner remain **unconfirmed assumptions**; operations must verify these details. [R01]

**Target process:** The volunteer consents, Saayam establishes legal eligibility by country/role, the identity provider checks ID and selfie, any failed/unclear result is reviewed, a separate legally permitted criminal check runs where required (with an unavailable-country branch), and an authorized human records approve/defer/decline and the deletion deadline.

```mermaid
flowchart TD
    A[Volunteer starts onboarding] --> B[Privacy notice and separate authorization]
    B --> C{Check lawful for this role and jurisdiction?}
    C -->|No / uncertain| X[Legal or safeguarding review and approved alternate route]
    C -->|Yes| D[Hosted government ID and live selfie check]
    D --> E{ID decision?}
    E -->|Failed / unclear| F[Assisted retry or accommodation]
    E -->|Passed| G{Criminal report required and available?}
    G -->|Yes| H[Authorized Checkr or local record search]
    G -->|No, permitted by policy| K[Human reviewer applies approved policy]
    G -->|Unclear| X
    H --> I{Report complete?}
    I -->|Hit / incomplete| J[Restricted review and applicant response]
    I -->|Complete| K
    J --> K
    F --> K
    X --> K
    K --> L[Recorded approve / defer / decline decision]
    L --> M[Audit event and retention or deletion schedule]
```

A vendor's **verified** signal never automatically promotes a volunteer; a watchlist or criminal-result hit is not by itself an automatic rejection. Future implementation may use Checkr's candidate invitations and `report.completed` events, with human oversight. [S08] [S17]

**Records kept by Saayam (Proposed):** applicant reference, provider/session ID, check type and jurisdiction, status/reason code, timestamps, reviewer decision and retention deadline. No raw ID images, biometric templates or full criminal reports stored in Saayam Postgres.

## 8. Business requirements

**Must** = needed before launch; **Should** = strong preference. **Proposed** means added beyond issue #694. A high vendor score cannot override a **Must** requirement. [R01]

| ID | Priority | Requirement | Rationale | Acceptance criterion | Origin |
|---|---|---|---|---|---|
| BR-01 | Must | Authenticate government-issued ID | Prevent document forgery | Provider supplies pass/fail/review with document type and country | Issue |
| BR-02 | Must | Screen legally accessible criminal history / relevant pending cases independently of IDV | Safeguarding | For each enabled country/role, record legally permitted source, scope, results and limitations; no unsupported "clear everywhere" claim | Issue |
| BR-03 | Must | Minimize predictable total spend | Nonprofit affordability | Costs for 100/500/1,000/month, minimums, retries and background add-ons documented before approval | Issue |
| BR-04 | Must | Support volunteer countries and uploaded passport/driver-license/ID variants | Global access | Coverage confirmed by country **and** document type for ≥95% of observed mix (proposed target) | Issue |
| BR-05 | Must | Support future AWS Lambda/Python/API Gateway/Postgres/web integration | Platform fit | Provider has documented API, authenticated webhook or polling, hosted/SDK capture and sandbox | Issue |
| BR-06 | Should | Live selfie, liveness and match to ID portrait | Reduce impersonation | Test live-capture and mismatch outcomes with synthetic fixtures; manual alternative exists | Issue |
| BR-07 | Must | Give explicit notice, lawful consent/other legal basis and separate screening authorization | Privacy and record-screening law | Signed-off notices, records of consent/authorization and legal country matrix before production | Proposed |
| BR-08 | Must | Human review of exceptions and safeguarding outcomes | Prevent unsafe or unfair automatic decisions | All hits, failures and unavailable searches move to reviewer queue; reason, reviewer and date recorded | Proposed |
| BR-09 | Must | Minimize and delete sensitive data | Reduce breach/legal exposure | Written retention schedule, access roles, vendor DPA and **demonstrated deletion/export behavior at the selected plan tier** approved | Proposed |
| BR-10 | Must | Provide a sandbox with synthetic test data and no real IDs | Safe public-only evaluation | Provider supplies documented test environment or fixtures; no real personal data processed | Proposed |
| BR-11 | Should | Authenticate provider results before updating status | Prevent spoofed or duplicated updates | Signed webhooks or authenticated polling, idempotency and no automatic promotion | Proposed |
| BR-12 | Should | Accessible and mobile-friendly capture with an assisted alternative | Avoid excluding volunteers | Browser/mobile test and documented fallback for unsupported IDs and camera access | Proposed |
| BR-13 | Should | Keep an audit record of each decision | Accountability | Store reviewer, timestamp, reason, check reference and retention expiry without raw evidence | Proposed |


## 9. Market overview and shortlist

**Fact / selection method:** Reviewed official pricing, product and developer documentation on 2026-11-25; selected pricing reviewed again on 2026-12-07. Candidates were chosen for published IDV or criminal-check capabilities, global reach, hosted capture, API fit and cost transparency. No vendor was contacted or registered. Stripe Identity, Didit and ID.me are explicitly required by issue #694. Vendor country-count claims are not validation of every real ID. [R01] [S01]–[S10]

| # | Provider | Job | Why shortlisted |
|---:|---|---|---|
| 1 | Stripe Identity | Identity | Existing Stripe account; named in issue [S03] |
| 2 | Didit | Identity + optional watchlists | Low-price global IDV; named in issue [S01] |
| 3 | ID.me | Identity | Government-oriented ID proofing; named in issue [S10] |
| 4 | Veriff | Identity + optional watchlists | International reach and hosted verification [S04] |
| 5 | Sumsub | Identity + AML on Compliance plan | KYC and screening breadth [S05] |
| 6 | Persona | Identity + optional screening | Flexible hosted workflows [S09] |
| 7 | Checkr | Criminal screening | Separate US/international report specialist [S07] |


## 10. Vendor evaluation

### 10.1 What each provider covers (public documentation; not live-tested)

Legend: **Yes** = documented, **Add-on** = optional/extra charge, **Partial** = related capability but not full criminal records, **No evidence** = cannot rely on it, **Specialist** = dedicated background-screening capability.

| Provider | Government ID authenticity | Selfie / liveness | AML / watchlists | Criminal-history / pending-case search | Document reach (vendor claim) | Public IDV price / commercial posture | Source |
|---|---|---|---|---|---|---|---|
| **Didit** | Yes | Yes | Add-on ($0.20 AML) | **No evidence of comprehensive criminal-record product** | Claims 220+ countries | $0.33 bundle; monthly credit conditions | [S01] [S02] |
| **Veriff** | Yes | Yes | Add-on ($0.64 AML) | **No evidence** | 230+ countries/territories, 12,500+ specimens | Essential $0.80; $49 monthly minimum | [S04] |
| **Sumsub** | Yes | Yes | Included in Compliance plan | **No evidence** | 220+ countries, 14,000+ ID documents | Basic $1.35; $149 minimum | [S05] [S06] |
| **Persona** | Yes | Yes | Available screening modules; confirm contract | **No evidence** | 200+ countries | **Contact sales**; startup eligibility restricted | [S09] |
| **Stripe Identity** | Yes | Yes (selfie match/live capture) | Not criminal screening | **No evidence** | Government IDs from 100+ countries | $1.50; first 50 free introductory offer | [S03] |
| **ID.me** | Yes | Yes in configured proofing flows; validate specific product | No evidence as criminal product | **No evidence** | ID documents from 230+ countries/territories; type varies | **Contact sales**; partner setup | [S10] |
| **Checkr** | ID verification available in selected packages/add-ons; **not evaluated as a selfie-IDV replacement** | No documented standard selfie bundle here | Yes, global watchlists | **Specialist** US criminal reports; international searches where legally available; pending-case visibility varies | Screening in 200+ countries/territories, by country/check | US Basic (limited criminal search) from $29.99; international Basic from $32 | [S07] [S08] |

**Crucial distinction:** A sanctions, politically exposed person (PEP), adverse-media or law-enforcement watchlist hit is *not* proof of a criminal conviction; no hit does *not* clear criminal history or pending charges. For example, Didit's own AML guidance distinguishes AML list results from criminal records. [S11]

### 10.1.1 Coverage against all business requirements

**Read first:** **Y** = marketed product capability; **P** = partial / conditional / requires Saayam process or contract; **N** = not a qualifying product capability; **?** = not confirmed from public sources. The matrix is an analyst assessment, **not certification, live testing or a promise that country-specific records exist**. BR-02 requires a separately authorized criminal-record source: AML/watchlist alone is **N** for that criterion. BR-07–13 are partly Saayam controls, not features any vendor can satisfy alone.

| Requirement | Didit | Veriff | Sumsub | Persona | Stripe | ID.me | Checkr |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **BR-01** ID document check | Y | Y | Y | Y | Y | Y | P |
| **BR-02** criminal records / pending cases | N | N | N | N | N | N | **P** |
| **BR-03** predictable low total cost | Y | P | P | ? | P | ? | P |
| **BR-04** actual-country/document coverage | P | P | P | P | P | P | P |
| **BR-05** AWS/Python/API + hosted flow | Y | Y | Y | Y | Y | P | Y |
| **BR-06** live selfie and face match | Y | Y | Y | Y | Y | P | P |
| **BR-07** legal consent/authorization | P | P | P | P | P | P | P |
| **BR-08** human review of exceptions | P | P | P | P | P | P | P |
| **BR-09** data minimization/deletion | P | P | P | P | P | P | P |
| **BR-10** accessibility/localization | P | P | P | P | P | P | P |
| **BR-11** authenticated result handling | P | P | P | P | P | P | P |
| **BR-12** accessible capture and fallback | P | P | P | P | P | P | P |
| **BR-13** audited reviewer decisions | P | P | P | P | P | P | P |

**Hard gates before selection:** independently confirm BR-01, BR-02 (where required), BR-04 and privacy/legal eligibility for the real countries/roles. A low weighted score or cheap AML feature never waives these gates. Checkr's BR-02 is partial because the published entry package and international records do not guarantee all local courts or pending cases. [R01] [S07] [L03]

### 10.2 Scores (Judgment; weights out of 100)

Weights reflect two hard trust needs plus global volunteer access: **ID authenticity 20%, selfie/liveness 10%, legally useful criminal/record capability 20%, actual country/document reach 15%, recurring price 15%, integration 10%, privacy controls 5%, assisted/manual handling 5%** (total **100%**). Scale **0–5**, where 0=no evidence, 3=adequate/conditional, 5=strong published fit. Unsupported capabilities receive conservative scores; scores are provisional until pilot/vendor terms. Weighted points = Σ(weight × score ÷ 5).

| Vendor | ID 20 | Live 10 | Criminal 20 | Reach 15 | Price 15 | API 10 | Privacy 5 | Review 5 | **Total / 100** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Didit | 5 | 5 | 1 | 5 | 5 | 5 | 3 | 3 | **80** |
| Veriff | 5 | 5 | 1 | 5 | 4 | 5 | 4 | 4 | **79** |
| Sumsub | 5 | 5 | 1 | 5 | 3 | 5 | 4 | 4 | **76** |
| Persona | 5 | 5 | 1 | 5 | 2 | 5 | 4 | 4 | **73** |
| Stripe Identity | 5 | 4 | 0 | 3 | 3 | 5 | 5 | 4 | **65** |
| ID.me | 5 | 4 | 0 | 5 | 1 | 3 | 4 | 5 | **61** |
| Checkr | 1 | 0 | 5 | 4 | 1 | 5 | 4 | 4 | **57** |

**Sensitivity check (Judgment):** If cost weight rises from 15% to 30%, taking 15 points from criminal-screening weight (20% to 5%), the IDV top three become Didit 92/100, Veriff 88/100, Sumsub 82/100. **No**, Didit, Veriff and Sumsub keep their order. This is a scenario calculation; screening-legality hard gates remain mandatory.

**Interpretation:** This ranking is a *directional shortlist score*, not a compliance pass. The seven vendors serve different functions, so Checkr is a **screening specialist**, not a failed IDV vendor. A high total score never overrides the hard gate for BR-02 or legal/privacy eligibility. IDV ranking does **not** mean Didit alone satisfies BR-02. Checkr's lower aggregate score reflects its different function; adding a background-check provider is mandatory wherever the role-specific legal policy requires a criminal search. Existing Stripe access does not automatically establish eligibility for Stripe Identity; confirm with Stripe. “Privacy” scores reflect publicly visible controls rather than an audited Saayam DPA. [S01]–[S10]

### 10.3 Provider profiles

- **Didit  leading IDV cost choice.** Document/liveness/face-match/device bundle, hosted workflow, API/webhooks/sandbox; very low published unit price. Surprise: as of **November 1, 2026**, Didit introduced a **$10 work-email monthly credit** instead of the older 500-free-check allowance; some older help/product pages still describe the old model, so use its dated announcement for pricing. [S12] Verify the provider's definition of a billable completed check and charges for retries during contracting. AML is not criminal records. **Limit:** confirm data-processing terms, regional documents and assisted-review routes. [S01] [S02] [S11]
- **Veriff  runner-up IDV.** Hosted page, robust reach, sandbox, APIs/webhooks; Essential $0.80 with $49 minimum. **Limit:** Essential does not include the human-review capabilities of Plus ($1.39; $99 minimum), and optional AML costs extra. [S04]
- **Sumsub  broad feature set.** 220+ country/document coverage, WebSDK/links and webhooks, Basic with IDV+liveness. **Limit:** Basic ($1.35; $149 minimum) **does not include AML screening**; Compliance ($1.85; $299 minimum) includes AML but **not a universal criminal background report**. [S05] [S06]
- **Persona  flexible workflow.** Hosted, embedded and mobile SDK flows, 200+ country ID coverage, API/webhooks, sandbox. **Limit:** standard per-check enterprise pricing not published; startup-program credit is not guaranteed to a nonprofit. [S09]
- **Stripe Identity  easiest existing-account candidate.** Prebuilt capture, API, 100+ country IDs, selfie verification, strong documented data controls. **Limit:** at $1.50/verification, costs more than Didit/Veriff at volume; no criminal history screening. [S03]
- **ID.me  high-assurance option.** Supports many countries' legal IDs and OAuth/partner APIs, with assisted/video pathways in selected flows. **Limit:** contract, use-case fit, partner testing arrangements and price require **contact sales**; available document *types* vary by country. [S10]
- **Checkr  criminal-screening complement.** US Basic includes national criminal database, sex-offender and global watchlist searches, **but no routine unlimited county/state/federal court coverage**; international Basic includes international criminal/**or adverse media** and global watchlists. **Limit:** country-specific scope, pass-through fees, and US Basic's limitations mean “no reportable hit” is not “no criminal record anywhere.” [S07] [S08]

## 11. Cost analysis

**Bottom line (Estimate):** At 500 applicants/month, the recommended Didit IDV costs **$142.40** and 10% Checkr US Basic reports cost at least **$1,499.50**, for **$1,641.90+ total** before pass-through fees (see below). All amounts are list-price scenarios, not quotes.

**Assumptions:** 100 / 500 / 1,000 completed identity checks per month; exactly one billable IDV bundle per applicant and, where noted, one paid criminal report for the stated share. No annual prepayment discounts, one-time trials, taxes, retries, support labor, court/registry pass-through fees or other product usage. Didit's Free credit requires an eligible work email; no incremental credit is assumed on top of the published **Growth $115** or **Scale $350** plan credit. The plan-minimizing calculations below use current **monthly** billing, not an enterprise quote. Published rates were spot-checked on 2026-12-07 for Didit, Veriff, Sumsub, Stripe and Checkr, but legal availability and product entitlements must be reconfirmed before purchase. [S12] [S14] [S07]

### 11.1 Identity and screening monthly cost (100 / 500 / 1,000)

| Vendor / scope | Model / important limits | **100** | **500** | **1,000** | Criminal report included? |
|---|---|---:|---:|---:|---|
| **Didit ID + selfie + liveness** | **$0.33/check**, select cheapest monthly Free / Growth / Scale | **$23.00** (Free) | **$142.40** (Growth) | **$299.00** (Scale) | No |
| Didit ID + AML/watchlist | $0.33 + $0.20/check; cheapest published monthly plan | **$43.00** (Free) | **$238.40** (Growth) | **$426.00** (Scale) | **No**  sanctions/PEP only |
| Stripe Identity, steady state | $1.50/check, 50 introductory checks free initially | $150 | $750 | $1,500 | No |
| Veriff Essential | $0.80/check, $49/month minimum; AI-only | $80 | $400 | $800 | No |
| Veriff Essential + AML | $0.80 + $0.64/check, plus plan minimum | $144 | $720 | $1,440 | No |
| Veriff Plus (assisted vendor review) | $1.39/check, $99 minimum | $139 | $695 | $1,390 | No |
| Sumsub Basic | $1.35/check; $149 minimum; **AML not included** | $149 | $675 | $1,350 | No |
| Sumsub Compliance | $1.85/check; $299 minimum; includes AML | $299 | $925 | $1,850 | No court report |
| Persona | **Contact sales** | Quote needed | Quote needed | Quote needed | No verified universal report |
| ID.me | **Contact sales** | Quote needed | Quote needed | Quote needed | No verified universal report |
| Checkr US Basic **alone** | $29.99+/report; **limited** US criminal coverage | $2,999.00+ | $14,995.00+ | $29,990.00+ | Partial US coverage |
| Checkr International entry **alone** | $32+/report; international criminal **or adverse-media**, by country | $3,200.00+ | $16,000.00+ | $32,000.00+ | Depends on country |
| **Didit ID + Checkr US Basic for 10%** | US Basic on 10% high-trust roles (illustrative only) | **$322.90+** | **$1,641.90+** | **$3,298.00+** | Only 10% screened |
| Didit ID + Checkr US Basic for 100% | IDV and US Basic on each applicant | **$3,022.00+** | **$15,137.40+** | **$30,289.00+** | Limited US scope |
| Didit ID + Checkr International entry for 100% | Country-dependent; base rate only | **$3,223.00+** | **$16,142.40+** | **$32,299.00+** | Varies; may be adverse media |

**How Didit plan costs were calculated (important):** Given monthly quantity `n` and list unit cost `u`, model cash expense as **plan fee + max(0, n × u × discount multiplier − included plan credit)**. Free = `max(0, n × u − 10)` (if eligible), Growth = `99 + max(0, n × u × 0.96 − 115)`, and Scale = `299 + max(0, n × u × 0.90 − 350)`. For example, with `n = 1,000` and `u = $0.33`, **Scale costs $299.00** (the discounted $297 usage is fully covered by its $350 credit), less than Growth's $300.80. With 500 ID checks, **Growth costs $142.40**, not $155; with 1,000 ID + AML checks, **Scale costs $426.00**, not $477. Plans are **alternatives**, not stackable: do not subtract an extra $10 Free credit from paid plans. This is our calculation, based on official rate/credit rules, not a vendor quote. [S12] [S14]

### 11.2 Criminal screening (separate from identity)

**Screening scope warning:** Checkr US Basic ($29.99+) includes a national criminal database search, sex-offender register and global watchlist; it is **not** a comprehensive all-courts search. Essential ($59.99+) adds county searches and Complete ($94.99+) adds state/federal searches. International entry screens may involve *adverse media instead of court records*, so coverage cannot be assumed to meet Saayam's pending-case requirement. Contract and country-level availability must be checked first. [S07] [S13]

### 11.3 Total option and potential extras

**Selected total scenarios:** IDV only = **$23 / $142.40 / $299**; IDV + Checkr US Basic for **10%** = **$322.90+ / $1,641.90+ / $3,298.00+**; IDV + Checkr US Basic for **100%** = **$3,022.00+ / $15,137.40+ / $30,289.00+** at monthly volumes of 100 / 500 / 1,000. The 10% share is an unapproved planning assumption.

**Hidden costs / sensitivity:** local court and registry charges, higher Checkr screening packages, rechecks/retries, paid completed-but-declined IDV steps, translations, optional NFC, AML monitoring, consent/adverse-action handling, international applicant assistance, taxes and foreign-exchange costs. A role mix of 10% is an unapproved example; 100% formal screening is about 10× the **background-report portion** of the 10% model, not 10× the whole budget. Do not claim a universal percentage surcharge on court fees. Didit bills completed **declined** feature checks as well. [S14] [S07] [S04]

### 11.4 Manual review comparison

**Manual visual review comparator  analyst scenario, not an observed baseline:** 20 minutes × $25/hour loaded staff time = **$8.33/applicant**; about **$833 / $4,167 / $8,333 per month** at 100 / 500 / 1,000 applicants. That is not equivalent to automated forgery detection, liveness or criminal-report coverage; Saayam must supply its real manual handling time, rework and labor costs. No background-check savings should be claimed without comparable scope.

## 12. Integration and technical fit

**Confirmed technical context:** The data repository documents AWS Lambda, Python and PostgreSQL (Aurora). The `saayam-for-all/webapp` `test` branch declares React 18, Vite and AWS Amplify. Issue #694 identifies API Gateway and an existing Stripe account as planning inputs. A separate native iOS/Android app **has not been confirmed**; evaluate mobile-browser capture first and ask the web/mobile owners before selecting native SDKs. [R01] [R02] [R03]

**Proposed asynchronous flow:** React starts onboarding → API Gateway/Python Lambda creates a provider-hosted IDV session → store a random applicant correlation ID and **pending** status in PostgreSQL → applicant completes hosted capture → vendor callback authenticates the server-side result (poll when needed) → determine role/country eligibility for a **separate** background report → Checkr or authorized local provider delivers the report → reviewer records approval/defer/decline → retention/deletion schedule starts. Never treat the browser redirect alone as a verified result.

| Provider | Capture / API and Python | Callback validation and test environment | Estimated future effort / qualification | Evidence |
|---|---|---|---|---|
| **Didit** | Hosted redirect or JS Web SDK; REST API and official Python **`didit-sdk`** (`Didit.sessions.create`, `retrieve_decision`) | **`X-Signature-V2`**, HMAC-SHA256 full-payload signature; SDK `didit.webhooks.verify`; free sandbox with synthetic scenarios | **Low**  strong Lambda/Python fit; confirm workflow eligibility, applicant coverage and retention | [S15] [S16] |
| **Stripe Identity** | Hosted flow or Stripe.js, official **`stripe`** Python SDK and Identity verification sessions | **`Stripe-Signature`** via `stripe.Webhook.construct_event`; Stripe test mode | **Low**  existing Stripe account helps, but Identity approval and a separate record-screening integration remain | [S03] [S20] |
| **Veriff** | Hosted page or JS SDK, REST API (Python `requests`/`httpx` wrapper) | **`X-HMAC-SIGNATURE`** and `X-AUTH-CLIENT`; 15-day test/trial | **Low–medium**  straightforward hosted flow; vendor manual review available on Plus, not Essential | [S04] [S18] |
| **Sumsub** | Hosted/WebSDK, REST API with App Token request signing | **`X-Payload-Digest`** with `X-Payload-Digest-Alg`; configured sandbox/test webhook | **Medium**  verification-level configuration, signature algorithms and multi-stage statuses | [S05] [S06] [S19] |
| **Persona** | Hosted/embedded inquiry flow, REST APIs and developer tools | Signed webhooks, sandbox for approved plan | **Medium**  inquiry-template setup and package entitlement confirmation | [S09] |
| **ID.me** | Hosted OAuth2/OIDC identity flow; services API | Partner-specific callbacks/authorization, test access by arrangement | **Medium–high**  procurement, use-case approval and configured flow add complexity | [S10] |
| **Checkr** | Hosted candidate invitation; REST API for candidates, invitations and reports | **`X-Checkr-Signature`** HMAC-SHA256 HTTPS webhooks or **AWS SNS** notifications; staging/test API | **Medium**  SNS fits AWS, but credentials, scope, authorization and adverse-action process are separate | [S07] [S08] [S17] |

**Proposed engineering security gates:** Verify signatures using the vendor-specified canonicalization/bytes (not one generic HMAC parser); require timestamp/replay checks where supported; apply idempotency by event ID and fetch the authoritative status before changing state. Checkr **does not guarantee webhook ordering**. For SNS, grant only scoped Publish permission; do not embed credentials in public source or the BRD. Store only minimal metadata (`volunteer_id`, provider, opaque session ID, jurisdiction, states, timestamps, reviewer and retention deadline), redact logs, and separate sandbox from production. **Vendor default retention may exceed the proposed 30–90-day window** (Didit currently lists up to one year on Free and longer on paid tiers); obtain contract/deletion capabilities before any real-data pilot. [S14] [S16] [S17]

## 13. Compliance, privacy and legal considerations

- **Biometric matching:** in EU/UK contexts, biometric data used to identify a person may be **special-category data**; lawful basis/Article 9 condition, transparency, risk assessment and consent suitability must be assessed. Explicit consent is *not automatically sufficient* when it cannot be freely refused. Provide an appropriate alternate process. [L01] [L02]
- **Criminal records:** GDPR Article 10 and local laws can restrict processing criminal-offence data even when a volunteer consents. Do not buy or retain records until a country-and-role legality assessment is approved. [L02] [L03]
- **US:** FCRA and similar state requirements **may** apply to third-party screening depending on the purpose and applicant relationship; do not assume every volunteer report is automatically covered or exempt. Counsel must confirm permissible purpose, disclosure/authorization, disputes, adverse-action rules and role-specific screening limits. [L04]
- **UK:** Eligible volunteer Standard/Enhanced DBS checks may be free; Basic DBS has a fee. Enhanced/Standard checks require legally eligible roles. A UK DBS check cannot comprehensively search other countries' records, including for a person who lived abroad. Do not mark international applicants “clear” solely on this basis. [L05] [L06] [L07]
- **Other countries:** criminal-certificate availability, consent, spent records, pending-case access, language, local service operators and transfer rules are **country-specific unknowns**. Leadership must first list the countries/roles; legal and vendor documentation must map each one before any real checks.
- **Controls (proposed):** separate identity and screening notices; purpose limitation, data minimization, DPA/vendor subprocessor and hosting review; encryption in transit/at rest; MFA and least-privilege access; no public URLs with personal data; data-subject deletion/access and breach-response plan; retention interval approved by counsel (do not invent a universal legal duration); human appeal and nondiscrimination procedures. [L01] [L02] [L03]

**Safeguarding rule:** a missing record is not a confirmed clean history, and a watchlist or pending-charge hit is not itself a conviction or automatic grounds to reject someone. An authorized reviewer must apply a written, lawful, role-relevant policy. [S07] [L03] [L04]

### 13.1 Rules and required decisions (for counsel)

| Topic | Rule / evidence | What Saayam must do before live use | Owner (proposed) |
|---|---|---|---|
| Selfie and face match | Special-category biometric rules may apply in EU/UK [L01] [L02] | Confirm lawful basis/Article 9 condition, clear notice, accessible alternate route | Privacy/legal |
| EU/UK criminal-offence records | National authorization needed; consent alone may not suffice [L03] | Approve country/role eligibility and minimal evidence policy | Legal/safeguarding |
| US third-party background reports | FCRA applicability depends on purpose; confirm volunteer context [L04] | Decide permissible purpose, authorization, dispute and adverse-action workflow | US counsel |
| Illinois biometric information | BIPA may require written release and published retention policy [L01] | Seek US state-law review before collection | US counsel |
| United Kingdom | DBS eligibility varies by role; overseas records remain incomplete [L05] [L06] [L07] | Select lawful DBS type and overseas-record fallback | UK counsel |
| US local/county records | US Basic is not a comprehensive court search [S07] | Confirm enhanced Checkr package where relevant | Safeguarding |
| No accessible criminal reports | Availability varies by country [L03] [S13] | Approve local certificate alternative or defer application | Safeguarding/legal |
| Provider use-case restrictions | Vendor product/use-case eligibility may vary [S03] [S07] | Confirm terms and data location before award | Procurement/legal |

### 13.2 Proposed data policy (subject to legal sign-off)

| Data | Saayam retains? | Provider retention | Access | Deletion / review proposal |
|---|---|---|---|---|
| Check status and reason code | Yes | As contracted | Authorized reviewer | Reassess annually; counsel sets period |
| Provider session ID and timestamps | Yes | As contracted | Reviewer/operations | Reassess annually; counsel sets period |
| Notice and consent/authorization record | Yes | As contracted | Privacy/legal | Retain per applicable legal obligations |
| Raw government-ID image and live selfie | **No** | Must verify actual vendor settings | Provider only | Proposed deletion within 30–90 days where lawful |
| Full criminal report | **No**, only status/reference | Country-dependent | Restricted safeguarding staff at provider | Legally approved minimal retention |


## 14. Risks, assumptions, dependencies and constraints

Likelihood and impact are **Judgments**; owners and mitigations are **Proposed**.

| # | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R-1 | Criminal records unavailable or incomplete in a country | High | High | Approve jurisdiction-by-role legal matrix and authorized alternate route | Legal/safeguarding |
| R-2 | Vendor terms exclude Saayam's volunteer-screening purpose | Medium | High | Confirm product use-case entitlement before contract or sandbox sign-up | Procurement/legal |
| R-3 | Criminal screening cost exceeds budget | High | High | Set spending cap; model 10% and 100% screening with court fees | Finance |
| R-4 | False watchlist/criminal match | Medium | High | Manual review and appeal; never automatically decline | Operations |
| R-5 | Unsupported countries or local ID variants | High | Medium | Pilot real country/document mix, provide alternative capture | Product |
| R-6 | Prices or monthly credits change | High | Medium | Recheck official rate card before purchase | Finance |
| R-7 | Biometric privacy, retention or security breach | Medium | High | DPA, data minimization, encryption, deletion tests and DPIA if needed | Privacy/security |
| R-8 | Duplicate or spoofed webhook result | Medium | High | Validate signatures/idempotency and require human promotion gate | Engineering |

**Assumptions:** 100/500/1,000 monthly applicant volumes are scenarios; 10% high-trust screening is an unapproved assumption; manual-review labor and Didit credit eligibility are illustrative. **Dependencies:** real country/ID mix, screening role policy, legal review, procurement budget and maintainer authorization for accounts/vendor contact. **Constraints:** public research and allowed sandboxes only; no real IDs, personal data, credentials, integration code or deployment. [R01]


## 15. Recommendation

| Job | Recommended | Runner-up | Reason (Judgment) |
|---|---|---|---|
| Identity: document, selfie, liveness | **Didit** | **Veriff Essential** | Didit leads provisional IDV score and is cheaper at modeled volume; verify actual local-ID pass rate and privacy controls [S01] [S04] |
| Criminal screening | **Checkr** where lawful and with an adequate package; approved local records route otherwise | Local legally authorized police/DBS/court certificate workflow | Different countries and roles require different authorized sources; watchlists are not a court record [S07] [L03] |

**Choose differently if** real applicant IDs fail Didit's capture testing: select Veriff after comparing pass/retry rates. If existing-account setup dominates cost and applicant documents are supported, consider Stripe Identity with a separate criminal-screening partner. [S03] [S04]

**Not recommended as a stand-alone criminal screening solution:** Didit, Veriff, Stripe Identity, Sumsub, Persona or ID.me, because no evaluated IDV bundle has evidenced universal court-record coverage. [S01]–[S10]

**Before any award:** country/document support, legal country-by-role screening and privacy/retention/deletion terms must be confirmed; a high weighted score does not waive any of them.


## 16. Proposed next steps

A synthetic sandbox pilot tests the **workflow**, not statistical accuracy on real applicant documents. Any live-user pilot requires separate consent, legal and leadership approval.

| # | Step | Owner (proposed) | Due (proposed) | Result / decision gate |
|---|---|---|---|---|
| 1 | Confirm top countries, document types, volumes and high-trust roles | Leadership / operations | Week 1 after approval | Country/role matrix and budget assumptions |
| 2 | Approve notices, retention and lawful criminal-screening routes | Legal / privacy / safeguarding | Weeks 1–2 | Written approval or blocked jurisdiction list |
| 3 | Test Didit and Veriff with synthetic test cases only | Engineering / product | Weeks 2–3 | Hosted capture, errors, webhook and deletion evidence |
| 4 | Plan a 30-person consented live pilot, **only if separately authorized** | Operations / legal | After legal sign-off | Measured completion and accuracy; no unauthorized PII |
| 5 | Compare provider outcomes with Section 4 targets and total cost | Product / finance / leadership | After pilot | Go, switch to runner-up or stop |

**Open questions for leadership (from the prior draft):** Which countries and ID types dominate applications? Which volunteer roles require formal criminal checks? Which authorized fallback applies in unsupported jurisdictions? What is the actual monthly volume/budget? Who reviews false positives and appeals? How are IDs currently stored? Is there a separate native mobile app? What is the final retention period and who signs vendor terms?


## 17. Appendix

### 17.1 Source register

**Original source-review date: 2026-11-25 unless noted; selected prices spot-checked on 2026-12-07.** Prices/features may change; source claims do not prove contractual entitlement or local legal eligibility. Public documentation and repository pages only.

| ID | Source (publisher) | Link | Checked |
|---|---|---|---|
| R01 | Issue #694 requirements (Saayam) | https://github.com/saayam-for-all/data/issues/694 | 2026-11-25 |
| R02 | Data repository contributing guide  Python/Lambda/Aurora (Saayam) | https://github.com/saayam-for-all/data/blob/test/data-engineering/CONTRIBUTING.md | 2026-11-25 |
| R03 | Webapp `package.json`  React/Vite (Saayam) | https://github.com/saayam-for-all/webapp/blob/test/package.json | 2026-11-25 |
| S01 | Current published full ID + optional AML list prices (Didit) | https://didit.me/solutions/ | 2026-11-25 |
| S02 | Current published ID + AML + free-credit model (Didit) | https://didit.me/products/aml-screening/ | 2026-11-25 |
| S03 | Identity product, coverage, privacy (Stripe) / USD pricing (Stripe) | https://stripe.com/identity ; https://stripe.com/pricing | 2026-11-25 |
| S04 | Self-Serve plans, fees, features, document coverage, sandbox (Veriff) | https://www.veriff.com/pricing | 2026-11-25 |
| S05 | Basic/Compliance pricing, monthly minimums and trial (Sumsub) | https://sumsub.com/pricing/ | 2026-11-25 |
| S06 | Global ID coverage (Sumsub Docs) / webhooks (Sumsub Docs) | https://docs.sumsub.com/docs/identity-verification ; https://docs.sumsub.com/docs/user-verification-webhooks | 2026-11-25 |
| S07 | US and international packages, screening coverage, pass-through fees (Checkr) | https://checkr.com/pricing | 2026-11-25 |
| S08 | Candidate invitations, API, staging and webhooks (Checkr Docs) | https://docs.checkr.com/apis/getting-started | 2026-11-25 |
| S09 | Pricing tiers and startup plan (Persona) / country coverage and workflows (Persona Docs) | https://withpersona.com/pricing ; https://help.withpersona.com/articles/5vXD7S7pQCq8Q9Z4RztxLw/ ; https://docs.withpersona.com/2026-09-29/inquiries | 2026-11-25 |
| S10 | International legal IDs and country-specific types (ID.me Docs) / Services API and sandbox (ID.me Docs) / enterprise (ID.me) | https://docs.id.me/guides/learn-more/supported-legal-ids ; https://docs.id.me/apis/services-api/overview ; https://docs.id.me/integrations/deploy-and-monitor/launching-in-production ; https://www.id.me/enterprise | 2026-11-25 |
| S11 | AML screen scope (Didit) | https://didit.me/products/aml-screening/ | 2026-11-25 |
| S12 | **Nov 1, 2026 pricing revision:** replacing 500-free-check allowance, $10/month credit, Growth/Scale credits and discounts (Didit official announcement) | https://didit.me/blog/new-pricing-november-2026/ | 2026-11-25 |
| S13 | International screening fees and country-specific checks (Checkr) | https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees | 2026-11-25 |
| S14 | Published monthly plan credit/discount rules and billable completed checks (Didit) | https://help.didit.me/billing-credits/how-pricing-and-credits-work ; https://help.didit.me/billing-credits/what-counts-as-billable | 2026-11-25 |
| S15 | Official Didit Python `didit-sdk`, webhook verification helper | https://docs.didit.me/integration/server-sdks/python | 2026-11-25 |
| S16 | Didit signed webhook formats, V2/timestamp and test scenarios | https://docs.didit.me/integration/webhooks | 2026-11-25 |
| S17 | Checkr signed webhooks, ordering and AWS SNS | https://docs.checkr.com/apis/webhooks | 2026-11-25 |
| S18 | Veriff webhook HMAC authentication and raw-payload rules | https://devdocs.veriff.com/docs/webhooks-guide | 2026-11-25 |
| S19 | Sumsub webhook `X-Payload-Digest` and algorithm header | https://docs.sumsub.com/docs/webhook-manager | 2026-11-25 |
| S20 | Stripe Identity outcome webhooks and signature verification | https://docs.stripe.com/identity/handle-verification-outcomes ; https://docs.stripe.com/webhooks/signature | 2026-11-25 |
| L07 | UK volunteer DBS eligibility and overseas-record limitations (UK government) | https://www.gov.uk/guidance/dbs-check-requests-guidance-for-employers | 2026-11-25 |
| L01 | Biometric data lawful processing (UK ICO) | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/how-do-we-process-biometric-data-lawfully | 2026-11-25 |
| L02 | Data protection basics, special/criminal-offence data (European Data Protection Board) | https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en | 2026-11-25 |
| L03 | Article 10 criminal data rules (UK ICO) | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/ | 2026-11-25 |
| L04 | Third-party background screening and FCRA (US FTC) | https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know | 2026-11-25 |
| L05 | DBS volunteer checks and price (UK government) | https://www.gov.uk/government/publications/dbs-check-application-process-for-volunteers/disclosure-application-process-for-volunteers | 2026-11-25 |
| L06 | DBS overseas record limits and charity sector (UK government) | https://www.gov.uk/government/publications/dbs-guidance-leaflets/working-with-children-in-the-charity-sector-and-overseas-aid-organisations | 2026-11-25 |

**Submission rule:** Commit only this Markdown file; link the matching full BRD and separate Decision Brief in the PR description. Do not commit Word files.

### 17.2 Glossary

**Glossary:** **IDV** = identity verification; **KYC** = know your customer; **AML** = anti-money-laundering screening (e.g., sanctions, PEP, adverse media), *not* a full criminal-record check; **PEP** = politically exposed person; **liveness** = test whether the face capture comes from a present, real person; **DPA** = data-processing agreement; **DPIA** = data-protection impact assessment; **SDK** = software development kit; **webhook** = server-to-server event notification; **FCRA** = US Fair Credit Reporting Act; **DBS** = UK Disclosure and Barring Service; **pass-through fee** = third-party database/court cost charged on top of screening provider's base price.

<!-- Inline evidence references, with review dates and additional URLs in the table above. -->
[R01]: https://github.com/saayam-for-all/data/issues/694
[R02]: https://github.com/saayam-for-all/data/blob/test/data-engineering/CONTRIBUTING.md
[R03]: https://github.com/saayam-for-all/webapp/blob/test/package.json
[S01]: https://didit.me/solutions/
[S02]: https://didit.me/products/aml-screening/
[S03]: https://stripe.com/pricing
[S04]: https://www.veriff.com/pricing
[S05]: https://sumsub.com/pricing/
[S06]: https://docs.sumsub.com/docs/identity-verification
[S07]: https://checkr.com/pricing
[S08]: https://docs.checkr.com/apis/getting-started
[S09]: https://withpersona.com/pricing
[S10]: https://docs.id.me/guides/learn-more/supported-legal-ids
[S11]: https://didit.me/products/aml-screening/
[S12]: https://didit.me/blog/new-pricing-november-2026/
[S13]: https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees
[S14]: https://help.didit.me/billing-credits/how-pricing-and-credits-work
[S15]: https://docs.didit.me/integration/server-sdks/python
[S16]: https://docs.didit.me/integration/webhooks
[S17]: https://docs.checkr.com/apis/webhooks
[S18]: https://devdocs.veriff.com/docs/webhooks-guide
[S19]: https://docs.sumsub.com/docs/webhook-manager
[S20]: https://docs.stripe.com/identity/handle-verification-outcomes
[L07]: https://www.gov.uk/guidance/dbs-check-requests-guidance-for-employers
[L01]: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/how-do-we-process-biometric-data-lawfully
[L02]: https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en
[L03]: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/
[L04]: https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know
[L05]: https://www.gov.uk/government/publications/dbs-check-application-process-for-volunteers/disclosure-application-process-for-volunteers
[L06]: https://www.gov.uk/government/publications/dbs-guidance-leaflets/working-with-children-in-the-charity-sector-and-overseas-aid-organisations
