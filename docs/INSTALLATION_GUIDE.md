# Installation Guide

## Windows prerequisites
- Docker Desktop with WSL 2
- Git
- Internet access for package and base-image downloads

## Docker installation
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Paste the generated value as `FOODSHARE_SECRET_KEY` in `.env`.

```powershell
New-Item -ItemType Directory -Force data
docker compose up -d --build
docker compose ps
```

Open http://localhost:5000.

## Persistent data
- `./data/` contains `food_waste.db`
- `./static/uploads/` contains profile and donation images
- Do not delete these directories while preserving records.

## Fresh clone
Docker automatically creates the SQLite parent directory and database. Uploads use the bind-mounted directory.

## Stop and restart
```powershell
docker compose down
docker compose restart
docker compose up -d --build
```
