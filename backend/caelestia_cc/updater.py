"""Git versioning and auto-update engine for Caelestia ControlCenter."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import get_version
from .constants import REPO_URL


def _run_git(repo_root: Path, *args: str, timeout: float = 20.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def get_git_info(repo_root: Path) -> dict[str, Any]:
    """Return local Git metadata (version, commit hash, branch, remote URL, dirty flag)."""
    version = get_version()
    if not (repo_root / ".git").exists():
        return {
            "version": version,
            "is_git_repo": False,
            "branch": "main",
            "commit": "unknown",
            "remote_url": REPO_URL,
            "dirty": False,
        }

    branch_p = _run_git(repo_root, "rev-parse", "--abbrev-ref", "HEAD")
    commit_p = _run_git(repo_root, "rev-parse", "--short", "HEAD")
    remote_p = _run_git(repo_root, "remote", "get-url", "origin")
    status_p = _run_git(repo_root, "status", "--porcelain")

    return {
        "version": version,
        "is_git_repo": True,
        "branch": branch_p.stdout.strip() if branch_p.returncode == 0 else "main",
        "commit": commit_p.stdout.strip() if commit_p.returncode == 0 else "uncommitted",
        "remote_url": remote_p.stdout.strip() if remote_p.returncode == 0 else REPO_URL,
        "dirty": bool(status_p.stdout.strip()) if status_p.returncode == 0 else False,
    }


def check_update(repo_root: Path, remote: str = "origin") -> dict[str, Any]:
    """Fetch from Git remote and report whether updates are available + commit changelog."""
    info = get_git_info(repo_root)
    if not info["is_git_repo"]:
        return {"ok": False, "error": "Not a git repository", **info}

    branch = info["branch"]
    fetch_p = _run_git(repo_root, "fetch", remote, branch, "--tags", timeout=25.0)
    if fetch_p.returncode != 0:
        err = (fetch_p.stderr or fetch_p.stdout).strip() or "git fetch failed"
        return {"ok": False, "error": err, "update_available": False, "behind": 0, "changelog": [], **info}

    remote_ref = f"{remote}/{branch}"
    verify_p = _run_git(repo_root, "rev-parse", "--verify", remote_ref)
    if verify_p.returncode != 0:
        return {
            "ok": True,
            "update_available": False,
            "behind": 0,
            "changelog": [],
            "remote_version": info["version"],
            "note": f"Remote branch {remote_ref} not pushed yet",
            **info,
        }

    count_p = _run_git(repo_root, "rev-list", "--count", f"HEAD..{remote_ref}")
    behind = int(count_p.stdout.strip()) if count_p.returncode == 0 and count_p.stdout.strip().isdigit() else 0

    changelog: list[dict[str, str]] = []
    if behind > 0:
        log_p = _run_git(repo_root, "log", f"HEAD..{remote_ref}", "--pretty=format:%h|%cs|%s", "-n", "15")
        if log_p.returncode == 0:
            for line in log_p.stdout.splitlines():
                parts = line.split("|", 2)
                if len(parts) == 3:
                    changelog.append({"hash": parts[0], "date": parts[1], "subject": parts[2]})

    ver_p = _run_git(repo_root, "show", f"{remote_ref}:VERSION")
    remote_version = ver_p.stdout.strip() if ver_p.returncode == 0 and ver_p.stdout.strip() else info["version"]

    return {
        "ok": True,
        "update_available": behind > 0,
        "behind": behind,
        "remote_version": remote_version,
        "changelog": changelog,
        **info,
    }


def apply_update(repo_root: Path, remote: str = "origin") -> dict[str, Any]:
    """Pull fast-forward updates from Git remote and attempt daemon restart if active."""
    check = check_update(repo_root, remote=remote)
    if not check.get("ok"):
        return check
    if not check.get("update_available"):
        return {"ok": True, "updated": False, "message": "Already up to date", **check}

    branch = check["branch"]
    stashed = False
    if check.get("dirty"):
        st = _run_git(repo_root, "stash", "push", "-u", "-m", "caelestia-cc-auto-update")
        stashed = st.returncode == 0

    pull_p = _run_git(repo_root, "pull", "--ff-only", remote, branch, timeout=30.0)
    if pull_p.returncode != 0:
        if stashed:
            _run_git(repo_root, "stash", "pop")
        return {
            "ok": False,
            "updated": False,
            "error": (pull_p.stderr or pull_p.stdout).strip() or "git pull --ff-only failed",
        }

    if stashed:
        _run_git(repo_root, "stash", "pop")

    new_version = (repo_root / "VERSION").read_text(encoding="utf-8").strip() if (repo_root / "VERSION").is_file() else check["version"]
    new_commit_p = _run_git(repo_root, "rev-parse", "--short", "HEAD")
    new_commit = new_commit_p.stdout.strip() if new_commit_p.returncode == 0 else check["commit"]

    # Try restarting daemon non-interactively if sudoers/polkit allows, otherwise notify user
    daemon_restarted = False
    systemctl = shutil.which("systemctl")
    if systemctl:
        active = subprocess.run(
            [systemctl, "is-active", "--quiet", "caelestia-controlcenterd.service"],
            check=False,
        )
        if active.returncode == 0:
            res = subprocess.run(
                ["sudo", "-n", systemctl, "restart", "caelestia-controlcenterd.service"],
                capture_output=True,
                check=False,
            )
            daemon_restarted = res.returncode == 0

    return {
        "ok": True,
        "updated": True,
        "version": new_version,
        "commit": new_commit,
        "daemon_restarted": daemon_restarted,
        "message": f"Updated to v{new_version} ({new_commit})",
    }
