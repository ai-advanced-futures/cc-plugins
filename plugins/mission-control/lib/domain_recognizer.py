# lib/domain_recognizer.py
from dataclasses import dataclass
from typing import Optional


@dataclass
class DomainDetectionResult:
    """Result of domain detection."""
    domain: str  # "sdlc" or "product_launch"
    confidence: int  # 0-100
    method: str  # "keyword_match", "llm_classification", "user_override"
    reasoning: Optional[str] = None

class DomainRecognizer:
    """Detects goal domain using hybrid detection strategy."""

    # Tier 1: Keyword patterns
    SDLC_KEYWORDS = [
        "refactor", "implement", "fix bug", "add feature", "test", "deploy",
        "optimize", "debug", "code review", "architecture", "API", "database"
    ]

    PRODUCT_LAUNCH_KEYWORDS = [
        "launch", "product", "MVP", "market", "startup", "SaaS",
        "validate idea", "go to market", "beta", "customers", "business"
    ]

    def __init__(self, llm_client=None):
        """
        Initialize DomainRecognizer.

        Args:
            llm_client: Optional LLM client for classification. If None, uses default.
        """
        self.llm_client = llm_client

    def detect_domain_keywords(self, goal: str) -> Optional[DomainDetectionResult]:
        """
        Tier 1: Detect domain using keyword matching.

        Returns DomainDetectionResult if strong match (3+ keywords, confidence > 70),
        None if ambiguous (proceed to LLM classification).
        """
        goal_lower = goal.lower()

        # Count keyword matches
        sdlc_matches = sum(1 for keyword in self.SDLC_KEYWORDS
                          if keyword.lower() in goal_lower)
        product_matches = sum(1 for keyword in self.PRODUCT_LAUNCH_KEYWORDS
                             if keyword.lower() in goal_lower)

        # Calculate confidence scores
        # Base confidence on number of matches: 3 matches = 70%, each additional = +10%
        sdlc_confidence = min(100, 70 + (sdlc_matches - 3) * 10) if sdlc_matches >= 3 else 0
        product_confidence = min(100, 70 + (product_matches - 3) * 10) if product_matches >= 3 else 0

        # Strong SDLC match
        if sdlc_matches >= 3 and sdlc_confidence > product_confidence:
            return DomainDetectionResult(
                domain="sdlc",
                confidence=sdlc_confidence,
                method="keyword_match",
                reasoning=f"Matched {sdlc_matches} SDLC keywords"
            )

        # Strong product launch match
        if product_matches >= 3 and product_confidence > sdlc_confidence:
            return DomainDetectionResult(
                domain="product_launch",
                confidence=product_confidence,
                method="keyword_match",
                reasoning=f"Matched {product_matches} product launch keywords"
            )

        # Ambiguous - need LLM classification
        return None

    def classify_with_llm(self, goal: str) -> DomainDetectionResult:
        """
        Tier 2: Classify domain using LLM when keywords are ambiguous.

        Args:
            goal: User's goal text

        Returns:
            DomainDetectionResult with LLM classification
        """
        if not self.llm_client:
            raise ValueError("LLM client required for classification")

        prompt = f"""Classify this goal into domain: sdlc or product_launch.

Goal: {goal}

SDLC goals focus on software development tasks: refactoring, implementing features,
fixing bugs, adding tests, deploying code, optimizing performance.

Product launch goals focus on full product lifecycle: ideation, market validation,
product design, MVP development, launching to market, growing user base, operations.

If the goal mentions building software as PART of a larger product journey, classify
as product_launch. If it's purely about software development tasks, classify as sdlc.

Respond in JSON format:
{{
  "domain": "sdlc" or "product_launch",
  "confidence": 0-100,
  "reasoning": "1-2 sentences explaining your classification"
}}"""

        response = self.llm_client.query(prompt)

        return DomainDetectionResult(
            domain=response["domain"],
            confidence=response["confidence"],
            method="llm_classification",
            reasoning=response["reasoning"]
        )

    def detect(self, goal: str) -> DomainDetectionResult:
        """
        Detect goal domain using hybrid strategy:
        1. Try keyword matching (fast)
        2. Fall back to LLM classification if ambiguous
        3. User confirmation happens in orchestrator (Tier 3)

        Args:
            goal: User's goal text

        Returns:
            DomainDetectionResult
        """
        # Tier 1: Keyword matching
        keyword_result = self.detect_domain_keywords(goal)

        if keyword_result:
            return keyword_result

        # Tier 2: LLM classification for ambiguous cases
        if self.llm_client:
            return self.classify_with_llm(goal)

        # Fallback: default to SDLC (existing behavior)
        return DomainDetectionResult(
            domain="sdlc",
            confidence=50,
            method="default_fallback",
            reasoning="No LLM available, defaulting to SDLC"
        )
