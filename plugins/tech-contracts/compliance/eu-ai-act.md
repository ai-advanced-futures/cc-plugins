# EU AI Act Compliance Requirements

**Authority:** European Parliament and Council / EU Regulation 2024/1689
**Key dates:** Prohibited AI: February 2, 2025; GPAI models: August 2, 2025; Full applicability: August 2, 2026
**Applies-to:** AI systems placed on EU market or affecting EU persons; risk-tiered (unacceptable / high / limited / minimal)
**MCC-AI:** EU Model Contractual Clauses for AI (MCC-AI, March 2025 update) provide model contract language

---

## Requirement: ai-act-gov-001
- **Regulation:** EU AI Act
- **Article/Section:** Article 9 (Risk Management System) + MCC-AI §3 (Model Governance)
- **Applies-to:** All contracts for high-risk AI systems placed on or affecting the EU market; applies to both AI providers (developers) and deployers (customers using AI in regulated contexts); full applicability August 2, 2026; GPAI models from August 2, 2025
- **Required-clause:** The contract must require the AI provider to maintain a risk management system established, implemented, documented, and maintained throughout the AI system's lifecycle. The contract must specify: the AI system version covered; version control obligations and notification of updates that affect risk profile; technical documentation as required by Annex IV (purpose, design, architecture, training methodology, performance metrics, known limitations, intended use cases); obligations to update documentation when the AI system is substantially modified; a process for reviewing and updating the risk management system at least annually.
- **Keywords:** model governance, model version, AI version control, model documentation, technical documentation
- **Deadline:** 2026-08-02
- **Penalty:** Up to €30M or 6% global annual turnover, whichever is higher (for prohibited AI violations); up to €20M or 4% for high-risk violations; up to €10M or 2% for incorrect information
- **Recommendation:** Attach a Model Governance Exhibit to the contract using MCC-AI §3 language: "Provider shall maintain technical documentation for the AI System in accordance with Annex IV of Regulation (EU) 2024/1689 and shall make such documentation available to Customer and competent authorities upon request. Provider shall notify Customer of any substantial modification to the AI System that affects its risk classification or performance characteristics at least thirty (30) days before deployment of such modification. Provider shall maintain version records for a minimum of ten (10) years post-market and shall provide Customer with version-specific documentation upon request."

---

## Requirement: ai-act-prov-002
- **Regulation:** EU AI Act
- **Article/Section:** Article 10 (Data and Data Governance) + MCC-AI §4 (Training Data Provenance)
- **Applies-to:** All contracts for high-risk AI systems; providers must ensure training, validation, and testing data meet quality criteria; deployers must ensure data used in operation is fit for purpose
- **Required-clause:** The contract must require the AI provider to disclose and warrant the data governance practices for training, validation, and testing datasets, including: the origin and provenance of training data; any data collection practices; relevant data preparation and labelling methodologies; known limitations, gaps, or biases in training datasets; the criteria used for data selection; and how data quality has been assessed. The provider must warrant that training data has been collected lawfully and that intellectual property rights have been cleared.
- **Keywords:** training data, data provenance, training dataset, data lineage, data source
- **Deadline:** 2026-08-02
- **Penalty:** Up to €20M or 4% global annual turnover for high-risk AI violations
- **Recommendation:** Include a Training Data Disclosure Schedule: "Provider warrants that: (i) all training, validation, and testing data used in the AI System has been collected and processed in accordance with applicable law, including GDPR; (ii) Provider maintains documentation of data sources, collection methods, and quality assessment criteria; (iii) Provider has assessed and documented known biases, limitations, and gaps in training datasets; (iv) all intellectual property rights in training data have been lawfully cleared; and (v) Provider shall disclose to Customer the data provenance summary attached as Schedule [X] and shall update such disclosure within thirty (30) days of any material change to training data practices."

---

## Requirement: ai-act-risk-003
- **Regulation:** EU AI Act
- **Article/Section:** Article 6 — Classification Rules for High-Risk AI Systems; Annexes II and III
- **Applies-to:** All AI system contracts where the AI system may fall within high-risk categories listed in Annex III (biometric identification, critical infrastructure, education, employment, essential services, law enforcement, migration, administration of justice, democratic processes) or is safety component of products under Annex II directives
- **Required-clause:** The contract must include a declaration of the AI system's risk classification under the EU AI Act (unacceptable / high-risk / limited-risk / minimal-risk). For high-risk AI systems, the contract must identify which Annex III category applies and require the provider to maintain a conformity assessment. The provider must warrant that the AI system has undergone conformity assessment before being placed on the market and that a CE mark (where applicable) or EU declaration of conformity has been issued. The contract must require notification if the risk classification changes due to intended use modification.
- **Keywords:** risk classification, high-risk AI, AI risk tier, risk assessment, risk category
- **Deadline:** 2026-08-02
- **Penalty:** Up to €20M or 4% global annual turnover for high-risk violations; up to €30M or 6% for placing prohibited AI on the market
- **Recommendation:** Include a Risk Classification Exhibit: "Provider represents and warrants that the AI System is classified as [RISK TIER] under Regulation (EU) 2024/1689 based on the following analysis: [Annex III category or 'not listed']. For High-Risk AI Systems, Provider shall: (i) maintain a complete conformity assessment file; (ii) register the AI System in the EU database established under Article 71; (iii) affix the CE mark where required; and (iv) notify Customer within fifteen (15) business days of any change in the AI System's intended use or functionality that may affect its risk classification."

