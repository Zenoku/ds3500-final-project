# Independent cloud deployment

The repository includes a Render Blueprint (`render.yaml`) for the existing
Streamlit + FastAPI + SQLite application. This is a deployment configuration,
not evidence that a cloud service has already been provisioned.

## Deployment settings

- Source: `Zenoku/ds3500-final-project`, branch `main`.
- Runtime: Python 3.12; build: `python -m pip install -r requirements.txt`.
- Start: `python -m scripts.serve_cloud`.
- One public Streamlit service; its FastAPI backend listens only on loopback.
- The launcher checks `/predict/options` and loads the model before starting
  Streamlit. If either process fails, it stops the service so the host can restart it.
- Health check: `/_stcore/health`.
- SQLite: `/var/data/boston.db` on a 1 GB persistent disk. The first API startup
  imports the checked-in CSV; subsequent starts preserve prediction history.
- One instance, because the SQLite disk is attached to a single service.
- Automatic deployment is off to avoid unreviewed changes during grading.

## Publish

1. Sign in to [Render](https://dashboard.render.com/).
2. Create a Blueprint from the public repository URL above. Select `main` and
   the root `render.yaml`. If using a Web Service form instead, copy the exact
   runtime, build, start, environment and disk settings from that file.
3. Review the **paid compute and disk estimate**. The configured `0.5c-512mb`
   instance is the smallest paid compute tier, with 512 MB RAM; it must be
   verified under actual hosted load. Do not silently upgrade if memory is
   insufficient: review the larger plan's cost first.
4. Confirm only after the account owner approves the cost. This step creates
   recurring resource charges. A paid workspace upgrade is not required by
   this configuration; check the dashboard's full estimate before proceeding.
5. Wait for the build and health check to pass. Copy the real HTTPS URL
   displayed by Render. Do not assume a hostname from the service name.
6. Complete the acceptance checks below, then replace the temporary Cloudflare
   demo URL in README with the verified Render URL and remove the tunnel warning.

## Acceptance checks

- Open the public URL from a browser not signed in to Render. Confirm the new
  house illustration and “Every home. A little more perspective.” heading.
- Visit Estimate, History, Insights, Comparables and Explore map; confirm
  there are no API connection errors. Test both CD and R1 estimates.
- Save two estimates, compare them in History, rerun one, and delete only an
  explicitly disposable test record. Check comparable filters and two map
  recommendations; inspect the actual map tiles and imagery in the browser.
- Restart the cloud service and confirm saved prediction IDs still exist.
- Stop the **local** Streamlit, API and tunnel; confirm the cloud URL still
  opens and predictions still work. Restart local preview only if needed.
- Update README with the verified URL and deployment date only after passing.

## Local check of the cloud launcher

From the repository root with dependencies installed:

```bash
PORT=8532 INTERNAL_API_PORT=8032 BOSTON_DB_PATH=/tmp/ds3500-cloud-check.db python -m scripts.serve_cloud
```

Open `http://127.0.0.1:8532`. For live HTTP page checks from another terminal:

```bash
API_URL=http://127.0.0.1:8032 python -m scripts.smoke_boston_production
```

Stop and restart the launcher with the same `BOSTON_DB_PATH` to check persistence.
These POSIX environment assignments are for macOS/Linux. Render supplies them
through its service settings.

## Hosting limits

This Blueprint uses paid compute because [Render Free services sleep after
15 idle minutes and lose local files on restart](https://render.com/docs/free).
[Persistent disks](https://render.com/docs/disks) require paid services. Paid
compute avoids idle spin-down; it does not guarantee zero downtime during
maintenance, restarts, disk-backed redeployments or provider incidents.

The cloud database starts fresh, independent of the developer's local history.
The public demo's history is shared among visitors; use example scenarios,
not private personal or financial information. Google Street View embedding
remains optional. A Google key is not required for core features; external
imagery availability is controlled by its providers.
