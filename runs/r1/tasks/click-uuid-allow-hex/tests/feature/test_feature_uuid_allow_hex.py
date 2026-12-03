from __future__ import annotations
import pytest

def test_c1_uuid_parameter_type_init_allow_hex():
    import click
    t_default = click.UUIDParameterType()
    assert t_default.allow_hex is False
    t_false = click.UUIDParameterType(allow_hex=False)
    assert t_false.allow_hex is False
    t_true = click.UUIDParameterType(allow_hex=True)
    assert t_true.allow_hex is True

def test_c2_uuid_parameter_type_convert_allow_hex_false():
    import click
    from click.exceptions import BadParameter
    t = click.UUIDParameterType(allow_hex=False)
    val = "12345678123456781234567812345678"
    with pytest.raises(BadParameter) as exc_info:
        t.convert(val, None, None)
    assert f"{val!r} is not a valid UUID." in str(exc_info.value)

def test_c3_uuid_parameter_type_convert_allow_hex_true_hex():
    import click
    import uuid
    t = click.UUIDParameterType(allow_hex=True)
    val = "12345678123456781234567812345678"
    res = t.convert(val, None, None)
    assert isinstance(res, uuid.UUID)
    assert res.hex == val

def test_c4_uuid_parameter_type_convert_allow_hex_true_standard():
    import click
    import uuid
    t = click.UUIDParameterType(allow_hex=True)
    val_str = "12345678-1234-5678-1234-567812345678"
    res1 = t.convert(val_str, None, None)
    assert isinstance(res1, uuid.UUID)
    assert res1.hex == "12345678123456781234567812345678"

    u_obj = uuid.UUID(val_str)
    res2 = t.convert(u_obj, None, None)
    assert res2 == u_obj

def test_c5_uuid_parameter_type_convert_allow_hex_true_invalid():
    import click
    from click.exceptions import BadParameter
    t = click.UUIDParameterType(allow_hex=True)
    val = "not-a-valid-uuid-string"
    with pytest.raises(BadParameter) as exc_info:
        t.convert(val, None, None)
    assert f"{val!r} is not a valid UUID." in str(exc_info.value)
