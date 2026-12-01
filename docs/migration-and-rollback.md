# Kế hoạch migration và rollback (chuẩn bị trước cutover)

## Nguồn / trạng thái trước

- Source: `ng-trng-phcc/md05_ss13_bai_01`, commit
  `2c2d09f997ef5d3210ee240a68b7ba26dae3b2cc`, thư mục `backend/`.
- Native backend PID 3674, `/home/deploy/ss13-bai-01/ecommerce-backend.jar`.
- Start cũ: `/home/deploy/ss13-bai-01/scripts/start-backend.sh`.
- Stop: xác minh exact `/proc/PID/cmdline`, SIGTERM và chờ exit (script cũ có thể
  coi zombie là alive; migration dùng kiểm tra trạng thái an toàn thay thế).
- Prometheus cũ `ss13-bai01-prometheus`, image v3.16.0, Compose `ss13-bai-01`.
- Args cũ: config.file `/etc/prometheus/prometheus.yml`, storage path `/prometheus`.
- Config gốc: `/home/deploy/ss13-bai-01/prometheus/prometheus.yml`, jobs backend/node,
  global interval 15s. Retention mặc định 15d giữ nguyên, không rule file bổ sung.
- Volume lịch sử **`ss13-bai-01_prometheus-data`**.
- Node Exporter v1.13.1 giữ chạy ở `172.17.0.1:9100` (project riêng, không phải
  service thứ ba). UFW rule bridge cũ giữ để rollback.

## Trình tự

1. Maven build/test trên openSUSE; image Temurin JRE 21.0.13.1 patch tag; Java chạy
   UID10001, max heap 256 MiB; không Maven/JDK trong runtime.
2. Deploy riêng `ecommerce-api` trên default bridge mới, **không publish 8080**.
   Verify products, health, metrics qua service DNS bằng helper container `--rm`.
3. Backup config/Compose/args và query lịch sử tại timestamp trước migration.
   `scripts/capture-baseline.py` ghi `migration-baseline.json` và backup timestamped.
4. Validate full Compose với migration override và Prometheus config bằng cùng
   promtool v3.16.0. Chuẩn bị rule UFW source/subnet/bridge mới → 172.17.0.1:9100.
5. Graceful stop writer Prometheus cũ. Xác minh stopped trước mọi writer mới.
6. Archive TSDB **khi writer đã dừng**, read-only volume → backup tar.gz trên guest.
   Helper chỉ chạy tar, không Prometheus, không privileged hoặc Docker socket.
7. Xác minh native PID rồi SIGTERM backend cũ. Giữ JAR/source/log/config cũ.
8. Start hai service project mới **với external historical volume override**.
   Kiểm tra volume name thật, hai targets UP và truy vấn historical sample khớp
   chính xác với kết quả baseline tại cùng timestamp.
9. Bất kỳ lỗi trong migration: trap dừng writer mới trước khi start writer cũ,
   khôi phục native backend và kiểm tra cả jobs UP. Không report PASS nếu rollback
   chưa phục hồi môi trường.

## Vì sao phải có override?

Base `docker-compose.yml` tự tạo project-scoped volume cho clean deployment.
Để migration dùng historical volume, luôn chạy:

```bash
cd /home/deploy/ss13-bai-04
docker compose -f docker-compose.yml -f docker-compose.migration.yml up -d
```

Không chỉ dựa vào cùng logical key `prometheus-data`; project khác sẽ tạo volume
khác. Không dùng `down -v`, prune, hay hai writer cùng volume.

## Rollback chính xác

```bash
ssh rikkei-deploy /home/deploy/ss13-bai-04/scripts/rollback.sh
```

Script stop stack mới (giữ container/network/volume), start native JAR cũ và
`docker start ss13-bai01-prometheus`, đợi backend/node targets UP. Config runtime
cũ không bị sửa nên vẫn scrape `host.docker.internal:8080`. Rule cũ vẫn tồn tại.
Nếu không tiếp tục project mới, xóa chỉ rule mới khi network còn tồn tại:

```bash
ssh rikkei-staging 'sudo /home/deploy/ss13-bai-04/scripts/node-firewall.sh remove'
```

TSDB backup là phương án phục hồi sự cố dữ liệu, không cần restore vào trạng thái
thành công. Không giải nén archive đè lên TSDB khi bất kỳ Prometheus writer nào
đang chạy. Archive và backups nằm ngoài Git; đường dẫn cụ thể trong baseline log.

## Time-series identity

Giữ job `backend`, nhưng instance đổi từ `host.docker.internal:8080` sang
`ecommerce-api:8080`: **series mới**, không tự merge lịch sử. Kiểm thử lịch sử dùng
instance cũ và timestamp đã ghi. Nhãn `environment=staging` chỉ là demo reload;
được gỡ và reload lại ở trạng thái cuối, cũng tạo series identity tạm riêng.

## Cutover đã thực hiện

- Backup directory: `/home/deploy/ss13-bai-04/backups/20261201T200539Z/`.
- TSDB archive: `prometheus-tsdb-stopped.tar.gz`, tạo lúc writer cũ đã stopped.
- SHA-256 archive:
  `e03fda13574880aaf2e8fefd0b0f7afe8f38d58b02de98d3fb88d32c6d4c46a2`.
- Prometheus cũ dừng clean exit 0; native PID 3674 nhận SIGTERM, không forced kill.
- Query lịch sử tại timestamp **1796155419** khớp chính xác trước/sau migration:
  up instance backend cũ, 8 JVM memory series của instance cũ, up node.
- Network mới **ss13-compose-monitoring_default**, bridge **br-e6b5a480fc76**,
  subnet **172.19.0.0/16**; hai services dùng network này.
- Rule mới chỉ cho subnet/interface đó tới **172.17.0.1:9100/tcp**; rule bridge cũ
  giữ cho rollback, không đổi SS10_UFW_DOCKER hoặc external UFW allowances.
- Không rollback trong trạng thái thành công; procedure đã chuẩn bị và kiểm tra
  cú pháp, không tuyên bố đã test full disaster restore/reboot.

### Ghi chú công cụ chẩn đoán

BusyBox wget của image Prometheus báo `bad address` cho URL service dù nslookup
resolve đúng. Curl từ image JRE có sẵn trả 200 qua chính service name; Prometheus
Go runtime scrape cũng UP. Không dùng static IP/localhost để thay target, không
thêm tool vào image production. Các helper chạy `--rm` và đã được xóa tự động.

Lần kiểm tra reload đầu tiên gặp lỗi parser Python 3.10 với timestamp RFC3339
nanosecond của Prometheus; HTTP reload đã trả 200 nhưng script chưa hoàn tất
verification nên không coi lần đó là PASS. Đã sửa parser chỉ chuẩn hóa precision
để so sánh thời gian, kiểm tra lại toàn bộ trước/sau và chụp lại bằng chứng thật.
