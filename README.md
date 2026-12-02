# FoodShare - A Containerized AI-Based Food Waste Prediction and Surplus Food Donation System

FoodShare is a Flask-based mini-project that helps users predict food waste before cooking and coordinate surplus food donations after service. The project is containerized with Docker and can be run consistently on Windows, Linux, and macOS.

## Features

- Donor and food-recipient registration
- Secure profile management
- Random Forest food-waste prediction
- Prediction history and actual-results recording
- Surplus food donation registration
- Public or organization-specific donation availability
- Registered recipient food collection
- Donation status and history tracking
- SQLite database persistence
- Docker and Docker Compose support
- GitHub Actions-compatible Docker configuration

## Technology stack

| Area | Technology |
|---|---|
| Backend | Python 3.14, Flask 3.1.3 |
| Machine learning | scikit-learn 1.9.1, Random Forest, Joblib |
| Data | pandas 3.0.6, NumPy 2.5.3 |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Web server | Gunicorn 23.0.0 |
| Containerization | Docker, Docker Compose |
| Version control | Git and GitHub |

## GitHub Actions CI

The workflow in `.github/workflows/docker-ci.yml` runs for pushes and pull requests targeting `main`, and can also be started manually.

It:

- Builds the existing Dockerfile using Docker Buildx.
- Starts an isolated temporary container with a temporary SQLite database.
- Uses a temporary CI-only secret.
- Verifies public pages, stylesheet delivery, protected-route redirects, database tables, and the trained Random Forest model.
- Stops and removes the temporary container after testing.

No real `.env`, private database, password, or uploaded image is used in CI.

To view workflow results:

1. Open the [FoodShare GitHub repository](https://github.com/Sujalhalli/FoodShare).
2. Select **Actions**.
3. Open **Docker CI** and choose a run.

To run it manually:

1. Open **Actions**.
2. Select **Docker CI**.
3. Select **Run workflow**.
4. Choose `main` and select **Run workflow**.

[![Docker CI](https://github.com/Sujalhalli/FoodShare/actions/workflows/docker-ci.yml/badge.svg)](https://github.com/Sujalhalli/FoodShare/actions/workflows/docker-ci.yml)

## Project documentation

- [Project overview](docs/PROJECT_OVERVIEW.md)
- [System architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Installation guide](docs/INSTALLATION_GUIDE.md)
- [User manual](docs/USER_MANUAL.md)
- [Docker implementation](docs/DOCKER_IMPLEMENTATION.md)
- [GitHub implementation](docs/GITHUB_IMPLEMENTATION.md)
- [CI workflow](docs/CI_WORKFLOW.md)
- [Testing report](docs/TESTING_REPORT.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Viva questions](docs/VIVA_QUESTIONS.md)
- [Project handover](docs/PROJECT_HANDOVER.md)
- [Screenshot and presentation guide](docs/SCREENSHOT_GUIDE.md)
- [Report and PPT content](docs/REPORT_PPT_CONTENT.md)

## System architecture

```text
Browser
  |
  | HTTP on port 5000
  v
Docker container
  |
  +-- Flask and Gunicorn
  +-- Random Forest Joblib model
  +-- templates and static files
  +-- SQLite bind mount
  +-- Uploaded-image bind mount
```

The SQLite database and uploaded profile/donation images are stored outside the container filesystem using bind mounts. Rebuilding or restarting the container therefore does not remove existing application records or images.

## Project structure

```text
Food_Waste_Project/
|-- app.py
|-- requirements.txt
|-- Dockerfile
|-- docker-compose.yml
|-- .dockerignore
|-- .env.example
|-- .gitignore
|-- food_waste_model.pkl
|-- food_waste_dataset.csv
|-- train_model.py
|-- generate_food_waste_dataset.py
|-- check_dataset.py
|-- templates/
|-- static/
|   |-- css/
|   |-- images/
|   `-- uploads/
```

Private files excluded from Git and the Docker image include:

- `.env`
- `venv/` and `.venv/`
- `food_waste.db`
- `data/`
- `static/uploads/`
- backup files and ZIP archives

## Run locally without Docker

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

## Run with Docker

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Replace the example secret with a long random value. A suitable PowerShell command is:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Create the persistent database folder and copy an existing database if one is being preserved:

```powershell
New-Item -ItemType Directory -Force data
Copy-Item food_waste.db data\food_waste.db
```

Build and start:

```powershell
docker compose build
docker compose up -d
docker compose ps
docker compose logs --tail=100
```

Open http://localhost:5000.

Stop, restart, or rebuild:

```powershell
docker compose down
docker compose restart
docker compose up -d --build
```

## Database persistence

The Docker Compose configuration bind-mounts:

```text
./data -> /app/data
./static/uploads     -> /app/static/uploads
```

Keep the local `data/`, `static/uploads/`, and database files outside Git or a team member should restore them securely through an agreed private process. Never commit passwords or personal information.

## Git collaboration

```powershell
git status
git pull origin main
# Make changes
git add .
git status
git commit -m "Describe the change"
git push origin main
```

Use separate branches for larger changes:

```powershell
git switch -c feature/update-name
git add .
git commit -m "Add feature update"
git push -u origin feature/update-name
```

Open a Pull Request on GitHub before merging into `main`.

## Docker demonstration

For project demonstrations, show:

1. VS Code Docker configuration files.
2. Docker Desktop running `foodshare-app`.
3. `docker compose ps`.
4. `docker compose logs --tail=100`.
5. The website on http://localhost:5000.
6. A successful prediction.
7. Database counts before and after a container restart.
