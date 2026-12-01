# MD05 · SS13 · Bài 04 — Docker Compose monitoring stack

Container hóa backend E-commerce có sẵn, scrape bằng Docker service DNS và
chứng minh **HTTP hot reload không restart Prometheus**. Giữ dữ liệu lịch sử,
job Node Exporter, SSH/UFW và source các bài trước.

## 1. Nguồn và kiến trúc

- Source: <https://github.com/ng-trng-phcc/md05_ss13_bai_01>, commit
  **`2c2d09f997ef5d3210ee240a68b7ba26dae3b2cc`**, chỉ sao chép `backend/`.
- Giữ Maven, Java **21**, Spring Boot **3.5.16**, product API, Actuator,
  Micrometer registry và cả 4 tests. Java source, tests và pom.xml so sánh
  byte-for-byte tại [`docs/source-integrity.json`](docs/source-integrity.json).
- Chỉ thêm `exclude: env,shutdown` vào exposure; không thay nghiệp vụ/database.
- Host: openSUSE; Docker chạy **trong VM Ubuntu 22.04.5** `rikkei-staging`,
  `staging-server`, **192.168.122.187**, 2 vCPU/~1.9 GiB RAM.
- Docker **29.10.1**, Compose **v5.8.1**; không cài infrastructure mới ngoài stack.

```text
workstation browser → SSH localhost:9090 → Ubuntu 127.0.0.1:9090
                                                │
Compose ss13-compose-monitoring_default (bridge 172.19.0.0/16)
  ├─ prometheus :9090 ── Docker DNS ──> ecommerce-api :8080
  │     │                             /actuator/prometheus
  │     ├─ readonly config bind       /api/products, /api/products/{id}
  │     └─ historical TSDB volume      no host-published ports
  └─ host.docker.internal:9100 → Node Exporter riêng trên host gateway
```

**Đúng hai services** trong Compose: `ecommerce-api` và `prometheus`. Node Exporter
v1.13.1 của Bài 03 là project riêng, giữ chạy, không thêm thành service thứ ba.

## 2. Dockerfile và build

[`backend/Dockerfile`](backend/Dockerfile) dùng workflow JAR đã build/test trên
workstation, tránh compile trong VM 2 GB. Final runtime chỉ có Temurin JRE,
không Maven/JDK; UID/GID **10001**, exec-form ENTRYPOINT, `/app`, port 8080,
heap tối đa **256 MiB**, metaspace 128 MiB, container memory limit 512 MiB.

```dockerfile
FROM eclipse-temurin:21.0.13.1_2-jre-jammy
WORKDIR /app
COPY --chown=10001:10001 target/ecommerce-backend.jar /app/ecommerce-backend.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-Xms64m", "-Xmx256m", "-XX:MaxMetaspaceSize=128m", "-jar", "/app/ecommerce-backend.jar"]
```

Image ứng dụng: **`ss13-ecommerce-api:1.0`**. Base patch tag được xác minh trong
build log với digest
`sha256:a1f290685211bdddc1bae17d9de360807e6e2c21db84111d9420416786905e9c`.
Prometheus giữ **v3.16.0**, digest
`sha256:e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06`.

```bash
# HOST
mvn -B -f backend/pom.xml clean verify
# 4 tests, 0 failures/errors/skips; backend/target/ecommerce-backend.jar
```

`.dockerignore` chỉ cho Dockerfile và executable JAR vào build context;
`.gitignore` loại JAR, target/cache, backup archive và credentials.

## 3. Complete Compose và cấu hình cuối

[`docker-compose.yml`](docker-compose.yml):

```yaml
name: ss13-compose-monitoring
services:
  ecommerce-api:
    build:
      context: ./backend
    image: ss13-ecommerce-api:1.0
    expose:
      - "8080"
    restart: unless-stopped
    mem_limit: 512m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

  prometheus:
    image: prom/prometheus:${PROMETHEUS_VERSION:-v3.16.0}
    ports:
      - "127.0.0.1:9090:9090"
    extra_hosts:
      - "host.docker.internal:host-gateway"
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.enable-lifecycle'
      - '--no-config.auto-reload'
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    restart: unless-stopped

volumes:
  prometheus-data:
```

