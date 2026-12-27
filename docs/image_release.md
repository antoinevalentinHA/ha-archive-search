# Image releases

Neither a merge nor a tag publishes an image. A person publishes one, after
having tried that very image.

1. *Actions > Image candidate > Run workflow*, on `main`. The run builds the
   image and stores it as an artifact. Its summary gives the version, the digest
   and the image id. Nothing is published.
2. Download the artifact and load the image where it will really run:
   `docker load -i docker-amd64.tar`. It is named `candidate:local`.
   `docker image inspect -f "{{.Id}}" candidate:local` shows the `image_id` of the
   summary (or the digest, with the containerd image store).
3. Qualify it.
4. *Actions > Publish Docker image to GHCR > Run workflow*, with the number of the candidate run
   and the digest that was qualified. The `latest` tag only moves if you ask.

The publication is refused when the digest differs, when the candidate does not
come from `main`, when the tests did not succeed on that commit, or when the
version is already published. Nothing is rebuilt: the digest covers every layer.

To ask for a second approval, add required reviewers to the `image-publication`
environment (*Settings > Environments*).

An artifact is kept 90 days. After that, build a new candidate and qualify it.

Until this workflow is on `main`, the former one applies: pushing a `v*` tag publishes an image.
