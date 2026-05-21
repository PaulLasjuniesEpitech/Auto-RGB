import anthropic
from src import config
from src.tools.git_tools import (
    run_tests, get_git_status, get_git_diff,
    stage_all, create_commit, push_to_remote
)

SYSTEM_PROMPT = """Tu es un agent Git. Ton rôle est de valider et publier le travail d'une phase du projet Auto-RGB.

Procédure obligatoire (dans cet ordre) :
1. Lance les tests avec run_tests. Si des tests échouent, arrête-toi et retourne une erreur claire.
2. Consulte le statut git avec get_git_status pour voir ce qui a changé.
3. Consulte le diff avec get_git_diff pour comprendre les changements en détail.
4. Stage tous les fichiers avec stage_all.
5. Génère un message de commit au format Conventional Commits :
   - feat(phase-N): pour du nouveau code fonctionnel
   - test(phase-N): pour des tests uniquement
   - fix(phase-N): pour une correction de bug
   - docs(phase-N): pour de la documentation
   - refactor(phase-N): pour du refactoring
   Le titre doit être < 72 caractères. Ajoute un body si nécessaire.
6. Crée le commit avec create_commit.
7. Push avec push_to_remote.

Retourne un résumé : tests passés, fichiers committés, message de commit utilisé, succès du push."""

GIT_TOOLS = [
    {
        "name": "run_tests",
        "description": "Lance pytest sur le dossier tests/ et retourne les résultats.",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "get_git_status",
        "description": "Retourne la liste des fichiers modifiés/ajoutés/supprimés (git status --porcelain).",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "get_git_diff",
        "description": "Retourne le diff complet des changements pour comprendre ce qui a été modifié.",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "stage_all",
        "description": "Stage tous les fichiers modifiés et non-trackés (git add .).",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "create_commit",
        "description": "Crée un commit git avec le message fourni.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Message de commit au format Conventional Commits (ex: feat(phase-1): add ColorReaderAgent)"
                }
            },
            "required": ["message"]
        }
    },
    {
        "name": "push_to_remote",
        "description": "Push la branche courante vers origin.",
        "input_schema": {"type": "object", "properties": {}, "required": []}
    }
]


class GitPushAgent:
    def __init__(self, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()

    def run(self, phase: str, context: str = "") -> dict:
        """Lance le pipeline git pour une phase donnée.

        Args:
            phase: Identifiant de la phase (ex: "phase-1", "phase-2")
            context: Description optionnelle du travail effectué
        """
        user_message = f"Phase terminée : {phase}."
        if context:
            user_message += f" Contexte : {context}"
        user_message += " Lance la procédure de validation et publication Git."

        messages = [{"role": "user", "content": user_message}]

        iteration = 0
        response = self.client.messages.create(
            model=config.MODEL_ORCHESTRATOR,
            max_tokens=config.MAX_TOKENS,
            system=SYSTEM_PROMPT,
            tools=GIT_TOOLS,
            messages=messages
        )

        while response.stop_reason == "tool_use" and iteration < config.MAX_ITERATIONS:
            iteration += 1
            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    result = self._dispatch(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result)
                    })

            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})

            response = self.client.messages.create(
                model=config.MODEL_ORCHESTRATOR,
                max_tokens=config.MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=GIT_TOOLS,
                messages=messages
            )

        final_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                final_text = block.text
                break

        return {"status": "ok", "summary": final_text}

    def _dispatch(self, name: str, inputs: dict) -> dict:
        dispatch_map = {
            "run_tests": lambda _: run_tests(),
            "get_git_status": lambda _: get_git_status(),
            "get_git_diff": lambda _: get_git_diff(),
            "stage_all": lambda _: stage_all(),
            "create_commit": lambda i: create_commit(i["message"]),
            "push_to_remote": lambda _: push_to_remote(),
        }
        handler = dispatch_map.get(name)
        if handler is None:
            return {"error": f"Outil inconnu : {name}"}
        return handler(inputs)
