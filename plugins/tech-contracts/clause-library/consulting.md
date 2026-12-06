# Consulting / Services Engagement Clause Library

**Framework citations:** A&O Shearman — How to capture IP created by employees and contractors; CCB Journal — Work-for-Hire Doctrine Almost Never Works in Software Development Contracts; KTS Law — 4 Key Takeaways: Consulting Agreements – Who Owns the IP?; ABA Model Consulting Agreement; US Copyright Act §101

---

## Clause: con-sow-001
- **Name:** Scope of Work (SOW) Definition
- **Status:** required
- **Keywords:** scope of work, SOW, deliverables, project scope, statement of work
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 33
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** high
- **Jurisdiction-notes:** None
- **Recommendation:** The SOW must precisely define all deliverables, acceptance criteria, delivery timelines, and the project boundaries including what is explicitly out of scope. Each deliverable should be described with enough specificity to permit objective evaluation of completion. The SOW should reference and incorporate any technical specifications, design documents, or functional requirements by attachment. Ambiguous or aspirational scope language ("best efforts to deliver X") must be replaced with deterministic criteria to prevent disputes over completion.

## Clause: con-milestone-002
- **Name:** Milestone-Based Deliverables
- **Status:** required
- **Keywords:** milestone, deliverable schedule, project milestone, acceptance testing, milestone payment
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 228
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** high
- **Jurisdiction-notes:** None
- **Recommendation:** The contract must define discrete project milestones with specific deliverables, acceptance criteria, and payment triggers for each. The acceptance process must specify: the review period (typically 10–15 business days), the format for acceptance or rejection notices, the cure period for deficient deliverables, and the deemed-acceptance rule if no written rejection is received within the review window. Milestone payments should be structured so that no more than 20% of total fees are held back pending final acceptance.

## Clause: con-ip-003
- **Name:** IP Ownership — Foreground IP Assignment to Client
- **Status:** required
- **Keywords:** IP assignment, foreground IP, work product ownership, IP transfer, intellectual property assignment
- **Citation:** A&O Shearman — How to capture IP created by employees and contractors; KTS Law — 4 Key Takeaways: Consulting Agreements – Who Owns the IP?; ABA Model Consulting Agreement
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** medium
- **Jurisdiction-notes:** An explicit written assignment is required under 17 U.S.C. § 204 for copyright transfers. Verbal or implied assignments are not enforceable for US copyright. In the UK, the Copyright, Designs and Patents Act 1988 § 11 vests initial copyright in the author (the consultant), making an explicit contractual assignment essential.
- **Recommendation:** The contract must contain an explicit present-tense assignment clause: the consultant "hereby assigns" to the client all right, title, and interest in all foreground IP — defined as all inventions, software, works of authorship, and other IP created specifically for the client under this engagement. The assignment must include all copyright, patent rights, trade secrets, and moral rights (to the extent waivable). The clause must include a future-assignment covenant ("will assign") and a power of attorney authorizing the client to execute assignment documents on the consultant's behalf if needed.

## Clause: con-bkgnd-004
- **Name:** Background IP Carve-Out (contractor retains)
- **Status:** required
- **Keywords:** background IP, pre-existing IP, contractor IP, background technology, IP carve-out
- **Citation:** A&O Shearman — How to capture IP created by employees and contractors; KTS Law — 4 Key Takeaways: Consulting Agreements – Who Owns the IP?
- **Consumer-priority:** medium
- **Seller-priority:** low
- **Consultant-priority:** high
- **Jurisdiction-notes:** None
- **Recommendation:** The contract must carve out from the foreground IP assignment all background IP — defined as IP that (i) was created by the consultant prior to the engagement, (ii) is independently developed by the consultant without use of client confidential information, or (iii) is generally applicable tooling, frameworks, or methodologies not specific to the client's deliverables. Background IP must be listed in an attachment to the agreement at signing. The client receives only a non-exclusive, royalty-free license to use background IP embedded in deliverables for the purpose for which the deliverables were created.

