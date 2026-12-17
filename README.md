# Flask Dependencies Practice

A practice Flask API with an application factory, environment-based
configuration, SQLAlchemy, Flask-Migrate, JWT authentication, and
user-owned goals.

The Docker Compose setup runs the API with Gunicorn and PostgreSQL 16.
Database data is stored in a persistent named volume.

## Project structure

```text
flask_dependencies_practice/
    __init__.py       # Application factory and blueprint registration
    config.py         # Environment-based configuration
    extensions.py     # Database and migration extension objects
    models.py         # Database models
    auth.py           # Registration, login, and authenticated routes
    goals.py          # User-owned goal endpoints
    main.py           # Main blueprint

migrations/           # Existing database migrations
Dockerfile
docker-compose.yml
.env.example          # Safe environment variable template
.gitignore
requirements.txt
README.md
```

## Prerequisites

- Git
- Docker with Docker Compose available
- Docker running on your machine
- PowerShell for the verification commands below

A host Python installation or virtual environment is not required for
the Docker Compose workflow.

## Clone the repository

New users should run:

```powershell
git clone https://github.com/crohnsie/flask-dependencies-practice.git
cd flask-dependencies-practice
```

If you already have this repository locally, open a terminal in its root
directory instead. Do not clone it inside itself.

## Configure the environment

For a fresh setup, copy the example file:

```powershell
Copy-Item .env.example .env
```

Do not overwrite an existing `.env` containing your local settings.

Edit `.env` and configure:

| Variable | Purpose |
| --- | --- |
| `POSTGRES_USER` | Database account used by the application. |
| `POSTGRES_PASSWORD` | Password for the database account. |
| `POSTGRES_DB` | Application database name. |
| `DATABASE_URL` | SQLAlchemy URL matching the database credentials and database name. |
| `JWT_SECRET` | Long, randomly generated secret used to sign access tokens. |

The connection URL has this structure:

```text
postgresql+psycopg://USERNAME:PASSWORD@db:5432/DATABASE_NAME
```

Replace `USERNAME`, `PASSWORD`, and `DATABASE_NAME` with your configured
values. URL-encode special characters in credentials within the URL;
keep `POSTGRES_PASSWORD` itself as the original password.

The hostname is `db`, matching the Compose database service. It is not
`localhost`: the API connects to Postgres over the Compose network.

Compose reads `.env` for interpolation and explicitly passes the required
settings into the containers through `docker-compose.yml`.

The Compose configuration also sets:

- `APP_CONFIG=development`
- `PORT=8000`
- `JWT_ACCESS_TOKEN_TTL_SECONDS=900`

Do not commit `.env`, passwords, or access tokens. Commit only the safe
`.env.example` template.

The `POSTGRES_*` initialization settings apply when the database volume
is first initialized. Changing them later does not automatically change
the credentials or database inside an existing volume.

## Build and start

Validate the Compose configuration without displaying its secret values:

```powershell
docker compose config --quiet
```

Build and start in the background:

```powershell
docker compose up --build -d
docker compose ps
```

Alternatively, run in the foreground to view logs:

```powershell
docker compose up --build
```

For foreground mode, leave that terminal running and open another
terminal in the repository root for subsequent commands.

For later starts when no rebuild is needed:

```powershell
docker compose up -d
```

Postgres has a readiness healthcheck. The web service depends on the
database becoming healthy before starting.

The API is available at:

```text
http://127.0.0.1:8000
```

This configuration is for local development, not a production deployment.

## Apply existing migrations

Run migrations inside the web container:

```powershell
docker compose exec web flask --app flask_dependencies_practice:create_app db upgrade
```

This loads the application factory and applies the existing migrations
to the configured database.

Do not run `flask db init` or generate new migrations during normal setup.
The repository already includes its migration history.

## Verify the API

Run the following examples in the same PowerShell session so the account,
token, and goal variables remain available.

Stop if a request fails and inspect the error before continuing.

### Health

Request: `GET /health`

```powershell
$baseUrl = "http://127.0.0.1:8000"

$healthResponse = Invoke-WebRequest -UseBasicParsing -Method Get -Uri "$baseUrl/health" -ErrorAction Stop

$healthResponse.StatusCode
$healthResponse.Content
```

Expected: `200` and:

```json
{"status":"ok"}
```

### Register

Request: `POST /auth/register`

Content type: `application/json`

Body fields: `email`, `password`. Passwords must contain 15-128 characters.

Use only a disposable test password in this example. The prompt is visible.

