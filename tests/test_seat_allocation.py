"""Verify 50% round-half-up Lok Sabha seat allocation (792 State + 32 UT = 824)."""
from src.seats import build_seat_allocation_table, compute_expanded_seats


def test_round_half_up_examples():
    assert compute_expanded_seats(21) == 32  # Odisha: 31.5 -> 32
    assert compute_expanded_seats(2) == 3    # Goa/Arunachal/Manipur/Meghalaya/Tripura
    assert compute_expanded_seats(1) == 2    # 1.5 -> 2
    assert compute_expanded_seats(80) == 120 # UP
    assert compute_expanded_seats(39) == 59  # TN: 58.5 -> 59
    assert compute_expanded_seats(5) == 8    # UK/J&K: 7.5 -> 8
    assert compute_expanded_seats(7) == 11   # Delhi: 10.5 -> 11
    assert compute_expanded_seats(13) == 20  # Punjab: 19.5 -> 20
    assert compute_expanded_seats(25) == 38  # AP/RJ: 37.5 -> 38
    assert compute_expanded_seats(17) == 26  # Telangana: 25.5 -> 26


def test_national_totals_824():
    df = build_seat_allocation_table()
    assert len(df) == 36
    states = df[df["entity_type"] == "state"]
    uts = df[df["entity_type"] == "ut"]
    assert len(states) == 28
    assert len(uts) == 8
    assert int(states["existing_seats"].sum()) == 524
    assert int(uts["existing_seats"].sum()) == 19
    assert int(df["existing_seats"].sum()) == 543
    assert int(states["expanded_seats"].sum()) == 792
    assert int(uts["expanded_seats"].sum()) == 32
    assert int(df["expanded_seats"].sum()) == 824


def test_specific_entities():
    df = build_seat_allocation_table().set_index("slug")
    assert int(df.loc["odisha", "expanded_seats"]) == 32
    assert int(df.loc["goa", "expanded_seats"]) == 3
    assert int(df.loc["uttar-pradesh", "expanded_seats"]) == 120
    for slug in ["manipur", "meghalaya", "tripura", "arunachal-pradesh"]:
        assert int(df.loc[slug, "expanded_seats"]) == 3
    for slug in ["sikkim", "mizoram", "nagaland", "chandigarh", "ladakh", "lakshadweep", "andaman-and-nicobar-islands", "puducherry"]:
        assert int(df.loc[slug, "expanded_seats"]) == 2
