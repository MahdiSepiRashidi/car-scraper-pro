# Upwork Project Assets

Copy for the Upwork portfolio project and three architecture diagrams.

## Title

AI-Powered Car Marketplace Aggregator | Django + Angular + AI Chat Search

## Description (<= 600 chars)

Built and shipped a live web app (boomdeal.net) that unifies ~49,000 used-car listings from three
marketplaces into one searchable portal. Features a conversational AI assistant that answers
plain-English requests like "Toyota Camry 2020" and returns only real, available cars — grounded in
a live database, with typo/shorthand handling (BWM M4, rav 4, S400) and smart suggestions when exact
results are missing. Includes an automated scraping pipeline, scheduled listing validation, responsive
Angular UI, and CI/CD deployment. Full-stack Django, Angular, PostgreSQL, Celery, and AI integration.

## Skills

1. Django
2. Angular
3. PostgreSQL
4. Web Scraping
5. AI Chatbot Development (LLM Integration)

---

## Architecture Images

The three diagrams below are written in Mermaid. GitHub renders them automatically. To attach them on
Upwork, export each code block to PNG (e.g. via https://mermaid.live — paste the code, then
"Actions → Download PNG"). Save as `diagram-1-system-overview.png`, etc. next to this file.

### Diagram 1 — System Overview (High Level)

```mermaid
flowchart LR
    Buyer(["Buyer\n(Web Browser)"]) --> UI["Angular 19 Web App\n(responsive + SSR)"]
    UI --> API["Django REST API"]
    API --> SEARCH["Search Engine\n(shared logic)"]
    SEARCH --> DB[(PostgreSQL\n~49k listings)]
    API <--> AI["AI Assistant\n(LLM)"]
    API <--> CACHE[(Redis\nsession cache)]

    subgraph Background["Automated Background Jobs (Celery)"]
        SCRAPE["Scrapers\nDubizzle / OpenSooq / SooqCars"] --> PIPE["Clean + Dedupe"]
        PIPE --> DB
        VALIDATE["Listing validator\n(hide sold/expired)"] --> DB
    end
```

### Diagram 2 — AI Chat Search Flow (How an Answer Is Built)

```mermaid
sequenceDiagram
    participant U as Buyer
    participant API as Django API
    participant AI as LLM
    participant DB as PostgreSQL
    participant R as Redis

    U->>API: "I want a Toyota Camry 2020"
    API->>R: Load conversation state
    API->>AI: Understand message (returns structured intent)
    AI-->>API: {brand: Toyota, model: Camry, year: 2020}
    API->>API: Deterministic guards
    Note over API: brand-change, reset, shorthand,<br/>required-field checks
    API->>DB: Resolve brand/model + run real search
    DB-->>API: Real listings, counts, price ranges
    alt No exact results
        API->>DB: Find nearby years / similar models
        DB-->>API: Real alternatives with counts
        API-->>U: "No 2013, but 2015/2017/2021 available — show those?"
    else Results found
        API-->>U: Matching cars + market analysis
    end
    API->>R: Save updated conversation state
```

### Diagram 3 — Data Pipeline & Deployment (End to End)

```mermaid
flowchart TB
    subgraph Sources["Data Sources"]
        D["Dubizzle"]
        O["OpenSooq"]
        S["SooqCars"]
    end

    D --> SC["Scraper (per platform)\nretry + rate limiting"]
    O --> SC
    S --> SC

    SC --> RAW[(Raw staging data)]
    RAW --> PROC["Processing + dedupe\nnormalize brands/models"]
    PROC --> DB[(PostgreSQL catalog)]
    VALID["Scheduled validator\nruns every few hours"] --> DB
    DB --> APP["Django API + Angular UI"]
    APP --> USERS(["Live users\nboomdeal.net"])

    subgraph CI["CI/CD (GitHub Actions)"]
        PUSH["git push"] --> BUILD["Build Docker image"] --> PUSHIMG["Publish to registry"] --> DEPLOY["Auto-deploy"]
    end
    DEPLOY --> APP
```
