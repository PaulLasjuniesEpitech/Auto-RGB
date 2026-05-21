# Auto-RGB — Todo List Architecture

> Pour chaque tâche : chemin exact, nom de l'agent/classe, system prompt, outils, entrée/sortie.
> Tout passe par des sous-agents. L'orchestrateur ne fait rien lui-même.

---

## Architecture cible

```
Auto-RGB/
├── src/
│   ├── main.py                          # Point d'entrée
│   ├── config.py                        # Constantes et chargement .env
│   ├── watcher.py                       # Détection changements Windows
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── orchestrator_agent.py        # Coordonne les 3 sous-agents
│   │   ├── color_reader_agent.py        # Lit la couleur Windows
│   │   ├── color_transform_agent.py     # Optimise la couleur via Claude
│   │   └── rgb_sender_agent.py          # Envoie au hardware
│   └── tools/
│       ├── __init__.py
│       ├── definitions.py               # Schémas JSON + fonctions pures
│       ├── windows_color.py             # Accès registre Windows
│       └── rgb_sender.py                # Accès OpenRGB
├── tests/
│   ├── __init__.py
│   ├── test_color_reader.py
│   ├── test_color_transform.py
│   └── test_rgb_sender.py
├── docs/
│   └── claude-agents-reference.md      # Documentation Claude (ce projet)
├── notes/
│   └── research.md                     # Tes observations Phase 0
├── .env                                # ANTHROPIC_API_KEY (ne jamais committer)
├── .gitignore
├── requirements.txt
├── TODO.md                             # Ce fichier
└── README.md
```

---

## Flux d'appels au runtime

```
main.py
  └── ColorWatcher.watch()
        └── on_color_change() [déclenché à chaque changement dans le registre]
              └── OrchestratorAgent.run_pipeline()
                    │
                    ├── [tool: run_color_reader]
                    │     └── ColorReaderAgent.run()
                    │           └── [tool: get_windows_accent_color]
                    │                 └── windows_color.get_accent_color() → (R, G, B)
                    │
                    ├── [tool: run_color_transform(R, G, B)]
                    │     └── ColorTransformAgent.run(R, G, B)
                    │           └── [tool: adjust_color(R, G, B)]
                    │                 └── definitions.adjust_color() → (R', G', B')
                    │
                    └── [tool: run_rgb_sender(R', G', B')]
                          └── RGBSenderAgent.run(R', G', B')
                                └── [tool: send_rgb_to_hardware(R', G', B')]
                                      └── rgb_sender.send_color_with_retry() → résultat
```

---

## Spécifications des agents

### OrchestratorAgent
- **Fichier :** `src/agents/orchestrator_agent.py`
- **Classe :** `OrchestratorAgent`
- **Modèle :** `claude-sonnet-4-6`
- **System prompt :**
  ```
  Tu es un orchestrateur RGB. Tu coordonnes trois sous-agents dans cet ordre strict :
  1. Appelle run_color_reader pour obtenir la couleur Windows actuelle en (R, G, B).
  2. Passe cette couleur à run_color_transform pour obtenir une couleur optimisée.
  3. Passe la couleur optimisée à run_rgb_sender pour l'appliquer au hardware.
  Tu ne transformes pas les couleurs toi-même.
  Tu n'envoies pas de couleurs toi-même.
  Tu ne sautes aucune étape.
  Si un sous-agent retourne une erreur, arrête le pipeline et retourne l'erreur.
  ```
- **Outils :** `run_color_reader`, `run_color_transform`, `run_rgb_sender`
- **Entrée :** signal de déclenchement (aucun paramètre)
- **Sortie :** `{"status": "ok"|"error", "color_applied": [R, G, B], "error": str|None}`

---

### ColorReaderAgent
- **Fichier :** `src/agents/color_reader_agent.py`
- **Classe :** `ColorReaderAgent`
- **Modèle :** `claude-haiku-4-5-20251001`
- **System prompt :**
  ```
  Tu es un agent de lecture de couleur. Ton seul rôle est de lire la couleur
  d'accentuation Windows via l'outil get_windows_accent_color.
  Retourne le résultat tel quel : {"r": int, "g": int, "b": int}.
  Ne transforme pas la couleur. Ne fais aucune autre opération.
  En cas d'échec de l'outil, retourne {"error": "<raison>"}.
  ```
