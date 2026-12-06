# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""State validation for mission-control.

Validates execution-state.yaml and CHECKPOINT.yaml files against their
schemas, including state transition legality checks.

This module is used by:
- Python tests (directly imported)
- Bash hooks (called via `python -m lib.state_validator`)
"""

import sys
from pathlib import Path
from typing import List, Optional, Tuple

import yaml

SCHEMA_DIR = Path(__file__).parent.parent / "schemas"


def load_schema(schema_name: str) -> dict:
    """Load a schema YAML file from the schemas directory."""
    schema_path = SCHEMA_DIR / schema_name
    with open(schema_path) as f:
        return yaml.safe_load(f)


def load_transitions() -> dict:
    """Load state transition rules."""
    return load_schema("state-transitions.yaml")


def is_valid_transition(
    state_type: str, from_state: str, to_state: str,
    transitions: Optional[dict] = None
) -> bool:
    """Check if a state transition is valid.

    Args:
        state_type: One of 'mission_states', 'dpo_states', 'step_states'
        from_state: Current state
        to_state: Target state
        transitions: Optional pre-loaded transitions dict

    Returns:
        True if the transition is valid
    """
    if transitions is None:
        transitions = load_transitions()
    allowed = transitions.get(state_type, {}).get("transitions", {}).get(from_state, [])
    return to_state in allowed


def validate_execution_state(data: dict) -> Tuple[bool, List[str]]:
    """Validate an execution-state.yaml file against its schema.

    Args:
        data: Parsed YAML content

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    schema = load_schema("execution-state.schema.yaml")
    errors = []

    # Check required top-level fields
    for field in schema["required_fields"]:
        if field not in data:
            errors.append(f"Missing required field: {field}")

    # Check status is valid enum
    if "status" in data:
        if data["status"] not in schema["status_values"]:
            errors.append(
                f"Invalid status '{data['status']}'. "
                f"Valid values: {schema['status_values']}"
            )

    # Check mission sub-fields
    if "mission" in data:
        for field in schema["mission_required"]:
            if field not in data["mission"]:
                errors.append(f"Missing required mission field: {field}")

    # Check progress sub-fields
    if "progress" in data:
        for field in schema["progress_required"]:
            if field not in data["progress"]:
                errors.append(f"Missing required progress field: {field}")

    return (len(errors) == 0, errors)


def validate_checkpoint(data: dict) -> Tuple[bool, List[str]]:
    """Validate a CHECKPOINT.yaml file against its schema.

    Args:
        data: Parsed YAML content

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    schema = load_schema("checkpoint.schema.yaml")
    errors = []

    for field in schema["required_fields"]:
        if field not in data:
            errors.append(f"Missing required field: {field}")

    # Check status is valid enum
    if "status" in data and "status_values" in schema:
        if data["status"] not in schema["status_values"]:
            errors.append(
                f"Invalid status '{data['status']}'. "
                f"Valid values: {schema['status_values']}"
            )

    return (len(errors) == 0, errors)


def validate_file(file_path: str) -> Tuple[bool, List[str]]:
    """Validate a state file based on its name.

    Args:
        file_path: Path to the YAML file to validate

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    path = Path(file_path)
    with open(path) as f:
        data = yaml.safe_load(f)

    if data is None:
        return (False, ["File is empty or not valid YAML"])

    if path.name == "execution-state.yaml":
        return validate_execution_state(data)
    elif path.name == "CHECKPOINT.yaml":
        return validate_checkpoint(data)
    else:
        return (True, [])  # Unknown file type, skip validation


# CLI interface for hooks to call
if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m lib.state_validator <file_path>", file=sys.stderr)
        sys.exit(1)

    file_path = sys.argv[1]
    is_valid, errors = validate_file(file_path)

    if is_valid:
        print("VALID")
        sys.exit(0)
    else:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
