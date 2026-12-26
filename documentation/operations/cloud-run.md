# Twiggy Genie · Cloud Run operations

**Live competition demo, v4.4.0 verified 26 December 2026 IST.** [Open the service](https://twiggy-genie-694372807258.asia-south1.run.app) · [Health](https://twiggy-genie-694372807258.asia-south1.run.app/health) · [Storage design](../decisions/001-storage.md).

The operator approved using the already-billed project after Google declined new project creation due to quota. The `twiggy-genie` service, named Firestore database, `twiggy` image repository, private build-source bucket and identities are dedicated to this demo. All five pre-existing services had the same ready revisions before and after deployment.

Service revision `twiggy-genie-chat-delivery-440` takes 100% of traffic. Build `4c7081cb-f4fd-42b2-a46b-8bc27cea193a`, image digest `sha256:d607dc07bd73faab308a4b4767c4767de0e8fa1133cd813025380e49ac9ab2b7`. Cloud Run and Firestore region: `asia-south1` (Mumbai).

## Verify offline

From the project root, `python -m scripts.verify --full` checks the application on loopback. `gcloud meta list-files-for-upload .` lists the source files selected by `.gcloudignore` locally. Compare with `.dockerignore` and the explicit `COPY` instructions. Only the server, browser assets, model, runtime dependencies, Docker metadata and restaurant/dish JSON belong in the build. Never upload the entire working directory as a ZIP.

With a local Linux container engine, build and start a disposable container:

```sh
docker build -t twiggy-genie:local .
docker run --rm -p 127.0.0.1:8080:8080 twiggy-genie:local
```

Open `http://127.0.0.1:8080/health` and run `python -m tests.e2e.check_mcp http://127.0.0.1:8080`. The image runs as UID 10001, uses one worker, writes SQLite under `/data` and listens on `$PORT`. This smoke check uses throwaway accounts. Local persistence requires a writable volume mounted at `/data`.

## Deployment boundary

1. Always specify the approved project and Mumbai region explicitly. Check current revisions and digest before changing only `twiggy-genie`. Keep operator credentials outside the checkout. No service-account keys are required.
2. Use [cloudbuild.yaml](../../deploy/cloud-run/cloudbuild.yaml), `--ignore-file=.gcloudignore`, `--service-account` with the full builder resource name, and `--gcs-source-staging-dir` pointing to the private Twiggy build bucket. Cloud Build publishes an image tagged by build ID. Deploy by immutable digest.
3. [Service configuration](../../deploy/cloud-run/service.yaml.template) describes the runtime. Supply `PROJECT_ID`, `PROJECT_NUMBER` and `IMAGE_SHA256` (hex only). Preserve `PUBLIC_ORIGIN` and the named database. The live deployment also sets a service-level maximum of one instance. Never set disposable mode on this service.
4. Verify the public URL and `/health` storage field, then run `python -m tests.e2e.check_mcp` with the HTTPS base URL. Use synthetic data for browser checks and the sample evaluator. Compare all existing ready revision names before and after deployment.

## Access and identities

| Identity | Scope | Purpose |
|---|---|---|
| Builder `twiggy-builder` | Artifact Registry Writer on `twiggy`, object read on its dedicated build source bucket, Logs Writer in new project | Read source, write images and build logs |
| Runtime `twiggy-runtime` | Datastore User with an IAM condition matching the `twiggy-genie` database resource exactly | Persist demo state via attached credentials |
| Public visitor | Cloud Run Invoker on this service only | Load the app or request a guest session; API operations and MCP still require bearer authentication |

## Operations and rollback

The service targets zero idle instances, a maximum of one, concurrency 24, 1 vCPU, 1 GiB and a 300-second timeout. Streams keep an instance active. Storage, builds, egress and running time may be billed. Review [request metrics](../../metrics/README.md#runtime-signals). No budget alert or external uptime monitor was set up.

If the UI regresses, shift traffic to `twiggy-genie-persist-411` on the same service after verifying schema compatibility. That revision predates the group-button timing fix. A revision rollback does not undo Firestore writes. Cross-revision recovery passed; backup restoration and independent release review remain open.