## Clause: con-assign-005
- **Name:** Explicit IP Assignment Clause (not work-for-hire)
- **Status:** required
- **Keywords:** IP assignment clause, assignment language, hereby assigns, copyright assignment, patent assignment
- **Citation:** CCB Journal — Work-for-Hire Doctrine Almost Never Works in Software Development Contracts; A&O Shearman — How to capture IP created by employees and contractors; 17 U.S.C. § 204
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** high
- **Jurisdiction-notes:** California: ensure explicit assignment does not create employer-employee relationship; use 'hereby assigns' language with carve-outs. California Labor Code § 2870 limits the enforceability of assignments of IP developed by an employee or contractor entirely on their own time without use of employer resources, even in a consulting context.
- **Recommendation:** The IP assignment must use explicit "hereby assigns" language and must not rely on work-for-hire characterization as the primary ownership mechanism. The clause should read: "Consultant hereby assigns to Client all right, title, and interest, including all intellectual property rights, in and to the Deliverables and Foreground IP." The assignment should be structured as a present-tense conveyance, not a covenant to assign, to ensure ownership vests immediately upon creation without requiring a further act.

## Clause: con-wfh-006
- **Name:** Work-for-Hire Language in Software Context
- **Status:** red-flag
- **Keywords:** work made for hire, work for hire, work-for-hire
- **Citation:** CCB Journal — Work-for-Hire Doctrine Almost Never Works in Software Development Contracts; 17 U.S.C. § 101
- **Consumer-priority:** low
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** Under 17 U.S.C. § 101, a work-for-hire designation for a non-employee requires the work to fall into one of nine enumerated categories (compilations, instructional texts, etc.). Custom software developed by an independent contractor does not fall into any of these categories and therefore cannot be a work made for hire by contract, regardless of how the parties label it.
- **Recommendation:** Work-for-hire language must not be used as the primary IP ownership mechanism in a software consulting agreement involving an independent contractor. Its presence is a drafting error that creates a false sense of ownership for the client while providing no legal effect. Flag for immediate legal review and replacement with an explicit IP assignment clause using "hereby assigns" language. If work-for-hire language is used alongside an assignment clause, the agreement may inadvertently suggest an employment relationship, creating misclassification risk.

## Clause: con-ca-007
- **Name:** California Contractor Classification Warning
- **Status:** red-flag
- **Keywords:** work made for hire, work for hire
- **Citation:** California Labor Code § 3351.5(c); California Labor Code § 2870; AB 5 (California, 2019); 17 U.S.C. § 101
- **Consumer-priority:** low
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** California Labor Code: work-for-hire language for independent contractors may trigger statutory employee reclassification. California Labor Code § 3351.5(c) explicitly provides that a person hired to create a work-for-hire may be deemed an employee of the hiring party, triggering payroll tax obligations, workers' compensation requirements, and employee benefit entitlements. AB 5 further restricts the use of independent contractor classification in California.
- **Recommendation:** In any consulting agreement governed by California law or involving a California-based contractor, work-for-hire language must be removed entirely and replaced with an explicit IP assignment clause. The presence of work-for-hire language in a California consulting agreement creates dual risk: (i) the IP ownership mechanism fails because custom software cannot be work-for-hire under federal copyright law, and (ii) California may deem the contractor a statutory employee, creating significant liability for unpaid employment taxes, benefits, and workers' compensation. Flag for immediate legal review by California employment counsel.

