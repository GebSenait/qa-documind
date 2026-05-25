import difflib
import re
from pathlib import Path
from threading import Lock

from git import Repo
from git.exc import GitCommandError, InvalidGitRepositoryError, NoSuchPathError

from app.models.requirement import (
    RequirementCreateRequest,
    RequirementCreateResponse,
    RequirementHistoryEntry,
    RequirementHistoryResponse,
    RequirementReadResponse,
)

REQUIREMENT_FILE_PATTERN = re.compile(r"^REQ-(\d{3})\.md$")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS_STORAGE_DIR = PROJECT_ROOT / "storage" / "requirements"
requirement_lock = Lock()


def create_requirement(
    requirement: RequirementCreateRequest,
) -> RequirementCreateResponse:
    title = requirement.title.strip()
    description = requirement.description.strip()

    if not title or not description:
        raise ValueError("title and description must not be empty")

    REQUIREMENTS_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    with requirement_lock:
        requirement_id = _generate_requirement_id()
        requirement_path = _get_requirement_path(requirement_id)
        requirement_path.write_text(
            _build_requirement_markdown(
                requirement_id=requirement_id,
                title=title,
                description=description,
            ),
            encoding="utf-8",
        )
        try:
            _commit_generated_file(requirement_path, requirement_id)
        except RuntimeError:
            if requirement_path.exists():
                requirement_path.unlink()
            raise

    return RequirementCreateResponse(requirement_id=requirement_id)


def get_requirement(requirement_id: str) -> RequirementReadResponse:
    normalized_requirement_id = _normalize_requirement_id(requirement_id)
    requirement_path = _get_requirement_path(normalized_requirement_id)
    if not requirement_path.exists():
        raise FileNotFoundError(f"requirement {normalized_requirement_id} was not found")

    return RequirementReadResponse(
        requirement_id=normalized_requirement_id,
        content=requirement_path.read_text(encoding="utf-8"),
    )


def get_requirement_history(requirement_id: str) -> RequirementHistoryResponse:
    normalized_requirement_id = _normalize_requirement_id(requirement_id)
    requirement_path = _get_requirement_path(normalized_requirement_id)
    relative_path = requirement_path.relative_to(PROJECT_ROOT).as_posix()
    repo = _get_repo()
    commits = list(repo.iter_commits(paths=relative_path))

    if not commits:
        if requirement_path.exists():
            raise FileNotFoundError(
                f"requirement {normalized_requirement_id} has no git history yet"
            )
        raise FileNotFoundError(f"requirement {normalized_requirement_id} was not found")

    versions: list[RequirementHistoryEntry] = []
    previous_content = ""

    for index, commit in enumerate(reversed(commits)):
        content = repo.git.show(f"{commit.hexsha}:{relative_path}")
        diff_summary = (
            "Initial version."
            if index == 0
            else compare_requirements(previous_content, content)
        )
        versions.append(
            RequirementHistoryEntry(
                commit_hash=commit.hexsha,
                commit_message=commit.message.strip(),
                committed_at=commit.committed_datetime.isoformat(),
                content=content,
                diff_summary=diff_summary,
            )
        )
        previous_content = content

    return RequirementHistoryResponse(
        requirement_id=normalized_requirement_id,
        versions=versions,
    )


def compare_requirements(old: str, new: str) -> str:
    diff_lines = list(
        difflib.unified_diff(
            old.splitlines(),
            new.splitlines(),
            fromfile="previous",
            tofile="current",
            lineterm="",
        )
    )

    if not diff_lines:
        return "No changes detected."

    added_lines = sum(
        1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")
    )
    removed_lines = sum(
        1 for line in diff_lines if line.startswith("-") and not line.startswith("---")
    )
    diff_body = "\n".join(diff_lines)
    return (
        f"{added_lines} line(s) added, {removed_lines} line(s) removed.\n"
        f"{diff_body}"
    )


def _generate_requirement_id() -> str:
    highest_id = 0

    for requirement_file in REQUIREMENTS_STORAGE_DIR.glob("REQ-*.md"):
        match = REQUIREMENT_FILE_PATTERN.match(requirement_file.name)
        if match:
            highest_id = max(highest_id, int(match.group(1)))

    return f"REQ-{highest_id + 1:03d}"


def _build_requirement_markdown(
    requirement_id: str,
    title: str,
    description: str,
) -> str:
    return (
        f"# {requirement_id}: {title}\n\n"
        "## Description\n\n"
        f"{description}\n"
    )


def _normalize_requirement_id(requirement_id: str) -> str:
    normalized_requirement_id = requirement_id.strip().upper()

    if not REQUIREMENT_FILE_PATTERN.match(f"{normalized_requirement_id}.md"):
        raise ValueError("requirement id must use REQ-001 format")

    return normalized_requirement_id


def _get_requirement_path(requirement_id: str) -> Path:
    return REQUIREMENTS_STORAGE_DIR / f"{requirement_id}.md"


def _commit_generated_file(requirement_path: Path, requirement_id: str) -> None:
    repo = _get_repo()
    relative_path = requirement_path.relative_to(PROJECT_ROOT).as_posix()

    try:
        repo.git.add(relative_path)
        repo.git.commit("-m", f"Add requirement {requirement_id}", "--", relative_path)
    except GitCommandError as error:
        _cleanup_failed_commit(repo, relative_path)
        raise RuntimeError(
            f"failed to create git commit for requirement {requirement_id}"
        ) from error


def _get_repo() -> Repo:
    try:
        return Repo(PROJECT_ROOT)
    except (InvalidGitRepositoryError, NoSuchPathError) as error:
        raise RuntimeError("git integration requires a valid git repository") from error


def _cleanup_failed_commit(repo: Repo, relative_path: str) -> None:
    try:
        if repo.head.is_valid():
            repo.git.restore("--staged", relative_path)
        else:
            repo.git.rm("--cached", "--ignore-unmatch", relative_path)
    except GitCommandError:
        pass
