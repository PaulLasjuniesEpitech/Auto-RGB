# Auto-RGB — Sur-application L-Connect 3

> **Objectif pédagogique principal :** Apprendre l'IA agentique en construisant un vrai projet utile.
> Chaque phase est conçue pour t'exposer à un concept clé de l'agentique, pas juste pour faire fonctionner le code.

---

## Vue d'ensemble du projet

L'application intercepte la couleur d'accentuation du thème Windows, la transforme si nécessaire, puis la transmet à L-Connect 3 (logiciel RGB de Lian Li) pour synchroniser l'éclairage du hardware avec l'OS en temps réel.

```
Windows Accent Color ──► Agent de lecture ──► Agent de transformation ──► OpenRGB/L-Connect 3
        │                                                                           │
        └──────────────── Boucle de surveillance (watcher) ──────────────────────►┘
```

---

## Stack technique

| Rôle | Outil | Raison |
|---|---|---|
| Langage principal | Python 3.11+ | Écosystème IA riche, prototypage rapide |
| Couleur Windows | `winreg` + `ctypes` (WinRT) | Accès natif registre Windows |
| Communication RGB | OpenRGB Python SDK | Bridge officiel vers L-Connect 3 (beta) |
| Orchestration agents | `anthropic` SDK | Agents Claude pour les décisions intelligentes |
| Packaging | `pyinstaller` | Exécutable autonome Windows |

---

## Concepts agentiques abordés (par phase)

| Phase | Concept agentique |
|---|---|
| 1 | **Outil (Tool)** — un agent appelle une fonction du monde réel |
| 2 | **Mémoire à court terme** — l'agent se souvient de l'état précédent |
| 3 | **Chaîne d'agents (Pipeline)** — sortie d'un agent = entrée du suivant |
| 4 | **Décision autonome** — l'agent choisit comment transformer la couleur |
| 5 | **Boucle d'observation (ReAct)** — observer → raisonner → agir → recommencer |
| 6 | **Robustesse & fallback** — l'agent gère les échecs sans planter |

---

## Phase 0 — Environnement & compréhension (Recherche)

**Objectif :** Comprendre ce qu'on contrôle avant d'écrire une ligne de code.

### 0.1 — Installer les outils
```bash
pip install anthropic openrgb-python pywin32
```

### 0.2 — Comprendre OpenRGB
- Télécharger et lancer **OpenRGB** (Windows)
- Dans L-Connect 3 : activer l'intégration OpenRGB (Settings → OpenRGB)
- Vérifier que le serveur OpenRGB écoute sur `localhost:6742`
- Tester avec le client Python :
```python
from openrgb import OpenRGBClient
client = OpenRGBClient()
print(client.devices)  # liste les appareils détectés
```

**Concept agentique :** Avant de construire un agent, on mappe ses **outils disponibles**. OpenRGB est ici l'outil d'action, le registre Windows est l'outil de perception.

### 0.3 — Comprendre la couleur Windows
- Ouvrir `regedit.exe`
- Naviguer vers : `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent`
- Observer la valeur `AccentColorMenu` (DWORD en ABGR)
- Changer la couleur dans *Paramètres → Personnalisation → Couleurs* et voir la valeur changer

**Livrable :** Un fichier `notes/research.md` avec tes observations sur les valeurs du registre.

---

## Phase 1 — Agent de perception (Lecture couleur Windows)

**Objectif :** Créer le premier outil d'un agent : lire la couleur d'accentuation.

**Concept agentique : L'outil (Tool)**
Un agent ne peut interagir avec le monde qu'à travers des fonctions bien définies. Ici tu construis le premier outil de perception.

### 1.1 — Lire la couleur via le registre
```python
# src/tools/windows_color.py
import winreg

def get_accent_color() -> tuple[int, int, int]:
    """Retourne (R, G, B) de la couleur d'accentuation Windows."""
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
    )
    value, _ = winreg.QueryValueEx(key, "AccentColorMenu")
    winreg.CloseKey(key)
    # Format 0xAABBGGRR → RGB
    r = value & 0xFF
    g = (value >> 8) & 0xFF
    b = (value >> 16) & 0xFF
    return (r, g, b)
```

### 1.2 — Transformer en définition d'outil Claude
```python
# src/tools/definitions.py
GET_ACCENT_COLOR_TOOL = {
    "name": "get_windows_accent_color",
    "description": "Lit la couleur d'accentuation actuelle du thème Windows.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}
```