```powershell
$email = "compose-test-$([guid]::NewGuid().ToString('N'))@example.com"
$password = Read-Host "Enter a disposable test password (15-128 characters)"

$authBody = @{
    email = $email
    password = $password
} | ConvertTo-Json -Compress

$registerResponse = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$baseUrl/auth/register" -ContentType "application/json" -Body $authBody -ErrorAction Stop

$registerResponse.StatusCode
$registerResponse.Content
```

Expected: `201` with the user's `id`, `email`, and `created_at`.

### Login

Request: `POST /auth/login`

Content type: `application/json`

Body: the same email and password used for registration.

```powershell
$loginResponse = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$baseUrl/auth/login" -ContentType "application/json" -Body $authBody -ErrorAction Stop

$token = ($loginResponse.Content | ConvertFrom-Json).access_token

if ([string]::IsNullOrWhiteSpace($token)) {
    throw "Login response did not contain an access_token."
}

$loginResponse.StatusCode
'{"access_token":"<redacted>"}'
```

Expected: `200` with an `access_token`.

The actual token remains in `$token`. Do not publish it in screenshots,
documentation, or commits.

### Create a goal

Request: `POST /goals`

Headers:

```text
Content-Type: application/json
Authorization: Bearer <token>
```

The following command sends the actual token stored in `$token`:

```powershell
$headers = @{
    Authorization = "Bearer $token"
}

$goalBody = @{
    title = "Verify Compose persistence"
    game_name = "Compose Test"
    description = "This goal should survive a Compose down/up cycle."
    is_completed = $false
} | ConvertTo-Json -Compress

$goalResponse = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$baseUrl/goals" -Headers $headers -ContentType "application/json" -Body $goalBody -ErrorAction Stop

$createdGoal = $goalResponse.Content | ConvertFrom-Json
$goalId = $createdGoal.id

$goalResponse.StatusCode
$goalResponse.Content
```

Expected: `201` with the created record, including its `id`, `user_id`,
fields, and timestamps.

Save the goal ID and response for comparison after restarting.
IDs are assigned by the database and are not necessarily `1`.

## Verify persistence

Keep the same PowerShell session open.

Remove and recreate the containers:

```powershell
docker compose down
docker compose up -d
docker compose ps
```

Do not add `-v` or `--volumes` to `docker compose down`. That option
removes the declared named volume and its stored database data.

Once the services are ready, log in with the existing account.
Do not register another account or create another goal.

```powershell
$loginResponse = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$baseUrl/auth/login" -ContentType "application/json" -Body $authBody -ErrorAction Stop

$token = ($loginResponse.Content | ConvertFrom-Json).access_token

if ([string]::IsNullOrWhiteSpace($token)) {
    throw "Login response did not contain an access_token."
}

$headers = @{
    Authorization = "Bearer $token"
}

$loginResponse.StatusCode
```

Expected: `200`, showing the account survived.

Retrieve the original goal:

```powershell
$persistedResponse = Invoke-WebRequest -UseBasicParsing -Method Get -Uri "$baseUrl/goals/$goalId" -Headers $headers -ErrorAction Stop

$persistedResponse.StatusCode
$persistedResponse.Content
```

Expected: `200` with the same goal ID, owner, fields, and original
timestamps.

Together, fresh login and retrieval of the unchanged goal verify that
the tested account and goal survived container removal and recreation.

If the PowerShell session was closed, recreate `$baseUrl` and `$authBody`
using the original credentials, and set `$goalId` to the saved goal ID
before repeating login and retrieval.

## Troubleshooting

Inspect service status and recent logs:

```powershell
docker compose ps
docker compose logs --tail 60 web db
```

If a command reports that `web` is not running, start the services and
inspect their status before retrying:

```powershell
docker compose up -d
docker compose ps
```

If you change the Dockerfile or installed dependencies, rebuild:

```powershell
docker compose up --build -d
```

If an access token expires, log in again and update the Authorization
header with the fresh token.

Avoid sharing expanded Compose configuration or `.env` contents because
they can expose credentials.

## Stop the application

```powershell
docker compose down
```

This removes the containers and Compose network while retaining the
database volume for the next run.

## Verification scope

Manual checks have demonstrated:

- Existing migrations running against Postgres inside Compose.
- HTTP health responding successfully.
- Registration and login.
- Authenticated goal creation.
- Account and goal persistence across a Compose down/up cycle.

These manual observations are not a complete automated regression suite
or a production security review.

## Git workflow

Keep `master` runnable. Do each unit's work on its own feature branch
and merge completed work back with a visible merge commit.

Track application source, migrations, dependency files, Docker
configuration, documentation, and the safe environment template.

Keep local environment settings, virtual environments, Python caches,
editor settings, and instance data out of version control.