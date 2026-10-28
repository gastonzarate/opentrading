import pandas as pd

from harness.data.crtsh import public_rows


def test_public_at_is_max_of_not_before_and_entry_timestamp():
    j = [
        {"not_before": "2020-04-30T00:00:00", "entry_timestamp": "2020-04-30T13:45:10.123", "name_value": "app.1inch.io\n*.1inch.io"},
        {"not_before": "2021-01-01T10:00:00", "entry_timestamp": "2021-01-01T09:00:00", "name_value": "beta.1inch.io"},  # entrada antes (reloj CA): se conserva not_before
        {"not_before": "2022-05-05T00:00:00", "name_value": "v2.1inch.io"},  # sin entry_timestamp
    ]
    df = public_rows(j, "1inch.io").set_index("name")["ts"]
    assert df["app.1inch.io"] == pd.Timestamp("2020-04-30 13:45:10.123", tz="UTC")
    assert df["beta.1inch.io"] == pd.Timestamp("2021-01-01 10:00:00", tz="UTC")
    assert df["v2.1inch.io"] == pd.Timestamp("2022-05-07", tz="UTC")  # sin entry_timestamp: not_before + 2 días (cota segura CA/B Forum)
    assert "*.1inch.io" not in df.index
