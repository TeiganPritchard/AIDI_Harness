---
name: assignment-review
description: Review the AIDI 1100 harness documents, check an assignment against its brief, or verify an A3, A4, or A5 handoff before submission.
---

# Assignment review

1. Find the assignment in [CONTEXT.md](../../../CONTEXT.md) and read its Validate section, notes, and linked course brief. Use the [Validate phase](../../../workflows/04_validate/CONTEXT.md) to check the evidence and [PROJECT.md](../../../PROJECT.md) to find the next action.
2. Run `python tools/check_harness.py` for routing, skills, and local links. For a delivery review, check the evidence listed in the selected workflow. Read the saved A4 holdout result when reviewing that evaluation and use development data for any experiment rerun.
3. Report the check you ran, what it showed, and any remaining action. Mark unchecked items as pending. For publication status, inspect the relevant Git branch or GitHub ref. Ask the student about a choice still needed for the submission.
4. When asked to update docs, correct verified errors in the file that owns them, and update the handoff links and next action in `PROJECT.md`.
