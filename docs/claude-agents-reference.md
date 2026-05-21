# Référence Claude — Agents & Tool Use

> Ce fichier est la documentation de référence du projet Auto-RGB.
> Il est organisé pour minimiser les recherches futures : cherche le concept, pas la page.

---

## 1. Vocabulaire fondamental

| Terme | Définition |
|---|---|
| **Tool (outil)** | Fonction que Claude peut appeler. Définie en JSON, exécutée par ton code Python. |
| **Tool Use** | Mécanisme par lequel Claude demande l'exécution d'un outil. |
| **Tool Result** | La réponse que ton code renvoie à Claude après exécution de l'outil. |
| **stop_reason** | Raison pour laquelle Claude a arrêté de générer. Deux valeurs clés : `"tool_use"` et `"end_turn"`. |
| **Agentic loop** | Boucle `while stop_reason == "tool_use"` — le cœur de tout agent. |
| **ReAct** | Pattern Reasoning + Acting : Claude raisonne, appelle un outil, observe le résultat, raisonne à nouveau. |
| **Orchestrateur** | Agent central qui coordonne des sous-agents spécialisés. |
| **Sous-agent** | Instance Claude dédiée à une tâche unique, appelée par l'orchestrateur. |
| **System prompt** | Instructions permanentes données à Claude avant chaque conversation. Définit le rôle et les règles de l'agent. |

---

## 2. Définir un outil (Tool Definition)

Chaque outil est un dictionnaire Python avec 3 clés obligatoires :

```python
TOOL = {
    "name": "nom_de_loutil",          # snake_case, sans espaces
    "description": "Ce que fait l'outil — soyez précis, Claude s'en sert pour décider quand l'appeler.",
    "input_schema": {
        "type": "object",
        "properties": {
            "param1": {
                "type": "string",      # string | integer | number | boolean | array | object
                "description": "Description du paramètre"
            },
            "param2": {
                "type": "integer",
                "minimum": 0,
                "maximum": 255
            }
        },
        "required": ["param1"]        # liste des paramètres obligatoires
    }
}
```

**Outil sans paramètres :**
```python
TOOL_NO_PARAMS = {
    "name": "get_current_time",
    "description": "Retourne l'heure actuelle.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}
```

---

## 3. Appel API de base avec outils

```python
import anthropic

client = anthropic.Anthropic()  # lit ANTHROPIC_API_KEY depuis l'env

response = client.messages.create(
    model="claude-sonnet-4-6",   # modèle recommandé pour les agents (bon rapport coût/capacité)
    max_tokens=1024,              # TOUJOURS définir un max pour éviter les dérapages de coût
    system="Tu es un agent...",  # system prompt
    tools=[TOOL_A, TOOL_B],      # liste des outils disponibles
    messages=[
        {"role": "user", "content": "Fais quelque chose."}
    ]
)
```

**Réponse — structure :**
```python
response.stop_reason      # "tool_use" | "end_turn" | "max_tokens" | "stop_sequence"
response.content          # liste de blocs : TextBlock | ToolUseBlock
response.usage.input_tokens
response.usage.output_tokens
```

---

## 4. La boucle agentique (Agentic Loop)

C'est le pattern central. À mémoriser absolument.

```python
import anthropic
from anthropic.types import ToolUseBlock

client = anthropic.Anthropic()
messages = [{"role": "user", "content": "Ton instruction initiale."}]

while True:
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        messages=messages
    )

    # Ajouter la réponse de Claude à l'historique
    messages.append({"role": "assistant", "content": response.content})

    # Si Claude a fini → sortir de la boucle
    if response.stop_reason == "end_turn":
        break

    # Si Claude veut appeler des outils
    if response.stop_reason == "tool_use":
        tool_results = []
        for block in response.content:
            if isinstance(block, ToolUseBlock):
                result = execute_tool(block.name, block.input)  # ton dispatcher
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,   # OBLIGATOIRE : lier le résultat à l'appel
                    "content": str(result)      # toujours une string ou une liste de blocs
                })

        # Renvoyer les résultats à Claude
        messages.append({"role": "user", "content": tool_results})

# Extraire le texte final de Claude
final_text = next(b.text for b in response.content if hasattr(b, "text"))
```

**Erreur fréquente :** oublier `tool_use_id`. Sans lui, Claude ne sait pas à quel appel correspond le résultat.

---

## 5. Le dispatcher (exécuteur d'outils)

```python
def execute_tool(name: str, inputs: dict) -> dict | str:
    """Reçoit le nom et les paramètres d'un outil, retourne le résultat."""
    if name == "get_windows_accent_color":
        r, g, b = get_accent_color()
        return {"r": r, "g": g, "b": b}
    if name == "send_rgb_to_hardware":
        return send_color_with_retry(inputs["r"], inputs["g"], inputs["b"])
    if name == "adjust_color":
        return adjust_color(inputs["r"], inputs["g"], inputs["b"])
    raise ValueError(f"Outil inconnu : {name}")
```

---

## 6. Architecture multi-agents (Orchestrateur + Sous-agents)

### Pourquoi ?
- Réduire la consommation de tokens : chaque sous-agent a un contexte court et ciblé
- Séparation des responsabilités : chaque agent fait une seule chose
- Réutilisabilité : un sous-agent peut être appelé depuis plusieurs endroits

### Pattern de base

