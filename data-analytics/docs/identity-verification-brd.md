# Identity Verification for Volunteer Onboarding – Business Requirements and Vendor Evaluation

## 1. Document Control

| Field | Value |
|---|---|
| Title | Identity Verification for Volunteer Onboarding – Business Requirements and Vendor Evaluation |
| Project | Saayam Volunteer Onboarding |
| Author | Product Analysis – Issue #694 |
| Date / Source Review | December 1, 2026 |
| Version | 1.0 |
| Status | **Draft – Leadership, Legal and Engineering Review Required** |
| Reviewers (Proposed) | Product/Volunteer Operations Lead, Safeguarding/Legal/Privacy Lead, Engineering Lead, Finance/Procurement Lead |
| Repository Target | `data-analytics/docs/identity-verification-brd.md` |
| Base Branch | `test` |

**Evidence key:** Vendor and government statements are based on linked public sources reviewed on December 1, 2026. Proposed targets, scores, assumptions and cost scenarios are analyst estimates, not vendor commitments or approved Saayam policies.

No vendor accounts were created, no sales representatives were contacted, and no real identity documents or personal data were submitted during this evaluation.

---

## 2. Executive Summary – Leadership Decision

### Decision Requested

Approve a **sandbox-only evaluation of Didit and Veriff** for international government-ID verification, document authenticity, selfie matching and liveness detection. Evaluate **Checkr separately** as a potential criminal-background screening provider for countries and volunteer roles where such screening is legally permitted.

This recommendation does not authorize procurement, production integration, real applicant processing, or automated volunteer approval.

### Business Problem

Saayam needs a reliable and affordable way to establish that prospective volunteers are who they claim to be. The platform also wants to assess relevant criminal history and pending cases where legally permitted.

These are two separate business capabilities:

1. **Identity verification (IDV):** Validates government-issued documents, checks document authenticity, and may compare a live selfie against the ID photograph using face matching and liveness detection.
2. **Criminal-background screening:** Searches permitted criminal, court or other relevant records for a person, subject to country-specific availability and legal restrictions.

An authentic identity document, a successful liveness check, or a sanctions/watchlist result does **not** establish that an individual has no criminal history. Criminal-record coverage and access permissions differ significantly by jurisdiction. [S01][S07][L01][L02]

### Provisional Recommendation

- **Preferred identity-verification candidate: Didit.** Its published full-KYC price is $0.33 per check, with a current monthly-credit model and API/sandbox options. It advertises document verification, liveness and face matching. [S01][S02]
- **Runner-up identity-verification candidate: Veriff.** Its Essential plan starts at $0.80 per verification with a $49 monthly minimum and includes automated verification and liveness detection. [S03]
- **Separate background-screening candidate: Checkr.** Its US Basic package starts at $29.99 per report, but it is a limited criminal-search package, not a comprehensive worldwide criminal-history check. International entry screening starts at $32 and may provide an international criminal search or adverse-media search depending on the country. [S07][S08]

### Illustrative Monthly Cost

The following estimates use current published pricing and assume one completed identity-verification check per applicant. Background screening is shown separately because it is not included in the IDV products.

| Monthly applicants | Didit IDV only | Didit IDV + Checkr US Basic for 10% | Didit IDV + Checkr US Basic for 100% |
|---:|---:|---:|---:|
| 100 | $23.00 | $322.90+ | $3,022.00+ |
| 500 | $142.40 | $1,641.90+ | $15,137.40+ |
| 1,000 | $299.00 | $3,298.00+ | $30,289.00+ |

All amounts are USD. The 10% screening scenario is an illustration only, not an approved Saayam screening policy. Checkr totals exclude pass-through fees, taxes, retries and staff review time. Didit calculations use its current monthly plans and credit rules. [S02][S07][S09]

### Main Risks

- Criminal-record checks may be unavailable, incomplete or restricted in some countries.
- A provider may not support the specific ID documents used by Saayam's volunteers.
- False matches or inaccurate records could unfairly affect a volunteer.
- Biometric and criminal-record information creates significant privacy and security responsibilities.
- Country-specific fees, retries, manual reviews and minimum commitments may increase costs.

### Leadership Approval Needed

Leadership should confirm the target countries, volunteer roles requiring screening, monthly budget, legal/privacy owner, and permission to conduct sandbox testing.

**No production vendor should be selected until country coverage, legal eligibility, data retention, security terms, total cost and integration behavior have been validated.**

---

## 3. Business Context and Problem Statement

Saayam connects volunteers with people and communities seeking assistance. A reliable onboarding process is important because volunteers may interact with beneficiaries, access personal information, or perform activities that require additional trust and safeguarding.

The issue identifies the need to evaluate identity-verification providers that can support government-issued IDs from multiple countries, maintain affordability, provide programmatic integration, and preferably support live selfie capture and liveness checks. [R01]

### Current-State Understanding

The precise existing onboarding and review process must be confirmed with the Saayam product and operations teams.

For this evaluation, the current process is treated as an assumption: volunteers submit registration information and identification documents, and an authorized reviewer may be involved in approval. The exact storage, review, verification and deletion procedures are not established by this BRD.

### Business Problem

A manual or inconsistent document-review process may create:

- Difficulty identifying forged, altered or expired documents.
- Inconsistent identity decisions.
- Limited assurance that the person submitting an ID is its rightful holder.
- Longer volunteer onboarding times.
- Exposure of sensitive identity documents to unnecessary internal users.
- Difficulty applying consistent screening requirements across countries.
- Risk of confusing identity verification with criminal-background screening.

### Desired Business Outcome

Saayam needs a cost-conscious, internationally usable onboarding approach that improves identity assurance while protecting volunteer privacy and providing a legally appropriate process for any additional background screening.

---

## 4. Objectives and Measurable Success Criteria

The following are **proposed pilot targets** for review. They are not existing service-level commitments.

| Objective / Metric | Proposed Target | Measurement |
|---|---|---|
| Identity verification turnaround | At least 90% of completed submissions receive a provider decision within five minutes | Compare submission and decision timestamps |
| Document coverage | Support at least 95% of actual country/document combinations in the pilot | Compare pilot applicants' document mix against vendor support |
| Verification completion | At least 85% of eligible applicants complete the first verification attempt or an assisted retry | Measure completion and abandonment |
| IDV cost | Target $1.50 or less per completed identity-verification check | Include retries and applicable monthly minimums in final cost review |
| Manual review | 100% of inconclusive or flagged results routed for authorized review | Audit exception queue |
| Screening coverage | Document permitted screening availability for 100% of pilot countries and roles | Maintain country/role/legal matrix |
| Privacy controls | 100% of pilot cases have appropriate notice and consent/authorization records | Audit consent and authorization records |
| Integration reliability | All sandbox verification outcomes can be mapped to an internal status | Test API and webhook scenarios |

