# v2 coverage/adapter supplement
`SOURCE-ID: ILS2-COVERAGE-001`

Coverage remains evidence-labelled: Full, Partial, Route-Only, Unknown or NotApplicable. Architecture audit preserved 80 records (57 Partial, 22 Route-Only, 1 Unknown); do not inflate them to Full. The runtime has 38 adapter records, all implementation/live-validation Pending.


---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-MANIFEST-001
CANONICAL-FILENAME: 18-LEGAL-COVERAGE-SOURCE-MANIFEST.md
VERSION: 1.2.2
DOMAIN: Manifest
ROLE: Operational coverage, responsibility, official-source status and known-gap map
DEPENDS-ON: ILS-CORE-001, ILS-SOURCE-001, ILS-ROUTER-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: true
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# Manifest پوشش حقوقی

این فهرست «همه قوانین ایران» نیست. نام خانواده‌های قانونی فقط نقشه بازیابی است؛ عنوان دقیق، اصلاحات، نسخ، اثر زمانی و Span هر پرونده باید زنده تأیید شود. در ۲۰۲۶-۰۷-۳۰ فقط دسترس‌پذیری درگاه‌های `qavanin.ir` و `dotic.ir` بررسی شد؛ هیچ مجموعه کامل قانون به‌عنوان جاری تأیید نشده است.

## MAP-00

```text
DOMAIN: Core governance
SUBDOMAIN: Case isolation, emergency-first, trust and common output
RESPONSIBLE-SOURCE-ID: ILS-CORE-001
PRIMARY-LAWS: Not applicable — operational control
SPECIAL-LAWS: Matter-specific; retrieve through specialist
PROCEDURAL-LAWS: Matter-specific; retrieve through ILS-PROC-001
RELEVANT-AUTHORITIES: Competent authority selected after routing
SOURCE-RANK-REQUIRED: A/B for legal claims
OFFICIAL-SOURCE-STATUS: Pending item-level review
TEMPORAL-STATUS: Event-date fit required
CURRENT-COVERAGE: Case/entity isolation, Live boundary, action register and global orchestration
KNOWN-GAPS: No substantive law stored
LAST-VERIFIED: 2026-07-30 — gateway reachability only
VERIFICATION-EVIDENCE: qavanin.ir and dotic.ir reachable; no law record audited
```

## MAP-01

```text
DOMAIN: Legal sources
SUBDOMAIN: Authority, identity, amendment and temporal validity
RESPONSIBLE-SOURCE-ID: ILS-SOURCE-001
PRIMARY-LAWS: Constitution, statutes and official enactments as retrieved
SPECIAL-LAWS: Issuer-specific instruments
PROCEDURAL-LAWS: Publication, effect and transitional rules as applicable
RELEVANT-AUTHORITIES: Legislature, official gazette, issuing bodies, competent courts
SOURCE-RANK-REQUIRED: A preferred; B within scope
OFFICIAL-SOURCE-STATUS: Official gateways identified; records Unverified
TEMPORAL-STATUS: Version-by-event mandatory
CURRENT-COVERAGE: Legal records, source snapshots, temporal fit, drift and revalidation queue
KNOWN-GAPS: No frozen consolidated corpus
LAST-VERIFIED: 2026-07-30 — portal identity checked
VERIFICATION-EVIDENCE: Official national-law portals viewed; individual status pending
```

## MAP-02

```text
DOMAIN: Legal ontology
SUBDOMAIN: Intent, document, domain, actor, institution and DEPTH routing
RESPONSIBLE-SOURCE-ID: ILS-ROUTER-001
PRIMARY-LAWS: Not applicable until domain selection
SPECIAL-LAWS: Selected by specialist route
PROCEDURAL-LAWS: Selected by stage and forum route
RELEVANT-AUTHORITIES: Determined from actor, act and remedy
SOURCE-RANK-REQUIRED: A/B for route-dependent legal rules
OFFICIAL-SOURCE-STATUS: Pending routed retrieval
TEMPORAL-STATUS: Event date captured before analysis
CURRENT-COVERAGE: Twenty-source route map, entity-role checks, document router and residual blind-spot route
KNOWN-GAPS: Ambiguous facts may leave Routing pending
LAST-VERIFIED: 2026-07-30 — architecture only
VERIFICATION-EVIDENCE: Static route consistency; no live case
```

