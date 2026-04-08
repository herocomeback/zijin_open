# 架构图（Mermaid 汇总）

本文件提供与 PlantUML 对应的一套 Mermaid 图示，便于在 Git 平台直接预览。

注意：PlantUML 图（.puml）为“规范版/权威版”，Mermaid 仅为在线预览的“镜像版”。若两者不一致，以 PlantUML 与 ADR 所描述之“目标架构”为准，并据此同步修正 Mermaid。

---

## 1) 系统上下文（System Context）
```mermaid
flowchart LR
  admin[Admin]
  browser[User Browser]
  fe[Zijin Frontend - Next.js]
  be[Zijin Backend - FastAPI]
  pg[(PostgreSQL)]
  redis[(Redis)]
  minio[(MinIO)]
  chroma[(Chroma)]

  subgraph ex[External Agents]
    scribe[scribe_*]
    danqing[danqing_*]
    tingwei[tingwei_*]
    oracle[oracle_*]
    xihe[xihe_*]
    yuelao[yuelao_*]
    shennong[shennong_*]
  end

  admin --> browser
  browser --> fe
  fe --> be

  be --> pg
  be --> redis
  be --> minio
  be --> chroma

  be -- HTTP invoke --> scribe
  be -- HTTP invoke --> danqing
  be -- HTTP invoke --> tingwei
  be -- HTTP invoke --> oracle
  be -- HTTP invoke --> xihe
  be -- HTTP invoke --> yuelao
  be -- HTTP invoke --> shennong

  scribe -. Registration / Heartbeat .-> be
  danqing -. Registration / Heartbeat .-> be
  tingwei -. Registration / Heartbeat .-> be
  oracle -. Registration / Heartbeat .-> be
  xihe -. Registration / Heartbeat .-> be
  yuelao -. Registration / Heartbeat .-> be
  shennong -. Registration / Heartbeat .-> be

  %% 注：Chroma 主要用于 'yuelao' 的语义检索，经由后端访问
```

---

## 2) 服务发现（Registration & Invocation）
```mermaid
sequenceDiagram
  participant Agent as AgentService
  box Backend
    participant API as Backend API
    participant Invoker as Invoker in Backend
  end
  participant PG as PostgreSQL

  %% Registration
  Agent->>API: POST /api/v1/registry/agents/register
  API->>PG: UPSERT agents
  API-->>Agent: 201 Created

  %% Invocation
  Invoker->>PG: SELECT entry_point\nWHERE module/agent_id[/version]\nAND status='stable' (if no version)
  Invoker->>Agent: POST {entry_point} payload
  Agent-->>Invoker: result
```

---

## 3) 运行生命周期（Runtime/Executor）
```mermaid
sequenceDiagram
  actor Operator
  participant Frontend
  participant API as "Backend API (FastAPI)"
  participant RT as "Runtime (Executor)"
  participant Redis
  participant PG as PostgreSQL
  participant MinIO
  participant AG as Agent

  Operator->>Frontend: Start Run (site_id, plan_id, input)
  Frontend->>API: POST /api/v1/engine/runs
  API->>PG: INSERT runs (status=pending)
  API-->>Frontend: 201 { run_id }

  %% Execution
  RT->>Redis: LOAD MasterState(run_id)
  RT->>PG: INSERT run_events(node_started)
  RT->>AG: POST entry_point(payload)
  AG-->>RT: result/output
  RT->>MinIO: PUT artifacts (if any)
  RT->>PG: INSERT run_events(node_completed)
  RT->>Redis: SAVE MasterState(updated)
  RT->>PG: UPDATE runs (status=completed)

  %% Observation
  Frontend->>API: GET /engine/runs/{run_id}
  API->>PG: SELECT runs
  API-->>Frontend: RunRead
  Frontend->>API: GET /engine/runs/{run_id}/events
  API->>PG: SELECT run_events ORDER BY timestamp
  API-->>Frontend: RunEventRead[]
```

---

## 4) 前端导航（菜单与页面）
```mermaid
stateDiagram-v2
  [*] --> Login
  Login --> Main: authenticated

  state Main {
    state Sidebar {
      Dashboard --> Runs
      Runs --> Sites
      Sites --> Plans
      Plans --> Agents
      Agents --> Insights
      Insights --> Scheduler
    }

    state Pages {
      state Dashboard
      state Runs {
        [*] --> RunList
        RunList --> RunDetail: select run
      }
      state Sites
      state Plans {
        [*] --> PlanList
        PlanList --> PlanEditorNew: new
        PlanList --> PlanEditorEdit: edit
      }
      state Agents
      state Insights
      state Scheduler
      %% Gateway Admin URLs use explicit prefix '/gateway/*'
      %% Example: /gateway/dashboard, /gateway/models, /gateway/credentials, /gateway/logs, /gateway/quotas, /gateway/playground
    }
  }
```

---

## 5) 本地部署（docker-compose）
```mermaid
flowchart LR
  subgraph host[Developer Host]
    subgraph net[zijin_network]
      fe[frontend:3000]
      be[backend:8000]
      pg[(postgres:5432)]
      redis[(redis:6379)]
      minio[(minio:9000)]
      chroma[chroma:8001]
      scribe[scribe_agent:8080]
    end
  end

  fe --> be
  be --> pg
  be --> redis
  be --> minio
  be --> chroma
  be --> scribe

  %% note: backend CMD: alembic upgrade head && uvicorn ...
```

---

## 6) 数据模型（核心关系）
```mermaid
erDiagram
  SITES ||--o{ RUNS : "site_id"
  PLANS ||--o{ RUNS : "plan_id"
  RUNS ||--o{ RUN_EVENTS : "run_id"
  RUNS ||--o{ ARTIFACTS : "run_id"
  SITES }o..|| PLANS : "default_plan"
  AGENTS }o..o{ PLANS : "referenced in DSL"

  SITES {
    uuid id PK
    string name
    string url
  }
  PLANS {
    uuid id PK
    string name
    string version
  }
  RUNS {
    uuid id PK
    uuid site_id FK
    uuid plan_id FK
    string status
  }
  RUN_EVENTS {
    bigint id PK
    uuid run_id FK
    string event_type
    datetime timestamp
  }
  ARTIFACTS {
    uuid id PK
    uuid run_id FK
    string artifact_type
    string uri
  }
  AGENTS {
    uuid id PK
    string module
    string agent_id
    string version
  }
```

---

> 注：Mermaid 与 PlantUML 表达等价；可根据场景选择其一或并行使用。