Targets should be reviewed by country, document type, device, accessibility needs and verification outcome. A high automated pass rate should not be pursued at the expense of accuracy or fair treatment.

---

## 5. Scope

### 5.1 In Scope

- Government-issued identity-document verification.
- Document authenticity and validity checks.
- Passport, national ID and driver's-license support where available.
- Selfie capture, face matching and liveness detection.
- International country and document coverage evaluation.
- Separate criminal-background screening vendor evaluation.
- Country-specific screening availability and legal constraints.
- API, SDK, webhook and hosted verification-flow assessment.
- Pricing comparison and monthly cost scenarios.
- Privacy, consent, retention and security considerations.
- Manual-review and exception-handling requirements.
- Vendor recommendation and proposed pilot.

### 5.2 Out of Scope

- Implementing vendor APIs or SDKs.
- Modifying Saayam's frontend, backend or database.
- Writing production integration code.
- Purchasing vendor subscriptions or signing contracts.
- Creating vendor accounts in Saayam's name without approval.
- Contacting sales representatives on Saayam's behalf without approval.
- Uploading real volunteer IDs or personal data to vendor demonstrations.
- Making final legal decisions about volunteer eligibility.
- Automatically rejecting volunteers based only on an unreviewed screening result.

### 5.3 Future Considerations

- Periodic re-verification.
- Ongoing monitoring where legally permitted.
- NFC-enabled passport verification.
- Additional country-specific identity services.
- Role-based screening policies.
- Volunteer appeal and dispute-management workflows.

---

## 6. Stakeholders and Users

| Stakeholder | Role / Interest |
|---|---|
| Volunteer / Applicant | Understand the purpose of verification, submit an accepted document, provide consent and complete the process |
| Beneficiary | Benefit from an appropriately safeguarded volunteer community |
| Product Owner | Define onboarding requirements and approve business rules |
| Volunteer Operations | Review pending, failed and flagged cases; support applicants |
| Safeguarding / Legal / Privacy | Confirm screening eligibility, consent, data use, retention and review procedures |
| Engineering Team | Evaluate vendor APIs, SDKs, webhooks, security and system integration |
| Finance / Procurement | Review total cost, subscriptions, fees and vendor terms |
| Vendor | Provide identity or screening services, documentation, support and service commitments |

---

## 7. Current and Target Process

### 7.1 Current Process

The exact current production process is not confirmed and should be validated with the Saayam team.

**Working assumption:** A volunteer registers and submits the required information and documents. The platform or an authorized reviewer then processes the registration according to the existing onboarding process.

The current process should be documented by the product and operations owners before implementation decisions are made.

### 7.2 Proposed Target Process

1. Volunteer begins registration.
2. Platform explains the verification purpose and provides the applicable privacy notice.
3. Volunteer provides appropriate consent or authorization.
4. Platform determines the applicant's country and applicable volunteer-role requirements.
5. Volunteer submits an accepted government ID through the provider's hosted or embedded flow.
6. Provider checks document authenticity and validity.
7. Provider performs selfie matching and liveness detection where required and supported.
8. Provider returns a result: verified, failed, pending or manual review.
9. Platform determines whether a separate background check is required and legally available.
10. If required, the applicant receives the appropriate screening notice and authorization process.
11. An authorized screening provider performs the permitted search.
12. An authorized reviewer assesses exceptions and applicable screening results.
13. Platform records the final onboarding decision and audit information.
14. Data is retained or deleted according to the approved policy.

### 7.3 Proposed Process Diagram

```mermaid
flowchart TD
    A[Volunteer Starts Registration] --> B[Privacy Notice and Consent]
    B --> C[Identify Country and Volunteer Role]
    C --> D{Is Verification / Screening Permitted?}
    D -->|No or Unclear| E[Legal or Safeguarding Review]
    D -->|Yes| F[Government ID Submission]
    F --> G[Document Authenticity Check]
    G --> H[Selfie and Liveness Check]
    H --> I{Identity Result}
    I -->|Failed or Unclear| J[Retry or Manual Review]
    I -->|Verified| K{Background Check Required?}
    K -->|No| M[Authorized Onboarding Review]
    K -->|Yes| L[Separate Screening Authorization]
    L --> N[Background Screening Provider]
    N --> O{Screening Result}
    O -->|Potential Match| P[Restricted Human Review]
    O -->|Complete| M
    O -->|Unavailable| E
    P --> M
    J --> M
    E --> M
    M --> Q[Approve, Defer or Decline]
    Q --> R[Audit and Retention / Deletion]
```

A vendor verification result should not automatically promote a volunteer. The final decision must follow an approved Saayam policy and applicable legal requirements.

---

## 8. Business Requirements

### Priority Definitions

- **Must:** Required for an acceptable initial solution.
- **Should:** Strongly preferred; may be phased.
- **Could:** Optional enhancement for a future release.

Requirements marked **[Proposed]** are analyst-added requirements that should be reviewed by the product owner.