[`docker-compose.migration.yml`](docker-compose.migration.yml):

```yaml
volumes:
  prometheus-data:
    external: true
    name: ${EXISTING_PROMETHEUS_VOLUME:?Set verified historical volume in .env}
```

`.env` thực tế được tạo từ `.env.example`: version v3.16.0 và existing volume
**`ss13-bai-01_prometheus-data`**. Base Compose tự tạo volume riêng để clean setup
có thể tái hiện; migration **luôn** dùng override để không tạo nhầm volume rỗng.

[`prometheus.yml`](prometheus.yml), final không giữ nhãn demo:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'backend'
    metrics_path: '/actuator/prometheus'
    static_configs:
      - targets: ['ecommerce-api:8080']

  - job_name: 'node'
    metrics_path: '/metrics'
    static_configs:
      - targets: ['host.docker.internal:9100']
```

## 4. Trả lời bảy câu hỏi của bài

1. **Hai service giao tiếp thế nào?** Compose tự tạo default bridge và DNS nội
   bộ; Prometheus gọi `http://ecommerce-api:8080/actuator/prometheus` trên cùng
   network. Runtime đã xác minh cả hai container thuộc `ss13-compose-monitoring_default`.
2. **Vì sao service-name DNS?** `localhost` là chính container Prometheus; static
   container IP có thể đổi khi recreate. Service alias ổn định và DNS cập nhật
   địa chỉ endpoint. Không dùng host gateway cho E-commerce; hostname đó chỉ dành
   cho Node Exporter ngoài Compose.
3. **Bind mount hoạt động thế nào?** Source `./prometheus.yml` là file trên
   **Ubuntu Docker host**, destination `/etc/prometheus/prometheus.yml` ở trong
   container. `ro` ngăn ghi từ container; user có quyền trên host vẫn sửa được.
   File openSUSE không tự đồng bộ sang Ubuntu: phải transfer/update rõ ràng.
4. **Sửa file có tự áp dụng không?** Không trong cấu hình này: auto reload đã
   disable. File được nhìn thấy ngay qua bind mount nhưng active runtime config
   chỉ đổi sau reload. Ghi in-place + fsync giữ inode; atomic replace có thể để
   single-file bind đọc inode cũ, không nên nhầm điều đó với lỗi Prometheus.
5. **Lệnh HTTP reload?** `curl -X POST http://127.0.0.1:9090/-/reload`, sau
   `promtool check config`. Lệnh đầy đủ bên dưới.
6. **Vì sao cần lifecycle flag?** `--web.enable-lifecycle` cho phép HTTP reload
   (disabled mặc định). Flag cũng cho phép **shutdown `/-/quit`**. Không bật admin
   API. Restart là cách khác nhưng không cần; **SIGHUP** cũng hỗ trợ reload.
7. **Vì sao không public?** Người truy cập có thể reload hoặc shutdown monitoring;
   UI/API còn lộ metadata và metrics. Chỉ publish Ubuntu loopback + SSH tunnel,
   chỉ tin cậy các container/users có quyền vào private Compose network.

`expose: 8080` chỉ tài liệu hóa internal port, không publish và không phải access
control. Không có `ports` ở backend; container khác cùng trusted network vẫn
truy cập được. DNS không phải cơ chế authentication.

## 5. Migration và dữ liệu lịch sử

Kế hoạch trước cutover và command rollback tại
[`docs/migration-and-rollback.md`](docs/migration-and-rollback.md).

Đã build/test image và API nội bộ trước khi stop cũ; backup config/Compose/args,
graceful stop Prometheus cũ, archive TSDB read-only **khi writer đã dừng**, stop
native backend bằng PID identity + SIGTERM, start stack mới với external volume.
**Không có hai Prometheus writer đồng thời**, không down -v/prune/xóa history.

Backup guest: `/home/deploy/ss13-bai-04/backups/20261201T200539Z/`, có config cũ và
`prometheus-tsdb-stopped.tar.gz`. Native JAR/source/config và container cũ giữ lại.
Old Prometheus clean exit **0**, old native PID **3674** đã dừng.

