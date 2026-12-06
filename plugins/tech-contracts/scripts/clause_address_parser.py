# scripts/clause_address_parser.py
"""Single source of truth for clause address parsing, normalization, matching, and status tracking."""  # noqa: E501
from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime, timezone

from scripts.models import ClauseAddress, MatchResult, RedlineRecord


class ClauseAddressParser:
    """Parses and normalizes contract clause addresses across decimal, article-section, and clause patterns."""  # noqa: E501

    ROMAN_MAP = {
        "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
        "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
        "xi": 11, "xii": 12,
    }
    ROMAN_NUMERALS = set(ROMAN_MAP.keys())
    # Letters that, when followed by (i), indicate a letter sequence: h->i is a letter sequence
    LETTER_BEFORE_I = set("hijklmnopqrstuvwxyz")

    def parse(self, raw_text: str, heading: str = "") -> ClauseAddress:
        """Parse a raw clause address string into a ClauseAddress with normalized form."""
        raw = raw_text.strip()
        if re.match(r'^(?:Article|ARTICLE)\s+[IVXivx]+', raw):
            return self._parse_article_section(raw, heading)
        if re.match(r'^(?:Clause|CLAUSE)\s+\d+', raw):
            return self._parse_clause(raw, heading)
        return self._parse_decimal(raw, heading)

    def normalize(self, address: ClauseAddress) -> str:
        """Return the normalized string for a ClauseAddress."""
        return address.normalized

    # ---- private helpers ----

    def _parse_decimal(self, raw: str, heading: str) -> ClauseAddress:
        depth: list[str] = []
        normalized_parts: list[str] = []

        num_match = re.match(r'^(\d+(?:\.\d+)*)', raw)
        if num_match:
            nums = num_match.group(1).split(".")
            labels = ["section", "subsection", "paragraph", "sub_paragraph"]
            path_so_far = ""
            for i, n in enumerate(nums[:4]):
                path_so_far = f"{path_so_far}.{n}" if path_so_far else n
                depth.append(f"{labels[i]}:{path_so_far}")
                normalized_parts.append(n)

        rest_start = num_match.end() if num_match else 0
        items_raw = re.findall(r'\(([a-z]+)\)', raw[rest_start:])
        resolved = self._resolve_items(items_raw)

        item_labels = ["item", "sub_item", "sub_sub_item"]
        for i, item in enumerate(resolved):
            label = item_labels[i] if i < len(item_labels) else "sub_sub_item"
            depth.append(f"{label}:({item})")
            normalized_parts.append(item)

        normalized = ".".join(normalized_parts)
        return ClauseAddress(raw=raw, normalized=normalized, pattern="decimal", heading=heading, depth=depth)  # noqa: E501

    def _parse_article_section(self, raw: str, heading: str) -> ClauseAddress:
        depth: list[str] = []
        normalized_parts: list[str] = []

        art_match = re.match(r'(?:Article|ARTICLE)\s+([IVXivx]+)', raw)
        if art_match:
            art_str = art_match.group(1).lower()
            num = self.ROMAN_MAP.get(art_str, art_str)
            depth.append(f"article:{num}")
            normalized_parts.extend(["article", str(num)])

        sec_match = re.search(r'(?:Section|SECTION|§)\s+(\d+(?:\.\d+)*)', raw)
        if sec_match:
            nums = sec_match.group(1).split(".")
            path_so_far = ""
            for i, n in enumerate(nums[:3]):
                path_so_far = f"{path_so_far}.{n}" if path_so_far else n
                labels = ["section", "subsection", "paragraph"]
                depth.append(f"{labels[i]}:{path_so_far}")
                if i == 0:
                    normalized_parts.extend(["section", n])
                else:
                    normalized_parts.append(n)

        rest_start = sec_match.end() if sec_match else (art_match.end() if art_match else 0)
        items_raw = re.findall(r'\(([a-z]+)\)', raw[rest_start:])
        resolved = self._resolve_items(items_raw)
        item_labels = ["item", "sub_item", "sub_sub_item"]
        for i, item in enumerate(resolved):
            label = item_labels[i] if i < len(item_labels) else "sub_sub_item"
            depth.append(f"{label}:({item})")
        normalized_parts.extend(resolved)

        normalized = ".".join(normalized_parts)
        return ClauseAddress(raw=raw, normalized=normalized, pattern="article-section", heading=heading, depth=depth)  # noqa: E501

    def _parse_clause(self, raw: str, heading: str) -> ClauseAddress:
        depth: list[str] = []
        normalized_parts: list[str] = ["clause"]

        num_match = re.match(r'(?:Clause|CLAUSE)\s+(\d+(?:\.\d+)*)', raw)
        if num_match:
            nums = num_match.group(1).split(".")
            labels = ["clause", "sub_clause", "paragraph"]
            path_so_far = ""
            for i, n in enumerate(nums[:3]):
                path_so_far = f"{path_so_far}.{n}" if path_so_far else n
                depth.append(f"{labels[i]}:{path_so_far}")
                normalized_parts.append(n)

        rest_start = num_match.end() if num_match else 0
        items_raw = re.findall(r'\(([a-z]+)\)', raw[rest_start:])
        resolved = self._resolve_items(items_raw)
        item_labels = ["item", "sub_item", "sub_sub_item"]
        for i, item in enumerate(resolved):
            label = item_labels[i] if i < len(item_labels) else "sub_sub_item"
            depth.append(f"{label}:({item})")
        normalized_parts.extend(resolved)

        normalized = ".".join(normalized_parts)
        return ClauseAddress(raw=raw, normalized=normalized, pattern="clause", heading=heading, depth=depth)  # noqa: E501

    def match(self, addr1: ClauseAddress, addr2: ClauseAddress) -> MatchResult:
        """Compare two clause addresses. Returns confidence level and basis."""
        if addr1.normalized == addr2.normalized:
            return MatchResult(
                confidence="exact",
                addr1_normalized=addr1.normalized,
                addr2_normalized=addr2.normalized,
                basis="normalized paths identical",
            )
        if addr1.heading and addr2.heading and addr1.heading == addr2.heading:
            return MatchResult(
                confidence="heading",
                addr1_normalized=addr1.normalized,
                addr2_normalized=addr2.normalized,
                basis=f"headings match: '{addr1.heading}'",
            )
        if addr1.heading and addr2.heading:
            edit_dist = self._edit_distance(addr1.heading.lower(), addr2.heading.lower())
            if edit_dist <= 2:
                return MatchResult(
                    confidence="fuzzy",
                    addr1_normalized=addr1.normalized,
                    addr2_normalized=addr2.normalized,
                    basis=f"heading edit distance {edit_dist}: '{addr1.heading}' \u2194 '{addr2.heading}'",  # noqa: E501
                )
        return MatchResult(
            confidence="none",
            addr1_normalized=addr1.normalized,
            addr2_normalized=addr2.normalized,
            basis="no path or heading match",
        )

    def update_status(
        self,
        prior_records: list[RedlineRecord],
        revised_records: list[RedlineRecord],
    ) -> list[RedlineRecord]:
        """
        Compare prior redline records against revised contract records and update status fields.
        Returns updated copies of prior_records.
        """
        updated = []
        now = datetime.now(timezone.utc).isoformat()

        for prior in prior_records:
            # Find best match in revised records
            best_match = None
            best_confidence = "none"
            confidence_order = {"exact": 0, "heading": 1, "fuzzy": 2, "none": 3}

            for revised in revised_records:
                result = self.match(prior.clause_address, revised.clause_address)
                if confidence_order[result.confidence] < confidence_order[best_confidence]:
                    best_match = revised
                    best_confidence = result.confidence

            if best_match is None:
                new_status = "superseded"
            else:
                current_text = best_match.original or ""
                if current_text.strip() == (prior.proposed or "").strip():
                    new_status = "accepted"
                elif current_text.strip() == (prior.original or "").strip():
                    new_status = "rejected"
                else:
                    new_status = "pending"

            updated.append(replace(prior, status=new_status, status_updated_at=now))

        return updated

    def _edit_distance(self, s1: str, s2: str) -> int:
        """Levenshtein distance between two strings."""
        m, n = len(s1), len(s2)
        dp = list(range(n + 1))
        for i in range(1, m + 1):
            prev = dp[0]
            dp[0] = i
            for j in range(1, n + 1):
                temp = dp[j]
                if s1[i - 1] == s2[j - 1]:
                    dp[j] = prev
                else:
                    dp[j] = 1 + min(prev, dp[j], dp[j - 1])
                prev = temp
        return dp[n]

    def _resolve_items(self, items: list[str]) -> list[str]:
        """Disambiguate Roman numerals from letters using sequence context."""
        resolved: list[str] = []
        for idx, item in enumerate(items):
            if item not in self.ROMAN_NUMERALS:
                resolved.append(item)
                continue
            # Multi-char Romans (ii, iii, iv, vi, etc.) are unambiguous
            if len(item) > 1:
                resolved.append(str(self.ROMAN_MAP[item]))
                continue
            # Single char Roman candidates: i, v, x
            # If previous item is a letter >= 'h', it's a letter sequence (h->i)
            if idx > 0 and items[idx - 1] in self.LETTER_BEFORE_I:
                resolved.append(item)  # letter sequence: keep as letter
            else:
                resolved.append(str(self.ROMAN_MAP[item]))  # Roman numeral: convert to integer
        return resolved
