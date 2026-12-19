# GDELT relay (Cloudflare Worker)

Added Dec 19 2026. GDELT refuses requests from Render's shared outbound
addresses, even a single request after two quiet hours. This Worker relays
the gateway's GDELT calls so they leave from Cloudflare instead.
`gdelt_gateway.py` v2.5.0 uses it only when both env vars below are set on a
Render service; without them nothing changes.

It is a test: if GDELT also refuses Cloudflare's addresses, the logs will say
`429 via relay`, and the backup plan is GDELT's bulk 15-minute files.

## Deploy (Cloudflare dashboard, about 10 minutes, from a computer)

1. Make a secret: a random string of 32+ letters and digits (a password
   manager's generator works). You'll paste it in two places. Don't share it.
2. Cloudflare dashboard > Workers & Pages > Create > Create Worker.
   Name it `gdelt-relay`, keep the starter code, press Deploy.
3. On the new Worker press Edit code. Select all, delete, paste the whole of
   `worker.js` from this folder, press Deploy.
4. Worker > Settings > Variables and Secrets > Add. Type: Secret.
   Name: `RELAY_TOKEN`. Value: the secret from step 1. Deploy.
5. Copy the Worker's address from its overview page. It looks like
   `https://gdelt-relay.<your-subdomain>.workers.dev`.
6. Check: open that address in a browser. It should say `forbidden`. That's
   right: it refuses anyone without the secret.

## Switch a backend onto the relay (Render)

For each of the five backends (asifah-backend, africa, asia, europe, wha):
Render > service > Environment > Add environment variable, twice:

- `GDELT_RELAY_URL` = the Worker address from step 5 (starts with https://)
- `GDELT_RELAY_TOKEN` = the secret from step 1

Save; Render redeploys. The boot log then shows
`[GDELT Gateway] route: relay (gdelt-relay....workers.dev)`.

To switch back, delete the two variables.

Note: lebanon-stability-backend runs its own copy of the gateway and stays
on the direct route until it gets v2.5.0.
