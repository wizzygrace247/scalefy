# Scalefy backend on Azure Container Apps — walkthrough

State checked 2026-12-26: Azure for Students active ($100/$100, expires
26 Dec 2027, no card). GitHub `main` has `backend/Dockerfile` (commit
`fbcf2b5`) but **not** Paystack billing, frontend warm-up, or the tighter
caps — deploying now puts the scan backend live; Pro billing is a later
push. Backend verified booting on port 10000, `/health` ok, ~70 MB idle.

## Why this route (and not the portal's GitHub import)

Azure Container Apps has two different doors and they are easy to mix up:

- **"Source code or artifact"** builds with buildpacks and ignores your
  Dockerfile — no `git` binary guaranteed, so repo cloning breaks.
- **"Container image"** expects an image that already exists in a registry.

So we build the image where it's free — **GitHub Actions → GitHub Container
Registry (GHCR)** — then point Azure at that image. No Azure Container
Registry (which would burn ~$5/month of the $100 credit), auto-rebuild on
every push to `backend/**`.

Cost shape: Consumption plan, min replicas 0 (scale to zero), 0.25 CPU /
0.5 GiB. Monthly free grant per subscription: 180,000 vCPU-seconds,
360,000 GiB-seconds, 2M requests — at Scalefy's size that's roughly
200 active replica-hours/month before the credit is touched. Ingress
request timeout is fixed at **240 seconds**; typical scans are seconds,
but a worst-case clone (60 s) + archive fallback (60 s) + slow Groq calls
could exceed it — known limit, async jobs are the eventual fix.

## Step 1 — Commit the image workflow (PowerShell, ~2 min, tiny download)

Apply `scalefy-azure-image.patch` (adds `.github/workflows/scalefy-backend-image.yml`,
`backend/.dockerignore`, and `EXPOSE 10000` in the Dockerfile), or create
those files from the zip. Then:

```powershell
cd C:\path\to\scalefy
git add .github/workflows/scalefy-backend-image.yml backend/.dockerignore backend/Dockerfile
git commit -m "Build backend image to GHCR for Azure Container Apps"
git push origin main
```

Then GitHub repo → **Actions** tab → "Build Scalefy backend image" should
run and go green in a few minutes. The image lands at
`ghcr.io/wizzygrace247/scalefy-backend:latest`.

## Step 2 — Registry token for Azure (GitHub, ~2 min)

Azure needs credentials to pull from GHCR even for a public image.

GitHub → Settings → Developer settings → Personal access tokens →
**Tokens (classic)** → Generate new token → name `azure-scalefy-pull`,
scope **`read:packages`** only → copy the token somewhere safe (shown once).
Never paste it in chat.

## Step 3 — Create the Container App (Azure Cloud Shell, ~5 min)

Portal → top bar **Cloud Shell** icon (`>_`) → Bash. First run may ask to
create a storage account — accept the defaults (pennies of credit).
Then paste, replacing the three `<...>` values (Supabase service-role key,
Groq key, GHCR token from Step 2). `ALLOWED_ORIGINS` starts as localhost;
we update it once the frontend URL exists.

```bash
az containerapp create \
  --name scalefy-backend \
  --resource-group scalefy-rg \
  --environment scalefy-env \
  --image ghcr.io/wizzygrace247/scalefy-backend:latest \
  --registry-server ghcr.io \
  --registry-username wizzygrace247 \
  --registry-password <GHCR_TOKEN> \
  --ingress external \
  --target-port 10000 \
  --cpu 0.25 --memory 0.5Gi \
  --min-replicas 0 --max-replicas 1 \
  --secrets supabase-key=<SUPABASE_SERVICE_ROLE_KEY> groq-key=<GROQ_API_KEY> \
  --env-vars SUPABASE_URL=https://<your-project>.supabase.co \
             SUPABASE_KEY=secretref:supabase-key \
             GROQ_API_KEY=secretref:groq-key \
             ALLOWED_ORIGINS=http://localhost:5173 \
  --query properties.configuration.ingress.fqdn -o tsv
```

Notes:
- If `scalefy-rg` / `scalefy-env` don't exist yet (portal attempt may not
  have saved them), create first:
  `az group create -n scalefy-rg -l westeurope` and
  `az containerapp env create -n scalefy-env -g scalefy-rg -l westeurope --logs-destination none`
  (`--logs-destination none` avoids Log Analytics ingestion charges).
- `SUPABASE_URL`/`SUPABASE_KEY` are required at boot — the app crashes
  without them. `GROQ_API_KEY` is needed for fix prompts.
- Max replicas 1 for launch: one scan at a time per replica keeps memory
  and quota behavior predictable at 0.5 GiB.

## Step 4 — Verify

Open `https://<fqdn>/health` — first hit after idle is a cold start
(~10–30 s), then `{"status":"ok"}`.

## Step 5 — Wire the frontend

Cloudflare Pages env vars (then redeploy frontend; `VITE_*` bakes at build):
`VITE_API_URL=https://<fqdn>`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`.
Then update the backend origin and restart:

```bash
az containerapp update -n scalefy-backend -g scalefy-rg \
  --set-env-vars ALLOWED_ORIGINS=https://<your-frontend-origin>
```

Supabase → Authentication → URL Configuration: Site URL + Redirect URLs =
frontend origin.

## Later, in order

1. Push Paystack billing + caps + warm-up (patches already prepared),
   run the Supabase billing migration, create Paystack plans, set webhook
   to `https://<fqdn>/billing/webhook`, add Paystack env vars/secrets.
2. Custom domain via the free Name.com/.TECH domain when ready.
3. Watch Azure cost analysis weekly the first month; set a budget alert
   at $10 so the credit never surprises you. Credit exhaustion disables
   the subscription — no card, no bill.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Actions build red | Open the failed step log; usually a Dockerfile path/context issue — context must be `backend`. |
| Azure `UNAUTHORIZED` pulling image | GHCR token scope must include `read:packages`; username is `wizzygrace247`; image name all lowercase. |
| App created but `/health` 502/timeout | Target port must be 10000; check Log stream for missing `SUPABASE_URL`/`SUPABASE_KEY` crash. |
| CORS error from frontend | `ALLOWED_ORIGINS` must exactly match the frontend origin, no trailing slash; update + new revision. |
| Scan dies around 4 minutes | Azure's fixed 240 s ingress timeout; retry (clone cache path is faster) — async scan jobs are the structural fix. |
