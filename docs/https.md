# Private LAN access with HTTPS

This optional example publishes the packaged inventory app at
`https://inventory.office.test/`. NGINX handles TLS on the app host and
connects to Waitress over loopback. Keep the existing executable and stable
program and data paths during [package upgrades](deployment.md#stop-upgrade-or-remove).
Clients only need a browser and certificate trust. Budget for separate host
proxy updates and certificate renewal. Local-only users can skip this guide.

## Prepare a dedicated host

Use the [Linux startup guide](deployment.md#linux-systemd) and an initialized
inventory installation with named accounts. Schedule downtime and save the
current settings and web server configuration before making changes.

1. Choose a stable IPv4 address and an internal DNS name. Replace the example
   address `10.0.2.15`, name `inventory.office.test` and client subnet
   `10.0.2.0/24` consistently in [the site file](deployment/webapp.nginx).
   Use a dedicated listener without other virtual hosts or real-IP rewrites.
2. Restrict inbound TCP 443 at the firewall to the intended client subnet.
   Block external access to 5003 and 80, including over IPv6. Keep the
   service off public networks. The example uses no Internet gateway rules,
   HTTP redirect listener or cloud service. Give clients the full HTTPS URL.
3. Install Debian's `nginx` package separately. On a fresh dedicated host,
   disable the distribution's unused default site. Preserve unrelated sites.
   Confirm that `/etc/nginx/nginx.conf` includes `sites-enabled/*` inside
   `http` and that the example site paths are unused.
4. Ask the office certificate authority for a server certificate whose DNS
   subject alternative name matches the chosen hostname. Install the PEM
   chain (server first, then intermediates) as `/etc/nginx/webapp.crt`.
   Keep the matching key at `/etc/nginx/webapp.key`, readable only by root
   (mode `0600`). Distribute the verified CA trust anchor through the managed
   client trust store. Never copy a private key to clients or bypass browser
   certificate warnings. See [NGINX HTTPS configuration](https://nginx.org/en/docs/http/configuring_https_servers.html).

## Upload request size

The example sets [`client_max_body_size`](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size)
to `52m` for the whole request. That allows two 25 MiB files and 2 MiB for
other fields and multipart overhead. The app separately enforces
[`uploads.max_file_size_mb`](uploads.md#per-file-limit) on each new file.

Choose a total that fits your largest form. Sites without uploads can
remove the directive to inherit their normal limit. If you increase the
file size or number of attachments, update the site file as needed, test
with `sudo nginx -t` and reload NGINX. If the total exceeds the proxy
limit, NGINX returns HTTP 413 before the app can show a per-file message.

## Activate

Stop the service with `sudo systemctl stop webapp.service`. Merge these
values into the existing tables in `/var/lib/webapp/settings.toml`.
Preserve the application ID, existing database settings and credentials.

```toml
[server]
# Only NGINX on this host should reach the backend.
host = "127.0.0.1"
port = 5003
open_browser = false

[authentication]
# Keep the existing named-account mode and require HTTPS session cookies.
mode = "accounts"
require_login = true
secure_cookie = true
```

From the source tree, after adapting a copy of the site file, run the
following. Stop on any error and check the service logs before continuing.

```sh
# Check the existing account configuration and bring up Waitress privately.
sudo -u webapp /opt/webapp/webapp --data-dir /var/lib/webapp --check-config
sudo systemctl start webapp.service
# Confirm 127.0.0.1:5003 is the only backend listener before proceeding.
sudo ss -ltnp 'sport = :5003'

# Use the path to your adapted copy. Create the link once.
sudo install -m 0644 docs/deployment/webapp.nginx /etc/nginx/sites-available/webapp
sudo ln -s /etc/nginx/sites-available/webapp /etc/nginx/sites-enabled/webapp
# Validate before starting or reloading the proxy.
sudo nginx -t && sudo systemctl reload-or-restart nginx
```

The [network rules](https://nginx.org/en/docs/http/ngx_http_access_module.html)
allow the office subnet first and deny other peers. The
[proxy configuration](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass_request_headers)
sets a fixed Host and passes only the application headers needed here.
It discards client-supplied forwarding headers. Keep forwarding trust off.
Flask sees HTTP and the loopback proxy peer, so all clients share the peer
login throttle. Named accounts also have an account throttle. Keep links
and redirects host-relative, such as `/login`. An app that requires other
headers or absolute URLs needs separate review.

## Verify from a second device

Use a fresh browser profile on an allowed LAN client. Open its network
inspector and preserve the log across navigation. Avoid sharing traces
containing credentials or cookies.

1. Open the HTTPS root. Confirm certificate trust, a 302 to `/login`
   and a styled login page. Check that Bootstrap CSS and JavaScript,
   `starter.css` and `theme.js` load locally under `/_starter/` before login.
2. Sign in as an Editor or Admin. Check the protected inventory list and
   the session cookie's [Secure, HttpOnly and SameSite=Lax attributes](https://flask.palletsprojects.com/en/stable/web-security/#set-cookie-options).
3. In a test deployment, save a disposable equipment record using the form
   with its hidden CSRF token. Confirm a redirect to `/` and the saved record.
   Log out and reopen the protected list. Expect the login page again.
   Every browser request must stay on the HTTPS origin.
4. From that client, request `http://10.0.2.15:5003/` without credentials.
   Expect no HTTP response. Even a login redirect indicates direct access.
   Recheck the bind address and firewall before use.

### Verified setup

The packaged inventory app ran in a Debian 12.15 QEMU guest with NGINX
1.22.1-9+deb12u12. Chrome 159.0.8154.112 on the Linux Mint 22.3 host
used an isolated NSS trust store with the test CA. A browser hostname
mapping sent the HTTPS connection to host `127.0.0.1:26482`, forwarded to
guest `10.0.2.15:443`. This exercised a virtual LAN between separate OS
instances. Physical office routing and firewall rules still need local checks.

TLS 1.3 succeeded with certificate validation enabled. All four login assets,
named login, protected list, CSRF edit/save, logout, login after a subsequent
protected GET, relative redirects and cookie attributes passed. The equivalent
forward to the guest interface on port 5003 returned no HTTP response and
`ss` confirmed the loopback binding.

## Renewal and rollback

Schedule renewal before expiry with the issuing CA. Replace the chain and
matching key together, retain restrictive permissions, run
`sudo nginx -t && sudo systemctl reload nginx` and confirm the new expiry
and trust from a client. Plan trust distribution first if the issuer changes.

To withdraw access, first close the LAN firewall rule for this site.
Check the symlink points to the site created above, then remove only that
link. Keep the installed configuration, certificates and data.

```sh
# Remove only this site's activation link and validate the remaining sites.
sudo unlink /etc/nginx/sites-enabled/webapp
sudo nginx -t && sudo systemctl reload nginx
```

Stop the application before restoring the previous settings. Confirm
`host = "127.0.0.1"` before restarting it. For local HTTP only, revert
`secure_cookie` to the prior local setting after withdrawing LAN access.