**Exercice :** Pourquoi définir l'outil en JSON séparément de la fonction Python ? Réfléchis à ce que Claude "voit" vs ce que Python exécute.

---

## Phase 2 — Agent de mémoire (Détection de changement)

**Objectif :** L'agent ne doit agir que si la couleur a changé. Il faut une mémoire d'état.

**Concept agentique : La mémoire à court terme**
Un agent sans mémoire répond aux stimuli de façon identique à chaque fois. La mémoire lui permet de raisonner sur l'évolution dans le temps.

### 2.1 — Watcher basique
```python
# src/watcher.py
import time
from tools.windows_color import get_accent_color

class ColorWatcher:
    def __init__(self, poll_interval: float = 1.0):
        self.poll_interval = poll_interval
        self._last_color: tuple | None = None  # mémoire d'état

    def has_changed(self) -> tuple[bool, tuple[int, int, int]]:
        current = get_accent_color()
        changed = current != self._last_color
        if changed:
            self._last_color = current
        return changed, current

    def watch(self, callback):
        while True:
            changed, color = self.has_changed()
            if changed:
                callback(color)
            time.sleep(self.poll_interval)
```

**Exercice :** Quelles autres formes de mémoire pourrait avoir un agent ? (fichier, base de données, vecteurs...)

---

## Phase 3 — Agent d'action (Envoi vers OpenRGB)

**Objectif :** Créer l'outil d'action qui envoie la couleur au hardware.

**Concept agentique : Le pipeline**
La sortie de l'agent de perception devient l'entrée de l'agent d'action. C'est le pattern fondamental du chaînage d'agents.

### 3.1 — Outil d'envoi RGB
```python
# src/tools/rgb_sender.py
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor

def send_color_to_devices(r: int, g: int, b: int) -> dict:
    """Envoie une couleur RGB à tous les appareils via OpenRGB."""
    try:
        client = OpenRGBClient()
        color = RGBColor(r, g, b)
        for device in client.devices:
            device.set_color(color)
        return {"success": True, "devices_updated": len(client.devices)}
    except Exception as e:
        return {"success": False, "error": str(e)}
```

### 3.2 — Définition de l'outil Claude
```python
SEND_RGB_TOOL = {
    "name": "send_rgb_to_hardware",
    "description": "Envoie une couleur RGB à tous les périphériques connectés via OpenRGB/L-Connect.",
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
```

---

## Phase 4 — Cerveau Claude (Décision intelligente)

**Objectif :** Laisser Claude décider comment transformer la couleur, pas toi.

**Concept agentique : La décision autonome**
Au lieu de règles codées en dur (`if luminosité < 50: augmenter`), tu délègues le raisonnement à Claude. L'agent peut alors s'adapter à des cas non prévus.

### 4.1 — L'orchestrateur agent
```python
# src/agent.py
import anthropic
from tools.definitions import GET_ACCENT_COLOR_TOOL, SEND_RGB_TOOL
from tools.windows_color import get_accent_color
from tools.rgb_sender import send_color_to_devices

client = anthropic.Anthropic()

SYSTEM_PROMPT = """
Tu es un agent de synchronisation RGB. Ton rôle est d'optimiser la couleur d'accentuation
Windows avant de l'envoyer au hardware RGB.

Règles :
- Si la luminosité est trop faible (< 30), augmente-la pour que le RGB soit visible.
- Si la saturation est trop forte, atténue légèrement pour éviter l'agressivité visuelle.
- Sinon, envoie la couleur telle quelle.

Tu dois toujours appeler send_rgb_to_hardware à la fin.
"""

def run_color_sync_agent():
    r, g, b = get_accent_color()

    messages = [{
        "role": "user",
        "content": f"La couleur Windows actuelle est RGB({r}, {g}, {b}). Synchronise le hardware."
    }]

    tools = [GET_ACCENT_COLOR_TOOL, SEND_RGB_TOOL]

    # Boucle agentique (ReAct)
    while True:
        response = client.messages.create(
            model="claude-opus-4-7",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages
        )

        if response.stop_reason == "end_turn":
            break

        # Traitement des appels d'outils
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(result)
                })

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

def execute_tool(name: str, inputs: dict):
    if name == "get_windows_accent_color":
        r, g, b = get_accent_color()
        return {"r": r, "g": g, "b": b}
    if name == "send_rgb_to_hardware":
        return send_color_to_devices(inputs["r"], inputs["g"], inputs["b"])
```