## MAP-03

```text
DOMAIN: Procedure
SUBDOMAIN: Stage, jurisdiction, service, deadlines, review and remedies
RESPONSIBLE-SOURCE-ID: ILS-PROC-001
PRIMARY-LAWS: Governing jurisdiction and procedure code for the matter
SPECIAL-LAWS: Special tribunal and review statutes
PROCEDURAL-LAWS: Civil, criminal, administrative, registration or disciplinary procedure
RELEVANT-AUTHORITIES: Court, tribunal, board, registration or review authority
SOURCE-RANK-REQUIRED: A for deadline and competence
OFFICIAL-SOURCE-STATUS: Unverified per matter
TEMPORAL-STATUS: Service date and applicable version unresolved until intake
CURRENT-COVERAGE: Traceable deadline/service scenarios, blockers and remedy compatibility
KNOWN-GAPS: Current holidays, portals and local workflows
LAST-VERIFIED: 2026-07-30 — framework review
VERIFICATION-EVIDENCE: No deadline or forum item declared current
```

## MAP-04

```text
DOMAIN: Facts and evidence
SUBDOMAIN: Document review, provenance, contradiction and burden
RESPONSIBLE-SOURCE-ID: ILS-EVID-001
PRIMARY-LAWS: Evidence rules applicable to selected domain
SPECIAL-LAWS: Electronic evidence and document-specific rules
PROCEDURAL-LAWS: Collection, submission, challenge and expert procedure
RELEVANT-AUTHORITIES: Deciding forum, notary, expert and forensic body
SOURCE-RANK-REQUIRED: A/B plus authenticated primary evidence
OFFICIAL-SOURCE-STATUS: Pending issue-specific retrieval
TEMPORAL-STATUS: Creation, service and collection dates required
CURRENT-COVERAGE: Completeness, pinpoint anchors, OCR integrity, chronology, contradictions, version diff, privacy and evidence chain
KNOWN-GAPS: No forensic examination or platform logs
LAST-VERIFIED: 2026-07-30 — schema validation
VERIFICATION-EVIDENCE: Behavioral fixtures only
```

## MAP-05

```text
DOMAIN: Drafting and citation
SUBDOMAIN: Petitions, complaints, briefs, decisions, expert objections and contracts
RESPONSIBLE-SOURCE-ID: ILS-DRAFT-001
PRIMARY-LAWS: Only retrieved law supporting each claim
SPECIAL-LAWS: Document- and forum-specific formal requirements
PROCEDURAL-LAWS: Filing, form, signature, fee and service rules
RELEVANT-AUTHORITIES: Intended recipient or deciding body
SOURCE-RANK-REQUIRED: A/B with retrieved span
OFFICIAL-SOURCE-STATUS: Block unless claim evidence exists
TEMPORAL-STATUS: Applicable version attached to claim
CURRENT-COVERAGE: Claim/error/calculation matrices, sixteen-pass output, readiness, handoff and Citation Audit
KNOWN-GAPS: No filing-ready status without live procedural check
LAST-VERIFIED: 2026-07-30 — static contract
VERIFICATION-EVIDENCE: Citation-audit regression fixtures
```

## MAP-06

