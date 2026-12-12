"""Identify the source tree containing the runner, independent of the caller's directory."""
from pathlib import Path
import subprocess


def source_state(*, simulated):
    root = Path(__file__).resolve().parents[3]

    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=root, text=True, stderr=subprocess.PIPE
        ).strip()

    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
            raise ValueError("source directory is inside an unrelated checkout")
        git("ls-files", "--error-unmatch", str(Path(__file__).resolve().relative_to(root)))
        revision = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        if simulated:
            # PlannedRun uses a 40-character field. The null object ID is
            # reserved for simulated runs without a Git checkout.
            return "0" * 40, None
        raise ValueError("measurements require a Git checkout of the runner") from error
    if dirty and not simulated:
        raise ValueError("measurements require a clean checkout of the runner")
    return revision, dirty
