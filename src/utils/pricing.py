from src.config import EBS_STORAGE_PRICING


def estimate_ebs_monthly_cost(volume_type, size_gb, region):
    """
    Estimate monthly EBS storage charges.

    Returns None when pricing is unavailable.
    """

    regional_pricing = EBS_STORAGE_PRICING.get(region, {})

    price_per_gb = regional_pricing.get(volume_type)

    if price_per_gb is None:
        return None

    return round(size_gb * price_per_gb, 2)
