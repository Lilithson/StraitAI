# StraitAI team workflow

The team approved the source audit, product scope, architecture, roles and provisional sprint plan. Apply the approved academic traceability matrix and use [GitHub Issues](https://github.com/Lilithson/StraitAI/issues) and [Project 8](https://github.com/users/Lilithson/projects/8) for live ownership, state and evidence. Verify the issue's owner and reviewer before acting.

## Ownership and account use

| Student | Account | Responsibility |
| --- | --- | --- |
| Faruk Emre Afşar | `Lilithson` | Scrum Master, architecture, ORM, migrations, data integrity, integration |
| İpek Ertürk | `ipekerturk` | Product Owner, backlog, acceptance criteria, UI, student dashboards and reports |
| Begüm Uzuner | `uznrbegum` | Authentication, authorization, instructor portal and academic workflows |
| Berkay Bıyık | `BerkayBiyik` | Calculations, bulk grade import, testing, performance and CI/CD |

Use the assigned workstream for planning, implementation, tests and documentation. Parallelize independent issues in separate checkouts. Arrange a second technical review and record its findings. A student must personally review, understand and approve the specific changes before a commit under their identity. A technical review or issue assignment alone cannot establish student approval. Preserve actual authorship and history. Use only genuine evidence for contributions and reviews. Keep individual assistant names and co-author credits out of issue descriptions, code, templates and commit trailers.

## From issue to integration

1. Read the issue, acceptance criteria, academic IDs, dependencies, owner and planned reviewer. Check the Project and existing branches. Move selected work from Sprint Backlog to In Progress when it starts. Use one feature branch from current `develop` per story, such as `feature/US-03-enrollment-management`. Use the issue's stated branch for technical tasks.
2. Work in an isolated checkout. Write failing tests first for key behavior, observe the failure, implement, verify and refactor. Run Django checks, migration drift checks, migrations on a fresh PostgreSQL database and the full tests. Check permissions, invalid inputs and data integrity. Record actual results and outstanding failures.
3. Stage only the intended files. Inspect `git diff --cached --check`, `git diff --cached` and `git status --short --branch`. Present the tested revision for owner review. If changes are made after approval, obtain approval for the updated diff. Use small English commits with actual issue references. Never infer a student's approval from account access.
4. Set `user.name` and `user.email` locally in the assigned checkout. Confirm `git var GIT_AUTHOR_IDENT` and `git var GIT_COMMITTER_IDENT`. Switch the authorized GitHub CLI account for the push and PR, then verify it with `gh api user --jq .login`. GitHub CLI account selection and Git commit identity are separate. Serialize account switches and restore `Lilithson` for private Project updates. Avoid global Git configuration changes.
5. Push the feature branch and create a PR targeting `develop`. Use a Markdown body file with `Refs #NUMBER`, changes, tests, acceptance criteria and evidence. Request the actual issue reviewer. Verify the PR's head, base, author and reviewer. Move the issue to In Review. GitHub records human approvals on the PR. Never submit a review on a student's behalf.
6. Verify the designated reviewer's latest approval applies to the exact tested commit. Check discussion resolution, mergeability and successful `PostgreSQL checks`. Address findings and recheck updated revisions. Merge only with authorization, using `gh pr merge NUMBER --merge --match-head-commit SHA` when the gate is satisfied. If someone has already merged, verify that merge directly.
7. Confirm the merge on `develop`, verify its CI run, and record links on the issue. Because `master` is the default branch, verify closure explicitly after merging into `develop`. Close a satisfied issue, verify Done on the Project and fast-forward the integration checkout. Keep unresolved issues open. Record bug reports as actual issues.

## Project, release and academic evidence

Use Product Backlog, Sprint Backlog, In Progress, In Review and Done. The Issue Reviewer field is the planned reviewer. GitHub PR review history records actual decisions. The board has four iterations and four matching milestones. The December dates are the planning baseline. Fibonacci estimates remain provisional until the four students vote and agree through Planning Poker. Use only real completed points, dated status changes and verified increments for velocity, burndown and reviews.

Integrate approved features into `develop`. In Sprint 4, branch `release/v1.0.0` from the tested increment for stabilization only. After release verification, review and CI, merge into `master`, tag `v1.0.0` and bring relevant release fixes back to `develop`. Reserve `hotfix/` branches from `master` for genuine post-release fixes.

Maintain traceability from academic source to issue, code, commit, PR, CI, demo and report. Use synthetic data. Collect actual PostgreSQL measurements and GitHub activity. Prepare separate six-section CSE 311 and CSE 321 reports with team and repository details on page 1, printed figures and code at 125% visibility, and course-specific demo and defense materials. Keep English technical artifacts and individual Turkish study guides.