- **Outils :** `get_windows_accent_color` (pas de paramètres)
- **Entrée :** aucune
- **Sortie :** `{"r": int, "g": int, "b": int}` ou `{"error": str}`

---

### ColorTransformAgent
- **Fichier :** `src/agents/color_transform_agent.py`
- **Classe :** `ColorTransformAgent`
- **Modèle :** `claude-haiku-4-5-20251001`
- **System prompt :**
  ```
  Tu es un agent d'optimisation de couleur pour hardware LED.
  Tu reçois une couleur RGB brute et décides si elle doit être ajustée.

  Règles (évalue en HSL) :
  - Si luminosité < 0.15 : augmente à 0.15 (les LEDs ne montrent pas les couleurs très sombres)
  - Si luminosité > 0.90 : réduis à 0.90 (évite le blanc aveuglant)
  - Si saturation < 0.20 et la couleur n'est pas un gris pur : augmente à 0.20
  - Si saturation > 0.95 : réduis à 0.95
  - Sinon : retourne la couleur sans modification

  Appelle adjust_color exactement une fois.
  Retourne toujours {"r": int, "g": int, "b": int}.
  ```
- **Outils :** `adjust_color` (paramètres : `r`, `g`, `b`)
- **Entrée :** `{"r": int, "g": int, "b": int}`
- **Sortie :** `{"r": int, "g": int, "b": int}`

---

### RGBSenderAgent
- **Fichier :** `src/agents/rgb_sender_agent.py`
- **Classe :** `RGBSenderAgent`
- **Modèle :** `claude-haiku-4-5-20251001`
- **System prompt :**
  ```
  Tu es un agent d'envoi RGB. Ton seul rôle est d'envoyer une couleur
  au hardware via l'outil send_rgb_to_hardware.
  Si l'outil échoue, réessaie jusqu'à 3 fois (le retry est géré par l'outil).
  Retourne le résultat tel quel : {"success": bool, "devices_updated": int}.
  En cas d'échec définitif, retourne {"success": false, "error": "<raison>"}.
  ```
- **Outils :** `send_rgb_to_hardware` (paramètres : `r`, `g`, `b`)
- **Entrée :** `{"r": int, "g": int, "b": int}`
- **Sortie :** `{"success": bool, "devices_updated": int|None, "error": str|None}`

---

## Phase 0 — Setup & Recherche

- [ ] **0.1** Créer le dossier `notes/`
- [ ] **0.2** Créer `notes/research.md` (notes personnelles, pas de code)
- [ ] **0.3** Installer les dépendances :
  ```bash
  pip install anthropic openrgb-python pywin32 python-dotenv
  ```
- [ ] **0.4** Créer `requirements.txt` avec les versions pinnées :
  ```
  anthropic>=0.40.0
  openrgb-python>=0.2.15
  pywin32>=306
  python-dotenv>=1.0.0
  ```
- [ ] **0.5** Créer `.env` avec `ANTHROPIC_API_KEY=sk-ant-...`
- [ ] **0.6** Vérifier que `.gitignore` contient `.env` ✓ (déjà fait)
- [ ] **0.7** Télécharger et lancer **OpenRGB** sur Windows
- [ ] **0.8** Dans L-Connect 3 : activer l'intégration OpenRGB via *Settings → OpenRGB*
- [ ] **0.9** Tester la connexion Python → OpenRGB :
  ```python
  from openrgb import OpenRGBClient
  client = OpenRGBClient()  # se connecte à localhost:6742
  print(client.devices)
  ```
- [ ] **0.10** Ouvrir `regedit.exe` → `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent` → noter la valeur `AccentColorMenu` (DWORD)
- [ ] **0.11** Changer la couleur Windows et observer que le DWORD change — noter le format ABGR
- [ ] **0.12** Documenter dans `notes/research.md` : chemin registre, format ABGR, formule de décalage, port OpenRGB, liste de tes appareils

---

