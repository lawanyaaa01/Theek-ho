# Working on this code

**Names say what a thing is.** `user_count`, not `uc`. Boring beats clever.

**Nothing left over.** No unused variables, no commented-out code. `ruff` and `eslint` fail the check if they find any.

**Comments say why,** not what.

## Review comments

Use one formula: **what you noticed + why it matters + a suggestion.**

> `create_visit` accepts a date in the past. The person would never get a reminder and would not know why. Reject it in `VisitIn` with a clear message.

## Before you push

```bash
cd backend  && ruff check . && ruff format . && pytest
cd frontend && npm run lint && npm run typecheck && npm run build
```

## Roles

A new endpoint names one permission from `permissions.py`. If it is about a patient, use `allow_for_patient`, which also checks the link.

## Rules for medical content

- Every entry in `catalog.json` needs a source link you have opened and read.
- Every ingredient of a recipe in `recipes.json` must be in its `ingredients` list, because allergies are checked against that list.
- Never let AI write or change a caution.
- "No listed caution" is not the same as "safe". Keep that wording.
