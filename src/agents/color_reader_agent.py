import anthropic
from src.tools.windows_color import get_accent_color
from src.tools.definitions import GET_ACCENT_COLOR_TOOL
from src import config

SYSTEM_PROMPT = """Tu es un agent de lecture de couleur.
Ton seul rôle est de lire la couleur d'accentuation Windows via l'outil get_windows_accent_color.
Retourne le résultat tel quel : {"r": int, "g": int, "b": int}.
Ne transforme pas la couleur. Ne fais aucune autre opération.
En cas d'échec de l'outil, retourne {"error": "<raison>"}."""


class ColorReaderAgent:
    def __init__(self, client: anthropic.Anthropic):
        self.client = client

    def run(self) -> dict:
        messages = [{"role": "user", "content": "Lis la couleur d'accentuation Windows actuelle."}]

        response = self.client.messages.create(
            model=config.MODEL_SUBAGENT,
            max_tokens=config.MAX_TOKENS,
            system=SYSTEM_PROMPT,
            tools=[GET_ACCENT_COLOR_TOOL],
            messages=messages
        )

        # Boucle agentique : traite les appels d'outils jusqu'à end_turn
        while response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = self._execute_tool(block.name)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result)
                    })

            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})

            response = self.client.messages.create(
                model=config.MODEL_SUBAGENT,
                max_tokens=config.MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=[GET_ACCENT_COLOR_TOOL],
                messages=messages
            )

        # Extraire le résultat du dernier message
        for block in response.content:
            if hasattr(block, "text"):
                import json
                import re
                match = re.search(r'\{.*\}', block.text, re.DOTALL)
                if match:
                    try:
                        return json.loads(match.group())
                    except json.JSONDecodeError:
                        pass

        return {"error": "Impossible d'extraire la couleur de la réponse de l'agent"}

    def _execute_tool(self, name: str) -> dict:
        if name == "get_windows_accent_color":
            try:
                r, g, b = get_accent_color()
                return {"r": r, "g": g, "b": b}
            except RuntimeError as e:
                return {"error": str(e)}
        return {"error": f"Outil inconnu : {name}"}
