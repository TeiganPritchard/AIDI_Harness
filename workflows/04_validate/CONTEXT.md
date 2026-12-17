# Validate

**Read** · The selected guide's Validate section, the spec's acceptance checks, and the actual results. Use [assignment-review](../../.agents/skills/assignment-review/SKILL.md) for a submission or handoff review.

**Do**

- Run the checks that cover the changed behavior and capture observed results in the assignment write-up or its linked artifacts.
- Compare the required submission items with what exists. If asked about publishing, confirm the result against the actual GitHub branch and follow the student's authorization.
- Report any result that still needs evidence or a student decision. Update the next action in [PROJECT.md](../../PROJECT.md).

**Check** · The assignment write-up points to the evidence for the required checks. Any remaining action is specific enough to resume.

## Verification record

Keep a compact record in the owning assignment section or linked artifact. Group checks that share the same environment and revision.

- **Criterion and candidate:** the behavior checked, base and candidate Git revisions for a diff review, and any uncommitted changes included. A commit hash alone does not identify a modified working tree; identify its changed files or saved diff.
- **Environment and inputs:** the command, runtime or container identity, relevant dependency versions, and data/model/config identities. Use checksums or versioned artifact links where they affect reproduction.
- **Observed result:** what the command actually returned and how it meets the criterion. Distinguish newly executed checks from previously saved evidence.
- **Limits:** failures, skipped checks, fixture limitations, and differences from the target environment. Leave unavailable proof pending.

Before reusing evidence after edits, compare the candidate and inputs with what was tested and repeat only affected checks. Documentation-only changes need harness checks and relevant navigation review, not model retraining or another holdout score.

Adapted from the ICM template's [Validate stage](https://github.com/bipin-a/icm-software-workspace-template/blob/main/workflows/04_validate/CONTEXT.md).
