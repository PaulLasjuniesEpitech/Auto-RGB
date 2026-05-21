"""Tests pour la lecture de couleur Windows.

Ces tests vérifient la logique de décodage sans accéder au vrai registre Windows.
"""
import sys
import types
import pytest
from unittest.mock import patch, MagicMock

# Injecte un faux module winreg dans sys.modules avant tout import de windows_color
# (winreg n'existe que sur Windows — on le mock pour les tests Linux/CI)
_fake_winreg = types.ModuleType("winreg")
_fake_winreg.HKEY_CURRENT_USER = 0
_fake_winreg.OpenKey = MagicMock()
_fake_winreg.QueryValueEx = MagicMock()
_fake_winreg.CloseKey = MagicMock()
sys.modules.setdefault("winreg", _fake_winreg)


# --- Tests de la formule de décodage (logique pure, sans registre) ---

def decode_dword(value: int) -> tuple[int, int, int]:
    """Réplique exacte de la formule dans windows_color.py."""
    r = value & 0xFF
    g = (value >> 8) & 0xFF
    b = (value >> 16) & 0xFF
    return (r, g, b)


def test_decode_cyan():
    # 0xffbc9900 observé dans le registre → cyan/teal
    r, g, b = decode_dword(0xffbc9900)
    assert r == 0
    assert g == 0x99   # 153
    assert b == 0xbc   # 188


def test_decode_beige():
    # 0xff6993af observé dans le registre → beige/doré
    r, g, b = decode_dword(0xff6993af)
    assert r == 0xaf   # 175
    assert g == 0x93   # 147
    assert b == 0x69   # 105


def test_decode_pure_red():
    # Rouge pur : 0xff0000ff
    r, g, b = decode_dword(0xff0000ff)
    assert r == 255
    assert g == 0
    assert b == 0


def test_decode_pure_blue():
    # Bleu pur : 0xffff0000
    r, g, b = decode_dword(0xffff0000)
    assert r == 0
    assert g == 0
    assert b == 255


def test_decode_values_in_range():
    # Toutes les valeurs doivent être dans [0, 255]
    test_values = [0xff6993af, 0xffbc9900, 0xff000000, 0xffffffff, 0xff123456]
    for val in test_values:
        r, g, b = decode_dword(val)
        assert 0 <= r <= 255
        assert 0 <= g <= 255
        assert 0 <= b <= 255


# --- Tests avec mock du registre Windows ---

def test_get_accent_color_mocked():
    """Teste get_accent_color() en mockant winreg."""
    mock_key = MagicMock()

    with patch("src.tools.windows_color.winreg.OpenKey", return_value=mock_key), \
         patch("src.tools.windows_color.winreg.QueryValueEx", return_value=(0xffbc9900, 4)), \
         patch("src.tools.windows_color.winreg.CloseKey"):

        from src.tools.windows_color import get_accent_color
        r, g, b = get_accent_color()

    assert r == 0
    assert g == 0x99
    assert b == 0xbc


def test_get_accent_color_raises_on_registry_error():
    """Teste que get_accent_color() lève RuntimeError si le registre échoue."""
    with patch("src.tools.windows_color.winreg.OpenKey", side_effect=OSError("accès refusé")):
        from src.tools.windows_color import get_accent_color
        with pytest.raises(RuntimeError, match="Impossible de lire"):
            get_accent_color()