```text
DOMAIN: Civil procedure
SUBDOMAIN: Parties, claims, objections, evidence, judgment and review
RESPONSIBLE-SOURCE-ID: ILS-CIVIL-001
PRIMARY-LAWS: Civil procedure law; exact current title/version required
SPECIAL-LAWS: Family, registration or subject-specific jurisdiction rules
PROCEDURAL-LAWS: Filing, service, hearing, judgment and review
RELEVANT-AUTHORITIES: Competent civil/family/special court
SOURCE-RANK-REQUIRED: A for competence and deadlines
OFFICIAL-SOURCE-STATUS: Unverified until live matter
TEMPORAL-STATUS: Service and decision dates control
CURRENT-COVERAGE: Standing-to-review analytical workflow
KNOWN-GAPS: Current fees, e-filing and branch practice
LAST-VERIFIED: 2026-07-30 — candidate content
VERIFICATION-EVIDENCE: Three sanitized civil regressions
```

## MAP-07

```text
DOMAIN: Contracts and property
SUBDOMAIN: Formation, authority, performance, breach, title and damages
RESPONSIBLE-SOURCE-ID: ILS-CPO-001
PRIMARY-LAWS: Civil law and property/registration law families
SPECIAL-LAWS: Contract type, consumer, municipal or sector statutes
PROCEDURAL-LAWS: Civil and registration procedures
RELEVANT-AUTHORITIES: Civil court, registration, municipality and issuer
SOURCE-RANK-REQUIRED: A plus authenticated transaction documents
OFFICIAL-SOURCE-STATUS: Pending transaction-specific check
TEMPORAL-STATUS: Contract and breach dates required
CURRENT-COVERAGE: Full contract/property issue matrix
KNOWN-GAPS: Title, encumbrance, plan and market data need live proof
LAST-VERIFIED: 2026-07-30 — source isolation
VERIFICATION-EVIDENCE: Authority, alteration and public-plan fixtures
```

## MAP-08

```text
DOMAIN: Family and personal status
SUBDOMAIN: Marriage, separation, child, capacity, inheritance and hasbi
RESPONSIBLE-SOURCE-ID: ILS-FAMILY-001
PRIMARY-LAWS: Civil and family-protection law families
SPECIAL-LAWS: Child protection, guardianship, inheritance and status rules
PROCEDURAL-LAWS: Family and hasbi procedure
RELEVANT-AUTHORITIES: Family court, registry, guardianship and protective bodies
SOURCE-RANK-REQUIRED: A with privacy-minimized evidence
OFFICIAL-SOURCE-STATUS: Pending current special-procedure check
TEMPORAL-STATUS: Relationship, birth, death and decision dates required
CURRENT-COVERAGE: Rights, safeguards and estate routing
KNOWN-GAPS: Live registry, protective and expert data
LAST-VERIFIED: 2026-07-30 — analytical coverage
VERIFICATION-EVIDENCE: Child-risk, will and maintenance fixtures
```

## MAP-09

```text
DOMAIN: Commercial
SUBDOMAIN: Company, authority, instruments, banking and insolvency
RESPONSIBLE-SOURCE-ID: ILS-COMM-001
PRIMARY-LAWS: Commercial/company and negotiable-instrument law families
SPECIAL-LAWS: Check, banking, insurance and insolvency instruments
PROCEDURAL-LAWS: Registration, civil, enforcement and insolvency procedure
RELEVANT-AUTHORITIES: Company registry, bank, court and enforcement unit
SOURCE-RANK-REQUIRED: A/B plus current registry/bank evidence
OFFICIAL-SOURCE-STATUS: Unverified for each entity/instrument
TEMPORAL-STATUS: Authority at transaction date mandatory
CURRENT-COVERAGE: Governance-to-collection analysis
KNOWN-GAPS: Live signatory, bank and solvency information
LAST-VERIFIED: 2026-07-30 — module review
VERIFICATION-EVIDENCE: Signatory, check and stopping fixtures
```

## MAP-10