## Phase 1 — Outil de lecture + ColorReaderAgent

> **Concept appris :** L'outil (Tool) — une fonction Python exposée à Claude

- [ ] **1.1** Créer `src/` dossier
- [ ] **1.2** Créer `src/tools/` dossier
- [ ] **1.3** Créer `src/agents/` dossier
- [ ] **1.4** Créer `tests/` dossier
- [ ] **1.5** Créer `src/__init__.py` (vide)
- [ ] **1.6** Créer `src/tools/__init__.py` (vide)
- [ ] **1.7** Créer `src/agents/__init__.py` (vide)
- [ ] **1.8** Créer `tests/__init__.py` (vide)
- [ ] **1.9** Créer `src/config.py` :
  - Charger `.env` avec `python-dotenv`
  - Définir les constantes : `OPENRGB_HOST`, `OPENRGB_PORT = 6742`, `POLL_INTERVAL = 0.5`, `MODEL_ORCHESTRATOR = "claude-sonnet-4-6"`, `MODEL_SUBAGENT = "claude-haiku-4-5-20251001"`, `MAX_TOKENS = 1024`, `MAX_RETRIES = 3`, `MAX_ITERATIONS = 10`
- [ ] **1.10** Créer `src/tools/windows_color.py` :
  - Fonction `get_accent_color() -> tuple[int, int, int]`
  - Ouvre la clé registre `HKEY_CURRENT_USER\...\Accent`
  - Lit `AccentColorMenu` (DWORD)
  - Convertit 0xAABBGGRR → RGB :
    ```python
    r = value & 0xFF
    g = (value >> 8) & 0xFF
    b = (value >> 16) & 0xFF
    ```
  - Retourne `(r, g, b)`
  - Lève `RuntimeError` descriptif en cas d'échec
- [ ] **1.11** Créer `src/tools/definitions.py` :
  - Définir `GET_ACCENT_COLOR_TOOL` (dict — schéma Claude, 0 paramètre)
  - Définir `SEND_RGB_TOOL` (dict — schéma Claude, paramètres `r, g, b` entiers 0-255)
  - Définir `ADJUST_COLOR_TOOL` (dict — schéma Claude, paramètres `r, g, b`)
  - Implémenter `adjust_color(r, g, b) -> dict` avec `colorsys` (stdlib) :
    ```python
    import colorsys
    h, l, s = colorsys.rgb_to_hls(r/255, g/255, b/255)
    # appliquer les 5 règles du ColorTransformAgent
    r2, g2, b2 = colorsys.hls_to_rgb(h, l, s)
    return {"r": int(r2*255), "g": int(g2*255), "b": int(b2*255)}
    ```
- [ ] **1.12** Créer `src/agents/color_reader_agent.py` :
  - Classe `ColorReaderAgent`
  - Constructeur : prend `anthropic.Anthropic` client en paramètre
  - Méthode `run() -> dict` :
    - Envoie un message Claude avec `GET_ACCENT_COLOR_TOOL`
    - Exécute l'appel d'outil via `get_accent_color()`
    - Retourne `{"r": int, "g": int, "b": int}` ou `{"error": str}`
  - System prompt : voir section spécifications ci-dessus
  - Modèle : `claude-haiku-4-5-20251001`
- [ ] **1.13** Créer `tests/test_color_reader.py` :
  - Tester la formule ABGR → RGB avec des valeurs connues (sans accès registre)
  - Mocker `winreg` pour les tests unitaires
  - Vérifier que `get_accent_color()` retourne un tuple de 3 entiers dans 0-255

---

## Phase 2 — Watcher (mémoire d'état)

> **Concept appris :** La mémoire à court terme — l'agent se souvient de l'état précédent

- [ ] **2.1** Créer `src/watcher.py` :
  - Classe `ColorWatcher`
  - Constructeur : `poll_interval: float = 0.5`, attribut `_last_color: tuple | None = None`
  - Méthode `has_changed() -> tuple[bool, tuple[int, int, int]]` :
    - Appelle `get_accent_color()`
    - Compare avec `self._last_color`
    - Met à jour `self._last_color` si changement
    - Retourne `(changed: bool, current_color: tuple)`
  - Méthode `watch(callback: Callable[[tuple], None])` :
    - Boucle infinie appelant `has_changed()` toutes les `poll_interval` secondes
    - Appelle `callback(color)` quand un changement est détecté
    - Gère `KeyboardInterrupt` proprement

