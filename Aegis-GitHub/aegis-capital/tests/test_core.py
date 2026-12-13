import pytest

from aegis.contracts import Settings


def test_contract():
    with pytest.raises(ValueError):
        Settings(cutoff="today", live=True)
