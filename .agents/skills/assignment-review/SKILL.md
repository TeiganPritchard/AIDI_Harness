---
name: assignment-review
description: Review the AIDI 1100 harness documents, check an assignment against its brief, or verify an assembled A5 prediction path or assignment handoff before submission.
---

# Assignment review

1. Find the assignment in [CONTEXT.md](../../../CONTEXT.md) and read its Validate section, notes, and linked course brief. Use the [Validate phase](../../../workflows/04_validate/CONTEXT.md) to check the evidence and [PROJECT.md](../../../PROJECT.md) to find the next action.
2. Run `python tools/check_harness.py` for routing, skills, and local links. For a delivery review, check the evidence listed in the selected workflow. Read the saved A4 holdout result when reviewing that evaluation and use development data for any experiment rerun.
3. For an A5 integration review, follow the complete path described below. For harness routing changes, use the [walk test](../../../A3.md#walk-test); structural checks alone do not prove navigation.
4. Report findings with the affected file or boundary, observed behavior, expected consequence, and evidence. A clean review states its coverage and omissions. Record checks using the [verification record](../../../workflows/04_validate/CONTEXT.md#verification-record). Mark unchecked items as pending. For publication status, inspect the relevant Git branch or GitHub ref. Review does not authorize publication.
5. When asked to update docs, correct verified errors in the file that owns them, and update the handoff links and next action in `PROJECT.md`.

## A5 integration review

Review the complete candidate diff and affected behavior against the `A5.md` contract and [A4 handoff](../../../A4.md#part-5--handoff-to-a5). Follow address and date validation through lot lookup, imported data, the shared feature module, fitted preprocessing and model, explanation, and API serialization. Component test results do not establish that these boundaries agree.

- Send a request resolving to the saved A4 lot and date through the Dockerized API. Compare its ordered features, class, probability, and explanation with the saved artifacts using the agreed tolerances. Internal features may be inspected in a test; this does not require exposing them in the public response.
- Exercise no match, multiple matches, and invalid dates against the documented responses. Check that the proposed date reaches the feature module unchanged and the response identifies the model and data versions used.
- Verify bad-record rejection and repeated import through storage and lookup. Check that an import cannot silently change the lot selected by the saved example or duplicate its lookup result.
- Verify explanations use the fitted model and fixed development reference. Preserve the one-time holdout evaluation; use saved artifacts and development fixtures for this review.

Report any missing A2 app, container, data, or contract as a coverage gap. Do not invent responses or mark an unavailable path as verified.

Adapted from the ICM template's [integration review](https://github.com/bipin-a/icm-software-workspace-template/blob/main/.agents/skills/integration-review/SKILL.md).
