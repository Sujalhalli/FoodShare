# Project Handover

## Final status
- Repository: https://github.com/Sujalhalli/FoodShare
- Branch: `main`
- Latest documented commit: `f3edcbf`
- Docker container: `foodshare-app`
- Website: http://localhost:5000
- CI: successful run 46932570068

## Commands
```powershell
docker compose up -d
docker compose ps
docker compose restart
docker compose down
docker compose up -d --build
docker compose logs --tail=100
git pull origin main
```

## Backup and recovery
Back up the active database and uploads together:
```powershell
Copy-Item -LiteralPath .\data\ -Destination <backup>\data -Recurse -Force
Copy-Item -LiteralPath .\static\uploads -Destination <backup>\static\uploads -Recurse -Force
```
For recovery, place the database in `data/food_waste.db` and restore the uploads directories before starting Compose.

## Remaining manual work
- Desktop and mobile appearance
- Real browser registration/login
- Browser photo upload
- Search and JavaScript visual behavior
- Donation and account workflows using disposable users
