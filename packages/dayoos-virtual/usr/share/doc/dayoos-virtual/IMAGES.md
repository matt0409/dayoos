# Container images

```sh
dayo-virt img-list
dayo-virt img-pull docker.io/library/alpine:3
dayo-virt img-inspect docker.io/library/alpine:3
dayo-virt img-history docker.io/library/alpine:3
dayo-virt img-verify docker.io/library/alpine:3
dayo-virt img-rm docker.io/library/alpine:3 --yes
```

- Pulling records the digest seen at pull time;
  `img-verify` re-inspects and flags drift.
- Inspect shows digests, size, layer count,
  entrypoint/cmd/user and any
  `org.opencontainers.image.*` provenance labels.
  Inspection executes nothing from the image.
- Pulls use the runtime's configured registries
  (Podman: `/etc/containers/registries.conf`).
  Fully-qualified references avoid ambiguity.
  Registry *search* needs a registry API and is not
  faked in Dayo.
- Treat unfamiliar images as untrusted: a digest
  proves identity, not safety.
