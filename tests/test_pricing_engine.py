from backend.services.pricing_engine import calculate_job_cost


def test_basic_spread():
    # bid=5000, floor=3000, tokens=1000
    # gross = 5000*1000/10000 = 500¢
    # platform = 500*0.05 = 25¢
    # creator_spread = (5000-3000)*1000/10000 = 200¢; net = 200*0.95 = 190¢
    result = calculate_job_cost(bid_per_mtoken=5000, floor_per_mtoken=3000, total_tokens=1000)
    assert result["gross_cost_cents"] == 500
    assert result["platform_fee_cents"] == 25
    assert result["creator_earning_cents"] == 190


def test_zero_spread():
    # bid == floor → creator earns $0
    result = calculate_job_cost(bid_per_mtoken=3000, floor_per_mtoken=3000, total_tokens=1000)
    assert result["gross_cost_cents"] == 300
    assert result["creator_earning_cents"] == 0


def test_zero_tokens():
    result = calculate_job_cost(bid_per_mtoken=5000, floor_per_mtoken=3000, total_tokens=0)
    assert result["gross_cost_cents"] == 0
    assert result["creator_earning_cents"] == 0
    assert result["platform_fee_cents"] == 0


def test_no_floats():
    # Ensure all returned values are integers
    result = calculate_job_cost(bid_per_mtoken=5001, floor_per_mtoken=3003, total_tokens=777)
    for v in result.values():
        assert isinstance(v, int), f"Expected int, got {type(v)} for {v}"


def test_large_token_count():
    # 1M tokens at bid $5/M → $5000 gross
    result = calculate_job_cost(bid_per_mtoken=5000, floor_per_mtoken=3000, total_tokens=1_000_000)
    assert result["gross_cost_cents"] == 500_000  # $5000
    assert result["platform_fee_cents"] == 25_000  # $250