---

## Phase 3 — Outil d'envoi + RGBSenderAgent

> **Concept appris :** Le pipeline — sortie d'un agent = entrée du suivant

- [ ] **3.1** Créer `src/tools/rgb_sender.py` :
  - Fonction `send_color_to_devices(r, g, b) -> dict` :
    - Connecte `OpenRGBClient()`
    - Applique la couleur sur tous les appareils
    - Retourne `{"success": True, "devices_updated": len(devices)}` ou `{"success": False, "error": str}`
  - Fonction `send_color_with_retry(r, g, b, max_retries=MAX_RETRIES) -> dict` :
    - Réessaie avec backoff exponentiel (`2**attempt` secondes)
    - Retourne le résultat final
- [ ] **3.2** Créer `src/agents/rgb_sender_agent.py` :
  - Classe `RGBSenderAgent`
  - Constructeur : prend `anthropic.Anthropic` client
  - Méthode `run(r: int, g: int, b: int) -> dict` :
    - Message Claude avec `SEND_RGB_TOOL`
    - Exécute via `send_color_with_retry()`
    - Retourne `{"success": bool, "devices_updated": int|None, "error": str|None}`
  - System prompt : voir spécifications ci-dessus
  - Modèle : `claude-haiku-4-5-20251001`
- [ ] **3.3** Créer `tests/test_rgb_sender.py` :
  - Mocker `OpenRGBClient`
  - Tester le chemin succès (retourne bon `devices_updated`)
  - Tester le retry : 3 échecs consécutifs → retourne `{"success": False}`
  - Tester que le backoff exponentiel est bien appliqué

---

## Phase 4 — ColorTransformAgent (Claude comme cerveau)

> **Concept appris :** La décision autonome — Claude raisonne, ton code exécute

- [ ] **4.1** Créer `src/agents/color_transform_agent.py` :
  - Classe `ColorTransformAgent`
  - Constructeur : prend `anthropic.Anthropic` client
  - Méthode `run(r: int, g: int, b: int) -> dict` :
    - Message Claude avec la couleur brute et `ADJUST_COLOR_TOOL`
    - Claude décide des ajustements selon les règles HSL
    - Exécute `adjust_color()` avec les paramètres choisis par Claude
    - Retourne `{"r": int, "g": int, "b": int}`
  - System prompt : voir spécifications ci-dessus (5 règles HSL)
  - Modèle : `claude-haiku-4-5-20251001`
