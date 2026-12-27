#!/usr/bin/env bash
# Builds a candidate image once, and publishes that very image later.
#
#   image.sh build DOCKERFILE PLATFORMS OUTPUT_DIR
#   image.sh publish OUTPUT_DIR EXPECTED_DIGEST IMAGE_NAME VERSION [MOVING_TAG...]
#
# The digest covers every layer: what was qualified is what is published.
set -euo pipefail

digest_of() {
  tar -xOf "$1" index.json | python3 -c '
import json, sys
manifests = json.load(sys.stdin)["manifests"]
assert len(manifests) == 1, "one image expected"
print(manifests[0]["digest"])'
}

command="$1"; shift
case "$command" in
  build)
    dockerfile="$1" platforms="$2" out="$3"
    mkdir -p "$out"
    docker buildx build --file "$dockerfile" --platform "$platforms" \
      --provenance=false --sbom=false \
      --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
      --output "type=oci,dest=$out/image.oci.tar" .
    # The same image for `docker load`, on engines that cannot read OCI archives.
    # A build for several platforms is loaded one platform at a time.
    for platform in ${platforms//,/ }; do
      arch="${platform#linux/}"
      skopeo --override-os linux --override-arch "$arch" copy --quiet \
        "oci-archive:$out/image.oci.tar" \
        "docker-archive:$out/docker-$arch.tar:candidate:local"
      echo "image_id_$arch=sha256:$(tar -xOf "$out/docker-$arch.tar" manifest.json \
        | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["Config"].split(".")[0].split("/")[-1])')"
    done > "$out/candidate.txt"
    {
      echo "digest=$(digest_of "$out/image.oci.tar")"
      echo "revision=$(git rev-parse HEAD)"
    } >> "$out/candidate.txt"
    cat "$out/candidate.txt"
    ;;
  publish)
    out="$1" expected="$2" image="$3"; shift 3
    actual="$(digest_of "$out/image.oci.tar")"
    if [ "$actual" != "$expected" ]; then
      echo "Refused: the candidate is $actual, not the qualified $expected" >&2
      exit 1
    fi
    # An unanswered question is a refusal too, except for an image that does
    # not exist yet.
    if ! tags="$(skopeo list-tags "--tls-verify=${IMAGE_TLS:-true}" "docker://$image" 2>&1)" \
        && ! grep -qi "name unknown\|repository name not known" <<< "$tags"; then
      echo "Refused: cannot list the existing tags: $tags" >&2
      exit 1
    fi
    if grep -qF "\"$1\"" <<< "$tags"; then
      echo "Refused: $image:$1 already exists, and a version is never replaced" >&2
      exit 1
    fi
    for tag in "$@"; do
      skopeo copy --all --preserve-digests "--dest-tls-verify=${IMAGE_TLS:-true}" \
        "oci-archive:$out/image.oci.tar" "docker://$image:$tag"
    done
    ;;
  *) echo "Unknown command: $command" >&2; exit 2 ;;
esac
