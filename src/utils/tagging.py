from src.config import REQUIRED_TAGS


def normalize_tags(tags):
    """
    Convert AWS tag lists into a Python dictionary.
    """

    return {
        tag["Key"]: tag.get("Value", "")
        for tag in (tags or [])
    }


def get_missing_tags(tags):
    """
    Identify missing or empty required tags.
    """

    return [
        tag
        for tag in REQUIRED_TAGS
        if not tags.get(tag, "").strip()
    ]


def evaluate_tag_compliance(tags):
    """
    Evaluate resource tagging compliance.
    """

    missing_tags = get_missing_tags(tags)

    return {
        "compliant": len(missing_tags) == 0,
        "missing_tags": missing_tags
    }