# Contributing

Thank you for your interest in `ha-archive-search`.

This project prioritizes long-term architectural consistency,
protocol stability and deterministic behavior over rapid feature growth.

## Before contributing

Please read:

- `README.md`
- `docs/roadmap.md`
- relevant contracts in `docs/`

The roadmap and governance documents are normative.

---

## Project principles

Contributions should respect the following principles:

- infrastructure-side operation only;
- no direct Home Assistant runtime dependency;
- protocol stability matters;
- deterministic and grepable outputs;
- explicit architecture over implicit behavior;
- bounded scope over platform expansion.

---

## Pull requests

Pull requests should:

- remain narrowly scoped;
- include rationale for architectural changes;
- preserve compact protocol compatibility unless explicitly justified;
- include tests when modifying parser, renderer or protocol behavior.

Large speculative refactors are discouraged.

---

## Non-goals

The following directions are intentionally out of scope:

- persistent indexing engines;
- embedded databases;
- HA runtime integrations;
- MQTT-native platform behavior;
- cloud-oriented expansion.

See `docs/roadmap.md` for details.

---

## Development

Local Docker builds are intended for development workflows.

Production deployment should use official GHCR images.

---

## Philosophy

`ha-archive-search` is intentionally designed as a focused infrastructure tool,
not a general-purpose Home Assistant platform.