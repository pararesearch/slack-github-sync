"""Stage workflow: maps human-readable stage names to GitHub labels."""

STAGES: dict[str, str] = {
    "Triage": "stage:triage",
    "Ready for Code": "stage:ready-for-code",
    "In Progress": "stage:in-progress",
    "Done": "stage:done",
}

STAGE_LABELS: set[str] = set(STAGES.values())

STAGE_NAMES: list[str] = list(STAGES.keys())


def label_to_stage(label_name: str) -> str | None:
    """Given a GitHub label name, return the stage display name or None."""
    for stage_name, label in STAGES.items():
        if label == label_name:
            return stage_name
    return None


def stage_to_label(stage_name: str) -> str | None:
    """Given a stage display name, return the GitHub label name."""
    return STAGES.get(stage_name)


def get_current_stage(labels: list[str]) -> str | None:
    """Given a list of GitHub label names, find the current stage."""
    for label in labels:
        stage = label_to_stage(label)
        if stage:
            return stage
    return None