| ID | Priority | Requirement | Rationale | Acceptance Criteria |
|---|---|---|---|---|
| BR-01 | Must | The solution must verify government-issued identity documents. | Establish identity assurance. | Provider returns a documented result for a supported document. |
| BR-02 | Must | The solution must support relevant criminal-record screening separately from identity verification where legally permitted and required. | Address safeguarding needs. | Country/role screening scope, source and limitations are documented; no unsupported global-clear claim is made. |
| BR-03 | Must | The solution must keep verification costs as low as reasonably possible. | Cost is a stated business priority. | Costs for 100, 500 and 1,000 monthly applicants are compared, including minimums and additional fees. |
| BR-04 | Must | The solution must support multiple countries and government-document types. | Saayam may onboard international volunteers. | Required country/document combinations are confirmed before selection. |
| BR-05 | Must | The solution must provide a programmatic integration path compatible with the proposed AWS/Python/PostgreSQL architecture. | Enable future integration. | Documented API and sandbox are available, with a method to retrieve verification outcomes. |
| BR-06 | Should | The solution should support live selfie capture, liveness detection and face matching. | Reduce impersonation and spoofing. | Test scenarios demonstrate the supported liveness and face-match outcomes. |
| BR-07 | Must [Proposed] | The process must provide appropriate privacy notices and consent/authorization. | Protect applicant rights and meet legal obligations. | Approved notices and consent/authorization records are available before production. |
| BR-08 | Must [Proposed] | Failed, inconclusive and flagged results must support human review. | Reduce unfair or inaccurate decisions. | Authorized reviewers can record a decision and reason for each exception. |
| BR-09 | Must [Proposed] | The solution must support data minimization, access control and deletion. | Reduce privacy and security risk. | Retention, deletion, access and vendor data-processing terms are documented and approved. |
| BR-10 | Should [Proposed] | The solution should support mobile-friendly and accessible document capture. | Reduce applicant abandonment. | The flow is tested on common mobile and desktop browsers. |
| BR-11 | Must [Proposed] | The solution must provide secure result notifications or a documented result-retrieval method. | Keep internal status accurate. | API/webhook results can be authenticated and mapped to internal statuses. |
| BR-12 | Could [Proposed] | The solution should provide reporting on completion, failures, review rates and cost. | Support continuous improvement. | Operational metrics can be reviewed without unnecessary storage of raw identity data. |

**Important:** BR-01 and BR-02 are separate requirements. An IDV provider should not receive credit for criminal-record coverage merely because it offers sanctions, PEP or AML screening.

---

## 9. Market Overview and Vendor Shortlist

### 9.1 Evaluation Method

The shortlist considers publicly documented identity-verification and background-screening services. Selection factors include:

- Government-ID authenticity verification.
- Selfie matching and liveness.
- International country and document reach.
- Published pricing and minimum commitments.
- API, SDK, webhook and sandbox availability.
- Privacy and operational controls.
- Criminal-record screening as a separate capability.

Seven vendors are included:

1. Didit
2. Veriff
3. Sumsub
4. Stripe Identity
5. Persona
6. ID.me
7. Checkr

The first six are primarily evaluated for identity-verification capabilities. Checkr is included as a background-screening candidate.

Vendor-reported country counts and document totals are marketing/product claims. They do not guarantee that every document, record type or applicant will be supported.

---

## 10. Vendor Evaluation

### 10.1 Capability Comparison Matrix

Legend:

- **Yes:** Public documentation describes the capability.
- **Partial:** Available only in certain products, countries or workflows.
- **Add-on:** May require an additional paid feature.
- **No evidence:** No qualifying capability established from the reviewed public material.
- **Specialist:** Dedicated background-screening service.

| Provider | Government ID Verification | Selfie / Liveness | AML / Watchlist | Criminal Record Search | International Reach | Public Pricing |
|---|---|---|---|---|---|---|
| Didit | Yes | Yes | Add-on / separate product | No evidence of comprehensive criminal-report product | 220+ countries advertised | Yes |
| Veriff | Yes | Yes | Optional add-on | No evidence of comprehensive criminal-report product | 230+ countries/territories advertised | Yes |
| Sumsub | Yes | Yes | Included in Compliance plan | No evidence of universal criminal-report product | 220+ countries advertised | Yes |
| Stripe Identity | Yes | Yes | Not a criminal-screening product | No evidence | Government IDs from 100+ countries advertised | Yes |
| Persona | Yes | Yes | Product/plan-dependent | No evidence | Broad international coverage; exact support varies | Contact sales / plan-dependent |
| ID.me | Yes | Supported in configured identity flows; confirm use case | Not established as criminal screening | No evidence | International legal IDs; document types vary | Contact sales / partner inquiry |
| Checkr | Partial; selected packages include identity-related checks | Not a standard selfie-IDV replacement | Global watchlist | Yes, where legally available | International screening is country-dependent | Yes |

Sources: Didit pricing and product documentation [S01][S02]; Veriff pricing [S03]; Sumsub pricing and documents [S04][S05]; Stripe Identity [S06]; Persona [S07]; ID.me [S08]; Checkr [S09][S10].

**Important distinction:** AML, sanctions, PEP and adverse-media screening are not equivalent to a comprehensive criminal-record search. A lack of watchlist matches does not prove the absence of criminal history. A criminal-record search also may not cover every court, pending case or historical record.

### 10.2 Individual Vendor Profiles

#### A. Didit – Identity Verification

**Overview:** Didit offers identity verification, document checks, selfie matching, liveness and additional fraud/compliance products.

**Strengths**
- Published full-KYC price of $0.33 per check.
- Advertises broad international document coverage.
- Supports identity verification and liveness workflows.
- Offers API and developer integration options.
- Provides a sandbox for testing.
- Publishes pricing without requiring an initial sales quote.

**Limitations**
- AML screening is a separate capability and does not establish criminal-record coverage.
- Country-level document availability must be validated.
- Monthly credit and plan economics need to be considered, not just the advertised per-check price.
- Data-retention and deletion terms must be reviewed for the selected plan.

**Pricing consideration:** On November 1, 2026, Didit changed to a plan-and-credit model. The Free plan is $0 with $10 monthly credit for eligible work-email organizations; Growth is $99/month with $115 credit and a 4% discount; Scale is $299/month with $350 credit and a 10% discount. [S02]

**Assessment:** Preferred low-cost candidate for the initial identity-verification evaluation.

#### B. Veriff – Identity Verification

**Overview:** Veriff offers identity-document verification, liveness, face matching and hosted verification workflows.

**Strengths**
- Advertises 230+ countries and territories and 12,500+ document specimens.
- Essential plan includes automated identity verification and liveness detection.
- Hosted no-code verification page.
- Public per-verification pricing.
- Plus plan adds human review by verification specialists.
- Free trial and sandbox testing are advertised.

**Limitations**
- Essential plan does not include the same human-review functionality as Plus.
- AML screening is an additional paid option.
- Country-specific document support must be tested.
- Monthly minimum commitments apply.

**Pricing consideration:** Essential starts at $0.80 per verification with a $49 monthly minimum. Plus starts at $1.39 with a $99 minimum. [S03]

**Assessment:** Strong runner-up, particularly if document performance and assisted review justify the additional cost.

#### C. Sumsub – Identity Verification and Compliance

