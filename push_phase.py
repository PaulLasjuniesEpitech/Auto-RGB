"""Agent de publication git par phase.

Workflow :
  1. Vérifie que les fichiers sensibles ne sont pas exposés
  2. Lance les tests
  3. Crée une branche feat/<phase>
  4. Commit + push sur cette branche
  5. Affiche les instructions pour créer la PR

Usage :
    python3 push_phase.py phase-2
    python3 push_phase.py phase-2 "description optionnelle"
"""
import sys
import subprocess
import os

ROOT = os.path.dirname(os.path.abspath(__file__))

# Fichiers qui ne doivent JAMAIS être committés
SENSITIVE_PATTERNS = [
    ".env",
    ".pem", ".key",
    "secret", "credential", "password", "token", "api_key",
]

# Extensions/noms toujours suspects dans un diff
SENSITIVE_CONTENT_MARKERS = [
    "sk-ant-",       # clé Anthropic
    "ANTHROPIC_API_KEY=sk-",
    "-----BEGIN",    # clé privée
]


def run(cmd: list[str]) -> tuple[int, str]:
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return result.returncode, result.stdout + result.stderr


def step(n: int, total: int, label: str):
    print(f"\n{'─' * 52}")
    print(f"  [{n}/{total}] {label}")
    print(f"{'─' * 52}")


def abort(reason: str):
    print(f"\n✗  ABANDON — {reason}\n")
    sys.exit(1)


# ── Vérifications de sécurité ──────────────────────────────────────────────

def check_gitignore_coverage():
    """Vérifie que .env et autres fichiers sensibles sont bien ignorés."""
    step(1, 6, "Vérification gitignore")
    issues = []

    # Vérifie que .env est ignoré
    code, out = run(["git", "check-ignore", "-q", ".env"])
    if code != 0:
        issues.append(".env n'est PAS dans .gitignore — risque d'exposition de la clé API")

    # Cherche des fichiers non-ignorés dont le nom est suspect
    _, status = run(["git", "status", "--porcelain"])
    for line in status.splitlines():
        filename = line[3:].strip().lower()
        for pattern in SENSITIVE_PATTERNS:
            if pattern in filename and not filename.endswith(".example"):
                issues.append(f"Fichier suspect détecté : {line[3:].strip()}")

    if issues:
        print("⚠️  Problèmes de sécurité détectés :")
        for issue in issues:
            print(f"   ✗ {issue}")
        abort("Corrige le .gitignore avant de continuer.")

    print("✓  Aucun fichier sensible exposé")


def check_staged_content():
    """Vérifie que les lignes ajoutées ne contiennent pas de vrais secrets."""
    import re
    _, diff = run(["git", "diff", "--cached"])
    if not diff:
        _, diff = run(["git", "diff", "HEAD"])

    # Patterns qui ressemblent à de vrais secrets (pas juste les mots-clés)
    secret_patterns = [
        re.compile(r'sk-ant-[a-zA-Z0-9_\-]{20,}'),   # vraie clé Anthropic
        re.compile(r'ANTHROPIC_API_KEY\s*=\s*sk-ant-'), # assignation réelle
        re.compile(r'-----BEGIN (RSA|EC|PRIVATE) KEY'),  # clé privée réelle
    ]

    found = []
    for line in diff.splitlines():
        # Seulement les lignes ajoutées (pas les en-têtes ni les suppressions)
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for pattern in secret_patterns:
            if pattern.search(line):
                found.append(line.strip())

    if found:
        print("⚠️  Secret détecté dans les lignes ajoutées :")
        for line in found:
            print(f"   {line[:80]}")
        abort("Retire les secrets du code avant de committer.")


# ── Helpers git ────────────────────────────────────────────────────────────

def current_branch() -> str:
    _, out = run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    return out.strip()


def branch_exists(branch: str) -> bool:
    code, _ = run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"])
    return code == 0


