# StraitAI

Program Outcome Management System

Bridging Grades and Learning Outcomes

## Local setup

Use Python 3.12 and PostgreSQL 16. Create a PostgreSQL database and a local role with permission to create databases for Django tests.

Create a virtual environment and install dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate`.

Copy `.env.example` to `.env` and replace the placeholders with local values. Settings read environment variables directly. In PowerShell, load the file into the current session with the following command.

```powershell
Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object {
    $name, $value = $_ -split '=', 2
    Set-Item -Path "Env:$name" -Value $value
}
```

On macOS or Linux, load the local values with `set -a; source .env; set +a`.

Run migrations and start the development server.

```text
python manage.py migrate
python manage.py runserver
```

## Verification

With PostgreSQL running and environment variables loaded, run the following commands.

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

GitHub Actions runs these checks against PostgreSQL on pushes and pull requests. Workflow results must be verified in GitHub after publishing.
