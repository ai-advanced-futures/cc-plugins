"""Beads-backed planning, independent of Product installation and Sofa."""


class PlanError(ValueError):
    """A refused operation with no implied successful write."""


class ItemError(PlanError):
    """A refused operation whose cause is in 1 record only (PLAN-STORY-1022, D-11508)."""

    def __init__(self, item, text):
        super().__init__(text)
        self.item = item
