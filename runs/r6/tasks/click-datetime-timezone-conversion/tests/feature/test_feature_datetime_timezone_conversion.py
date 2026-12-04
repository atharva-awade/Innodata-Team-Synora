from __future__ import annotations


def test_c1_timezone_init():
    import datetime
    from click.types import DateTime

    dt_type = DateTime(timezone=datetime.timezone.utc)
    assert dt_type is not None


def test_c2_naive_localization():
    import datetime
    from zoneinfo import ZoneInfo
    from click.types import DateTime

    dt_type = DateTime(timezone="UTC")
    res = dt_type.convert("2023-01-01 12:00:00", None, None)
    assert res.tzinfo == ZoneInfo("UTC")
    assert res.hour == 12

    dt_type_offset = DateTime(timezone=datetime.timezone(datetime.timedelta(hours=5)))
    res_offset = dt_type_offset.convert("2023-01-01 12:00:00", None, None)
    assert res_offset.hour == 12
    assert res_offset.tzinfo.utcoffset(res_offset) == datetime.timedelta(hours=5)


def test_c3_aware_conversion():
    import datetime
    from zoneinfo import ZoneInfo
    from click.types import DateTime

    dt_type_utc = DateTime(timezone=datetime.timezone.utc)
    aware_dt = datetime.datetime(2023, 1, 1, 12, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    res = dt_type_utc.convert(aware_dt, None, None)
    assert res.tzinfo == datetime.timezone.utc
    assert res.hour == 17


def test_c4_none_timezone():
    import datetime
    from click.types import DateTime

    dt_type = DateTime(timezone=None)
    res_naive = dt_type.convert("2023-01-01 12:00:00", None, None)
    assert res_naive.tzinfo is None

    aware_dt = datetime.datetime(2023, 1, 1, 12, 0, 0, tzinfo=datetime.timezone.utc)
    res_aware = dt_type.convert(aware_dt, None, None)
    assert res_aware.tzinfo == datetime.timezone.utc


def test_c5_datetime_input():
    import datetime
    from zoneinfo import ZoneInfo
    from click.types import DateTime

    dt_type = DateTime(timezone="America/New_York")
    naive_dt = datetime.datetime(2023, 1, 1, 12, 0, 0)
    res = dt_type.convert(naive_dt, None, None)
    assert res.tzinfo == ZoneInfo("America/New_York")
    assert res.hour == 12


def test_c6_invalid_timezone():
    import pytest
    from click.types import DateTime

    with pytest.raises((LookupError, ValueError)):
        DateTime(timezone="NonExistent/Timezone")


def test_c2_invalid_format():
    import pytest
    import click
    from click.types import DateTime

    dt_type = DateTime(timezone="UTC")
    with pytest.raises((click.BadParameter, ValueError)):
        dt_type.convert("not-a-valid-date-string", None, None)