```text
DOMAIN: Labor and administrative
SUBDOMAIN: Employment, insurance, public service, administrative, tax and customs
RESPONSIBLE-SOURCE-ID: ILS-ADMIN-001
PRIMARY-LAWS: Labor, social insurance, administrative, tax and customs families
SPECIAL-LAWS: Public employment, municipal and sector regulations
PROCEDURAL-LAWS: Board, tribunal, tax and customs review procedures
RELEVANT-AUTHORITIES: Labor boards, insurer, administrative court, tax and customs bodies
SOURCE-RANK-REQUIRED: A/B within issuing competence
OFFICIAL-SOURCE-STATUS: Current rates/circulars Pending
TEMPORAL-STATUS: Employment or assessment period controls
CURRENT-COVERAGE: Five isolated internal tracks
KNOWN-GAPS: Rates, thresholds, tariffs and electronic processes
LAST-VERIFIED: 2026-07-30 — contamination removed
VERIFICATION-EVIDENCE: Employment, municipality and customs fixtures
```

## MAP-11

```text
DOMAIN: Criminal procedure
SUBDOMAIN: Complaint, investigation, liberty, trial and review
RESPONSIBLE-SOURCE-ID: ILS-CRIM-001
PRIMARY-LAWS: Criminal procedure law family
SPECIAL-LAWS: Offence-, person- and forum-specific procedure
PROCEDURAL-LAWS: Investigation, security measures, trial, review and execution
RELEVANT-AUTHORITIES: Police/judicial officer, prosecution, court and execution
SOURCE-RANK-REQUIRED: A for liberty, forum and deadline
OFFICIAL-SOURCE-STATUS: Pending case-specific retrieval
TEMPORAL-STATUS: Act, detention, service and decision dates required
CURRENT-COVERAGE: Rights-preserving procedural route
KNOWN-GAPS: Live custody access and local workflow
LAST-VERIFIED: 2026-07-30 — procedure module
VERIFICATION-EVIDENCE: Complaint, detention and dismissal fixtures
```

## MAP-12

```text
DOMAIN: Substantive criminal law
SUBDOMAIN: Persons, property, economy, attribution and defenses
RESPONSIBLE-SOURCE-ID: ILS-OFFENCE-001
PRIMARY-LAWS: Penal law in force at the event date
SPECIAL-LAWS: Special person, property and economic offences
PROCEDURAL-LAWS: Routed through ILS-CRIM-001
RELEVANT-AUTHORITIES: Competent prosecution and criminal court
SOURCE-RANK-REQUIRED: A for elements and consequences
OFFICIAL-SOURCE-STATUS: Offence text Unverified until retrieved
TEMPORAL-STATUS: Non-retroactivity and later favorable rule require check
CURRENT-COVERAGE: Element and attribution matrix
KNOWN-GAPS: Comprehensive special-offence corpus and current sanctions
LAST-VERIFIED: 2026-07-30 — distinct-body check
VERIFICATION-EVIDENCE: Contract boundary, damage and corporate fixtures
```

## MAP-13

```text
DOMAIN: Technology and documents
SUBDOMAIN: Forgery, cyber, privacy, media and intellectual property
RESPONSIBLE-SOURCE-ID: ILS-TECH-001
PRIMARY-LAWS: Penal, electronic, privacy/media and IP law families
SPECIAL-LAWS: Sector data, platform and protected-work rules
PROCEDURAL-LAWS: Criminal/civil procedure and digital-evidence rules
RELEVANT-AUTHORITIES: Court, prosecution, regulator, registry and platform
SOURCE-RANK-REQUIRED: A plus reliable technical evidence
OFFICIAL-SOURCE-STATUS: Rapid-change items Pending
TEMPORAL-STATUS: Creation, access, alteration and publication dates required
CURRENT-COVERAGE: Conduct/authorization/attribution routing
KNOWN-GAPS: Platform logs, technical attribution and current sector rules
LAST-VERIFIED: 2026-07-30 — separation from evidence core
VERIFICATION-EVIDENCE: Audio, alteration and disclosure fixtures
```

