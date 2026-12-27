# Network access

An archive describes a home, and may hold credentials written in clear text. The
application lets anyone who reaches it read everything. Its access is therefore
decided by what stands in front of it.

| Level | Who can read the archive | How |
|---|---|---|
| 1 | The NAS itself | Default of the Compose files |
| 2 | Chosen addresses, encrypted | DSM reverse proxy and access control profile |
| 3 | People with the password, encrypted | Level 2 with `docker-compose.auth.yml` |
| - | Everyone on the network | `HSA_BIND=0.0.0.0`. Not recommended |

Level 3 is recommended as soon as the network has guests, connected objects or
other people. An address identifies a machine, not a person.

Never forward the port on the router. From outside, use a VPN.

---

## Level 2: DSM reverse proxy

The menus are those of DSM 7. This procedure was not tested by the project on a
real NAS: check it with the table at the end.

1. Start `docker/docker-compose.synology.yml` with
   `HA_SEARCH_ALLOWED_HOSTS=search.home.example`.
2. *Control Panel > Login Portal > Advanced > Access Control Profile*: create a
   profile that allows your addresses (LAN subnet or, better, a few machines, and
   the VPN subnet), then denies all the others.
3. *Reverse Proxy > Create*:
   - source: HTTPS, `search.home.example`, port 443, the profile above;
   - destination: HTTP, `localhost`, port 8099.
4. *Control Panel > Security > Certificate*: assign a certificate to this name.
5. Make the name point to the NAS on your local DNS only.

---

## Level 3: password

`docker/docker-compose.auth.yml` puts Caddy in front of the application, which no
longer publishes any port. Its header gives the commands. Keep the DSM reverse
proxy in front: a password must not travel unencrypted.

On DSM, set `HSA_UID` and `HSA_GID` to an account that can read the archive, and
`HA_SEARCH_TIMEOUT` and `HA_SEARCH_DOCS_DIR` to the values you used before.

Without any user in the file, access stays closed.

---

## Check

From another machine of the network:

| Command | Expected |
|---|---|
| `curl -m 5 http://NAS:8099/health` | No connection |
| `curl -m 5 https://search.home.example/health` | Level 2: `200`. Level 3: `401` |
| The same from an address that is not allowed | Refused by DSM |
| `curl -m 5 -H 'Host: other.example' http://127.0.0.1:8099/health`, on the NAS | Level 2: `421` |

---

## Going back

Start the previous Compose file again. The application stores nothing, and the
archive is mounted read-only: there is nothing to restore.
