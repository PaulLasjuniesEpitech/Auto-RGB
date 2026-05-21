import subprocess


def run_tests() -> dict:
    """Lance pytest et retourne le résultat."""
    result = subprocess.run(
        ["python3", "-m", "pytest", "tests/", "-v", "--tb=short"],
        capture_output=True,
        text=True,
        cwd=_project_root()
    )
    return {
        "success": result.returncode == 0,
        "output": result.stdout + result.stderr
    }


def get_git_status() -> dict:
    """Retourne les fichiers modifiés/non-trackés."""
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True, text=True, cwd=_project_root()
    )
    return {"output": result.stdout.strip()}


def get_git_diff() -> dict:
    """Retourne le diff complet des changements non stagés."""
    result = subprocess.run(
        ["git", "diff", "HEAD"],
        capture_output=True, text=True, cwd=_project_root()
    )
    # Tronqué à 4000 chars pour ne pas exploser le contexte Claude
    diff = result.stdout[:4000]
    if len(result.stdout) > 4000:
        diff += "\n... (diff tronqué)"
    return {"diff": diff}


def stage_all() -> dict:
    """Stage tous les fichiers modifiés et non-trackés."""
    result = subprocess.run(
        ["git", "add", "."],
        capture_output=True, text=True, cwd=_project_root()
    )
    return {"success": result.returncode == 0, "output": result.stderr}


def create_commit(message: str) -> dict:
    """Crée un commit avec le message fourni."""
    result = subprocess.run(
        ["git", "commit", "-m", message],
        capture_output=True, text=True, cwd=_project_root()
    )
    return {
        "success": result.returncode == 0,
        "output": result.stdout + result.stderr
    }


def push_to_remote() -> dict:
    """Push la branche courante vers origin."""
    # Récupère le nom de la branche courante
    branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True, cwd=_project_root()
    ).stdout.strip()

    result = subprocess.run(
        ["git", "push", "origin", branch],
        capture_output=True, text=True, cwd=_project_root()
    )
    return {
        "success": result.returncode == 0,
        "branch": branch,
        "output": result.stdout + result.stderr
    }


def _project_root() -> str:
    import os
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
