# StraitAI release guide

The candidate for [US-17 #21](https://github.com/Lilithson/StraitAI/issues/21) starts from [develop at a951a5a](https://github.com/Lilithson/StraitAI/commit/a951a5a). The increment includes role-specific dashboards, outcome calculations, transactional CSV imports, printable reports and the synthetic demo. The release workflow adds a source archive and checksum after PostgreSQL checks pass.

## Select and verify the package

Open the successful [CI run](https://github.com/Lilithson/StraitAI/actions) for the approved commit. Match the full commit ID to the run and the artifact name `StraitAI-<commit>`. For a pull request, GitHub tests a temporary merge revision. Use the integration run for the published branch. Download and extract the artifact to an empty directory. It contains `StraitAI.zip` and `StraitAI.zip.sha256`.

On Linux, run `sha256sum -c StraitAI.zip.sha256`. In PowerShell, run the following commands in the same directory.

```powershell
$expected = (Get-Content .\StraitAI.zip.sha256 -Raw).Split()[0]
$actual = (Get-FileHash .\StraitAI.zip -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw "Checksum mismatch" }
Expand-Archive .\StraitAI.zip -DestinationPath .\unpacked
Set-Location .\unpacked\StraitAI
```

To rebuild from a checked-out commit, run `git archive --format=zip --prefix=StraitAI/ --output=StraitAI.zip HEAD`. Git archives the committed tree. The package includes the environment template, pinned direct dependencies, migrations, tests and documentation. Use the checksum supplied with the downloaded ZIP to verify that exact file.

## Clean installation

Follow [local setup](../README.md#local-setup) with Python 3.12, PostgreSQL 16, a new virtual environment and an empty database. Use a dedicated role that can create the Django test database. Set a random local secret and database password in the shell. Keep credentials and demo data local.

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py test
python manage.py seed_demo
python manage.py showmigrations --plan
```

Expect zero system check errors, no migration drift, a passing suite and all migrations marked applied. Confirm that repeating the seed reuses the four accounts. Set their passwords interactively using [the demo instructions](../README.md#synthetic-demo) and start the server on loopback.

## Demo checklist

Use the [speaking order and CSV examples](presentation/demo.md) and [role acceptance record](testing/role-acceptance.md). Start each rehearsal with a fresh synthetic database.

- [ ] The department head checks all 11 outcomes at target 80. PO 1 leads at 85.0 and PO 3 is lowest at 72.0.
- [ ] Instructor checks CSE311 averages of 90.0 and 80.0. Reject an invalid CSV, confirm the corrected batch and edit DEMO002's midterm to 75.
- [ ] Elif opens her calculation and printable report. Check LO 1 at 86.0, PO 1 at 85.0 and PO 2 at 82.9.
- [ ] The second student sees 75 and 72. Check that Elif's report returns 404 for this account and redirects to login after sign-out.
- [ ] Verify the two [course reports and defense guides](reports/evidence-checklist.md), rehearse all handoffs and inspect the printed copies.

## Release evidence and publication

Begüm published [PR #46](https://github.com/Lilithson/StraitAI/pull/46) at `7d7abe6`. Faruk (`Lilithson`) approved the head and merged it. The [PR](https://github.com/Lilithson/StraitAI/actions/runs/52118088641), [push](https://github.com/Lilithson/StraitAI/actions/runs/52118077853) and [integration](https://github.com/Lilithson/StraitAI/actions/runs/52118636598) checks passed. This baseline includes 145 tests and the seven-account acceptance run.

1. Record the approved #21 commit, reviewer, PR and push checks, student merge and successful integration run. Download the integration artifact and repeat the clean installation.
2. Prepare `release/v1.0.0` from the verified increment. Review and test any stabilization changes.
3. After the reviewed merge to `master` and successful CI, verify the package for that exact commit. Record the tag `v1.0.0`, CI run, ZIP checksum and demo results together. Preserve the ZIP and checksum with the release.
4. Bring any stabilization fixes back to `develop` through a reviewed PR.

The [academic checklist](reports/evidence-checklist.md) tracks outstanding team evidence. Record changes in the release notes with their issue, revision, verification result and any remaining limitation.
