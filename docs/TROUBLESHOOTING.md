# Troubleshooting

## Container does not start
```powershell
docker compose logs --tail=100
docker compose ps
```

## Port 5000 is occupied
Change the host port in `docker-compose.yml`, for example `5001:5000`.

## Database cannot open
Ensure `data/` is a directory, not a file. Restart:
```powershell
docker compose down
docker compose up -d --build
```

## Uploads are missing
Check `static/uploads/profiles/` and `static/uploads/donations/`.

## Git authentication fails
Use Git Credential Manager:
```powershell
git credential-manager github login
git push
```

## GitHub Actions fails
Open Actions, select the failed run and read the failed step/container logs.
