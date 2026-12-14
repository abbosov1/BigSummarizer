# BigSummarizer — Production Deployment Guide

## 1. Prerequisites
- Linux host with Docker & Docker Compose v2
- 100% self-hosted — zero paid cloud APIs required

## 2. Environment Setup
```bash
cp .env.example .env
# Generate a strong JWT_SECRET_KEY (64+ random characters) and set POSTGRES_PASSWORD
# For automatic HTTPS via Caddy, set SITE_ADDRESS=yourdomain.com
```

## 3. Launch Production Stack
```bash
docker compose -f docker-compose.prod.yml up -d --build
```

With Prometheus & Grafana monitoring:
```bash
docker compose -f docker-compose.prod.yml --profile monitoring up -d --build
```

## 4. Backup & Restore
```bash
# Create backup
bash scripts/backup_restore.sh backup ./backups

# Restore backup
bash scripts/backup_restore.sh restore ./backups/bigsummarizer_<ts>.sql ./backups/storage_<ts>.tar.gz
```