## Clause: con-conf-008
- **Name:** Confidentiality / NDA
- **Status:** required
- **Keywords:** confidentiality, NDA, non-disclosure agreement, confidential information, trade secret protection
- **Citation:** ABA Model Consulting Agreement; Defend Trade Secrets Act (DTSA) 18 U.S.C. § 1836
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** high
- **Jurisdiction-notes:** The Defend Trade Secrets Act (DTSA) provides a federal civil cause of action for trade secret misappropriation; notice of DTSA immunity for whistleblower disclosures must be included in agreements with employees and contractors per 18 U.S.C. § 1833(b). EU Trade Secrets Directive (2016/943) provides equivalent protection in the EU.
- **Recommendation:** The confidentiality clause must define confidential information broadly (all non-public information disclosed in connection with the engagement, including technical, financial, and business information), with standard carve-outs for information that is independently developed, publicly available, or received from third parties without restriction. The obligation must survive termination for at least 3 years for general confidential information and in perpetuity for trade secrets. The clause must include a DTSA immunity notice and specify permitted disclosure to legal counsel, courts, and regulators under compulsion.

## Clause: con-tradesecret-009
- **Name:** Trade Secret Protection (perpetual)
- **Status:** required
- **Keywords:** trade secret, trade secret protection, perpetual confidentiality, misappropriation, proprietary information
- **Citation:** Defend Trade Secrets Act (DTSA) 18 U.S.C. § 1836; Uniform Trade Secrets Act (UTSA); EU Trade Secrets Directive 2016/943
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** high
- **Jurisdiction-notes:** DTSA provides federal jurisdiction for trade secret misappropriation claims. Most US states have enacted the UTSA. EU Trade Secrets Directive requires member states to provide equivalent protection. Trade secret protection endures as long as the information remains secret, with no statutory expiration, making perpetual contractual obligations appropriate.
- **Recommendation:** Trade secret obligations must be expressly stated as perpetual and must survive any termination, expiration, or assignment of the agreement. The clause must require the consultant to: (i) use trade secrets only for the purposes of the engagement, (ii) implement reasonable security measures to prevent disclosure, (iii) promptly notify the client of any known or suspected misappropriation, and (iv) return or destroy all materials containing trade secrets upon termination. The client must also maintain reasonable security measures to preserve the trade secret status of its own information.

## Clause: con-payment-010
- **Name:** Payment Terms and Late Fees
- **Status:** required
- **Keywords:** payment terms, invoice, net 30, late fee, interest on overdue payments
- **Citation:** ABA Model Consulting Agreement; UCC § 2-310
- **Consumer-priority:** medium
- **Seller-priority:** high
- **Consultant-priority:** high
- **Jurisdiction-notes:** UK Late Payment of Commercial Debts (Interest) Act 1998 provides a statutory right to interest at 8% above the Bank of England base rate on overdue commercial debts; this right applies regardless of contractual terms. EU Directive 2011/7/EU on combating late payment establishes similar protections in EU member states.
- **Recommendation:** The contract must specify net payment terms (net 30 is standard; net 45 or 60 should be rejected for engagements with individuals or small firms), the invoice submission process, and late payment interest of no less than 1.5% per month on overdue balances. The consultant should have the right to suspend services after invoices remain unpaid beyond the cure period (typically 10–15 days after the due date), without this constituting a breach. Any payment disputes must be raised in writing within 10 business days of invoice receipt, with undisputed amounts due on the original schedule.

## Clause: con-creep-011
- **Name:** Scope Creep / Change Order Process
- **Status:** required
- **Keywords:** scope creep, change order, change request, out of scope, scope management
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 209
- **Consumer-priority:** medium
- **Seller-priority:** high
- **Consultant-priority:** high
- **Jurisdiction-notes:** None
- **Recommendation:** The contract must establish a formal change order process: all requests for work outside the defined SOW must be submitted in writing, assessed by the consultant for schedule and cost impact within 5 business days, and approved in writing by both parties before the work commences. No verbal or implied scope expansions are binding. The consultant is entitled to additional fees and schedule extensions for approved out-of-scope work. The clause should establish that client requests that would materially expand the deliverables constitute new work requiring a change order, even if the client characterizes them as "minor adjustments."

