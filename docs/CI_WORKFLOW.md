# GitHub Actions CI

Workflow: `.github/workflows/docker-ci.yml`

## Triggers
- Push to `main`
- Pull request targeting `main`
- Manual `workflow_dispatch`

## Pipeline
```mermaid
flowchart LR
    Checkout[Checkout source] --> Buildx[Set up Buildx]
    Buildx --> Image[Build temporary image]
    Image --> Container[Start isolated container]
    Container --> Health[Wait for health]
    Health --> Routes[Test routes]
    Routes --> DB[Test SQLite tables]
    DB --> ML[Test model prediction]
    ML --> Cleanup[Remove container]
```

CI uses a temporary database and secret. It does not publish or deploy a public image.

Successful run: https://github.com/Sujalhalli/FoodShare/actions/runs/46932570068