Tại timestamp **1796155419**, query backend cũ `up`, tám `jvm_memory_used_bytes`
series và node `up` trả **kết quả khớp chính xác trước/sau migration**.
Đổi target làm instance đổi từ `host.docker.internal:8080` thành
`ecommerce-api:8080`: **series identity mới, không tự merge**. History instance cũ
vẫn query được trong retention **15 ngày** vốn có.

Node Exporter giữ `172.17.0.1:9100`. Thêm duy nhất rule mới cho bridge
**br-e6b5a480fc76**, source **172.19.0.0/16**, destination **172.17.0.1:9100/tcp**.
Rule bridge cũ giữ để rollback; không mở 9100 toàn cục hoặc sửa SS10_UFW_DOCKER.

## 6. Hot reload thật — file visibility khác active config

Quy trình [`scripts/hot-reload.py`](scripts/hot-reload.py):

1. Record ID, StartedAt, direct `/metrics` process start/reload timestamp, active
   API config và target state.
2. Validate candidate, thêm tạm `environment: staging` vào backend static labels,
   update Ubuntu file **giữ inode**, checksum host/container bằng nhau.
3. Trước POST: mounted file có nhãn mới, `/api/v1/status/config` vẫn **chưa có**;
   backend/node UP. Chụp ảnh trạng thái thật này.
4. HTTP POST trả **200**, body trống bình thường. Kiểm tra API config có nhãn,
   đợi scrape sau reload, target vẫn UP.
5. So sánh ID, StartedAt, process start và RestartCount **không đổi**, reload
   timestamp tăng và successful=1.
6. Restore final file không nhãn demo, validate + HTTP reload lần nữa, kiểm tra
   jobs/history và checksum khớp source đã submit.

Chi tiết máy đọc được: [`docs/hot-reload.json`](docs/hot-reload.json). Một lỗi
parser timestamp Python 3.10 ban đầu đã được sửa; bài không coi HTTP 200 đơn lẻ
là PASS, đã chạy lại full verification và chụp lại ảnh sau sửa.

| Chỉ số | Before | After / restored |
|---|---|---|
| Container ID | `24c1cb0722c901762fe114e62f66921154bc43f7144594890c7c8e4fe143f17b` | Không đổi |
| StartedAt | `2026-12-01T20:12:57.866550181Z` | Không đổi |
| process_start_time_seconds | **1796155977.09** | **1796155977.09** |
| RestartCount | **0** | **0** |
| Reload success timestamp | 1796156398.1828058 | apply **1796156426.9672322**, restore **1796156470.5542274** |
| Reload successful | 1 | 1 |
| Bind file inode | 551007 | 551007 |

Snapshot PromQL cuối: backend up=**1**, scrape_samples_scraped=**108**,
`/api/products` HTTP 200 counter=**12**, 8 JVM memory series; node up=**1**.

## 7. Runtime/security verification

| Kiểm tra | Kết quả |
|---|---|
| Products list / product 1 | HTTP 200, catalog gốc 4 sản phẩm |
| Health / Actuator Prometheus | 200 UP / 200 exposition JVM thật |
| Docker service DNS | `ecommerce-api` resolve endpoint qua 127.0.0.11 |
| Backend target | `http://ecommerce-api:8080/actuator/prometheus`, UP, lastError rỗng |
| Node target | UP, instance host.docker.internal:9100 |
| JVM / HTTP metrics | Có JVM memory và product request counters sau request thật |
| Config bind | RW=false; ghi từ container bị `Read-only file system`; SHA-256 khớp |
| Lifecycle / auto reload / admin API | true / **false** / false |
| External guest-IP:8080 | Curl exit **7**, không listener; không bỏ UFW allow 8080 cũ |
| External guest-IP:9090 / :9100 | Curl exit **28**, timeout; HTTP 000 |
| Tunnel localhost:9090 | Ready HTTP 200 |
| SSH/UFW | SSH hoạt động, UFW active; root login/password auth vẫn disabled |