def generate_commit_message(phase: str, context: str, changed_files: list[str]) -> str:
    has_tests = any("test" in f for f in changed_files)
    has_src   = any(f.startswith("src/") for f in changed_files)
    has_docs  = any(f.endswith(".md") or "docs/" in f or "notes/" in f for f in changed_files)
    has_cfg   = any(f in ("requirements.txt", ".gitignore", "src/config.py", ".env.example") for f in changed_files)

    if context:
        summary = context[:60]
    elif has_src and has_tests:
        summary = f"implement {phase} with tests"
    elif has_tests:
        summary = f"add tests for {phase}"
    elif has_src:
        summary = f"implement {phase}"
    elif has_docs:
        summary = f"add documentation for {phase}"
    elif has_cfg:
        summary = "setup project configuration"
    else:
        summary = f"complete {phase}"

    if has_src or (has_src and has_tests):
        prefix = "feat"
    elif has_tests and not has_src:
        prefix = "test"
    elif has_docs and not has_src:
        prefix = "docs"
    elif has_cfg and not has_src:
        prefix = "chore"
    else:
        prefix = "feat"

    title = f"{prefix}({phase}): {summary}"
    body = "Files changed:\n" + "\n".join(f"  - {f}" for f in sorted(changed_files)[:15])
    if len(changed_files) > 15:
        body += f"\n  ... and {len(changed_files) - 15} more"

    return title + "\n\n" + body


# ── Pipeline principal ─────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : python3 push_phase.py <phase> [description]")
        print("Exemple : python3 push_phase.py phase-2")
        sys.exit(1)

    phase   = sys.argv[1]
    context = sys.argv[2] if len(sys.argv) > 2 else ""
    branch  = f"feat/{phase}"

    print(f"\n🚀  GitPushAgent — {phase}  →  branche : {branch}")

    # 1. Sécurité gitignore
    check_gitignore_coverage()

    # 2. Tests
    step(2, 6, "Tests")
    code, output = run(["python3", "-m", "pytest", "tests/", "-v", "--tb=short"])
    print(output)
    if code != 0:
        abort("Les tests échouent. Corrige-les avant de pusher.")
    print("✓  Tous les tests passent")

    # 3. Statut — y a-t-il quelque chose à committer ?
    step(3, 6, "Changements détectés")
    _, status = run(["git", "status", "--porcelain"])
    if not status.strip():
        print("Aucun changement à committer.")
        sys.exit(0)
    print(status)
    changed_files = [line[3:].strip() for line in status.strip().splitlines()]

    # 4. Création / bascule sur la branche de feature
    step(4, 6, f"Branche  {branch}")
    base = current_branch()

    if branch_exists(branch):
        # La branche existe déjà — on y bascule
        run(["git", "checkout", branch])
        print(f"✓  Basculé sur la branche existante {branch}")
    else:
        # Nouvelle branche depuis main
        if base != "main":
            run(["git", "checkout", "main"])
        code, out = run(["git", "checkout", "-b", branch])
        if code != 0:
            abort(f"Impossible de créer la branche : {out}")
        print(f"✓  Branche {branch} créée depuis main")

    # 5. Commit
    step(5, 6, "Commit")
    check_staged_content()
    message = generate_commit_message(phase, context, changed_files)
    print(f"Message :\n  {message.splitlines()[0]}")

    run(["git", "add", "."])
    code, out = run(["git", "commit", "-m", message])
    print(out)
    if code != 0:
        abort(f"Échec du commit : {out}")
    print("✓  Commit créé")

    # 6. Push
    step(6, 6, f"Push  origin/{branch}")
    code, out = run(["git", "push", "origin", branch])
    print(out)
    if code != 0:
        abort(f"Échec du push : {out}")

    # Résumé et instructions PR
    _, remote_url = run(["git", "remote", "get-url", "origin"])
    repo_url = remote_url.strip().replace("git@github.com:", "https://github.com/").removesuffix(".git")
    pr_url   = f"{repo_url}/compare/main...{branch}?expand=1"

    print(f"""
{'═' * 52}
  ✓  Phase {phase} publiée sur origin/{branch}
{'═' * 52}

  Crée la Pull Request ici :
  {pr_url}

  Ou via GitHub CLI :
  gh pr create --base main --head {branch} \\
    --title "feat({phase}): {context or phase}" \\
    --body "Phase {phase} terminée."
{'═' * 52}
""")