- [ ] **4.2** Créer `tests/test_color_transform.py` :
  - Tester `adjust_color()` directement (pas d'appel API) :
    - Couleur très sombre (luminosité < 0.15) → luminosité augmentée
    - Couleur très claire (luminosité > 0.90) → luminosité réduite
    - Couleur désaturée (saturation < 0.20) → saturation augmentée
    - Couleur sursaturée (saturation > 0.95) → saturation réduite
    - Couleur normale → inchangée

---

## Phase 5 — OrchestratorAgent + Boucle ReAct complète

> **Concept appris :** ReAct (Reasoning + Acting) — le pattern fondamental des agents modernes

- [ ] **5.1** Créer `src/agents/orchestrator_agent.py` :
  - Classe `OrchestratorAgent`
  - Constructeur :
    - Instancie `anthropic.Anthropic()` depuis config
    - Instancie `ColorReaderAgent`, `ColorTransformAgent`, `RGBSenderAgent`
  - Définir les 3 outils orchestrateur : `run_color_reader`, `run_color_transform`, `run_rgb_sender`
  - Méthode `_dispatch_tool(name: str, inputs: dict) -> str` : délègue au bon sous-agent
  - Méthode `run_pipeline() -> dict` :
    - Envoie le message initial à Claude
    - **Boucle agentique complète** (voir `docs/claude-agents-reference.md` section 4)
    - Guard anti-boucle infinie : `max_iterations = MAX_ITERATIONS`
    - Retourne `{"status": "ok", "color_applied": [R, G, B]}` ou `{"status": "error", "error": str}`
  - System prompt : voir spécifications ci-dessus
  - Modèle : `claude-sonnet-4-6`
- [ ] **5.2** Créer `src/main.py` :
  - Importer `OrchestratorAgent`, `ColorWatcher`, `config`
  - Instancier `OrchestratorAgent`
  - Définir `on_color_change(color: tuple)` : log + `orchestrator.run_pipeline()`
  - Instancier `ColorWatcher(poll_interval=config.POLL_INTERVAL)`
  - Appeler `watcher.watch(on_color_change)`
  - Guard `if __name__ == "__main__"`
  - Banner de démarrage avec la liste des appareils OpenRGB détectés

---

## Phase 6 — Robustesse & Gestion des erreurs

> **Concept appris :** Résilience — un agent en production ne plante jamais silencieusement

- [ ] **6.1** Remplacer tous les `print()` par `logging` dans tous les fichiers :
  - Dans `src/config.py` : configurer `logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")`
  - Dans chaque module : `logger = logging.getLogger(__name__)`
- [ ] **6.2** Dans `src/tools/windows_color.py` : attraper `OSError` et `WindowsError`, logguer un warning, propager l'erreur
- [ ] **6.3** Dans `src/watcher.py` : entourer `get_accent_color()` d'un try/except, logguer l'erreur et continuer la boucle
- [ ] **6.4** Dans `OrchestratorAgent.run_pipeline()` :
  - Si `ColorReaderAgent` retourne `{"error": ...}` → log + stopper le pipeline
  - Si `ColorTransformAgent` retourne une erreur → log warning + utiliser la couleur brute (bypass transform)
  - Si `RGBSenderAgent` retourne `{"success": False}` → log error, ne pas lever d'exception
- [ ] **6.5** Ajouter le guard `max_tokens=MAX_TOKENS` dans tous les appels `client.messages.create()`
- [ ] **6.6** Ajouter le guard `max_iterations` dans toutes les boucles agentiques

---

## Phase 7 — Packaging & démarrage automatique

- [ ] **7.1** Tester le flux complet manuellement : changer la couleur Windows → vérifier que le hardware se met à jour
- [ ] **7.2** Installer pyinstaller : `pip install pyinstaller`
- [ ] **7.3** Créer l'exécutable :
  ```bash
  pyinstaller --onefile --noconsole --name AutoRGB src/main.py
  ```
- [ ] **7.4** Tester `dist/AutoRGB.exe` sans Python installé
- [ ] **7.5** Configurer le démarrage automatique : ajouter un raccourci vers `AutoRGB.exe` dans `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`
- [ ] **7.6** (Optionnel) Ajouter icône système tray avec `pystray` + `Pillow` : menu Pause / Reprendre / Quitter

---

## Ordre de création des fichiers

| # | Fichier | Phase |
|---|---|---|
| 1 | `requirements.txt` | 0 |
| 2 | `.env` | 0 |
| 3 | `notes/research.md` | 0 |
| 4 | `src/__init__.py` | 1 |
| 5 | `src/config.py` | 1 |
| 6 | `src/tools/__init__.py` | 1 |
| 7 | `src/tools/windows_color.py` | 1 |
| 8 | `src/tools/definitions.py` | 1 |
| 9 | `src/agents/__init__.py` | 1 |
| 10 | `src/agents/color_reader_agent.py` | 1 |
| 11 | `tests/__init__.py` | 1 |
| 12 | `tests/test_color_reader.py` | 1 |
| 13 | `src/watcher.py` | 2 |
| 14 | `src/tools/rgb_sender.py` | 3 |
| 15 | `src/agents/rgb_sender_agent.py` | 3 |
| 16 | `tests/test_rgb_sender.py` | 3 |
| 17 | `src/agents/color_transform_agent.py` | 4 |
| 18 | `tests/test_color_transform.py` | 4 |
| 19 | `src/agents/orchestrator_agent.py` | 5 |
| 20 | `src/main.py` | 5 |
