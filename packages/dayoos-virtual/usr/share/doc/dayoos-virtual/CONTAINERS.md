# Containers

Podman-first (rootless by default when the host
allows), Docker as fallback. `dayo-virt ct-runtime`
shows the detected runtime and (via `info`) whether
it runs rootless.

Container definitions are Dayo-owned JSON
(`dayo-container` v1) stored under
`~/.local/share/dayoos/virtual/containers/`:

```json
{"name": "web", "image": "docker.io/library/nginx:alpine",
 "env": {"NGINX_PORT": "8080"},
 "volumes": [{"host": "~/site", "container": "/usr/share/nginx/html", "readonly": true}],
 "network": "default"}
```

```sh
dayo-virt ct-create --spec web.json
dayo-virt ct-list
dayo-virt ct-logs web --tail 50
dayo-virt ct-top web
dayo-virt ct-stop web
dayo-virt ct-export web --out web.json   # treat as sensitive if env has values
```

Safety gates:

- env keys that look like secrets need `--secrets-ok`
  (specs are plain JSON — prefer secret files);
- `network: host` and `publish` ports need
  `--exposed-ok`;
- volume host paths must be inside your home
  directory.
