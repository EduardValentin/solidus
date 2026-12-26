#!/usr/bin/env bash
# Deploys one image to the TEST host. Runs there as root, with the GHCR token on standard input.
set -euo pipefail

SRV_ROOT="${SRV_ROOT:-/srv}"
HEALTH_PATH="${HEALTH_PATH:-/api/health}"
API_START_SECONDS=180
POSTGRES_START_SECONDS=120
HEALTHY='{"status":"ok"}'
MINIMUM_FREE_KB=$((3 * 1024 * 1024))

deploy_folder="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
environment_file="${deploy_folder}/env/test.env"
route_file="${SRV_ROOT}/edge/dynamic/investing-research-test.yml"
docker_config=""
route_draft=""

refuse() {
  echo "deploy refused: $1" >&2
  exit 1
}

fail() {
  echo "deploy failed: $1" >&2
  exit 1
}

require_match() {
  local name="$1" pattern="$2" expected="$3"
  [[ "${!name:-}" =~ ${pattern} ]] || refuse "${name} must be ${expected}"
}

require_file() {
  [[ -s "$1" ]] || refuse "$1 is missing or empty; the host's configuration writes it"
}

# Prints the owner's addresses as a list of /32 ranges.
owner_ranges() {
  local octet='(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])'
  local ipv4="^${octet}\\.${octet}\\.${octet}\\.${octet}$"
  local addresses address ranges=""
  read -r -a addresses <<< "${OWNER_SOURCE_IPS//,/ }"
  for address in ${addresses[@]+"${addresses[@]}"}; do
    [[ "${address}" =~ ${ipv4} ]] || return 1
    ranges+="${ranges:+, }${address}/32"
  done
  [[ -n "${ranges}" ]] && printf '%s' "${ranges}"
}

# Keeps the image being deployed and the one that ran before it, of this repository only
remove_old_images() {
  local repository="${APP_IMAGE%@*}" listed deployed previous id tag digest reference
  listed="$(docker image ls --no-trunc --digests --format '{{.ID}} {{.Tag}} {{.Digest}}' "${repository}")" || {
    echo "the old images could not be listed, so none was removed"
    return
  }
  deployed="$(docker image inspect --format '{{.Id}}' "${APP_IMAGE}" 2> /dev/null)" || deployed=""
  previous="$(docker container inspect --format '{{.Image}}' "investing-research-${DEPLOY_ENV}-api" 2> /dev/null)" \
    || previous=""
  # With no other image running, the newest other one is kept; Docker lists the newest first
  if [[ -z "${previous}" || "${previous}" == "${deployed}" ]]; then
    previous="$(awk -v deployed="${deployed}" '$1 != deployed && !found { print $1; found = 1 }' <<< "${listed}")"
  fi
  while read -r id tag digest; do
    [[ -n "${id}" && "${id}" != "${deployed}" && "${id}" != "${previous}" ]] || continue
    reference="${repository}:${tag}"
    [[ "${tag}" != "<none>" ]] || reference="${repository}@${digest}"
    docker image rm "${reference}" > /dev/null 2>&1 < /dev/null \
      || echo "could not remove the old image ${reference}, so it stays"
  done <<< "${listed}"
}

require_free_space() {
  local data_root free_kb
  data_root="$(docker info --format '{{.DockerRootDir}}')" || fail "Docker did not say where it keeps its data"
  free_kb="$(df -Pk "${data_root}" | awk 'NR == 2 { print $4 }')" || fail "the free space could not be read"
  ((free_kb >= MINIMUM_FREE_KB)) || refuse "less than 3 GB is free where Docker keeps its data; \
on the host, find what fills it with df -h and docker system df, remove what no app needs, then deploy again"
}

compose() {
  local file="$1"
  shift
  docker compose --env-file "${environment_file}" -f "${deploy_folder}/docker-compose.${file}.yml" "$@"
}

# A Docker configuration of its own, so root's logins, which other apps use, stay as they are.
registry() {
  DOCKER_CONFIG="${docker_config}" docker "$@"
}