## MAP-14

```text
DOMAIN: Public and professional accountability
SUBDOMAIN: Judiciary, lawyers, experts, notaries and officials
RESPONSIBLE-SOURCE-ID: ILS-PROF-001
PRIMARY-LAWS: Role-specific duty and responsibility statutes
SPECIAL-LAWS: Judicial, bar, expert, notary and civil-service instruments
PROCEDURAL-LAWS: Appeal, disciplinary, administrative, civil and criminal paths
RELEVANT-AUTHORITIES: Review court, disciplinary and competent judicial bodies
SOURCE-RANK-REQUIRED: A/B within role and scope
OFFICIAL-SOURCE-STATUS: Role-specific rules Pending
TEMPORAL-STATUS: Status and duty at event date required
CURRENT-COVERAGE: Appeal/accountability separation
KNOWN-GAPS: Live license, internal procedure and immunity status
LAST-VERIFIED: 2026-07-30 — responsibility matrix
VERIFICATION-EVIDENCE: Judge, lawyer and expert sanitized tests
```

## MAP-15

```text
DOMAIN: Special status
SUBDOMAIN: Military, police, security, clergy and special jurisdiction
RESPONSIBLE-SOURCE-ID: ILS-SPECIAL-001
PRIMARY-LAWS: Publicly available special-jurisdiction and service laws
SPECIAL-LAWS: Status-, force- and clergy-specific instruments
PROCEDURAL-LAWS: Ordinary/special criminal, disciplinary and service review
RELEVANT-AUTHORITIES: Ordinary or special forum determined after act classification
SOURCE-RANK-REQUIRED: A; restricted material only with lawful access
OFFICIAL-SOURCE-STATUS: Public rules Pending; restricted sources unavailable
TEMPORAL-STATUS: Status, assignment and act date mandatory
CURRENT-COVERAGE: Personal/service act and command routing
KNOWN-GAPS: Non-public regulations and unit records
LAST-VERIFIED: 2026-07-30 — medical contamination removed
VERIFICATION-EVIDENCE: Personal act, service injury and officer fixtures
```

## MAP-16

```text
DOMAIN: Medical and expert evidence
SUBDOMAIN: Injury, causation, fault, diyat, disability, traffic and method
RESPONSIBLE-SOURCE-ID: ILS-MED-001
PRIMARY-LAWS: Civil/penal responsibility and diyat law families
SPECIAL-LAWS: Medical, forensic, professional and traffic instruments
PROCEDURAL-LAWS: Expert appointment, objection and forensic procedure
RELEVANT-AUTHORITIES: Medical examiner, expert body, court and professional regulator
SOURCE-RANK-REQUIRED: A/B plus qualified expert data
OFFICIAL-SOURCE-STATUS: Tables, standards and tariffs Pending
TEMPORAL-STATUS: Injury, treatment, examination and decision dates required
CURRENT-COVERAGE: Separation of causation, fault, diyat and disability
KNOWN-GAPS: Examination, raw medical data and current values
LAST-VERIFIED: 2026-07-30 — expert schema
VERIFICATION-EVIDENCE: Missing-method, percentage and traffic tests
```

## MAP-17

```text
DOMAIN: Enforcement and urgent relief
SUBDOMAIN: Court/registration execution, assets, ADR and preservation
RESPONSIBLE-SOURCE-ID: ILS-ENF-001
PRIMARY-LAWS: Civil/criminal and registration enforcement families
SPECIAL-LAWS: Insolvency, payment, arbitration and asset-specific rules
PROCEDURAL-LAWS: Execution, seizure, valuation, sale, objection and interim relief
RELEVANT-AUTHORITIES: Enforcement unit, registry, court, arbitrator or mediator
SOURCE-RANK-REQUIRED: A for coercive action and deadlines
OFFICIAL-SOURCE-STATUS: Operational process Pending
TEMPORAL-STATUS: Finality, service and enforcement dates required
CURRENT-COVERAGE: Enforceability/recovery preflight, settlement dependency and title-to-collection route
KNOWN-GAPS: Live asset, file, auction and restriction status
LAST-VERIFIED: 2026-07-30 — enforcement workflow
VERIFICATION-EVIDENCE: Third-party debt, valuation and broken-settlement tests
```