**Overview:** Sumsub offers identity verification, liveness, face matching and additional compliance services.

**Strengths**
- Advertises coverage across 220+ countries and territories.
- Advertises 14,000+ identity and address document types.
- API, SDK and webhook documentation.
- Sandbox and test-environment support.
- Compliance plan includes AML screening.

**Limitations**
- Basic plan has a $149 monthly minimum.
- Compliance plan has a $299 monthly minimum.
- AML screening is not equivalent to a universal criminal-background report.
- Additional features and country-specific capabilities may affect total cost.

**Pricing consideration:** Basic is $1.35 per verification with a $149 minimum. Compliance is $1.85 with a $299 minimum. [S04][S05]

**Assessment:** Strong alternative for a broader verification and compliance workflow if the higher minimum commitment is acceptable.

#### D. Stripe Identity

**Overview:** Stripe Identity provides government-ID verification and biometric selfie matching.

**Strengths**
- Published price of $1.50 per completed document-and-selfie verification.
- Hosted verification experience.
- API integration and test mode.
- Supports government IDs from 100+ countries.
- Data deletion and privacy controls are documented.
- Saayam already has a Stripe account, which may make evaluation convenient.

**Limitations**
- No criminal-record screening product is established by Stripe Identity.
- Country and document availability must be confirmed.
- The existence of a Stripe payments account does not automatically establish Identity access or approval.
- The published price is higher than Didit and Veriff's entry-level rates.

**Assessment:** Practical integration alternative, especially if the existing Stripe relationship simplifies administration.

#### E. Persona – Identity Verification Platform

**Overview:** Persona offers configurable identity verification and workflow automation.

**Strengths**
- Government-ID verification and selfie workflows.
- API and webhook integration.
- Hosted and embedded verification options.
- Configurable workflow and manual-review capabilities.
- Sandbox/developer resources.

**Limitations**
- Pricing depends on plan and commercial arrangement.
- Country/document coverage should be validated against Saayam's actual applicant mix.
- Additional screening features may require separate products or plan entitlements.
- No universal criminal-record coverage is established.

**Assessment:** Strong configurable platform, but commercial pricing must be obtained before comparing its total cost with published-price providers.

#### F. ID.me – Digital Identity Verification

**Overview:** ID.me provides digital identity verification and partner integration services.

**Strengths**
- Established identity-verification provider.
- International legal-ID support in documented flows.
- Partner API and identity workflows.
- May support assisted identity-proofing options depending on the product.

**Limitations**
- Exact document support varies by country and workflow.
- Partner onboarding and use-case approval may be required.
- Public per-check pricing is not established.
- Criminal-record screening is not established as part of its identity-verification service.

**Assessment:** Worth considering for specific use cases, but commercial and technical fit should be confirmed before prioritization.

#### G. Checkr – Background Screening

**Overview:** Checkr provides background-screening products, including criminal searches and international screening where available.

**Strengths**
- Published US background-screening packages.
- International screening products.
- API and webhook documentation.
- Global watchlist search.
- US packages provide different levels of criminal-search depth.

**Limitations**
- Not a replacement for a dedicated selfie/liveness identity-verification workflow.
- US Basic is a limited search package.
- International searches depend on country and requested record type.
- Pass-through court and database fees may apply.
- Pending-case visibility and legal eligibility must be confirmed by jurisdiction.

**Pricing consideration:** US Basic starts at $29.99/report; Essential at $59.99; Complete at $94.99. International Basic starts at $32/check, with the exact search dependent on country. [S09][S10]

**Assessment:** Potential separate background-screening provider, particularly for eligible US cases. It should not be treated as a complete global criminal-history solution.

### 10.3 Weighted Vendor Evaluation

The following scores are **preliminary analyst judgments** based on public documentation. They are not live test results, contractual guarantees or independent security certifications.

Scoring scale:

- 0 = No public evidence / not a qualifying capability.
- 1 = Limited.
- 2 = Below average.
- 3 = Adequate or conditional.
- 4 = Good.
- 5 = Strong published fit.

| Criterion | Weight |
|---|---:|
| Identity-document verification | 20% |
| Selfie / liveness capability | 10% |
| Criminal-record screening suitability | 20% |
| International country/document reach | 15% |
| Cost and pricing transparency | 15% |
| API and integration fit | 10% |
| Privacy and operational controls | 5% |
| Review and exception handling | 5% |
| **Total** | **100%** |

| Vendor | ID (20) | Live (10) | Criminal (20) | Reach (15) | Cost (15) | API (10) | Privacy (5) | Review (5) | Total / 100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Didit | 5 | 5 | 1 | 5 | 5 | 5 | 3 | 3 | **80** |
| Veriff | 5 | 5 | 1 | 5 | 4 | 5 | 4 | 4 | **79** |
| Sumsub | 5 | 5 | 1 | 5 | 3 | 5 | 4 | 4 | **76** |
| Persona | 5 | 5 | 1 | 4 | 2 | 5 | 4 | 4 | **70** |
| Stripe Identity | 5 | 4 | 0 | 3 | 3 | 5 | 5 | 4 | **65** |
| ID.me | 5 | 3 | 0 | 4 | 1 | 3 | 4 | 4 | **54** |
| Checkr | 1 | 0 | 5 | 3 | 1 | 5 | 4 | 4 | **55** |

**Calculation:** Weighted score = sum of (criterion score × criterion weight) ÷ 5.

**Interpretation:**
- Didit ranks highest as a cost-conscious IDV candidate.
- Veriff is a close runner-up with a published assisted-review tier.
- Sumsub has a broader compliance offering but higher minimum commitments.
- Checkr is included for its separate background-screening function, not as an IDV replacement.
- No provider satisfies all requirements by itself.

**Hard selection gates:** Before selection, Saayam must validate actual country/document support, the legal availability of criminal-record screening, privacy requirements and the accuracy of the provider's result handling. A weighted score cannot override these requirements.

---

## 11. Cost Analysis

All prices below are USD and reflect publicly displayed pricing reviewed on December 1, 2026. They are planning estimates, not vendor quotations.

### 11.1 Identity-Verification Pricing