**Exercice :** Modifie le `SYSTEM_PROMPT` pour que Claude gère aussi le mode sombre/clair Windows différemment. Observe comment le comportement change sans modifier le code Python.

---

## Phase 5 — Boucle ReAct complète (Observation → Raisonnement → Action)

**Objectif :** Assembler toutes les pièces dans une boucle autonome persistante.

**Concept agentique : ReAct (Reasoning + Acting)**
Le pattern ReAct est le fondement de la plupart des agents modernes : l'agent observe son environnement, raisonne sur quoi faire, agit, puis recommence.

```python
# src/main.py
from watcher import ColorWatcher
from agent import run_color_sync_agent

def on_color_change(color: tuple):
    print(f"Couleur changée : {color} → Lancement agent...")
    run_color_sync_agent()

if __name__ == "__main__":
    print("Auto-RGB démarré. En attente de changements de couleur Windows...")
    watcher = ColorWatcher(poll_interval=0.5)
    watcher.watch(on_color_change)
```

**Schéma du flux complet :**
```
┌─────────────────────────────────────────────────────────┐
│                    Boucle principale                    │
│                                                         │
│  Watcher ──► changement détecté ──► Agent Claude        │
│                                          │              │
│                              ┌───────────┴───────────┐  │
│                              │    Boucle ReAct        │  │
│                              │                        │  │
│                              │  Raisonne sur couleur  │  │
│                              │         ▼              │  │
│                              │  Appelle outil RGB     │  │
│                              │         ▼              │  │
│                              │  Confirme succès       │  │
│                              └───────────────────────-┘  │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 6 — Robustesse & gestion des échecs

**Objectif :** Un agent en production doit gérer les pannes sans intervention humaine.

**Concept agentique : Fallback et résilience**
Un agent robuste anticipe les états d'erreur et a des stratégies de repli. Sans cela, il se bloque ou plante silencieusement.

### Cas à gérer :
1. **OpenRGB non lancé** → retry avec backoff exponentiel, notification utilisateur
2. **L-Connect 3 déconnecté** → log + attente passive, reprise automatique
3. **Couleur invalide du registre** → fallback sur dernière couleur connue
4. **Appel Claude échoué** → appliquer la couleur brute sans transformation

```python
# src/tools/rgb_sender.py (version robuste)
import time

def send_color_with_retry(r: int, g: int, b: int, max_retries: int = 3) -> dict:
    for attempt in range(max_retries):
        result = send_color_to_devices(r, g, b)
        if result["success"]:
            return result
        wait = 2 ** attempt  # backoff exponentiel : 1s, 2s, 4s
        print(f"Tentative {attempt + 1} échouée. Nouvelle tentative dans {wait}s...")
        time.sleep(wait)
    return {"success": False, "error": "Max retries reached"}
