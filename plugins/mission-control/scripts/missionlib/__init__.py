"""The save code and the brain check of the mission graph (brain standard, section 8; ADR-069).

These modules are adapted copies of the general modules of plugins/competitive-intelligence/scripts/cilib.
No file can read a path outside its plugin, so each brain keeps its own copy.

The code reads no file of another plugin when it runs.
"""


class UsageError(Exception):
    """Wrong input or configuration. The command exits 2."""


class DataError(Exception):
    """A graph data error. The command exits 1."""
