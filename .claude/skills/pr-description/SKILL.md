---
name: pr-description
description: Writes a pull request title and description from the changes on the current branch. Use when the user asks to write, draft, update or improve a PR description, or to open a pull request.
argument-hint: "[base branch, default main]"
---

# Write a pull request description

Write for a reviewer who hasn't seen this conversation. They should learn what changed, why, and what to look at.

## 1. Collect the changes

The GitHub remote is named `Leave-Desk-App`, not `origin`. The base branch is `main` unless the user names another.

```
git fetch Leave-Desk-App
git status -sb
git log --format='%h %s%n%b' Leave-Desk-App/main..HEAD
git diff --stat Leave-Desk-App/main...HEAD
git diff Leave-Desk-App/main...HEAD
```

- Describe the diff, not the commit messages. Commits can be out of date or cover work that was later undone.
- Read the surrounding code where the diff alone doesn't explain the effect.
- If there are no commits ahead of the base, stop and say so. If the work is committed on `main`, say it needs its own branch.
- Uncommitted changes aren't part of the pull request. Leave them out and tell the user.

## 2. Find the reason

Take it from the conversation, the commits or a linked issue. If none of them gives a reason, ask the user or leave it out. Never invent one, and never make up an issue number.

## 3. Write it

**Title:** what the change does, starting with a verb, under about 70 characters. Example: "Keep line breaks from shortening long comments".

**Body:** use this template and delete any section that has nothing to say.

```markdown
<One to three sentences: what is different for people using the app, and why.>

## Changes
- <Grouped by behaviour, not one bullet per file>

## Testing
- <What was actually run, and the result>

## Notes for reviewers
- <Risks, decisions worth checking, follow-up work>
```

- Match the length to the change. A small fix needs a sentence or two and the testing line.
- For a bug fix, say what went wrong and when, then what happens now.
- Under Testing, list only checks that were run on this version of the code. If none were, write "Not tested" and tell the user. The test command is in `CLAUDE.md`.
- For a visible change, suggest that the user adds a screenshot. Don't claim there is one.

Always mention these under Notes when the diff includes them:

- **`SCHEMA` in `app.py`:** there are no migrations, so people must delete `instance\leave.db`, which resets their data.
- **`requirements.txt`:** dependencies need to be installed again.
- **Date, balance or leave type rules:** whether `static/app.js` was updated to match `validate_request()`.

The repository is public. Leave out secrets, personal details and anything from `instance/`.

## 4. Hand it over

Show the title, then the body in a Markdown code block so it can be copied. Don't push, open or edit a pull request unless the user asked for that.
