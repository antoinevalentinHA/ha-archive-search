# Security Policy

## Reporting a vulnerability

If you discover a security issue related to:

- archive exposure;
- path traversal;
- corpus isolation;
- export leakage;
- container deployment;
- unintended filesystem access;

please do not open a public issue immediately.

Instead, report it privately through GitHub Security Advisories
or by contacting the maintainer directly.

---

## Scope

`ha-archive-search` operates on extracted Home Assistant archives which may contain sensitive infrastructure data.

Deployments are expected to remain:

- infrastructure-side;
- LAN/VPN restricted;
- non-publicly exposed.

Public internet exposure is not a supported deployment model.

---

## Supported versions

Security fixes are generally applied to the latest release only.