"""Script de publication git par phase — sans API Anthropic.

Usage :
    python3 push_phase.py phase-1
    python3 push_phase.py phase-1 "description optionnelle"
"""
import sys
import subprocess
import os

ROOT = os.path.dirname(os.path.abspath(__file__))


def run(cmd: list[str]) -> tuple[int, str]:
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return result.returncode, result.stdout + result.stderr


def step(label: str):
    print(f"\n{'─' * 50}")
    print(f"  {label}")
    print(f"{'─' * 50}")


def abort(reason: str):
    print(f"\n✗ ABANDON : {reason}")
    sys.exit(1)


def generate_commit_message(phase: str, context: str, changed_files: list[str]) -> str:
    """Génère un message Conventional Commits depuis les fichiers modifiés."""
    has_tests = any("test" in f for f in changed_files)
    has_src = any(f.startswith("src/") for f in changed_files)
    has_docs = any(f.startswith("docs/") or f.startswith("notes/") or f.endswith(".md") for f in changed_files)
    has_config = any(f in (".env.example", "requirements.txt", ".gitignore", "src/config.py") for f in changed_files)

    if context:
        summary = context[:60]
    elif has_src and has_tests:
        summary = f"add code and tests for {phase}"
    elif has_tests:
        summary = f"add tests for {phase}"
    elif has_src:
        summary = f"implement {phase}"
    elif has_docs:
        summary = f"add documentation for {phase}"
    elif has_config:
        summary = f"setup project structure"
    else:
        summary = f"complete {phase}"

    if has_src and has_tests:
        prefix = "feat"
    elif has_tests:
        prefix = "test"
    elif has_docs and not has_src:
        prefix = "docs"
    elif has_config and not has_src:
        prefix = "chore"
    else:
        prefix = "feat"

    title = f"{prefix}({phase}): {summary}"

    body_lines = ["Files changed:"]
    for f in sorted(changed_files)[:15]:
        body_lines.append(f"  - {f}")
    if len(changed_files) > 15:
        body_lines.append(f"  ... and {len(changed_files) - 15} more")

    return title + "\n\n" + "\n".join(body_lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : python3 push_phase.py <phase> [description]")
        print("Exemple : python3 push_phase.py phase-1")
        sys.exit(1)

    phase = sys.argv[1]
    context = sys.argv[2] if len(sys.argv) > 2 else ""

    print(f"\n🚀 GitPushAgent — {phase}")

    # 1. Tests
    step("1/5 — Lancement des tests")
    code, output = run(["python3", "-m", "pytest", "tests/", "-v", "--tb=short"])
    print(output)
    if code != 0:
        abort("Les tests échouent. Corrige-les avant de pusher.")
    print("✓ Tous les tests passent")

    # 2. Statut git
    step("2/5 — Statut git")
    _, status = run(["git", "status", "--porcelain"])
    if not status.strip():
        print("Aucun changement à committer.")
        sys.exit(0)
    print(status)

    changed_files = [line[3:].strip() for line in status.strip().splitlines() if line.strip()]

    # 3. Message de commit
    step("3/5 — Génération du message de commit")
    message = generate_commit_message(phase, context, changed_files)
    print(f"\n{message}")

    # 4. Stage + commit
    step("4/5 — Commit")
    run(["git", "add", "."])
    code, output = run(["git", "commit", "-m", message])
    print(output)
    if code != 0:
        abort(f"Échec du commit : {output}")
    print("✓ Commit créé")

    # 5. Push
    step("5/5 — Push")
    _, branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    branch = branch.strip()
    code, output = run(["git", "push", "origin", branch])
    print(output)
    if code != 0:
        abort(f"Échec du push : {output}")

    print(f"\n✓ Phase {phase} publiée sur origin/{branch}")
