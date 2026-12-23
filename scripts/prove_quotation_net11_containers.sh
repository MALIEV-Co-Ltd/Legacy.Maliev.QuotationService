#!/usr/bin/env bash
# Actual Dockerfile qualification against one exact, isolated ServiceDefaults checkout.
set -euo pipefail
: "${EXPECTED_HEAD:?}" "${DEFAULTS_SHA:?}" "${CONTRACTS_SHA:?}"
test "$(git rev-parse HEAD)" = "$EXPECTED_HEAD"
test "$(git -C .dependencies/Legacy.Maliev.ServiceDefaults rev-parse HEAD)" = "$DEFAULTS_SHA"
test "$(git -C .dependencies/Legacy.Maliev.CompatibilityContracts rev-parse HEAD)" = "$CONTRACTS_SHA"
prefix="quotation-proof-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-${DEFAULTS_SHA:0:8}"
api="$prefix-api"
runner="$prefix-runner"
pg="$prefix-pg"
good="$prefix-good"
bad="$prefix-bad"
migration="$prefix-migration"
network="$prefix-net"
cleanup() {
  docker rm -f "$good" "$bad" "$migration" "$pg" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
  docker image rm "$api" "$runner" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker build --pull --tag "$api" -f Legacy.Maliev.QuotationService.Api/Dockerfile .
docker build --pull --tag "$runner" -f Legacy.Maliev.QuotationService.MigrationRunner/Dockerfile .
for image in "$api" "$runner"; do
  user="$(docker image inspect --format '{{.Config.User}}' "$image")"
  [[ "$user" =~ ^[1-9][0-9]*$ ]]
  docker run --rm --network none --entrypoint dotnet "$image" --list-runtimes | tee "/tmp/$image-runtime"
  grep -Eq '^Microsoft.NETCore.App 11\.0\.[0-9]+ ' "/tmp/$image-runtime"
  docker image inspect --format 'image={{.Id}} user={{.Config.User}}' "$image"
done
grep -Eq '^Microsoft.AspNetCore.App 11\.0\.[0-9]+ ' "/tmp/$api-runtime"
docker network create --internal "$network" >/dev/null
# Same immutable official PostgreSQL fixture index as existing native tests.
fixture_password="$(openssl rand -hex 24)"
docker run -d --name "$pg" --network "$network" \
  -e POSTGRES_USER=qualification -e "POSTGRES_PASSWORD=$fixture_password" -e POSTGRES_DB=qualification \
  public.ecr.aws/docker/library/postgres@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 >/dev/null
for i in {1..40}; do
  if docker exec "$pg" pg_isready -U qualification -d qualification >/dev/null 2>&1; then break; fi
  test "$i" -lt 40; sleep 1
done
# No credentials, live data, external network or host mounts are used at runtime.
public_key="$(openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 2>/dev/null | openssl pkey -pubout 2>/dev/null | base64 -w0)"
conn="Host=$pg;Database=qualification;Username=qualification"
common=(
  --network "$network"
  -e ASPNETCORE_ENVIRONMENT=Production -e DOTNET_ENVIRONMENT=Production
  -e "PGPASSWORD=$fixture_password"
  -e "ConnectionStrings__QuotationDbContext=$conn"
  -e "ConnectionStrings__QuotationRequestDbContext=$conn"
  -e Cache__RedisEnabled=false -e Observability__RuntimeMetricsEnabled=false
  -e MALIEV_OBSERVABILITY_STANDBY=true -e GoogleAnalyticsMeasurementProtocol__Enabled=false
  -e Jwt__Issuer=https://qualification.invalid -e Jwt__Audience=https://qualification.invalid/services
)
docker run -d --name "$good" "${common[@]}" -e "Jwt__PublicKey=$public_key" "$api" >/dev/null
ip="$(docker inspect --format "{{(index .NetworkSettings.Networks \"$network\").IPAddress}}" "$good")"
test -n "$ip"
for i in {1..45}; do
  if result="$(curl -fsS --connect-timeout 1 --max-time 2 "http://$ip:8080/quotation/liveness" 2>/dev/null)" && [[ "$result" == "Healthy" ]]; then break; fi
  test "$i" -lt 45; test "$(docker inspect --format '{{.State.Running}}' "$good")" = true; sleep 1
done
curl -fsS --connect-timeout 1 --max-time 5 "http://$ip:8080/quotation/readiness" >/dev/null
echo "Actual API Docker container: Production liveness and readiness pass (isolated synthetic DB)."
# Invalid PEM must exit exactly one, not expose source marker or stack trace.
marker="synthetic-container-privacy-$prefix"
invalid="$(printf '%s' "$marker" | base64 -w0)"
docker run -d --name "$bad" "${common[@]}" -e "Jwt__PublicKey=$invalid" "$api" >/dev/null
test "$(timeout 30 docker wait "$bad")" = 1
docker logs "$bad" >"/tmp/$bad.log" 2>&1
python3 -B - "/tmp/$bad.log" "$marker" <<'PY'
import json, pathlib, sys
p=pathlib.Path(sys.argv[1])
if p.stat().st_size > 65536:
    raise ValueError("container startup output exceeded bound")
s=p.read_text()
assert sys.argv[2] not in s and "Unhandled exception" not in s and "   at " not in s
records=[]
for line in s.splitlines():
    try:
        value=json.loads(line)
    except ValueError:
        continue
    if isinstance(value,dict) and value.get("eventId")==5102:
        records.append(value)
assert len(records)==1
r=records[0]
assert r.get("severity")=="CRITICAL" and r.get("EventName")=="StartupFailure" and r.get("Operation")=="HostInitialization"
assert r.get("exceptionType")=="System.ArgumentException" and "State" not in r and "Exception" not in r
PY
echo "Actual API Docker container: invalid PEM refuses startup with exact safe event and exit 1."
docker run -d --name "$migration" --network none "$runner" >/dev/null
test "$(timeout 30 docker wait "$migration")" = 2
docker logs "$migration" >"/tmp/$migration.log" 2>&1
grep -Fx 'Migration failed (MigrationConfigurationException). No database credentials or target coordinates were logged.' "/tmp/$migration.log"
test "$(wc -l <"/tmp/$migration.log")" = 1
echo "Actual migration-runner Docker container: no configuration refuses execution without network, exit 2."