| Provider / Plan | Published Price | Minimum / Commercial Terms | Notes |
|---|---:|---|---|
| Didit Free | $0/month | $10 monthly credit for eligible work-email organizations | Full ID check list price $0.33 |
| Didit Growth | $99/month | $115 monthly credit; 4% discount | Full ID check $0.3168 |
| Didit Scale | $299/month | $350 monthly credit; 10% discount | Full ID check $0.297 |
| Veriff Essential | $0.80/check | $49 monthly minimum | Automated verification and liveness |
| Veriff Plus | $1.39/check | $99 monthly minimum | Includes human review |
| Veriff Premium | $1.89/check | $209 monthly minimum | Additional customization and controls |
| Sumsub Basic | $1.35/check | $149 monthly minimum | ID verification, liveness and face match |
| Sumsub Compliance | $1.85/check | $299 monthly minimum | Includes AML and additional compliance features |
| Stripe Identity | $1.50/completed verification | First 50 verifications free offer advertised | Custom pricing for higher volume |
| Persona | Contact sales / plan-dependent | Confirm contract terms | Do not assume startup credits |
| ID.me | Contact sales | Partner-specific | No standard public per-check rate established |

Sources: Didit [S02], Veriff [S03], Sumsub [S04], Stripe [S06], Persona [S07], ID.me [S08].

### 11.2 Didit Monthly Cost Model

Didit's November 2026 pricing model uses a monthly plan credit and per-check pricing.

| Plan | Monthly Fee | Monthly Credit | Discount |
|---|---:|---:|---:|
| Free | $0 | $10 if eligible | 0% |
| Growth | $99 | $115 | 4% |
| Scale | $299 | $350 | 10% |

Monthly plan credit does not roll over. Additional top-ups are separate from monthly plan credit and follow the vendor's published top-up rules. [S02]

### 11.3 Estimated Monthly Identity-Verification Cost

Assumptions:
- 100, 500 or 1,000 completed identity-verification checks.
- One full ID check per applicant.
- No background screening included.
- No retries, taxes, manual-review labor or extra add-ons.
- Didit plan selected based on the lowest estimated monthly cash cost under its published credit model.

| Monthly Applicants | Didit | Veriff Essential | Sumsub Basic | Stripe Identity |
|---:|---:|---:|---:|---:|
| 100 | $23.00 | $80.00 | $149.00 | $150.00 |
| 500 | $142.40 | $400.00 | $675.00 | $750.00 |
| 1,000 | $299.00 | $800.00 | $1,350.00 | $1,500.00 |

**Calculation notes:**

- - Didit Free at 100: 100 × $0.33 = $33.00; subtract eligible $10 monthly credit = **$23.00**.
- Didit Growth at 500: 500 × $0.3168 = $158.40; subtract $115 credit and add $99 plan fee = **$142.40**.
- Didit Scale at 1,000: 1,000 × $0.297 = $297.00; covered by $350 credit, plus $299 plan fee = **$299.00**.
- Veriff and Sumsub estimates apply their published monthly minimums where relevant.
- Stripe estimate uses its published $1.50 price and excludes the introductory free allowance after it is consumed.

### 11.4 Background-Screening Cost

Checkr's published starting prices include:

| Package | Starting Price | Scope |
|---|---:|---|
| US Basic | $29.99/report | Limited criminal search, SSN trace, sex-offender registry and global watchlist |
| US Essential | $59.99/report | Adds unlimited county criminal search |
| US Complete | $94.99/report | Adds state and federal criminal searches |
| International Basic | $32/check | International criminal search or adverse media, plus global watchlist; country-dependent |
| International Professional | $102/check | Country-dependent expanded screening |
| International Professional+ | $124/check | Country-dependent expanded screening |

Third-party court and database access fees may be passed through at cost. [S09][S10]

**Important limitation:** Checkr US Basic is not a comprehensive all-courts criminal-history search. International Basic may return an international criminal search or adverse-media search depending on country. Neither should be described as a universal “no criminal history” check.

### 11.5 Combined Cost Scenarios

The following scenarios illustrate the impact of adding Checkr US Basic screening to Didit identity verification.

The 10% scenario is purely illustrative. Saayam has not approved a 10% screening policy.

| Monthly Applicants | Didit IDV Only | Didit + Checkr US Basic for 10% | Didit + Checkr US Basic for 100% |
|---:|---:|---:|---:|
| 100 | $23.00 | $322.90+ | $3,022.00+ |
| 500 | $142.40 | $1,641.90+ | $15,137.40+ |
| 1,000 | $299.00 | $3,298.00+ | $30,289.00+ |

For international screening at the published $32 starting price, the 100%-screened scenarios would be:

| Monthly Applicants | Didit IDV + Checkr International Basic Starting Price |
|---:|---:|
| 100 | $3,223.00+ |
| 500 | $16,142.40+ |
| 1,000 | $32,299.00+ |

These international estimates are not proof that the same check is available or legally permitted in every country.

### 11.6 Manual Review Cost Comparison

A manual-review scenario can help leadership understand the potential operational cost.

**Illustrative assumption:** 20 minutes of staff time per applicant at a loaded labor cost of $25/hour.

| Monthly Applicants | Estimated Manual Review Cost |
|---:|---:|
| 100 | $833.33 |
| 500 | $4,166.67 |
| 1,000 | $8,333.33 |

This is an analyst scenario, not an observed Saayam baseline. Manual review is not equivalent to automated document-authenticity checks, liveness detection or criminal-record screening. Saayam should measure actual review time before using this figure for a business case.

### 11.7 Potential Hidden Costs

- Failed or completed verification attempts.
- Re-verification and retries.
- Manual review and applicant support.
- Country-specific court and registry fees.
- Optional AML, sanctions and PEP screening.
- Proof-of-address checks.
- Data retention or enterprise security options.
- Monthly minimum commitments.
- Foreign-exchange costs and taxes.
- Vendor support and SLA upgrades.
- Legal review and adverse-action administration.
- Translation and accessibility support.

### 11.8 Cost Recommendation

Didit has the lowest published entry-level IDV pricing among the evaluated options, but leadership should compare actual monthly cash cost rather than just the advertised per-check rate.

Veriff offers a useful alternative where assisted review is important. Sumsub may be appropriate if its additional compliance capabilities justify its minimum commitment. Stripe offers a predictable published price and an existing vendor relationship.

Background screening should be separately budgeted and approved based on volunteer role and jurisdiction.

---

## 12. Integration and Technical Fit

### 12.1 Proposed Technology Context

The issue identifies the following desired integration environment:

- AWS Lambda.
- Amazon API Gateway.
- Python backend.
- PostgreSQL database.
- Web frontend.
- Existing Stripe account.

These are treated as the intended integration constraints for vendor evaluation. Engineering should confirm the exact current implementation before a technical design is approved.

### 12.2 Proposed Integration Flow

1. Volunteer starts verification from the web application.
2. Frontend requests a new verification session from the Saayam backend.
3. Backend authenticates the request and creates an internal verification record.
4. Python service running through AWS Lambda calls the provider API.
5. Provider returns a hosted verification URL or session reference.
6. Volunteer completes document and selfie capture.
7. Provider processes the verification.
8. Provider sends a result notification to an API Gateway webhook endpoint or makes the result available for retrieval.
9. Backend validates the provider's callback and retrieves the authoritative result.
10. Backend updates the verification status in PostgreSQL.
11. If required and legally permitted, a separate screening workflow is initiated.
12. Authorized staff review exceptions and record the final onboarding decision.

The browser redirect alone must never be treated as proof that verification succeeded.

### 12.3 Vendor Technical Fit

| Provider | Integration Options | Result Handling | Sandbox / Testing | Estimated Effort |
|---|---|---|---|---|
| Didit | REST API, hosted flow, web SDK and Python SDK | Signed webhooks and API result retrieval | Sandbox available | Low–Medium |
| Veriff | REST API, hosted page and web SDK | Authenticated webhook | Trial and sandbox options | Low–Medium |
| Sumsub | REST API, WebSDK and hosted flow | Signed webhook and API result retrieval | Sandbox/test environment | Medium |
| Stripe Identity | Stripe API, hosted flow and Stripe.js | Stripe webhook events | Stripe test mode | Low–Medium |
| Persona | REST API, hosted/embedded inquiry flows and SDKs | Signed webhooks | Sandbox/developer tools | Medium |
| ID.me | Partner APIs and hosted identity flows | Partner-specific result/callback process | Confirm partner access | Medium–High |
| Checkr | REST API and hosted candidate invitation | Webhooks and report retrieval | Staging/test environment | Medium |

These are preliminary integration assessments. Engineering should validate the exact product, plan entitlements, webhook security and account requirements before choosing a provider.

### 12.4 Proposed Security and Data Controls

- Store provider API credentials in AWS Secrets Manager or an equivalent secure service.
- Never expose vendor credentials in frontend code.
- Validate webhook signatures using the provider's documented method.
- Protect against duplicate event delivery and replay where supported.
- Use idempotency for session creation and status updates where supported.
- Store only the minimum information needed to track the verification.
- Avoid logging identity-document images, biometric data or complete criminal reports.
- Encrypt information in transit and at rest.
- Apply role-based access controls to manual-review records.
- Define retention and deletion schedules before production use.
- Separate sandbox and production credentials and environments.

### 12.5 Suggested Verification Record

The following is a conceptual data model, not an implementation requirement.

| Field | Purpose |
|---|---|
| verification_id | Internal verification record |
| volunteer_id | Volunteer reference |
| provider_name | Vendor used |
| provider_reference_id | Provider session or report identifier |
| verification_type | Identity, document, liveness or background screening |
| country_code | Relevant country |
| status | Pending, verified, failed, manual review, unavailable |
| created_at | Creation timestamp |
| updated_at | Last update timestamp |
| reviewed_by | Authorized reviewer, if applicable |
| review_reason | Restricted explanation of a manual decision |
| retention_deadline | Approved deletion/retention date |

Raw ID images, biometric templates and full background reports should not be copied into the Saayam database by default.

---

## 13. Compliance, Privacy and Legal Considerations

Identity verification and background screening involve sensitive personal information. Legal and privacy review must occur before any real applicant data is processed.

### 13.1 Consent and Transparency

Applicants should be informed about:

- Why their identity is being verified.
- What information is collected.
- Which vendor processes their information.
- Whether selfie or biometric processing is involved.
- Whether background screening is a separate process.
- Which records may be searched.
- How long information may be retained.
- How to request support or challenge inaccurate information.

The appropriate legal basis and consent requirements depend on the jurisdiction and type of data. Consent alone does not necessarily make every form of processing lawful.

### 13.2 Biometric Information

Selfie matching and liveness detection may involve biometric processing. Under applicable privacy laws, biometric data used to identify an individual can receive heightened protection.

Saayam should assess:
- The legal basis for processing.
- Whether a separate biometric notice is required.
- Whether an alternative verification method is needed.
- Vendor retention and deletion behavior.
- Data residency and international transfers.
- Whether a privacy impact assessment is required.

### 13.3 Criminal-Record Information

Criminal-record data may be subject to specific restrictions. Under GDPR Article 10, processing criminal-conviction and offence data is subject to additional requirements.

The availability of a public record does not automatically mean Saayam may lawfully obtain, retain or use it.

### 13.4 United States Considerations

Where a third-party consumer reporting agency provides a background report for an applicable eligibility decision, the Fair Credit Reporting Act (FCRA) may apply.

Legal review should confirm:
- Whether the proposed volunteer-screening use has a permissible purpose.
- Whether disclosure and authorization are required.
- Whether pre-adverse-action and adverse-action procedures apply.
- How an applicant can dispute inaccurate information.
- Whether state and local restrictions apply.

Saayam should not assume that every volunteer-screening situation is identical to employment screening.

### 13.5 International Screening

Criminal-record access varies by country. Depending on jurisdiction, screening may require:

- Applicant-issued police certificates.
- Local government authorization.
- Specific consent or legal eligibility.
- National or regional identity numbers.
- A local screening partner.
- Restrictions on spent, expunged or pending records.
- Additional data-transfer safeguards.

A provider's advertised international coverage does not mean every country offers a comprehensive criminal-record search.

### 13.6 Fairness and Human Review

- An arrest is not proof of guilt.
- A pending case is not a conviction.
- A watchlist match is not necessarily a criminal conviction.
- A missing record is not proof that no criminal history exists.
- False-positive matches must be reviewed.
- Volunteers should have an appropriate way to challenge inaccurate information.
- Decisions should be role-relevant, consistent and legally reviewed.

No volunteer should be automatically rejected solely because of an unreviewed provider match.

### 13.7 Privacy-by-Design Recommendations