```
OrchestratorAgent
    ├── Tool: run_color_reader  ──► ColorReaderAgent (instance Claude séparée)
    ├── Tool: run_color_transform ──► ColorTransformAgent (instance Claude séparée)
    └── Tool: run_rgb_sender    ──► RGBSenderAgent (instance Claude séparée)
```

### Comment l'orchestrateur appelle un sous-agent

```python
class OrchestratorAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.color_reader = ColorReaderAgent(self.client)
        self.color_transform = ColorTransformAgent(self.client)
        self.rgb_sender = RGBSenderAgent(self.client)

    def _dispatch_tool(self, name: str, inputs: dict) -> str:
        """Traduit un appel d'outil en appel de sous-agent."""
        if name == "run_color_reader":
            return str(self.color_reader.run())
        if name == "run_color_transform":
            return str(self.color_transform.run(**inputs))
        if name == "run_rgb_sender":
            return str(self.rgb_sender.run(**inputs))
        raise ValueError(f"Outil inconnu : {name}")
```

### Définir les outils de l'orchestrateur (qui appellent des sous-agents)

```python
ORCHESTRATOR_TOOLS = [
    {
        "name": "run_color_reader",
        "description": "Lit la couleur d'accentuation Windows actuelle. Retourne {r, g, b}.",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "run_color_transform",
        "description": "Optimise une couleur RGB pour l'affichage LED. Retourne {r, g, b} ajusté.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "minimum": 0, "maximum": 255},
                "g": {"type": "integer", "minimum": 0, "maximum": 255},
                "b": {"type": "integer", "minimum": 0, "maximum": 255}
            },
            "required": ["r", "g", "b"]
        }
    },
    {
        "name": "run_rgb_sender",
        "description": "Envoie une couleur RGB au hardware. Retourne {success, devices_updated}.",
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
]
```

---

## 7. Écrire un bon system prompt d'agent

### Règles

1. **Définir le rôle** en une phrase : "Tu es un agent de X."
2. **Lister les responsabilités** explicitement (ce que l'agent FAIT)
3. **Lister les interdictions** (ce que l'agent NE FAIT PAS — crucial pour les sous-agents)
4. **Définir le comportement d'erreur** : que faire si un outil échoue ?
5. **Définir le format de sortie** si nécessaire

### Template

```
Tu es un agent [nom du rôle].

Responsabilités :
- [Action 1]
- [Action 2]

Interdictions :
- Tu ne fais PAS [X] — c'est la responsabilité de [autre agent].
- Tu ne fais PAS [Y].

En cas d'erreur :
- Si [situation], retourne {"error": "<raison>"}.

Format de sortie :
- Toujours retourner un JSON avec les clés [liste].
```

### Exemple (ColorTransformAgent)

```
Tu es un agent d'optimisation de couleur pour hardware LED.
Tu reçois une couleur RGB brute et decides si elle doit être ajustée.

Règles de transformation :
- Convertis RGB en HSL pour évaluer luminosité et saturation.
- Si luminosité < 0.15 : augmente à 0.15 (les LEDs ne montrent pas les couleurs très sombres).
- Si luminosité > 0.90 : réduis à 0.90 (évite le blanc aveuglant).
- Si saturation < 0.20 et la couleur n'est pas un gris pur : augmente à 0.20.
- Si saturation > 0.95 : réduis à 0.95.
- Sinon : retourne la couleur sans changement.

Utilise l'outil adjust_color exactement une fois.
Retourne toujours {"r": int, "g": int, "b": int}.
```

---

## 8. Modèles disponibles et quand les utiliser

| Modèle | ID | Usage dans ce projet |
|---|---|---|
| Claude Opus 4.7 | `claude-opus-4-7` | Orchestrateur (raisonnement complexe) |
| Claude Sonnet 4.6 | `claude-sonnet-4-6` | Sous-agents standards (bon rapport) |
| Claude Haiku 4.5 | `claude-haiku-4-5-20251001` | Tâches simples, haute fréquence |

**Règle pour ce projet :** Orchestrateur → Sonnet 4.6, Sous-agents → Haiku 4.5 (économique).

---

## 9. Gestion des erreurs d'API

```python
from anthropic import APIConnectionError, RateLimitError, APIStatusError

try:
    response = client.messages.create(...)
except RateLimitError:
    # Attendre et réessayer
    time.sleep(60)
except APIConnectionError:
    # Problème réseau, réessayer avec backoff
    pass
except APIStatusError as e:
    print(f"Erreur API {e.status_code}: {e.message}")
```

---

## 10. Contrôle des coûts

- Toujours définir `max_tokens` (1024 suffit pour des agents ciblés)
- Utiliser Haiku pour les sous-agents simples (10x moins cher que Sonnet)
- Garder les system prompts courts et précis
- Ne pas inclure l'historique complet si non nécessaire (passer seulement le contexte minimal)
- Éviter les boucles infinies : ajouter un compteur `max_iterations = 10`

```python
max_iterations = 10
iteration = 0
while response.stop_reason == "tool_use" and iteration < max_iterations:
    iteration += 1
    # ... boucle agentique
```

---

## 11. Références externes

- Documentation officielle Anthropic : https://docs.anthropic.com/
- Tool use overview : https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview
- Agentic loop : https://docs.anthropic.com/en/docs/build-with-claude/agents-and-agentic-systems/agentic-loop
- SDK Python (PyPI) : `pip install anthropic`
- OpenRGB Python SDK : `pip install openrgb-python`
- OpenRGB protocole : localhost:6742 (TCP)
