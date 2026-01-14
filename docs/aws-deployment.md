# AWS deployment approach (wx-service)

Repo: https://github.com/jooglyp/weather-assessment

This document describes a practical, production-oriented way to deploy the API, database, and scheduled ingestion/stat computation to AWS while keeping the same “container-first” posture used locally with Docker Compose.

## Goals

- Run the **API** continuously (always-on).
- Run **ingest** and **compute-stats** as **scheduled, one-off jobs** (no cron host).
- Use a **managed Postgres** database (no self-managed EC2).
- Keep secrets out of source control and out of images.
- Maintain a simple, repeatable deployment story.

## Target architecture (high level)

1. **Compute (containers):** Amazon **ECS on Fargate**
   - One **service** for the API.
   - Separate **tasks** for migrations, ingestion, and stats computation.

2. **Database:** Amazon **RDS for PostgreSQL** (or Aurora PostgreSQL)
   - Private subnets, not publicly accessible.
   - Security groups allow traffic only from ECS tasks.

3. **Scheduling:** Amazon **EventBridge Scheduler** → **ECS RunTask**
   - Runs `ingest` and `compute-stats` on a schedule (e.g., nightly).
   - Optionally runs migrations as an explicit “release step” task.

4. **Artifacts & input data:** Amazon **S3**
   - Store the raw `wx_data` (and `yld_data` if used) in S3.
   - Job tasks download inputs at runtime (simplest) or stream line-by-line.

5. **Secrets & config:** AWS **Secrets Manager** (and/or SSM Parameter Store)
   - DB credentials and any API config injected into ECS task definitions.

6. **Ingress & TLS:** **Application Load Balancer (ALB)** + **ACM**
   - ALB terminates TLS and routes traffic to the API service.

7. **Observability:** **CloudWatch Logs**
   - API and job task logs centralized.
   - Optional alarms for task failures, latency, and 5xx rates.

## Service mapping

### 1) API (FastAPI/Uvicorn)

**AWS components**
- ECS Cluster (Fargate)
- ECS Service + Task Definition
- ALB + Target Group
- CloudWatch Logs

**Deployment behavior**
- The API container runs continuously.
- Health checks route `/health` (or equivalent) on the target group.

**Configuration**
- `WX_DB_URL` should point to the **RDS endpoint**.
- `WX_API_HOST=0.0.0.0`, `WX_API_PORT=8000` (internal container values).

### 2) Database (Postgres)

**AWS components**
- RDS for PostgreSQL in private subnets
- DB Subnet Group
- Security Group(s)

**Key behaviors**
- Security group rule: allow inbound `5432/tcp` from the ECS task security group.
- Use automated backups and Multi-AZ if the environment requires higher availability.

### 3) Migrations (Alembic)

**AWS components**
- ECS “RunTask” one-off task (same image or a dedicated job image)
- Triggered during deploy (CI/CD) or as an explicit manual step

**Recommended approach**
- Keep migrations explicit: run once per release, not on every container start.

### 4) Ingest job (scheduled)

**AWS components**
- EventBridge Scheduler rule (cron)
- ECS RunTask target

**Runtime**
- Task downloads input files from S3 to ephemeral storage.
- Runs: `wx ingest --data-dir /tmp/wx_data` (or equivalent).

### 5) Compute-stats job (scheduled)

**AWS components**
- EventBridge Scheduler rule (cron)
- ECS RunTask target

**Runtime**
- Runs: `wx compute-stats`

## Networking and security (VPC)

- Place ECS tasks and RDS in the **same VPC**.
- ECS tasks run in **private subnets** with NAT egress if they need to reach S3/APIs.
- RDS runs in **private subnets** and is not publicly accessible.
- Use **security groups** as the primary access control boundary.

## Secrets and configuration

- Store DB password (and optionally full DB URL parts) in **Secrets Manager**.
- In ECS Task Definitions, inject secrets as environment variables.
- The application should construct `WX_DB_URL` from injected values or accept a full `WX_DB_URL` secret.

## CI/CD and infrastructure-as-code

### CI/CD (example: GitHub Actions)

- Build Docker image → push to ECR
- Deploy:
  - Update ECS service task definition (API)
  - Run migration task (one-off)
  - Optionally run a smoke test task
- Promote to next environment (dev → stage → prod) via environment approvals.

### IaC

Use Terraform or AWS CDK to provision:
- VPC, subnets, route tables, NAT, security groups
- RDS instance + subnet group
- ECR repo
- ECS cluster, task definitions, service, ALB
- EventBridge Scheduler rules for ingest/compute-stats
- CloudWatch log groups + alarms

## Operational runbook (golden path)

1. Provision infra (Terraform/CDK).
2. Upload data to S3 (one-time for initial seed; then incremental).
3. Deploy API image to ECS service.
4. Run migrations as an ECS one-off task.
5. Trigger ingest task once manually (validate row counts).
6. Trigger compute-stats task once manually (validate stats table).
7. Enable EventBridge schedules for ongoing ingest/stats.
8. Confirm API routes:
   - `/docs` for OpenAPI UI
   - `/api/weather` and `/api/weather/stats` for data

## Notes and options

- **S3 vs EFS:** S3 is preferred for simplicity. Use EFS only if you need shared POSIX file semantics.
- **RDS access for debugging:** prefer Session Manager / bastion patterns rather than opening RDS publicly.
- **Scaling:** API can autoscale on CPU or ALB request metrics; jobs scale by concurrency (number of scheduled tasks).

## References (AWS docs)

- EventBridge Scheduler triggering ECS tasks (RunTask target): https://aws.amazon.com/blogs/containers/migrate-cron-jobs-to-event-driven-architectures-using-amazon-elastic-container-service-and-amazon-eventbridge/
- ECS: Inject secrets from Secrets Manager into task definitions: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/specifying-sensitive-data-tutorial.html
- ECS: Sensitive data via Secrets Manager/Parameter Store: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/specifying-sensitive-data.html
- RDS: Creating/connecting to PostgreSQL (private VPC best practice): https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_GettingStarted.CreatingConnecting.PostgreSQL.html
- RDS: Security groups access control: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.RDSSecurityGroups.html
