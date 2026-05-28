# Deploy to Cloud Run

This deploys the **stub-mode demo**: the hosted service answers from the
built-in fixtures (the same deterministic, verbatim-cited output that
`smoke.py` prints), so a judge can hit the URL with zero credentials.
Live MCP mode (`GEMINI_FIVETRAN_STUB=0`) launches the Fivetran MCP server
via the clone-and-run command in `FIVETRAN_MCP_COMMAND`, which is not in
this image; that path is meant for local runs, not this container.

## Prerequisites

- `gcloud` CLI authenticated: `gcloud auth login`
- A project selected: `gcloud config set project <PROJECT_ID>`
- Required APIs enabled:
  `gcloud services enable run.googleapis.com cloudbuild.googleapis.com`

## Deploy

```sh
gcloud run deploy gemini-fivetran-agent \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars GEMINI_FIVETRAN_STUB=1
```

`--source .` builds from the `Dockerfile` in this directory (it runs
`pip install .` so the `gemini_fivetran_agent` package resolves at runtime).
The command prints a `https://gemini-fivetran-agent-<hash>.us-central1.run.app`
URL.

## Verify

```sh
URL=$(gcloud run services describe gemini-fivetran-agent \
  --region us-central1 --format='value(status.url)')

curl -s "$URL/health"
curl -s "$URL/ask" -H 'Content-Type: application/json' \
  -d '{"question":"Why did the postgres_prod connector fail?"}'
```

Open `$URL` in a browser for the demo form. Then paste the URL into the
**Live demo** line in `README.md` and into the Devpost submission.