BusyBox wget có lỗi resolve URL service trong diagnostic image, trong khi nslookup
đúng. Dùng disposable curl helper từ image JRE đã có (không cài tools vào production),
và xác minh **Prometheus Go scraper thật UP qua chính DNS service name**. Không
đổi target sang static IP để né bài tập. Helper chạy `--rm` và đã loại bỏ.

## 8. Commands vận hành (HOST → Ubuntu)

```bash
# Transfer build/config: chạy sau mvn verify trên host
ssh rikkei-deploy 'mkdir -p /home/deploy/ss13-bai-04/{backend/target,scripts,docs,backups}'
scp docker-compose*.yml prometheus.yml .env.example rikkei-deploy:/home/deploy/ss13-bai-04/
scp backend/Dockerfile backend/.dockerignore rikkei-deploy:/home/deploy/ss13-bai-04/backend/
scp backend/target/ecommerce-backend.jar rikkei-deploy:/home/deploy/ss13-bai-04/backend/target/
scp scripts/* rikkei-deploy:/home/deploy/ss13-bai-04/scripts/

# ĐÃ MIGRATE: start/stop đúng project và đúng historical volume
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh up -d --build'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh stop -t 60'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh logs --tail=100'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh exec -T prometheus promtool check config /etc/prometheus/prometheus.yml'

# Ubuntu host file update: dùng write-in-place, không atomic rename
# Validate + reload qua HTTP, không docker restart:
ssh rikkei-deploy /home/deploy/ss13-bai-04/scripts/reload-prometheus.sh
ssh rikkei-deploy /home/deploy/ss13-bai-04/scripts/verify.sh
curl -fsS http://127.0.0.1:9090/api/v1/targets

# Tunnel nếu chưa có; không start duplicate tunnel khi port 9090 đã dùng
ssh -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:9090:127.0.0.1:9090 rikkei-deploy
# UI: http://localhost:9090/targets

# Rollback, chỉ khi cần: stop new writer trước khi start old writer
ssh rikkei-deploy /home/deploy/ss13-bai-04/scripts/rollback.sh
```

Lệnh HTTP đầy đủ trên Ubuntu (lifecycle trusted-only):

```bash
curl --fail-with-body -sS -o /dev/null -w 'HTTP status: %{http_code}\n' \
  -X POST http://127.0.0.1:9090/-/reload
```

Clean machine: build JAR, `.env` từ example, dùng **base Compose không migration
override** để tạo volume mới. Node job cần Node Exporter riêng; môi trường thực
tế này đã có và giữ nguyên. Không tự dựng replacement cho historical infrastructure.

## 9. Bằng chứng

Ảnh thật **workspace 8**, VS Code/Kitty/Firefox và grim, không image edit, không
agent/credentials. PNG 2560×1440, đọc lại và kiểm tra SHA-256:
[`SHA256SUMS`](homework/session_13/exercise_04/SHA256SUMS).

![Dockerfile](homework/session_13/exercise_04/01_ecommerce_dockerfile.png)
![Compose](homework/session_13/exercise_04/02_docker_compose.png)
![Final config](homework/session_13/exercise_04/03_prometheus_config.png)
![Running services](homework/session_13/exercise_04/04_compose_services_running.png)
![Internal networking](homework/session_13/exercise_04/05_internal_network_verification.png)
![Targets UP](homework/session_13/exercise_04/06_prometheus_target_up.png)
![Before reload](homework/session_13/exercise_04/07_configuration_before_reload.png)
![HTTP reload](homework/session_13/exercise_04/08_http_reload_success.png)
![After reload no restart](homework/session_13/exercise_04/09_configuration_after_reload.png)
![External isolation](homework/session_13/exercise_04/10_network_security.png)

Lệnh thật theo thời gian:
[`linux_commands.txt`](homework/session_13/exercise_04/linux_commands.txt).
Official docs đã đọc: [Management API](https://prometheus.io/docs/prometheus/latest/management_api/)
và [Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

**Bàn giao:** hai Compose services + Node Exporter đang chạy; native backend và
Prometheus cũ stopped, Bài 02 không chạy. Historical data/backups và previous repos
giữ nguyên. Không reboot/full disaster restore để demo; rollback procedure chuẩn
bị và syntax-checked nhưng không tuyên bố đã thực thi ở trạng thái thành công.