## Clause: con-indemn-012
- **Name:** Indemnification
- **Status:** required
- **Keywords:** indemnification, indemnify, hold harmless, IP indemnification, third-party claims
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 320
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** medium
- **Jurisdiction-notes:** UK indemnities are interpreted narrowly; the indemnifying party must be clearly identified and the scope of indemnified losses must be explicit. Australian courts may construe broad indemnities against the grantor under the contra proferentem doctrine.
- **Recommendation:** The indemnification clause must be mutual and cover: (i) consultant indemnification of client for third-party IP infringement claims arising from the deliverables (excluding claims arising from client-provided materials or specifications), and (ii) client indemnification of consultant for claims arising from the client's use of deliverables in ways not contemplated by the engagement. Each party's indemnification obligation should require: prompt written notice of claims, the right to control the defense, and cooperation from the indemnified party. Indemnification obligations for IP claims should not be subject to the general liability cap.

## Clause: con-liability-013
- **Name:** Liability Cap
- **Status:** required
- **Keywords:** liability cap, limitation of liability, aggregate liability, consequential damages, professional liability
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 351
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** medium
- **Jurisdiction-notes:** UK and EU jurisdictions prohibit exclusion of liability for gross negligence and willful misconduct. For professional services, UK courts may apply the Unfair Contract Terms Act 1977 to caps that are deemed unreasonable. Some professional liability insurance policies set minimum contractual liability caps that the consultant must maintain.
- **Recommendation:** The aggregate liability cap for consulting engagements should be set at a minimum of the total fees paid under the relevant SOW in the 12 months preceding the claim. Mutual exclusions of consequential and indirect damages should include carve-outs for: (i) breach of confidentiality, (ii) IP assignment failures, (iii) willful misconduct and gross negligence, and (iv) indemnification obligations. The cap must not prevent either party from obtaining injunctive relief for IP infringement or trade secret misappropriation.

## Clause: con-term-014
- **Name:** Termination for Convenience
- **Status:** required
- **Keywords:** termination for convenience, termination notice, termination payment, wind-down, notice period
- **Citation:** ABA Model Consulting Agreement; Restatement (Second) of Contracts § 261
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** medium
- **Jurisdiction-notes:** UK courts recognize termination for convenience clauses in commercial contracts. In France, abrupt termination of an established commercial relationship may give rise to liability under the French Commercial Code Art. L.442-1; adequate notice periods are essential.
- **Recommendation:** Either party should have the right to terminate for convenience upon 30 days' written notice (or longer for engagements exceeding 6 months in duration). Upon termination for convenience by the client, the consultant is entitled to payment for all work completed and accepted to the termination date, plus reasonable wind-down costs for non-cancellable commitments made in good faith prior to the notice date. The consultant must deliver all work in progress in a form usable by the client within 10 business days of termination, and all IP assignment obligations must survive termination.

## Clause: con-noncompete-015
- **Name:** Non-Compete / Non-Solicitation
- **Status:** optional
- **Keywords:** non-compete, non-solicitation, restrictive covenant, garden leave, competing services
- **Citation:** ABA Model Consulting Agreement; FTC Non-Compete Rule (blocked as of 2024 litigation); Restatement (Second) of Contracts § 188
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** California: non-compete agreements between businesses and independent contractors are unenforceable under California Business and Professions Code § 16600, with limited exceptions. FTC Non-Compete Rule (2024) was blocked by courts as of late 2024; enforceability of non-competes for independent contractors varies significantly by US state. UK non-competes are enforceable only if reasonable in geographic and temporal scope and if protecting a legitimate business interest.
- **Recommendation:** Non-compete provisions in consulting agreements must be narrowly tailored: limited in duration (no more than 12 months post-engagement), geographic scope (relevant market, not global), and activity scope (only directly competing services to named clients or in a defined product category). Non-solicitation of employees and customers is generally more enforceable than broad non-competes. For California-based consultants, non-compete provisions should be omitted entirely; non-solicitation of employees may be narrowly permissible. The clause must be supported by adequate consideration beyond continued engagement.
