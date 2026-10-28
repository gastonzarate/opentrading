import pandas as pd

from harness.data.beacon import clusters


def test_clusters_group_by_credential_and_use_nth_time():
    base = pd.Timestamp("2023-04-13 10:00", tz="UTC")
    rows = [{"validator": i, "slashed_at": base + pd.Timedelta(minutes=i), "cred": "A"} for i in range(12)]
    rows += [{"validator": 100 + i, "slashed_at": base + pd.Timedelta(minutes=i), "cred": "B"} for i in range(3)]  # <10: ignorado
    rows += [{"validator": 200, "slashed_at": base + pd.Timedelta(days=5), "cred": "A"}]  # fuera del racimo
    c = clusters(pd.DataFrame(rows), min_n=10)
    assert len(c) == 1 and c.loc[0, "n"] == 12 and c.loc[0, "cred"] == "A"
    assert c.loc[0, "avail"] == base + pd.Timedelta(minutes=9)  # el 10.º slashing