```

---

## Phase 7 — Packaging & démarrage automatique

**Objectif :** Transformer le script en application Windows autonome.

### 7.1 — Créer l'exécutable
```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name AutoRGB src/main.py
```

### 7.2 — Démarrage avec Windows
- Ajouter un raccourci de `AutoRGB.exe` dans :
  `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`

### 7.3 — Icône système (optionnel)
Utiliser `pystray` pour une icône dans la barre des tâches avec un menu (Pause / Quitter).

---

## Structure finale du projet

```
Auto-RGB/
├── src/
│   ├── main.py              # Point d'entrée, boucle principale
│   ├── agent.py             # Orchestrateur Claude (cerveau)
│   ├── watcher.py           # Détection changements Windows
│   └── tools/
│       ├── definitions.py   # Schémas JSON des outils pour Claude
│       ├── windows_color.py # Lecture registre Windows
│       └── rgb_sender.py    # Envoi via OpenRGB
├── notes/
│   └── research.md          # Tes observations (Phase 0)
├── tests/
│   ├── test_color_reader.py
│   └── test_rgb_sender.py
├── .env                     # ANTHROPIC_API_KEY (ne jamais committer)
├── .gitignore
├── requirements.txt
└── README.mb                # Ce fichier
```

---

## Ordre de réalisation recommandé

- [ ] **Phase 0** — Installer OpenRGB, vérifier la connexion L-Connect, observer le registre
- [ ] **Phase 1** — Lire la couleur depuis le registre, l'afficher en console
- [ ] **Phase 2** — Détecter les changements avec le watcher
- [ ] **Phase 3** — Envoyer une couleur fixe au hardware via OpenRGB
- [ ] **Phase 4** — Intégrer Claude comme cerveau de décision
- [ ] **Phase 5** — Assembler la boucle ReAct complète
- [ ] **Phase 6** — Ajouter la gestion d'erreurs
- [ ] **Phase 7** — Packager en `.exe` et configurer le démarrage auto

---

## Pour aller plus loin (bonus)

- **Profils par application** : détecter la fenêtre active (jeu, IDE, navigateur) et adapter les couleurs
- **Mode réactif audio** : synchroniser les couleurs sur le rythme de la musique jouée
- **Agent multi-appareils** : gérer des règles différentes par type de périphérique (ventilateurs vs strips LED)
- **Interface web locale** : un petit dashboard pour visualiser l'état en temps réel

---

---

## Objectif de transmission — Expliquer l'IA agentique à tes collègues

À la fin de ce projet, tu dois être capable d'expliquer les concepts suivants à quelqu'un qui n'a jamais fait d'IA agentique. Pour chaque concept, tu as construit un exemple concret dans ce projet.

### Ce que tu dois savoir expliquer

**1. Qu'est-ce qu'un agent IA ?**
> Un agent est un programme qui utilise un LLM pour décider quoi faire, puis agit dans le monde réel via des outils.
> *Exemple dans le projet :* l'`OrchestratorAgent` décide tout seul d'appeler les sous-agents dans le bon ordre.

**2. Qu'est-ce qu'un outil (Tool) ?**
> Un outil est une fonction Python que tu offres à Claude. Tu décris ce qu'elle fait en JSON — Claude lit cette description et décide seul quand l'appeler.
> *Exemple dans le projet :* `get_windows_accent_color` lit le registre Windows. Claude ne sait pas comment le faire — il appelle l'outil et tu exécutes.

**3. Qu'est-ce que la boucle agentique (ReAct) ?**
> Claude répond → veut appeler un outil → ton code l'exécute → envoie le résultat à Claude → Claude continue de raisonner → et ainsi de suite jusqu'à `end_turn`.
> *Exemple dans le projet :* chaque agent tourne cette boucle. L'orchestrateur appelle 3 outils en séquence avant de terminer.

**4. Pourquoi des sous-agents ?**
> Diviser le travail réduit le contexte de chaque agent (moins de tokens = moins cher, plus rapide). Chaque sous-agent est spécialisé et réutilisable.
> *Exemple dans le projet :* `ColorReaderAgent`, `ColorTransformAgent`, `RGBSenderAgent` — chacun fait une seule chose.

**5. Qu'est-ce qu'un system prompt d'agent ?**
> C'est le contrat de l'agent : ce qu'il fait, ce qu'il ne fait pas, comment il gère les erreurs. Sans règles claires, Claude improvise.
> *Exemple dans le projet :* le system prompt de `ColorReaderAgent` interdit explicitement de transformer la couleur — ça, c'est le rôle d'un autre agent.

**6. Qu'est-ce que la mémoire d'état ?**
> Un agent sans mémoire répond de la même façon à chaque stimulus. La mémoire lui permet de comparer avec le passé et d'agir seulement quand c'est nécessaire.
> *Exemple dans le projet :* `ColorWatcher._last_color` — sans ça, on enverrait la même couleur au hardware toutes les 500ms inutilement.

### Questions que tes collègues vont poser

| Question | Réponse courte |
|---|---|
| "Claude fait vraiment des décisions ?" | Oui — il choisit quels outils appeler et dans quel ordre, selon le contexte. |
| "C'est cher ?" | Haiku coûte ~$0.001 pour 1000 tokens. Un appel coûte moins d'un centime. |
| "C'est fiable ?" | Un agent bien designé avec des outils clairs et des fallbacks est très fiable. |
| "Pourquoi pas coder les règles directement ?" | Les règles codées ne s'adaptent pas. Claude raisonne sur des cas non prévus. |
| "Est-ce que Claude peut se tromper ?" | Oui — c'est pourquoi les tools sont déterministes et les décisions sont loggées. |

---

> Ce projet est volontairement incrémental. Chaque phase est autonome et testable indépendamment.
> L'objectif n'est pas juste de faire fonctionner le code — c'est de comprendre *pourquoi* chaque composant existe dans une architecture agentique.
