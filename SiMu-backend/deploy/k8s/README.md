# Развёртывание SiMu в Kubernetes

## Вариант 1: локально на kind (проверка манифестов)

```bash
bash scripts/k8s/up.sh
kubectl -n simu get pods
curl http://localhost:8081/actuator/health
```

Скрипт создаёт кластер `simu`, ставит ingress-nginx, собирает образы, загружает их в kind,
генерирует секрет из `.env` и применяет overlay `overlays/kind`: приложение и зависимости
(PostgreSQL, Redis, Kafka, MinIO, MailHog) в одном namespace, данные в `emptyDir`.

Требования: 6+ ядер, 10+ ГБ свободной памяти, kind и kubectl.

### Что поднимается

Namespace `simu`: 5 сервисов (1 реплика), 4 × PostgreSQL, Redis, Kafka (KRaft, 1 узел),
MinIO, MailHog, Job инициализации бакета. HPA отключены (в kind нет metrics-server),
NetworkPolicy не применяются (мешают ingress-nginx в другой namespace).

Проверено на Windows + kind v0.33: 14/14 подов Ready, `signup / music / playlists` через
ingress отвечают 200.

### Доступ

Ingress слушает хост `simu.local` на порту 8081. Либо добавьте
`127.0.0.1 simu.local` в `C:\Windows\System32\drivers\etc\hosts`, либо передавайте заголовок:

```bash
curl -H 'Host: simu.local' http://localhost:8081/actuator/health
```

### Если что-то не поднялось

| Симптом | Причина | Решение |
|---|---|---|
| `ImagePullBackOff` у minio | Docker Hub больше не отдаёт `minio/minio` | манифесты используют `bitnamilegacy/minio`, образ загружается в kind локально |
| Поды БД `0/1` | readiness `pg_isready -U postgres` | исправлено: `pg_isready` без пользователя |
| Kafka в CrashLoop | Service не публиковал порт контроллера 9093 | исправлено: в Service два порта |
| `Connection refused` на 8081 | ingress-nginx вставал на worker, а порт опубликован на control-plane | `up.sh` закрепляет контроллер на control-plane |
| MinIO `file access denied` | нет writable-тома | добавлен emptyDir + fsGroup 1001 |

## Вариант 2: кластер (k3s / managed)

```bash
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
kubectl apply -f deploy/k8s/base/namespace.yaml
bash scripts/k8s/secret.sh              # генерирует base/secret.yaml из .env (не коммитится)
kubectl apply -f deploy/k8s/base/secret.yaml
kubectl apply -f deploy/k8s/base/migrations.yaml
kubectl wait --for=condition=complete job -l role=migration -n simu --timeout=300s
kubectl apply -k deploy/k8s/base
```

Stateful-компоненты (PostgreSQL, Kafka, Redis, MinIO) в base намеренно не описаны:
в кластере их ставят операторами (CloudNativePG, Strimzi, Bitnami) или берут managed.
В `configmap.yaml` подставьте реальные адреса.

## Миграции

Deployment'ы стартуют с `SPRING_LIQUIBASE_ENABLED=false`. Схему применяют Job'ы из
`migrations.yaml` — тот же образ с `--app.migrate-only=true` (хук в модуле `common`):
контекст поднимается, Liquibase отрабатывает, процесс выходит с кодом 0.
Порядок выката: Job → complete → rolling update.

## Пробы

- `/actuator/health/liveness` — процесс жив;
- `/actuator/health/readiness` — БД и Redis доступны;
- `/actuator/health` — полный статус.

## Образы

CI пушит `ghcr.io/<owner>/simu-<module>:<sha>`. В манифестах стоит `:latest`;
в пайплайне тег подставляется через `kustomize edit set image` (шаг `manifests`).

## Что дальше

- `kube-prometheus-stack`: аннотации `prometheus.io/scrape` уже стоят на Deployment;
- Tempo/Jaeger для трейсинга (`TRACING_ENABLED=true`, `OTLP_ENDPOINT`);
- sealed-secrets или Vault вместо `secret.yaml`;
- ArgoCD/Flux для GitOps.