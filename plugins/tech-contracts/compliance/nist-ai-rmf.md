# NIST AI Risk Management Framework Compliance Requirements

**Authority:** National Institute of Standards and Technology (NIST) / AI RMF 1.0 (January 2023)
**Status:** Voluntary framework; increasingly referenced in US federal contracts and state AI regulations
**Functions:** GOVERN, MAP, MEASURE, MANAGE

---

## Requirement: nist-gov-001
- **Regulation:** NIST AI RMF 1.0
- **Article/Section:** GOVERN Function — Organizational Practices for AI Risk Management
- **Applies-to:** All AI contracts involving US federal procurement or state-regulated AI deployments; recommended for enterprise AI contracts where governance accountability is required; referenced in OMB guidance M-24-10 for federal AI use
- **Required-clause:** The contract must require the AI provider or deployer to have established and documented AI governance policies and accountability structures, including: designated AI risk management roles and responsibilities; documented policies for AI lifecycle management; a process for escalating AI risks to executive leadership; mechanisms for employees to raise AI-related concerns; a policy for evaluating third-party AI components; and processes for ensuring AI systems align with the organization's values and applicable legal requirements. Governance documentation must be available for customer review upon request.
- **Keywords:** AI governance, AI risk management, accountability, AI policy, AI lifecycle management, AI documentation
- **Deadline:** Ongoing (voluntary framework; contractual obligation as of execution date)
- **Penalty:** No statutory penalty (voluntary framework); contract breach for failure to maintain warranted governance posture; potential federal contract disqualification for federal procurements citing OMB M-24-10
- **Recommendation:** Include an AI Governance Attestation clause: "Provider warrants that it has established and maintains an AI governance program aligned with the GOVERN function of NIST AI RMF 1.0, including: (i) designated AI Risk Management Officer or equivalent role; (ii) documented AI use policies covering all AI systems in scope; (iii) AI risk escalation procedures to executive leadership; (iv) a third-party AI component evaluation policy; and (v) annual governance program reviews. Provider shall provide Customer with a copy of its AI Governance Policy Summary upon request and shall notify Customer within thirty (30) days of any material change to its AI governance structure."

---

## Requirement: nist-map-002
- **Regulation:** NIST AI RMF 1.0
- **Article/Section:** MAP Function — AI Risk Identification and Context Establishment
- **Applies-to:** All AI contracts where the customer needs visibility into how AI risks have been identified and contextualized; especially relevant for high-stakes AI deployments in critical sectors (healthcare, finance, hiring, criminal justice, critical infrastructure)
- **Required-clause:** The contract must require the AI provider to have performed and documented a risk mapping exercise for the AI system, including: identification of the AI system's intended uses and foreseeable misuses; identification of all affected stakeholders and impacted populations; assessment of potential negative impacts including discriminatory outcomes, safety risks, privacy harms, and security vulnerabilities; documentation of the AI system's context of deployment and operating environment assumptions; and identification of how risks may change across different deployment contexts or user populations.
- **Keywords:** risk mapping, AI risk identification, AI context, stakeholder impact, foreseeable misuse, AI risk assessment
- **Deadline:** Ongoing
- **Penalty:** No statutory penalty; contract breach for misrepresentation of risk mapping status
- **Recommendation:** Require a Risk Map Summary as a contract deliverable: "Provider shall deliver to Customer an AI Risk Map Summary documenting: (i) all intended use cases and foreseeable misuse scenarios for the AI System; (ii) affected and impacted stakeholder groups, including vulnerable populations; (iii) known negative impact categories (fairness/bias, privacy, security, safety); (iv) deployment context assumptions and operating environment constraints; and (v) risk scores or ratings for each identified risk category. Provider shall update the Risk Map Summary annually and within thirty (30) days of any material change to the AI System's intended use."

---

## Requirement: nist-meas-003
- **Regulation:** NIST AI RMF 1.0
- **Article/Section:** MEASURE Function — AI Risk Analysis, Assessment, and Benchmarking
- **Applies-to:** All AI contracts where customers require evidence of AI system performance, reliability, fairness, and risk quantification; essential for regulated-sector AI deployments where demonstrable bias testing and performance benchmarking are required
- **Required-clause:** The contract must require the AI provider to have conducted and documented quantitative and qualitative AI risk measurements, including: performance benchmarking on representative test datasets; bias and fairness testing across demographic groups; robustness testing under adversarial and out-of-distribution inputs; reliability metrics and failure rate documentation; privacy risk metrics (e.g., membership inference attack resistance); explainability metrics; and a process for ongoing re-measurement when the AI system or its operating context changes materially.
- **Keywords:** AI measurement, AI benchmarking, bias testing, fairness assessment, performance metrics, AI evaluation, robustness testing
- **Deadline:** Ongoing
- **Penalty:** No statutory penalty; potential regulatory exposure if discriminatory AI outcomes result from undisclosed bias
- **Recommendation:** Require a Measurement Evidence Package: "Provider shall maintain and, upon request, provide Customer with a Measurement Evidence Package including: (i) performance benchmarks on test datasets representative of Customer's deployment context; (ii) bias and fairness evaluation results disaggregated by relevant demographic attributes; (iii) adversarial robustness test results; (iv) a reliability and uptime SLA with associated performance data; and (v) documentation of any material performance degradation since last measurement. Provider shall conduct and document re-measurement within sixty (60) days of any substantial modification to the AI System."

---

## Requirement: nist-manage-004
- **Regulation:** NIST AI RMF 1.0
- **Article/Section:** MANAGE Function — AI Risk Response, Prioritization, and Residual Risk Treatment
- **Applies-to:** All AI contracts; the MANAGE function covers ongoing risk treatment, incident response, and residual risk acceptance — applicable throughout the full AI contract lifecycle
- **Required-clause:** The contract must require the AI provider to have implemented and documented risk treatment processes for identified AI risks, including: a risk prioritization framework identifying which risks require immediate treatment; documented risk response plans for high-priority risks (avoidance, mitigation, transfer, or acceptance with documented rationale); a process for monitoring residual risks after treatment; an AI-specific incident response plan covering detection, containment, investigation, and remediation; and a process for updating risk treatments as new risks emerge or the AI system evolves. Customer must be notified of any change in residual risk posture that exceeds agreed risk tolerance thresholds.
- **Keywords:** AI risk management, risk treatment, residual risk, AI incident response, risk prioritization, risk mitigation
- **Deadline:** Ongoing
- **Penalty:** No statutory penalty; contract breach for failure to maintain warranted risk management posture; potential regulatory liability in sectors where AI risk management is mandated
- **Recommendation:** Include a Risk Management Plan clause: "Provider shall maintain an AI Risk Management Plan aligned with the MANAGE function of NIST AI RMF 1.0 that includes: (i) a risk register for the AI System with current risk ratings and treatment status; (ii) documented treatment plans for all high and medium-rated risks; (iii) an AI incident response procedure with defined detection, escalation, containment, and remediation steps; (iv) a residual risk register with Customer-approved acceptance criteria; and (v) quarterly risk posture review reports delivered to Customer. Provider shall notify Customer within ten (10) business days if any risk in the risk register is elevated to 'Critical' status or if a new Critical risk is identified."
