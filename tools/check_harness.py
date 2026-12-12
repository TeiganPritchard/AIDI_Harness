"""Check the AIDI harness routes, skills and local Markdown links."""

import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
ROUTES = {f"workflows/A{number}.md" for number in (3, 4, 5)}
PHASE_DIRECTORIES = ("01_understand", "02_design", "03_build", "04_validate", "07_learn")
PHASE_LINKS = {f"{name}/CONTEXT.md" for name in PHASE_DIRECTORIES}
PHASES = {f"workflows/{link}" for link in PHASE_LINKS}
PHASE_HEADINGS = {name.split("_", 1)[1] for name in PHASE_DIRECTORIES}
WORKFLOW_INDEX = "workflows/CONTEXT.md"
SKILL_NAMES = (
    "assignment-decision", "assignment-review", "domain-modeling", "grill-with-docs",
    "human-call", "handoff", "ketchup",
)
SKILLS = {f".agents/skills/{name}/SKILL.md" for name in SKILL_NAMES}
CORE = {"AGENTS.md", "CONTEXT.md", "PROJECT.md", "GLOSSARY.md", "README.md", WORKFLOW_INDEX, *ROUTES, *PHASES, *SKILLS}
LINK = re.compile(r"\[[^\[\]\n]+\]\(([^()\n]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)(?:\s+#+)?$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def markdown_lines(text: str):
    fence = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
        elif fence is None:
            yield number, line


def markdown_anchors(text: str) -> set[str]:
    counts: Counter[str] = Counter()
    anchors = set()
    for _, line in markdown_lines(text):
        match = HEADING.match(line)
        if match:
            heading = re.sub(r"[^\w\s-]", "", match.group(1).strip().lower())
            slug = heading.replace(" ", "-")
            suffix = counts[slug]
            anchors.add(f"{slug}-{suffix}" if suffix else slug)
            counts[slug] += 1
    return anchors


def check(root: Path) -> tuple[list[str], int]:
    root = root.resolve()
    failures = [f"Missing harness file {name}" for name in sorted(CORE) if not (root / name).is_file()]
    if failures:
        return failures, 0

    documents = {root / name for name in CORE}
    documents.update(root.glob("A[345].md"))
    documents.update((root / "references").glob("*.md"))
    documents.update((root / ".agents" / "skills").glob("*/SKILL.md"))
    text = {path: path.read_text(encoding="utf-8-sig") for path in sorted(documents)}

    if "CONTEXT.md" not in LINK.findall(text[root / "AGENTS.md"]):
        failures.append("AGENTS.md should link to the CONTEXT.md route map.")
    linked_routes = set(LINK.findall(text[root / "CONTEXT.md"]))
    for name in sorted((ROUTES | SKILLS | {WORKFLOW_INDEX}) - linked_routes):
        failures.append(f"CONTEXT.md is missing the route to {name}.")

    phase_links = set(LINK.findall(text[root / WORKFLOW_INDEX]))
    for name in sorted(PHASE_LINKS - phase_links):
        failures.append(f"{WORKFLOW_INDEX} is missing the phase link to {name}.")
    for route in sorted(ROUTES):
        missing = PHASE_HEADINGS - markdown_anchors(text[root / route])
        if missing:
            failures.append(f"{route} is missing phase headings: {', '.join(sorted(missing))}.")

    project_lines = text[root / "PROJECT.md"].splitlines()
    for label, targets in (("Active assignment", ROUTES), ("Active phase", PHASES)):
        line = next((line for line in project_lines if line.startswith(f"**{label}**")), "")
        if len(targets.intersection(LINK.findall(line))) != 1:
            failures.append(f"PROJECT.md should have one valid link in its {label} entry.")

    anchors = {}
    for path, content in text.items():
        if path.name == "SKILL.md":
            frontmatter = content.split("---", maxsplit=2)
            expected = f"name: {path.parent.name}"
            if len(frontmatter) != 3 or frontmatter[0] or expected not in frontmatter[1].splitlines():
                failures.append(f"{path.relative_to(root)} should declare {expected} in YAML frontmatter.")
            elif not re.search(r"^description:[ \t]+\S", frontmatter[1], re.MULTILINE):
                failures.append(f"{path.relative_to(root)} should have a skill description.")

        for number, line in markdown_lines(content):
            for link in LINK.findall(line):
                url = urlsplit(link.strip().strip("<>"))
                if url.scheme or url.netloc:
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path
                location = f"{path.relative_to(root)}:{number}"
                if not target.is_relative_to(root) or not target.exists():
                    failures.append(f"{location} has an unresolved repository link to {link}.")
                elif url.fragment and target.suffix.lower() == ".md":
                    if target not in anchors:
                        anchors[target] = markdown_anchors(target.read_text(encoding="utf-8-sig"))
                    if unquote(url.fragment) not in anchors[target]:
                        failures.append(f"{location} has an unresolved heading link to {link}.")

    return failures, len(text)


def main() -> int:
    failures, checked = check(ROOT)
    if failures:
        print("Harness check failed.")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"Harness check passed for {len(ROUTES)} assignment routes, {len(PHASES)} phases, {len(SKILLS)} project skills, and {checked} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