- Collect only the information necessary for the approved purpose.
- Separate identity-verification records from background-screening records.
- Restrict access to sensitive reports.
- Encrypt data in transit and at rest.
- Avoid storing raw ID images unless necessary and approved.
- Establish a documented retention and deletion policy.
- Review vendor subprocessors and data-processing agreements.
- Provide an applicant support and dispute process.
- Obtain legal approval for each target country and volunteer role.

---

## 14. Risks, Assumptions, Dependencies and Constraints

### 14.1 Risk Register

| Risk | Likelihood | Impact | Proposed Mitigation |
|---|---|---|---|
| Criminal checks are unavailable or incomplete in some countries | High | High | Maintain a country/role legal matrix and approved alternative process |
| Vendor does not support a required ID document | Medium | High | Validate document support using the actual expected applicant mix |
| Pricing changes or additional fees increase total cost | High | Medium | Reconfirm current pricing and request a detailed cost breakdown before procurement |
| False identity rejection affects a legitimate volunteer | Medium | High | Provide retry, assisted review and appeal procedures |
| Criminal-record result is inaccurate or incomplete | Medium | High | Require human review and applicant dispute process |
| Biometric or identity information is exposed | Low–Medium | High | Apply encryption, access controls, data minimization and retention limits |
| Vendor outage interrupts onboarding | Medium | Medium | Use pending states, retries and support escalation |
| Webhook is duplicated or delayed | Medium | Medium | Validate events, use idempotency and retrieve authoritative status |
| Legal screening requirements are misunderstood | Medium | High | Obtain jurisdiction-specific legal review before processing |
| Applicant abandons verification | Medium | Medium | Test mobile usability, accessibility and supported document flows |
| Vendor retention exceeds Saayam's intended policy | Medium | High | Review deletion controls and contractual retention terms |

### 14.2 Assumptions

- Saayam intends to support volunteers from multiple countries.
- Government-issued identification is an acceptable primary identity-verification method.
- Selfie matching and liveness are preferred.
- Cost is an important vendor-selection factor.
- Saayam intends to use APIs to connect the service to its platform.
- Background screening may be required for some volunteer roles.
- The current production onboarding process needs confirmation from the product and operations teams.

### 14.3 Dependencies

- Confirmation of initial target countries.
- Volunteer role and safeguarding policy.
- Legal review of identity and criminal-screening requirements.
- Engineering confirmation of the current AWS/Python/PostgreSQL architecture.
- Vendor documentation and sandbox access.
- Approved budget and procurement process.
- Maintainer approval before vendor account creation or sales contact.

### 14.4 Constraints

- This issue is a product-analysis and documentation task, not an implementation task.
- Only public vendor information and safe sandbox resources should be used.
- No real ID documents or personal data should be uploaded to vendor demos.
- No API keys or credentials should be placed in the repository.
- No vendor account should be created in Saayam's name without maintainer approval.
- No sales representative should be contacted on Saayam's behalf without approval.
- No production decision should be made without legal, privacy and security review.

---

## 15. Recommendation and Alternatives

### 15.1 Primary Recommendation: Didit for Identity Verification

Didit is the preferred initial IDV candidate because:
- Its published full-KYC unit price is comparatively low.
- It supports document verification, liveness and face matching.
- It provides API and developer integration options.
- It advertises broad international document coverage.
- It provides a sandbox for safe evaluation.
- Its pricing is publicly available.

The recommendation is conditional on validating the exact document types, countries, data-retention terms, pricing model and operational workflow.

**Didit does not satisfy the criminal-record requirement by itself.**

### 15.2 Separate Background-Screening Candidate: Checkr

Checkr should be evaluated separately for criminal-background screening in the US and other countries where its specific checks are available and legally appropriate.

Before selection, Saayam must confirm:
- The exact record types searched.
- Whether pending cases are included.
- Country-specific limitations.
- Pass-through court and database fees.
- Permissible purpose and applicant authorization.
- Dispute and review procedures.

Where Checkr cannot provide an appropriate lawful search, Saayam may need an authorized local alternative or a different safeguarding process.

### 15.3 Runner-Up: Veriff

Veriff is the leading alternative for IDV. Its Essential plan has published pricing and liveness support, while Plus adds human review.

Veriff should be preferred over Didit if the pilot demonstrates better document performance, applicant completion, review handling or contractual privacy terms sufficient to justify its higher price.

### 15.4 Other Alternatives

- **Sumsub:** Consider if a broader identity and compliance workflow is required and the monthly minimum is acceptable.
- **Stripe Identity:** Consider if its hosted workflow and existing Stripe relationship simplify administration.
- **Persona:** Consider if configurable workflows and operational review capabilities justify the commercial price.
- **ID.me:** Consider for specific use cases after partner access and pricing are confirmed.

### 15.5 Final Selection Conditions

A production provider should not be selected until:

1. Target country and document support is confirmed.
2. Document authenticity, face matching and liveness are tested.
3. Pricing is confirmed, including retries, minimums and add-ons.
4. API and webhook handling is tested in a sandbox.
5. Privacy, security, retention and deletion terms are reviewed.
6. Criminal-screening legality is confirmed for each applicable country and role.
7. Manual review, dispute and appeal procedures are approved.

---

## 16. Proposed Next Steps and Pilot Plan

| Phase | Activity | Proposed Owner | Expected Output |
|---|---|---|---|
| 1. Requirements confirmation | Confirm countries, ID types, volunteer roles and screening needs | Product / Operations | Approved requirements and country/role matrix |
| 2. Legal and privacy review | Review notices, consent, screening eligibility and retention | Legal / Privacy | Legal and privacy approval conditions |
| 3. Vendor due diligence | Review Didit and Veriff, with Stripe as a comparison | Product / Engineering | Validated vendor comparison |
| 4. Sandbox evaluation | Test document, selfie, liveness and result-handling scenarios | Engineering | Sandbox findings and integration assessment |
| 5. Background-screening assessment | Review Checkr and permitted local alternatives | Safeguarding / Legal | Country-specific screening recommendation |
| 6. Cost review | Model actual volumes, screening percentages and fees | Finance / Product | Approved cost scenarios |
| 7. Leadership decision | Review pilot findings and choose next phase | Leadership | Vendor decision or documented deferral |

### Proposed Sandbox Test Scenarios

Use vendor-provided synthetic test fixtures only.

