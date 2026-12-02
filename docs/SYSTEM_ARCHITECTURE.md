# System Architecture

```mermaid
flowchart LR
    User[Web browser] --> Flask[Flask application]
    Flask --> Templates[HTML templates]
    Flask --> Static[CSS and JavaScript]
    Flask --> SQLite[(SQLite database)]
    Flask --> RF[Random Forest Joblib model]
    Flask --> Uploads[(Uploaded images)]
    Gunicorn[Gunicorn] --> Flask
    Docker[Docker Compose] --> Gunicorn
    Docker --> SQLite
    Docker --> Uploads
```

## Prediction workflow
```mermaid
flowchart TD
    A[Enter prediction details] --> B[Server validation]
    B --> C[Build model DataFrame]
    C --> D[Random Forest prediction]
    D --> E[Waste percentage and level]
    E --> F[Calculate consumption and recommendation]
    F --> G[Save prediction in SQLite]
    G --> H[Display and history]
```

## Donation workflow
```mermaid
flowchart TD
    A[Donor registers surplus food] --> B[Available or specific-recipient offer]
    B --> C[Recipient views eligible donation]
    C --> D[Recipient requests food]
    D --> E[Status: Requested]
    E --> F[Donor marks donation donated]
    F --> G[Status: Donated]
```

## Authentication workflow
```mermaid
sequenceDiagram
    participant U as User
    participant F as Flask
    participant DB as SQLite
    U->>F: Login credentials
    F->>DB: Find account
    DB-->>F: Password hash and user data
    F->>F: Verify hash
    F-->>U: Redirect or error
```

## Docker architecture
```mermaid
flowchart LR
    Source[Source and templates] --> Build[Docker build]
    Base[Python 3.14 slim] --> Build
    Build --> Image[FoodShare image]
    Image --> Container[Gunicorn container]
    HostDB[./data] --> Container
    HostUploads[./static/uploads] --> Container
```

## Database relationships
```mermaid
erDiagram
    USERS ||--o| USER_PROFILES : has
    USERS ||--o{ PREDICTIONS : creates
    USERS ||--o{ SURPLUS_FOOD : donates
    USERS ||--o{ SURPLUS_FOOD : receives
    USERS ||--o{ CONTACT_MESSAGES : sends
```
