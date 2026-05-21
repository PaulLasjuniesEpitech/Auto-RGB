try:
    import winreg
except ImportError:
    winreg = None  # Non-Windows (tests, CI)

REGISTRY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
REGISTRY_VALUE = "AccentColorMenu"


def get_accent_color() -> tuple[int, int, int]:
    """Lit la couleur d'accentuation Windows depuis le registre.

    Le registre stocke la valeur au format 0xAABBGGRR :
    - bits 31-24 : Alpha (ignoré)
    - bits 23-16 : Blue
    - bits 15-8  : Green
    - bits 7-0   : Red
    """
    if winreg is None:
        raise RuntimeError("winreg non disponible : ce module requiert Windows")
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH)
        value, _ = winreg.QueryValueEx(key, REGISTRY_VALUE)
        winreg.CloseKey(key)
    except OSError as e:
        raise RuntimeError(f"Impossible de lire la couleur Windows depuis le registre : {e}")

    r = value & 0xFF
    g = (value >> 8) & 0xFF
    b = (value >> 16) & 0xFF
    return (r, g, b)