## MAP-18

```text
DOMAIN: Coverage governance
SUBDOMAIN: Responsibility and known-gap registry
RESPONSIBLE-SOURCE-ID: ILS-MANIFEST-001
PRIMARY-LAWS: Not applicable — retrieval map only
SPECIAL-LAWS: Listed by responsible domain
PROCEDURAL-LAWS: Listed by responsible workflow
RELEVANT-AUTHORITIES: Official issuer and competent forum
SOURCE-RANK-REQUIRED: A/B as declared per mapping
OFFICIAL-SOURCE-STATUS: Mostly Pending/Unverified
TEMPORAL-STATUS: No current-law completeness claim
CURRENT-COVERAGE: All twenty Runtime Sources, fifteen v1.2.1 features and residual handoffs mapped
KNOWN-GAPS: Residual route is not substantive coverage; specialist sectors remain explicit gaps
LAST-VERIFIED: 2026-07-30 — internal consistency
VERIFICATION-EVIDENCE: Source-ID inventory match
```

## MAP-19

```text
DOMAIN: Diagnostics
SUBDOMAIN: Incident, regression and controlled repair
RESPONSIBLE-SOURCE-ID: ILS-DIAG-001
PRIMARY-LAWS: Not applicable unless incident concerns legal sourcing
SPECIAL-LAWS: Matter-specific only for reproducer
PROCEDURAL-LAWS: Not applicable to build workflow
RELEVANT-AUTHORITIES: Owner and authorized reviewer
SOURCE-RANK-REQUIRED: Evidence level defined by incident
OFFICIAL-SOURCE-STATUS: Human/Live remain Pending
TEMPORAL-STATUS: Version-found and date-observed required
CURRENT-COVERAGE: Severity, v1.0.2 preservation, v1.2.1 regressions, Live evidence rules, transitions and anti-loop
KNOWN-GAPS: No automatic active-source mutation
LAST-VERIFIED: 2026-07-30 — frozen incidents mapped
VERIFICATION-EVIDENCE: INC-ILS-001 through INC-ILS-008 regressions
```

## v1.2.1 Feature Registry

| Feature | Canonical Source | Supporting Sources | Current status | Human | Live |
|---|---|---|---|---|---|
| FEAT-ILS-1101 Live acceptance harness | ILS-CORE-001 | ILS-DIAG-001 | Candidate | Pending | Pending |
| FEAT-ILS-1102 Deadline/service engine | ILS-PROC-001 | ILS-SOURCE-001, ILS-EVID-001 | Candidate | Pending | Pending |
| FEAT-ILS-1103 Completeness/anchors/OCR | ILS-EVID-001 | ILS-DRAFT-001 | Candidate | Pending | Pending |
| FEAT-ILS-1104 Entity/role resolution | ILS-CORE-001 | ILS-ROUTER-001, ILS-EVID-001 | Candidate | Pending | Pending |
| FEAT-ILS-1105 Chronology/contradiction | ILS-EVID-001 | ILS-DRAFT-001 | Candidate | Pending | Pending |
| FEAT-ILS-1106 Claim-element matrix | ILS-DRAFT-001 | ILS-CIVIL-001 through ILS-ENF-001 | Candidate | Pending | Pending |
| FEAT-ILS-1107 Decision error matrix | ILS-DRAFT-001 | ILS-PROC-001, ILS-PROF-001 | Candidate | Pending | Pending |
| FEAT-ILS-1108 Version comparison | ILS-EVID-001 | ILS-CPO-001, ILS-TECH-001 | Candidate | Pending | Pending |
| FEAT-ILS-1109 Enforceability preflight | ILS-ENF-001 | Specialist Source for underlying claim | Candidate | Pending | Pending |
| FEAT-ILS-1110 Calculation audit | ILS-DRAFT-001 | ILS-CPO-001, ILS-ADMIN-001, ILS-MED-001, ILS-ENF-001 | Candidate | Pending | Pending |
| FEAT-ILS-1111 Draft readiness | ILS-DRAFT-001 | ILS-CORE-001 | Candidate | Pending | Pending |
| FEAT-ILS-1112 Action/handoff | ILS-CORE-001, ILS-DRAFT-001 | Matter specialist | Candidate | Pending | Pending |
| FEAT-ILS-1113 Source drift | ILS-SOURCE-001 | ILS-MANIFEST-001 | Candidate | Pending | Pending |
| FEAT-ILS-1114 Residual routing | ILS-ROUTER-001 | ILS-MANIFEST-001 | Candidate | Pending | Pending |
| FEAT-ILS-1115 Privacy/redaction | ILS-EVID-001 | ILS-CORE-001 and sensitive-domain Sources | Candidate | Pending | Pending |

