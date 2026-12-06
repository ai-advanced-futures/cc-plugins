# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
hook_prompt_classifier.py

Classifies user prompts for mission-control hook routing.
Called by mission-detect.sh to determine if a prompt signals:
  - "resume": user wants to continue an existing mission
  - "new_mission": prompt contains signals of a new complex goal
  - "none": no mission-control routing needed

Usage (from shell):
  python3 hook_prompt_classifier.py "user prompt text"

Output (stdout, JSON):
  {"type": "resume", "detected": true}
  {"type": "new_mission", "detected": true}
  {"type": "none", "detected": false}
"""

import json
import re
import sys

# Resume intent patterns — user wants to continue an existing mission
_RESUME_PATTERNS = [
    r'resume\s+(the\s+|my\s+|our\s+|this\s+)?mission',
    r'continue\s+(the\s+|my\s+|our\s+|this\s+)?mission',
    r'pick\s+up\s+(where|the\s+mission)',
    r'get\s+back\s+to\s+(the\s+|my\s+)?mission',
    r'mission\s+resume',
    r'continue\s+(where\s+we|from\s+where)',
    r'carry\s+on\s+(with\s+)?(the\s+|my\s+|our\s+|this\s+)?mission',
    r'next\s+(dpo|step)\s+(of|in)\s+(the\s+|my\s+|this\s+)?mission',
    r'where\s+(did\s+we|we)\s+(left?|leave)\s+off',
]

# New mission intent patterns — user has a complex multi-step goal
_NEW_MISSION_PATTERNS = [
    r'my\s+mission\s+(is|:)|i\s+have\s+a\s+mission|mission\s+(to|is:)|mission:|this\s+is\s+(a|my)\s+mission',
    r'orchestrate|coordinate\s+(multiple|several|all)|multi.?step|multi.?phase|phased\s+(approach|execution|rollout)|end.to.end\s+(implementation|plan|execution|workflow)',
    r'product\s+launch|feature\s+launch|launch\s+(a\s+|the\s+)?(new\s+|full\s+)?product|go.to.market\s+(plan|strategy|execution)|gtm\s+(plan|strategy|launch)|business\s+plan\s+execution|strategic\s+(plan|initiative|execution)\s+(for|to)',
    r'help\s+me\s+(plan\s+and\s+execute|achieve|accomplish|complete|deliver|ship).{5,}|i\s+need\s+(a\s+plan\s+to|to\s+orchestrate|to\s+coordinate|to\s+plan\s+and\s+execute|help\s+orchestrating|help\s+executing\s+a\s+multi)',
    r'(build|create|implement|develop|design|launch|ship|deliver|deploy).{5,50}(and\s+(then\s+|also\s+)?(test|review|deploy|document|integrate|validate|publish|release))',
    r'i\s+want\s+(a\s+plan|to\s+plan).{3,40}(and|then|before)\s+(execut|implement|build|create|ship|deploy)|create\s+(a|an)\s+(execution\s+|implementation\s+)?(plan|roadmap|strategy)\s+(for|to)\s+.{10,}',
]


def classify_prompt(prompt: str) -> dict:
    """Classify a user prompt for mission-control routing.

    Args:
        prompt: The raw user prompt text.

    Returns:
        A dict with keys "type" (str) and "detected" (bool).
        type is one of: "resume", "new_mission", "none".
    """
    text = prompt.lower().strip()

    # Check resume intent first (higher priority)
    for pattern in _RESUME_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return {"type": "resume", "detected": True}

    # Check new mission intent
    for pattern in _NEW_MISSION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return {"type": "new_mission", "detected": True}

    return {"type": "none", "detected": False}


if __name__ == "__main__":
    prompt = sys.argv[1] if len(sys.argv) > 1 else ""
    result = classify_prompt(prompt)
    print(json.dumps(result))
