# Licensed Software Contract Clause Library

**Framework citations:** ABA Technology License Agreements; SPDX License Standards; Uniform Computer Information Transactions Act (UCITA)

---

## Clause: lic-scope-001
- **Name:** License Scope and Grant
- **Status:** required
- **Keywords:** license grant, scope of license, permitted use, licensed software, license rights
- **Citation:** ABA Technology License Agreements; UCITA § 307
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** medium
- **Jurisdiction-notes:** None
- **Recommendation:** The license grant clause must precisely define the scope of rights granted: the specific software product, version(s) covered, permitted deployment environments (on-premise, cloud, hybrid), and the field of use. Rights not explicitly granted are reserved. The grant should distinguish between use rights, reproduction rights, and modification rights, and must state whether sublicensing is permitted.

## Clause: lic-seats-002
- **Name:** Seat Count / Named User Definitions
- **Status:** required
- **Keywords:** named user, seat count, concurrent users, authorized users, user license
- **Citation:** ABA Technology License Agreements; UCITA § 102
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The clause must define precisely what constitutes a "seat" or "named user," including whether shared credentials, service accounts, and API integrations count toward the licensed quantity. It should specify the process for adding seats mid-term, the per-seat fee structure, and whether unused seats carry over or expire at the end of the license period.

## Clause: lic-perpetual-003
- **Name:** Perpetual vs. Term License
- **Status:** required
- **Keywords:** perpetual license, term license, license duration, subscription, license expiration
- **Citation:** ABA Technology License Agreements; SPDX License Standards
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The contract must clearly designate whether the license is perpetual (survives termination of the agreement) or term-based (expires at a defined date). For perpetual licenses, the clause should address whether maintenance and support fees are required to retain access to updates. For term licenses, the effect of non-renewal on customer data and the grace period for migration must be defined.

## Clause: lic-audit-004
- **Name:** License Audit Rights
- **Status:** required
- **Keywords:** audit rights, license compliance audit, usage audit, true-up, software audit
- **Citation:** ABA Technology License Agreements; BSA Software Alliance Compliance Guidelines
- **Consumer-priority:** low
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The vendor's right to audit license compliance must be bounded: audits should be limited to once per calendar year, require a minimum of 30 days' advance written notice, and be conducted during normal business hours using a mutually agreed neutral auditor. The clause must cap the look-back period to 24 months and specify that the customer's only liability for discovered overuse is the retroactive license fee at then-current list price, without penalties or punitive damages unless willful infringement is established.

## Clause: lic-escrow-005
- **Name:** Source Code Escrow
- **Status:** recommended
- **Keywords:** source code escrow, escrow agent, escrow release, software escrow, continuity of operations
- **Citation:** ABA Technology License Agreements; Iron Mountain Escrow Standards
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** For mission-critical licensed software, the vendor should be required to deposit current source code, build scripts, third-party dependency manifests, and deployment documentation with a neutral escrow agent. Release conditions should include vendor insolvency, cessation of support obligations, or material breach uncured after 60 days. The escrow deposit must be updated with each major release and verified by the escrow agent at least annually.

## Clause: lic-restrict-006
- **Name:** Use Restrictions (no reverse engineering)
- **Status:** required
- **Keywords:** reverse engineering, decompile, disassemble, use restriction, prohibited activities
- **Citation:** ABA Technology License Agreements; UCITA § 503; DMCA 17 U.S.C. § 1201
- **Consumer-priority:** medium
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** EU Software Directive (2009/24/EC) Article 6 permits reverse engineering for interoperability purposes notwithstanding contractual restrictions; this exception cannot be waived by contract in the EU.
- **Recommendation:** The clause must enumerate prohibited activities: reverse engineering, decompilation, disassembly, modification, creation of derivative works, and circumvention of technical protection measures. Restrictions must be clearly scoped to the object code and must not impair the customer's right to use the software for its licensed purpose. Any EU deployment must include a carve-out for interoperability reverse engineering as required by Directive 2009/24/EC.

## Clause: lic-transfer-007
- **Name:** License Transfer Restrictions
- **Status:** required
- **Keywords:** license transfer, assignment, sublicense, change of control, transferability
- **Citation:** ABA Technology License Agreements; UCITA § 503
- **Consumer-priority:** medium
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The license must be expressly non-transferable and non-sublicensable without prior written consent, except in connection with a merger, acquisition, or sale of all or substantially all assets to which the agreement relates. Change-of-control provisions should specify whether a competitor of the vendor acquiring the customer triggers a termination right, and if so, what transition period and refund obligations apply.

## Clause: lic-warr-008
- **Name:** Software Warranty
- **Status:** recommended
- **Keywords:** software warranty, warranty period, conformance warranty, bug fix, warranty remedy
- **Citation:** ABA Technology License Agreements; UCITA §§ 402–406
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** UCITA has only been enacted in Maryland and Virginia; common-law warranty principles apply elsewhere. The UK Supply of Goods and Services Act 1982 implies a warranty of satisfactory quality that may supplement contractual terms.
- **Recommendation:** The vendor should warrant that the software will perform materially in accordance with its published documentation for a defined warranty period (minimum 90 days from delivery). The warranty should cover reproducible defects that prevent material functionality, with a tiered remedy structure: first, the vendor attempts to correct the defect; if uncorrected within a defined period, the customer may receive a refund of license fees for the affected module. Disclaimer of implied warranties must be in writing and conspicuous.

## Clause: lic-ip-009
- **Name:** IP Ownership and No-Assignment
- **Status:** required
- **Keywords:** intellectual property ownership, IP title, no assignment, proprietary rights, copyright ownership
- **Citation:** ABA Technology License Agreements; 17 U.S.C. § 202 (Copyright Act)
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** medium
- **Jurisdiction-notes:** None
- **Recommendation:** The agreement must explicitly state that the vendor retains all ownership of the licensed software, including all copyrights, patents, trade secrets, and other IP rights. The customer receives only the limited license rights expressly granted. Any feedback, suggestions, or error reports provided by the customer do not vest IP rights in the customer and may be used by the vendor without restriction or compensation. Customer-owned configuration data and custom reports built using the software must be explicitly carved out as customer property.

## Clause: lic-liability-010
- **Name:** Liability Cap
- **Status:** required
- **Keywords:** liability cap, limitation of liability, aggregate liability, consequential damages, damages exclusion
- **Citation:** ABA Technology License Agreements; UCITA § 804; Restatement (Second) of Contracts § 351
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** medium
- **Jurisdiction-notes:** Some jurisdictions (UK, certain EU member states) prohibit exclusion of liability for gross negligence, willful misconduct, death, or personal injury. The cap must include carve-outs for these categories to be enforceable.
- **Recommendation:** The aggregate liability cap should be set at a minimum of 12 months of license fees paid in the preceding year, or the total fees paid for a perpetual license. Mutual exclusions of consequential and indirect damages should include explicit carve-outs for: (i) breach of confidentiality, (ii) IP indemnification obligations, (iii) willful misconduct, and (iv) data breaches caused by the vendor's negligence. The cap must not shield the vendor from its core performance obligations.