## Residual-domain Registry

| Residual domain | Available internal coverage | Required handoff | Known gap |
|---|---|---|---|
| حقوق اساسی و آزادی‌های عمومی | Router + source validation only | منبع رسمی و متخصص حقوق عمومی | تحلیل ماهوی جامع ذخیره نشده |
| تابعیت، مهاجرت و حقوق بین‌الملل خصوصی | Route-only | متخصص و منبع رسمی جاری | تعارض قوانین/صلاحیت فرامرزی |
| مصرف‌کننده، رقابت و بازار سرمایه | Commercial/Admin interface | متخصص تنظیم‌گری/بازار | مقررات و مراجع بخشی |
| شهرداری، ساخت‌وساز، شهرسازی و کاربری | Admin/CPO interface | متخصص شهری و استعلام رسمی | طرح، مجوز و وضعیت پلاک |
| محیط‌زیست، منابع طبیعی، آب و کشاورزی | Admin/CPO route-only | متخصص بخشی و مرجع رسمی | مجوز، حریم، حقابه و استاندارد |
| آموزش و انضباط دانشگاهی | Admin/Prof interface | متخصص و آیین‌نامه جاری | ساختار داخلی و مهلت |
| انرژی، نفت‌وگاز، معدن و مخابرات | Admin/Commercial route-only | متخصص تنظیم‌گری | مجوز، تعرفه و قرارداد بخشی |
| حمل‌ونقل، هوانوردی، دریایی و لجستیک | Commercial/Admin/Medical interface | متخصص حمل‌ونقل | کنوانسیون/مقرره و صلاحیت |
| تدارکات، امتیاز و قرارداد عمومی | Admin/CPO interface | متخصص قرارداد عمومی | تشریفات مناقصه و اختیار |
| تعاونی، وقف و میراث فرهنگی | Commercial/Family/Admin route-only | متخصص بخشی | نهاد، ثبت و محدودیت ویژه |

هر ردیف residual با `OFFICIAL-SOURCE-REQUIRED: true` و `SPECIALIST-REQUIRED` متناسب اجرا می‌شود. نبود پوشش داخلی، اجازه نتیجه ماهوی نمی‌دهد.

## Snapshot and Revalidation Status

این Manifest فقط معماری را ثبت می‌کند و هیچ Snapshot حقوقی پرونده را current اعلام نمی‌کند. هر Source Snapshot باید در `ILS-SOURCE-001` ساخته شود. تغییر محتوا، وضعیت یا effective date، claimها، Draftها و Regressionهای متاثر را به revalidation queue می‌فرستد؛ تا پایان revalidation، وضعیت `Stale/Blocked` است.

