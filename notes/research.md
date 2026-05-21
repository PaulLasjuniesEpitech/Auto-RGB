# Notes de recherche — Phase 0

> Remplis ce fichier au fur et à mesure de tes observations.

## Registre Windows

**Chemin :**
```
HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent
```

**Valeur observée (`AccentColorMenu`) :**
- Valeur DWORD (hex) : 0xff6993af (4285109167)
- Couleur Windows visible : 0xffbc9900 (4290550016) 

**Format :** 0xAABBGGRR (Alpha, Blue, Green, Red du bit fort au bit faible)
Formule de décodage correcte :
```python
r = value & 0xFF
g = (value >> 8) & 0xFF
b = (value >> 16) & 0xFF
# alpha = (value >> 24) & 0xFF  → ignoré
```

**Exemple :**
| DWORD (hex) | R | G | B | Couleur |
|---|---|---|---|---|
| 0xff6993af | 175 | 147 | 105 | beige/doré |
| 0xffbc9900 | 0 | 153 | 188 | cyan/teal |

---

## OpenRGB

**Port :** `localhost:6742`

**Appareils détectés** (résultat de `client.devices`) :
```
*(à remplir après test Python)*
```

**Test de connexion réussi ?** *(oui/non)*

---

## L-Connect 3

**Intégration OpenRGB activée ?** *(oui/non)*
**Version L-Connect 3 :** *(à remplir)*

---

## Observations / surprises

*(Note ici tout ce qui t'a surpris pendant l'exploration)*
