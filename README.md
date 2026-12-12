# Flask Dependencies Practice

A practice Flask backend with an application factory, environment-based
configuration, pinned dependencies, and database extension setup.

## Project structure

```text
flask_dependencies_practice/
    __init__.py       # Application factory
    config.py         # Environment-based configuration classes
    extensions.py    # Database and migration extension objects
    main.py           # Main blueprint and route

.env.example         # Environment variable template
.gitignore           # Local files excluded from Git
requirements.txt     # Pinned Python dependencies
README.md
```

## Setup — Windows PowerShell

From the project root, create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the pinned dependencies:

```powershell
python -m pip install -r requirements.txt
```

Create a local environment file if one does not already exist:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder values before use.
Do not overwrite an existing `.env` containing your local settings.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Database connection URI, loaded into `SQLALCHEMY_DATABASE_URI`. |
| `JWT_SECRET` | Secret configuration value reserved for JWT functionality. |

Example local development values:

```dotenv
DATABASE_URL=sqlite:///dev.db
JWT_SECRET=replace-with-your-own-secret
```

The application loads `.env` using `python-dotenv`.

Development configuration falls back to `sqlite:///dev.db` when
`DATABASE_URL` is unset or empty. Testing configuration uses an in-memory
SQLite database. Production configuration has no database fallback.

Keep real secrets in your local `.env`, not in `.env.example` or commits.

## Check the application

From the project root with the virtual environment active:

```powershell
python -m flask --app "flask_dependencies_practice:create_app('development')" routes
```

The application currently exposes `/` through the `main` blueprint,
along with Flask's static-file route.

## Run locally

From the project root with the virtual environment active:

```powershell
python -m flask --app "flask_dependencies_practice:create_app('development')" run
```

Open the local address printed in the terminal.
Press Ctrl+C to stop the server.

## Database migrations — current status

The application defines the SQLAlchemy and Flask-Migrate extensions and
initializes them in the application factory.

A migrations directory has not yet been created in this project.
Migration initialization and schema changes remain future work.

## Git workflow

Keep `master` runnable. Do each unit's work on its own feature branch
and merge completed work back with a visible merge commit.

The repository tracks the application source, dependency list, documentation,
and environment template. Local environment settings, the virtual environment,
Python caches, editor settings, and the instance directory are excluded
by the project's ignore rules.

