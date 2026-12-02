# Docker Implementation

## Files
- `Dockerfile`: Python 3.14 slim image, dependencies, Gunicorn startup
- `requirements.txt`: pinned application and ML packages
- `docker-compose.yml`: service, port, environment and persistent mounts
- `.dockerignore`: excludes private and unnecessary files
- `.env.example`: secret placeholder

## Persistence
Docker Compose mounts `./data/` and `./static/uploads/` into `/app`.

## Health check
The Dockerfile checks the homepage every 30 seconds with curl.

## Container commands
```powershell
docker compose up -d
docker compose ps
docker compose logs --tail=100
docker compose restart
docker compose down
```
