import os
import subprocess
from pathlib import Path
import httpx
from .schemas import RepositoryRequest

EXCLUDED = {".git", ".env", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".aws", ".ssh"}


class EngineError(Exception):
    def __init__(self, category: str, message: str, model_calls=None):
        self.category = category
        self.model_calls = model_calls or []
        super().__init__(message)


def safe_path(root: Path, relative: str) -> Path:
    if "\\" in relative or ":" in relative or relative.startswith("/"):
        raise ValueError("Unsafe path")
    path = root / relative
    if ".." in Path(relative).parts or any(p in EXCLUDED for p in Path(relative).parts):
        raise ValueError("Unsafe path")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Path escapes workspace")
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError("Symlinks are unsupported")
    return path


def git(root: Path, *args: str, timeout=60):
    env = {
        k: v
        for k, v in os.environ.items()
        if k in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE"}
    }
    env.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    try:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, *args],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EngineError("REPOSITORY_ACCESS_FAILURE", "Git unavailable or clone timed out") from exc
    if result.returncode:
        raise EngineError(
            "REPOSITORY_ACCESS_FAILURE", "Git request failed; check public repository and reference"
        )
    return result.stdout.strip()


def metadata(request: RepositoryRequest):
    slug = request.url.removeprefix("https://github.com/")
    try:
        with httpx.Client(timeout=15, follow_redirects=False) as client:
            response = client.get(
                f"https://api.github.com/repos/{slug}", headers={"Accept": "application/vnd.github+json"}
            )
            response.raise_for_status()
            data = response.json()
            if data.get("private") or data.get("size", 0) > 50000:
                raise EngineError(
                    "REPOSITORY_UNSUPPORTED", "Private or oversized repository (50 MB metadata limit)"
                )
            branches = client.get(f"https://api.github.com/repos/{slug}/branches", params={"per_page": 30})
            return {
                "name": data["full_name"],
                "default_branch": data["default_branch"],
                "size_kb": data["size"],
                "branches": [b["name"] for b in branches.json()] if branches.is_success else [],
            }
    except httpx.HTTPError as exc:
        raise EngineError(
            "REPOSITORY_ACCESS_FAILURE", "GitHub unavailable, rate limited, or repository not public"
        ) from exc


def checkout(request: RepositoryRequest, destination: Path):
    metadata(request)
    destination.mkdir(parents=True, exist_ok=False)
    git(destination, "init", "--quiet")
    git(destination, "remote", "add", "origin", request.url + ".git")
    git(destination, "fetch", "--depth=1", "--no-tags", "origin", request.ref, timeout=90)
    # Inspect the Git tree before materializing files (including symlinks/submodules).
    tree = git(destination, "ls-tree", "-r", "FETCH_HEAD").splitlines()
    total = 0
    if len(tree) > 5000:
        raise EngineError("REPOSITORY_UNSUPPORTED", "Repository exceeds 5000 files")
    for entry in tree:
        mode, kind, rest = entry.split(" ", 2)
        sha, name = rest.split("\t", 1)
        if mode not in {"100644", "100755"} or name.startswith('"'):
            raise EngineError(
                "REPOSITORY_UNSUPPORTED", "Symlinks, submodules and escaped filenames are unsupported"
            )
        safe_path(destination, name)
        total += int(git(destination, "cat-file", "-s", sha))
        if total > 50_000_000:
            raise EngineError("REPOSITORY_UNSUPPORTED", "Checkout exceeds 50 MB")
    git(destination, "checkout", "--detach", "FETCH_HEAD")
    return git(destination, "rev-parse", "HEAD")
