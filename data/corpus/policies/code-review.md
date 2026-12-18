# Code Review Standards

Every change to main needs at least 2 approvals, one of which must be from a code owner. Pull requests should stay under 400 changed lines; larger changes need a design note first.

Safety-critical code (anything under `safety/`) requires a third approval from a member of the Functional Safety group. CI must be green before merge. Hotfixes may skip the second approval but need a retrospective within 3 working days.

The default branch is called `main`. Release branches are named `release/<major>.<minor>`.

## What reviewers check

Reviewers verify correctness, test coverage, naming, and the effect on safety-related behaviour. Every bug fix must come with a regression test. Reviewers should respond within one working day; if a review is pending for more than 2 working days the author may ask in the #reviews channel.

## Commit and branch rules

Commits follow the conventional format, for example `fix(nav): handle empty route`. Force pushes to `main` and `release/*` are blocked. Feature branches are deleted after merge. Squash merging is the default; merge commits are allowed only for release branches.

## Testing gates

Unit test coverage for new code must be at least 80%. Safety-critical code needs 95% branch coverage. Hardware-in-the-loop tests run nightly on the Eindhoven rig; a failing nightly blocks the next release cut.

## Releases

Release branches are cut on the first Monday of each month. A release candidate must run for 7 days on the internal test fleet before it can be offered to customers.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