---

## Requirement: ai-act-human-004
- **Regulation:** EU AI Act
- **Article/Section:** Article 14 — Human Oversight
- **Applies-to:** All contracts for high-risk AI systems; deployers bear primary obligations for human oversight implementation; providers must design systems enabling oversight
- **Required-clause:** The contract must require that the AI system is designed and deployed with appropriate human oversight measures, including: the ability for natural persons to understand the AI system's capabilities and limitations; the ability to monitor the AI system's operation; the ability to decide not to use the AI system or override its output; the ability to intervene and stop the AI system; clear identification of the human roles responsible for oversight and intervention. The provider must document the oversight measures built into the system design and provide deployer instructions for human oversight implementation.
- **Keywords:** human oversight, human review, human intervention, override capability, human in the loop
- **Deadline:** 2026-08-02
- **Penalty:** Up to €20M or 4% global annual turnover
- **Recommendation:** Use MCC-AI §6 language: "Provider shall design and maintain the AI System with the following human oversight capabilities: (i) a mechanism enabling authorised personnel to pause, stop, override, or reverse AI-generated outputs at any time; (ii) real-time monitoring dashboards showing system operation and output confidence levels; (iii) clear logging of all human override events; and (iv) documented procedures for the designated Human Oversight Role. Customer shall designate at least one Human Oversight Responsible Person who has received Provider's oversight training. Provider shall provide Customer with an Oversight Implementation Guide within thirty (30) days of contract execution."

---

## Requirement: ai-act-explain-005
- **Regulation:** EU AI Act
- **Article/Section:** Article 13 — Transparency and Provision of Information to Deployers
- **Applies-to:** All contracts for high-risk AI systems; limited-risk AI systems (chatbots, emotion recognition, deepfakes) have transparency obligations to end users; GPAI model providers have transparency obligations under Article 53
- **Required-clause:** The contract must require the AI provider to supply instructions for use that include: the identity and contact details of the provider; the AI system's intended purpose, level of accuracy, and known limitations; any circumstances likely to lead to risks; the data inputs the system is designed to process; when relevant, the logic and key parameters underlying the AI system's decision-making (to the extent needed for interpretation); the human oversight measures and the actions to implement them; the expected lifetime of the AI system and maintenance needs. For GPAI models, providers must publish a summary of training data used.
- **Keywords:** explainability, transparency, interpretability, AI explanation, decision explanation
- **Deadline:** 2026-08-02
- **Penalty:** Up to €20M or 4% global annual turnover; up to €15M or 3% for GPAI providers failing transparency obligations
- **Recommendation:** Require a transparency package as a contract deliverable: "Provider shall deliver to Customer, within ten (10) business days of contract execution, an AI Transparency Package including: (i) instructions for use meeting the requirements of Article 13(3) EU AI Act; (ii) a plain-language explanation of the AI system's decision-making process and key factors influencing outputs; (iii) a statement of the AI system's accuracy, robustness, and cybersecurity performance metrics; (iv) disclosure of any known limitations, failure modes, or circumstances where performance degrades; and (v) for GPAI models, a training data summary as required by Article 53. Provider shall update the Transparency Package within thirty (30) days of any substantial modification."

---

## Requirement: ai-act-incident-006
- **Regulation:** EU AI Act
- **Article/Section:** Article 73 — Reporting of Serious Incidents
- **Applies-to:** All contracts for high-risk AI systems; providers and deployers of high-risk AI have joint incident reporting obligations; providers must report to market surveillance authorities; deployers report to providers and authorities
- **Required-clause:** The contract must establish incident reporting obligations including: definition of what constitutes a "serious incident" under Article 3(49) (death, serious injury, significant disruption to infrastructure, property damage, serious fundamental rights violations); obligation on the deployer to notify the provider of any serious incident without undue delay; obligation on the provider to report serious incidents to the relevant market surveillance authority within 15 days of learning of the incident (or 2 days for life-threatening incidents); a joint incident response protocol; preservation of all logs and technical documentation related to the incident; cooperation obligations during regulatory investigations.
- **Keywords:** AI incident, serious incident, incident reporting, market surveillance, incident notification
- **Deadline:** 2026-08-02
- **Penalty:** Up to €20M or 4% global annual turnover; separate administrative penalties for failure to report
- **Recommendation:** Include an AI Incident Response Protocol exhibit: "Customer shall notify Provider of any Serious Incident involving the AI System without undue delay and in any event within twenty-four (24) hours of becoming aware. Provider shall: (i) acknowledge receipt within four (4) hours; (ii) report to the relevant national market surveillance authority within fifteen (15) days (or two (2) days if life-threatening), as required by Article 73 EU AI Act; (iii) preserve all system logs, outputs, and technical documentation related to the incident for a minimum of five (5) years; (iv) cooperate fully with Customer and competent authorities during any investigation; and (v) provide Customer with a root cause analysis and remediation plan within thirty (30) days of incident resolution."