- Valid supported identity document.
- Unsupported document type.
- Expired document.
- Unreadable or poor-quality image.
- Document authenticity failure.
- Selfie-to-document mismatch.
- Liveness failure.
- Pending verification.
- Duplicate webhook delivery.
- Delayed or unavailable result.
- API timeout or service error.

A proposed 30-scenario test set can be used to test workflow behavior. It is not a statistical proof of vendor accuracy.

### Pilot Success Measures

- Completion rate.
- Verification success and failure rates.
- Average processing time.
- Manual-review rate.
- Retry rate.
- Cost per completed identity check.
- Supported country/document combinations.
- Mobile and accessibility experience.
- Webhook reliability.
- Data deletion and retention behavior.

Any live-user pilot requires separate approval, appropriate notices, consent/authorization, and legal/privacy safeguards.

---

## 17. Open Questions for Leadership

1. Which countries account for the largest share of Saayam's current and expected volunteers?
2. Which passport, national-ID and driver's-license types are most commonly submitted?
3. Is identity verification mandatory for every volunteer?
4. Should criminal-background screening apply to every volunteer or only selected roles?
5. Which volunteer roles involve children, vulnerable beneficiaries, payments or sensitive information?
6. Is screening for pending cases a strict requirement, and which records are legally accessible in the target countries?
7. What should happen when criminal screening is unavailable or prohibited in a particular jurisdiction?
8. Who will review potential criminal-record matches and handle appeals?
9. What is the expected monthly onboarding volume?
10. What is the approved monthly budget for identity verification?
11. Is there a separate budget for criminal-background screening?
12. Who is responsible for approving vendor contracts, data-processing agreements and privacy notices?
13. What is the required data-retention period?
14. Does Saayam need a native mobile SDK, or is mobile-browser capture sufficient?
15. What is the exact current onboarding and manual-review process?
16. Is Saayam's existing Stripe account eligible for Stripe Identity in the intended operating countries?

---

## 18. Appendix – Sources and Glossary

### 18.1 Research Methodology

The evaluation uses publicly accessible vendor pricing pages, product documentation, API documentation, government guidance and Saayam repository/issue information.

No real personal data was submitted to vendors. No vendor accounts were created in Saayam's name, and no vendor was contacted on Saayam's behalf.

Pricing and product claims should be reconfirmed before procurement because product features, supported countries and commercial terms may change.

### 18.2 Vendor Sources

| ID | Source | URL | Date Checked |
|---|---|---|---|
| R01 | Saayam GitHub Issue #694 | https://github.com/saayam-for-all/data/issues/694 | 2026-12-01 |
| R02 | Saayam Data Repository | https://github.com/saayam-for-all/data | 2026-12-01 |
| S01 | Didit – Identity Verification and Products | https://didit.me/ | 2026-12-01 |
| S02 | Didit – November 2026 Pricing and Plans | https://didit.me/blog/new-pricing-november-2026/ | 2026-12-01 |
| S03 | Veriff – Pricing and Plans | https://www.veriff.com/pricing | 2026-12-01 |
| S04 | Sumsub – Pricing and Plans | https://sumsub.com/pricing/ | 2026-12-01 |
| S05 | Sumsub – Identity Verification and Supported Documents | https://docs.sumsub.com/docs/identity-verification | 2026-12-01 |
| S06 | Stripe – Identity Product and Pricing | https://stripe.com/identity | 2026-12-01 |
| S07 | Persona – Pricing | https://withpersona.com/pricing | 2026-12-01 |
| S08 | ID.me – Services API Overview | https://docs.id.me/apis/services-api/overview | 2026-12-01 |
| S09 | Checkr – Pricing and Background Screening | https://checkr.com/pricing | 2026-12-01 |
| S10 | Checkr – International Screening Fees | https://help.checkr.com/s/article/International-non-US-background-check-prices-and-fees | 2026-12-01 |

### 18.3 Legal and Regulatory Sources

| ID | Source | URL | Date Checked |
|---|---|---|---|
| L01 | European Data Protection Board – Data Protection Basics | https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en | 2026-12-01 |
| L02 | UK Information Commissioner's Office – Criminal-Offence Data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/criminal-offence-data/what-are-the-rules-on-criminal-offence-data/ | 2026-12-01 |
| L03 | US Federal Trade Commission – Background Checks | https://www.ftc.gov/business-guidance/resources/background-checks-what-employers-need-know | 2026-12-01 |
| L04 | US Equal Employment Opportunity Commission – Arrest and Conviction Records | https://www.eeoc.gov/laws/guidance/questions-and-answers-about-eeocs-enforcement-guidance-consideration-arrest-and | 2026-12-01 |
| L05 | UK Information Commissioner's Office – Biometric Data | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/how-do-we-process-biometric-data-lawfully | 2026-12-01 |

### 18.4 Research Limitations

- Public vendor documentation does not guarantee contractual entitlement.
- Country-level document coverage must be confirmed against Saayam's actual applicant mix.
- Criminal-record availability and permitted use are jurisdiction-specific.
- International screening packages may return different record types depending on the country.
- Pricing estimates exclude taxes, retries, manual-review labor and unlisted fees unless stated.
- No hands-on production verification or accuracy testing was conducted.
- Legal sources provide general guidance and are not a substitute for jurisdiction-specific legal advice.

### 18.5 Glossary

| Term | Definition |
|---|---|
| IDV | Identity Verification |
| KYC | Know Your Customer; identity checks commonly used in regulated services |
| Liveness Detection | Process used to determine whether a biometric capture comes from a live person rather than a photo or spoof |
| Face Matching | Comparing a selfie or live capture with the photograph on an identity document |
| AML | Anti-Money Laundering |
| PEP | Politically Exposed Person |
| Watchlist Screening | Checking information against designated government or regulatory lists |
| Background Screening | Searching relevant criminal, employment, education or other records |
| API | Application Programming Interface |
| SDK | Software Development Kit |
| Webhook | An event notification sent from one system to another |
| Sandbox | A test environment that allows integration testing without production transactions |
| FCRA | Fair Credit Reporting Act, a US law governing consumer reports and their use |
| GDPR | General Data Protection Regulation |
| DPA | Data Processing Agreement |
| DPIA | Data Protection Impact Assessment |
| Manual Review | Human assessment of a verification or screening result |
| Data Minimization | Collecting and retaining only the personal data needed for a defined purpose |
| Pass-Through Fee | Third-party database or court-access cost charged in addition to the provider's base price |

---

**End of Document**