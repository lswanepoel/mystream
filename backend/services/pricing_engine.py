from decimal import Decimal, ROUND_DOWN

PLATFORM_FEE_RATE = Decimal("0.05")


def calculate_job_cost(
    bid_per_mtoken: int,
    floor_per_mtoken: int,
    total_tokens: int,
) -> dict:
    """
    Returns gross_cost_cents, platform_fee_cents, creator_earning_cents.
    All arithmetic uses Decimal to avoid float rounding errors.
    """
    bid = Decimal(bid_per_mtoken)
    floor = Decimal(floor_per_mtoken)
    tokens = Decimal(total_tokens)

    # Consumer pays bid price for every token
    gross_microdollars = bid * tokens
    gross_cents = int((gross_microdollars / 10_000).to_integral_value(ROUND_DOWN))

    # Platform keeps 5% of gross
    platform_fee_cents = int(
        (Decimal(gross_cents) * PLATFORM_FEE_RATE).to_integral_value(ROUND_DOWN)
    )

    # Creator earns the spread (bid - floor) per token, minus platform fee
    creator_spread_microdollars = (bid - floor) * tokens
    creator_gross_cents = int(
        (creator_spread_microdollars / 10_000).to_integral_value(ROUND_DOWN)
    )
    creator_net_cents = int(
        (Decimal(creator_gross_cents) * (1 - PLATFORM_FEE_RATE)).to_integral_value(ROUND_DOWN)
    )

    return {
        "gross_cost_cents": gross_cents,
        "platform_fee_cents": platform_fee_cents,
        "creator_earning_cents": creator_net_cents,
    }
