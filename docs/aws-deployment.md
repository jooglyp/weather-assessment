# AWS deployment approach (extra credit)

## Recommendation
- API: ECS Fargate service (FastAPI/Uvicorn container) behind an ALB
- DB: Amazon RDS for PostgreSQL
- Scheduled jobs (ingest + compute-stats): EventBridge Schedule triggering an ECS Task
- Container registry: ECR
- Observability: CloudWatch Logs + Container Insights + alarms (5xx, latency, CPU/mem)

## Why ECS Fargate?
- Good fit for a small stateless API; scales easily.
- Clear separation between always-on API service and scheduled batch tasks.

## Data flow
1. Upload new station files to S3 (or EFS if you prefer POSIX semantics).
2. Scheduled ECS Task downloads data, runs `wx ingest`, then `wx compute-stats`.
3. API serves query traffic from RDS.

## IaC sketch
- Terraform or CDK can provision: VPC, subnets, ALB, ECS cluster/service/task defs, RDS, IAM, EventBridge schedules, and alarms.

## Tradeoffs / alternatives
- App Runner is simpler for HTTP services but less flexible for scheduled tasks.
- Lambda is possible but larger datasets + DB connections can be trickier.