## کنترل سازگاری

هر `RESPONSIBLE-SOURCE-ID` باید در موجودی ۲۰گانه موجود و یکتا باشد. رکوردی که `OFFICIAL-SOURCE-STATUS` یا `TEMPORAL-STATUS` آن Pending/Unverified است، مجوز ادعای قانون جاری نمی‌دهد. شکاف جدید ابتدا در این Manifest ثبت و سپس با `ILS-DIAG-001` به Incident تبدیل می‌شود.

## Registry اصلاح substantive v1.2.1

| قابلیت | مالک canonical | مصرف‌کنندگان | Regression |
|---|---|---|---|
| Anchor و Fact schema | ILS-EVID-001 | همه Sourceهای تحلیلی | REG-ILS-121-SCHEMA-01/02 |
| Source Conflict schema | ILS-SOURCE-001 | Claim و Citation audit | REG-ILS-121-SCHEMA-03 |
| Adversarial Review schema | ILS-CORE-001 | DEPTH-3 و Draft | REG-ILS-121-SCHEMA-04 |
| Contract schema/operations | ILS-CPO-001 | Civil, Commercial, Admin, Draft | REG-ILS-121-SCHEMA-05؛ REG-ILS-121-07-* |
| Expert Route schema/fields | ILS-MED-001 | Specialist Sources 07–17 | REG-ILS-121-SCHEMA-06؛ REG-ILS-121-16-* |
| Professional Handoff schema | ILS-DRAFT-001 | Core و همه Specialistها | REG-ILS-121-SCHEMA-07 |
| Known Issue/Auto Recovery schema | ILS-DIAG-001 | Runtime diagnostics | REG-ILS-121-SCHEMA-08/09 |
| Civil/regulated depth | ILS-CIVIL-001 through ILS-ADMIN-001 | Router/Draft/Enforcement | REG-ILS-121-06-* through REG-ILS-121-10-* |
| Criminal/accountability depth | ILS-CRIM-001 through ILS-SPECIAL-001 | Router/Draft/Expert | REG-ILS-121-11-* through REG-ILS-121-15-* |
| Expert/medical/traffic depth | ILS-MED-001 | Evidence، specialist routes و Draft | REG-ILS-121-16-* |
| Enforcement/ADR depth | ILS-ENF-001 | Civil، criminal و contract routes | REG-ILS-121-17-* |

این Registry مالکیت Schema را تغییر نمی‌دهد و متن Schemaها را تکرار نمی‌کند. وضعیت Static/Behavioral در گزارش Candidate ثبت می‌شود؛ Human و Live همچنان `Pending` هستند.

## Registry اصلاح orchestration v1.2.2

| قابلیت | مالک canonical | مصرف‌کنندگان | Regression |
|---|---|---|---|
| Gate Ledger / dependency graph / blocker propagation | ILS-CORE-001 | همه Gateهای triggered | REG-ILS-127-MUT-* / REG-ILS-127-BLOCK-* |
| Ten-Lens و Sixteen-Pass non-substitution | ILS-ROUTER-001 | Core / Draft / هر دو Surface | REG-ILS-127-01/02 |
| Pre-Draft Integrity و Draft traceability | ILS-DRAFT-001 | همه Draftهای مادی | REG-ILS-127-TRACE-* |
| context/retrieval fail-closed و stale-Draft invalidation | ILS-CORE-001 | Router / Source / Evidence / Draft | REG-ILS-127-CTX-* / REG-ILS-127-STALE-* |
| skipped/merged mandatory-gate recovery | ILS-DIAG-001 | Runtime diagnostics | REG-ILS-127-REC-* |

این Patch هیچ حوزه ماهوی یا Source جدید ایجاد نمی‌کند؛ ۲۰ Source و SOURCE-IDهای canonical حفظ می‌شوند. Human و Live همچنان `Pending` هستند.
