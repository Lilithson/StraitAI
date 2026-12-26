# Sprint 1 GitHub evidence

## Verification record

Read-back date: 15 December 2026.

Evidence locations

- [Repository branches](https://github.com/Lilithson/StraitAI/branches)
- [Repository rules settings](https://github.com/Lilithson/StraitAI/settings/rules) (administrator access)
- [Project 8](https://github.com/users/Lilithson/projects/8)
- [Pull requests](https://github.com/Lilithson/StraitAI/pulls)
- [Actions runs](https://github.com/Lilithson/StraitAI/actions)

The canonical repository is [Lilithson/StraitAI](https://github.com/Lilithson/StraitAI). Its default branch is `master`. The public branch listing shows `master` and `develop`. The initial commit is `d98aa62` with message `chore: initialize repository branches (#1)`. The team reported that the October registration evidence is unavailable. The instructor's shared Google Sheet registration remains unverified for [TECH-01](https://github.com/Lilithson/StraitAI/issues/1).

The lead's authenticated read-back confirmed Project 8, 23 mapped issues, four milestones, five saved views, four sprint iterations, and all 23 issue assignees. The views cover the product backlog, current sprint, Kanban, individual responsibilities and release progress. The Kanban view groups by Status. Project fields include Status, Priority, Sprint, Story Points, Story ID, Assignees, Issue Reviewer and Requirement IDs. Verify the saved configuration with the reviewer before sign-off.

At read-back, issues 1, 2 and 22 were In Progress, and issues 3–6 were in Sprint Backlog. This is a point-in-time observation. GitHub remains the source of current status. Additional grouping and sorting and repository-wide Auto-add remain unconfigured. The lead verified protection on both `develop` and `master` with one pull request review, conversation resolution, required `PostgreSQL checks`, up-to-date checks and administrator enforcement. The read-back showed zero pull requests and zero check runs. No accepted sprint increment has been recorded.

The local GitHub CLI returned HTTP 401 because its stored token was invalid. Public API reads confirmed the repository and issue bodies. The lead supplied the authenticated project observations above. No remote changes were made during this evidence review. Student sign-off from the assigned reviewer remains pending.

## Subsequent verification

The team verified all 23 issue assignments and integrated the foundation, academic model, course offerings and role access through [PR #24](https://github.com/Lilithson/StraitAI/pull/24), [PR #26](https://github.com/Lilithson/StraitAI/pull/26), [PR #27](https://github.com/Lilithson/StraitAI/pull/27) and [PR #28](https://github.com/Lilithson/StraitAI/pull/28). The role access merge was `671a251` with [passing PostgreSQL checks](https://github.com/Lilithson/StraitAI/actions/runs/51968591044). The [team workflow](team-workflow.md) records the approval gates and responsibilities.

### 26 December 2026

Faruk approved Begüm's enrollment commit `ad117e9` in [PR #29](https://github.com/Lilithson/StraitAI/pull/29). The PR merged into `develop` at `34be138`. [PostgreSQL checks](https://github.com/Lilithson/StraitAI/actions/runs/51999642062) passed on that merge.

The public issue list showed [#2](https://github.com/Lilithson/StraitAI/issues/2) through [#6](https://github.com/Lilithson/StraitAI/issues/6) closed. [#1](https://github.com/Lilithson/StraitAI/issues/1) and [#22](https://github.com/Lilithson/StraitAI/issues/22) remained open. GitHub CLI authentication for `Lilithson` returned HTTP 401. The private Project 8 status and configuration still need an authenticated check.

## Follow-up

Verify the registration if supporting evidence becomes available. Configure project automation and verify it on a real issue. Record links to actual workflow runs when available. Ask İpek Ertürk to review this evidence and record her decision on the issue or pull request. Close TECH-01 only after its acceptance criteria and Definition of Done are satisfied.
