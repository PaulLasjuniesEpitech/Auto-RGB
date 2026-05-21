import colorsys

GET_ACCENT_COLOR_TOOL = {
    "name": "get_windows_accent_color",
    "description": "Lit la couleur d'accentuation actuelle du thème Windows depuis le registre. Retourne {r, g, b}.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

SEND_RGB_TOOL = {
    "name": "send_rgb_to_hardware",
    "description": "Envoie une couleur RGB à tous les périphériques connectés via OpenRGB/L-Connect 3.",
    "input_schema": {
        "type": "object",
        "properties": {
            "r": {"type": "integer", "minimum": 0, "maximum": 255, "description": "Composante rouge"},
            "g": {"type": "integer", "minimum": 0, "maximum": 255, "description": "Composante verte"},
            "b": {"type": "integer", "minimum": 0, "maximum": 255, "description": "Composante bleue"}
        },
        "required": ["r", "g", "b"]
    }
}

ADJUST_COLOR_TOOL = {
    "name": "adjust_color",
    "description": "Ajuste une couleur RGB pour l'affichage LED selon les règles de luminosité et saturation.",
    "input_schema": {
        "type": "object",
        "properties": {
            "r": {"type": "integer", "minimum": 0, "maximum": 255},
            "g": {"type": "integer", "minimum": 0, "maximum": 255},
            "b": {"type": "integer", "minimum": 0, "maximum": 255}
        },
        "required": ["r", "g", "b"]
    }
}


def adjust_color(r: int, g: int, b: int) -> dict:
    """Optimise une couleur RGB pour l'affichage LED.

    Règles (évaluées en HLS) :
    - Luminosité < 0.15 → augmente à 0.15 (LEDs ne montrent pas les couleurs très sombres)
    - Luminosité > 0.90 → réduit à 0.90 (évite le blanc aveuglant)
    - Saturation < 0.20 sur couleur non-grise → augmente à 0.20
    - Saturation > 0.95 → réduit à 0.95
    """
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)

    l = max(0.15, min(0.90, l))

    is_grey = s < 0.05
    if not is_grey:
        s = max(0.20, min(0.95, s))

    r2, g2, b2 = colorsys.hls_to_rgb(h, l, s)
    return {
        "r": round(r2 * 255),
        "g": round(g2 * 255),
        "b": round(b2 * 255)
    }