clean_up() {
  if [[ -n "${docker_config}" ]]; then
    registry logout ghcr.io > /dev/null 2>&1 || true
    rm -rf "${docker_config}"
  fi
  if [[ -n "${route_draft}" ]]; then
    rm -f "${route_draft}"
  fi
}

write_route() {
  # The proxy reads only names that end in .yml, so it never sees the draft
  route_draft="$(mktemp "${route_file}.XXXXXX")"
  sed \
    -e "s|__EDGE_HOSTNAME__|${EDGE_HOSTNAME}|g" \
    -e "s|__APP_BASE_PATH__|${APP_BASE_PATH}|g" \
    -e "s|__OWNER_SOURCE_RANGES__|${source_ranges}|g" \
    "${deploy_folder}/traefik/test.yml.template" > "${route_draft}"
  chmod 0644 "${route_draft}"
  mv "${route_draft}" "${route_file}"
  route_draft=""
}

health_answer() {
  compose application exec -T api python -c \
    'import sys, urllib.request; print(urllib.request.urlopen(sys.argv[1], timeout=10).read().decode())' \
    "http://127.0.0.1:8321${APP_BASE_PATH}${HEALTH_PATH}" < /dev/null 2> /dev/null
}

hostname='^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$'
require_match APP_IMAGE '^[a-z0-9][a-z0-9./_-]*@sha256:[0-9a-f]{64}$' "an image reference by digest"
require_match EDGE_HOSTNAME "${hostname}" "a host name"
require_match HOST_LABEL "${hostname}" "a host name"
require_match OWNER_SOURCE_IPS '[^[:space:],]' "a comma-separated list of IPv4 addresses"
require_match GHCR_USERNAME '^[A-Za-z0-9-]+(\[bot\])?$' "a GitHub user name"
require_match HEALTH_PATH '^/[A-Za-z0-9/_.-]*$' "a path that starts with a slash"
source_ranges="$(owner_ranges)" || refuse "OWNER_SOURCE_IPS must be a comma-separated list of IPv4 addresses"
require_file "${SRV_ROOT}/apps/investing-research/.env"
require_file "${SRV_ROOT}/postgres/investing-research.env"

set -a
# shellcheck source=/dev/null
source "${environment_file}"
set +a
export SRV_ROOT APP_IMAGE EDGE_HOSTNAME HOST_LABEL

# Compose prints the line of an env file it cannot read, and this log is public
for file in infrastructure application; do
  compose "${file}" config --quiet > /dev/null 2>&1 \
    || refuse "Docker Compose cannot read the ${file} configuration; on the host, check the two secret files it reads"
done

IFS= read -r ghcr_token || true
[[ -n "${ghcr_token}" ]] || refuse "the GHCR token must be on standard input"

echo "removing old images"
remove_old_images
require_free_space

trap clean_up EXIT
docker_config="$(mktemp -d)"

mkdir -p "${SRV_ROOT}/documents/investing-research" "${SRV_ROOT}/sec-cache/investing-research"

echo "logging in to GHCR"
registry login ghcr.io --username "${GHCR_USERNAME}" --password-stdin <<< "${ghcr_token}" > /dev/null 2>&1 \
  || fail "GHCR refused the login"

echo "starting Postgres"
compose infrastructure up -d --wait --wait-timeout "${POSTGRES_START_SECONDS}" \
  || fail "Postgres is not healthy; read docker logs investing-research-test-postgres on the host"

echo "pulling the image"
registry pull --quiet "${APP_IMAGE}" > /dev/null || fail "the image could not be pulled"

docker network inspect "investing-research-${DEPLOY_ENV}-edge" > /dev/null 2>&1 \
  || refuse "the proxy network is missing; the host's edge stack creates it"

echo "starting the app"
compose application up -d --wait --wait-timeout "${API_START_SECONDS}" \
  || fail "the api or the worker did not start; read docker logs investing-research-test-api on the host"

echo "writing the route"
write_route

echo "checking the health of the api"
answer="$(health_answer)" || fail "the health check at HEALTH_PATH was not answered with 200"
[[ "${answer}" == "${HEALTHY}" ]] || fail "the health check at HEALTH_PATH did not answer that the api is ok"

echo "deployed"
