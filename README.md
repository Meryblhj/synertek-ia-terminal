# synertek-ia-terminal
Solution IA pour terminal cerealier - Stage Synertek

## Architecture de l'Application

```mermaid
graph TD
    %% Couleurs et styles avec texte forcé en noir (color:#000)
    classDef database fill:#f9f,stroke:#333,stroke-width:2px,color:#000;
    classDef backend fill:#bbf,stroke:#333,stroke-width:2px,color:#000;
    classDef frontend fill:#bfb,stroke:#333,stroke-width:2px,color:#000;
    classDef ai fill:#fbb,stroke:#333,stroke-width:2px,color:#000;

    subgraph Stockage & Données
        DB[(terminal_cerealier.db<br/>SQLite)]:::database
    end

    subgraph Couche Backend - FastAPI
        API[api/main.py<br/>REST API & CORS]:::backend
        Auth[auth.py<br/>Sécurité JWT]:::backend
    end

    subgraph Couche Application & Analyse
        Bridge[api_bridge.py<br/>Simulation & Flux]:::backend
        Analyzer[cadence_analyzer.py<br/>Calcul KPIs]:::backend
        Agent[ai_logistics_agent.py<br/>Agent IA Contexte]:::ai
        LLM[HuggingFaceLLMService<br/>Mistral-7B]:::ai
        Gen[dossier_generator.py<br/>Rapports Word .docx]:::backend
    end

    subgraph Couche Présentation - Frontend
        UI[index.html & styles.css<br/>Glassmorphism UI]:::frontend
        React[app.jsx<br/>React Hooks & Fetch]:::frontend
        Charts[Recharts.js<br/>Mibeanats SVG]:::frontend
    end

    %% Connexions
    DB <--> API
    React -- "1. Requête Auth (JWT)" --> Auth
    React -- "2. Récupération Données" --> API
    API --> Bridge
    Bridge --> Analyzer
    Analyzer --> Agent
    Agent --> LLM
    Analyzer & Agent --> Gen
    React -- "3. Chat en Temps Réel" --> Agent
```
