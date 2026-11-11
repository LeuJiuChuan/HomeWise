# AI-HDB Resale Price Advisor

Team 8's command line HDB resale price advisor. `main.py` coordinates
`io_manager`, `ai_manager`, `data_manager` and `logic_manager` for new searches
and saved search history. The detailed flow is in
[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Run locally

Use Python 3.14 (the same version used in CI and Docker):

```sh
python -m pip install -r requirements.txt
python main.py cli
```

On Windows, you can replace `python` with `py`. Set `GEMINI_API_KEY` in your
environment before running searches. `GEMINI_MODEL` optionally overrides the
AI manager's default model.

The included transaction CSV is `data/resale_flat_prices.csv`. Its required
columns are listed in `data_manager.REQUIRED_COLUMNS`. Set `HDB_DATA_PATH`
to use another CSV and `HDB_DATA_DIR` to choose where results, the AI cache and
logs are saved. Searches use the latest 12 months available in the CSV.

The menu offers new searches, past searches and quit. Confirm the parsed
criteria before a search runs. Results and cached AI responses are saved as
`results.json` and `ai_cache.json` in the data directory.

During AI calls, the terminal cycles one to three dots after `Loading`.
Retries show `Retrying(1)` and `Retrying(2)`, including any retry wait.
Each AI step allows three calls in total. Redirected output uses plain status
lines instead of animation.

## Web interface

`web_app.py` serves a browser version of the same app through Flask (same managers,
saved results and AI cache). Install `requirements.txt`, then run:

```sh
python main.py web    # then open http://127.0.0.1:8000
```

`PORT` and `HOST` override the address. It offers new searches (with a confirm
step), past-search filtering, re-running and deleting saved searches.

Docker runs `main.py web`, while Vercel imports its WSGI `app` through `index.py`
without starting a local server. Local and Docker runs retain JSON history
and cache in `HDB_DATA_DIR`; Vercel uses temporary instance storage.

## Validate and test locally

```sh
python -m compileall -q main.py app.py cli_app.py web_app.py index.py config.py docker_entrypoint.py ai_manager data_manager io_manager logic_manager tests
python -m tests.test_scripts
```

The test runner discovers function-based manager tests. The logic tests require
`data/ai_test_results.json`, which must be supplied before running the full
suite. The runner also includes the I/O checks in `tests/io_manager_testscript.py`.
The runner includes `tests/test_ai_retry.py`, which fakes AI responses and
waits, so no API key is needed. Run those checks separately with
`python -m tests.test_ai_retry`.
Project code and tests use functions without defining custom classes.

## Run with Docker

Push your committed changes to a CI-enabled branch

```sh
git push
```

Wait for the GitHub Actions workflow to finish and publish its generated image
commit. Then, with Docker running, load and start the image from this folder:

```sh
git pull
docker load -i ci-images/homewise-image.tar.gz
docker run --rm -p 8000:8000 -v homewise-data:/app/data homewise:latest
```

Then open http://localhost:8000. For the CLI instead, run
`docker run --rm -it -v homewise-data:/app/data homewise:latest python main.py cli`.

Docker initializes a new named volume with the image's bundled CSV. Existing
volumes retain their own dataset and saved files.

## CI/CD workflow

`.github/workflows/ci.yml` runs on pushes to `main` and `staging`,
including merges. It validates Python syntax and runs the manager tests, then
builds the web app image and checks that it serves `/api/info` and the page, then checks the CLI still exits through menu option 3.

The build requires the `GEMINI_API_KEY` repository secret. BuildKit passes it
to the build without placing its value in the Dockerfile or command line.
The image deliberately stores it in `/app/.gemini_api_key`; the entry point
loads it into the CLI environment. CI rebuilds without cache to pick up key
rotations and verifies availability without printing the key or calling Gemini.
Anyone who can download the image artifact or repository archive can extract
the embedded key. Rotating the secret requires rebuilding the image; old
images retain the old key until that key is revoked.

Successful builds save the `homewise:latest` image as the
`homewise-docker-image` artifact, retained for seven days. The workflow also
compresses the image and commits `ci-images/homewise-image.tar.gz` to the
triggering branch. The generated commit includes `[skip ci]` to avoid another
CI run. If newer commits exist, publication is left to the newer workflow run.

After pulling a generated image, run:

```sh
docker load -i ci-images/homewise-image.tar.gz
docker run --rm -p 8000:8000 -v homewise-data:/app/data homewise:latest
```

Alternatively, download `homewise-docker-image` from a successful GitHub
Actions run, extract the ZIP, and run:

```sh
docker load -i homewise-image.tar
docker run --rm -p 8000:8000 -v homewise-data:/app/data homewise:latest
```

The build job uses `GITHUB_TOKEN` with `contents: write`. Repository policies
must permit the bot to push. GitHub blocks files larger than 100 MiB; if the
compressed image reaches that limit, publication fails and the downloadable
artifact remains available. Running the container locally is a manual step.

## Live URLs

| Environment | Branch | URL |
| --- | --- | --- |
| Production (`homewise`) | `main` | <https://homewise-zeta.vercel.app> |
| Staging (`homewise-staging`) | `staging` | <https://homewise-staging.vercel.app> |

## Automatic Vercel deployment (Hobby)

The Docker build, smoke tests, downloadable artifact and image commit remain
part of CI. Vercel deploys the Python source through Flask; it does not use
the Docker image. `vercel.json` selects Flask even though a Dockerfile exists.
Python 3.14 is selected by `.python-version`, and the function duration is
set to Hobby's 300-second maximum with Fluid compute enabled.

### One-time account setup

1. Sign in to the Vercel account that will own this non-commercial project
   and use its Hobby team. Keep the app's usage within the
   [Hobby limits](https://vercel.com/docs/plans/hobby).
2. Use two projects under that Hobby team: `homewise` for `main`, and
   `homewise-staging` for `staging`. Both have been created with Flask and
   Fluid compute enabled and their Git integrations disconnected. Use the
   repository root as the root directory and leave build/output overrides
   unset. The local `.vercel/project.json` remains linked to `homewise`;
   CI explicitly selects the destination project independently of that file.
3. Add these GitHub repository Actions secrets:
   - `VERCEL_ORG_ID`: the shared Hobby team's ID.
   - `VERCEL_PROJECT_ID`: the `homewise` project ID (keep the existing value).
   - `VERCEL_STAGING_PROJECT_ID`: the `homewise-staging` project ID.
   - `VERCEL_TOKEN`: a token with deployment access to **both** projects.
     Create or update it at <https://vercel.com/account/settings/tokens>;
     a token restricted to `homewise` cannot deploy `homewise-staging`.
   Project IDs are available in each Vercel project's General settings.
   `.vercel/` is ignored by Git.
4. Add `GEMINI_API_KEY` as a GitHub repository secret. The workflow uses it
   for the Docker build and passes it to each Vercel deployment as a runtime
   environment variable. Optionally add `GEMINI_MODEL` to the **Production**
   environment in each project's Vercel settings.
   Both branches use the Production deployment slot of their own project,
   giving staging and main separate stable URLs and runtime environments.
   When deploying manually outside GitHub Actions, set `GEMINI_API_KEY` in
   that Vercel project's Production environment before deploying. Do not
   upload the Docker image or its embedded key to Vercel.
5. Keep Vercel's Git integration disconnected: GitHub Actions owns deployment.
   If the project was already imported from GitHub, disconnect it in Vercel's
   Git settings before enabling this workflow. `git.deploymentEnabled: false`
   in `vercel.json` also disables automatic Git-triggered deployments when
   that configuration is present on the connected branch. No Deploy Hook is
   needed. When using a Git-connected Hobby project, Vercel's
   [repository visibility and commit-author restrictions](https://vercel.com/docs/git#using-hobby-teams)
   still apply; a CI token does not remove those restrictions.
6. Commit these files and push to `staging` to deploy `homewise-staging`.
   Merge into `main` to deploy `homewise`. The Actions deployment job writes
   its URL to the workflow run summary. A missing staging project secret
   fails deployment; it never falls back to the main project's ID. Using
   the same ID for both project secrets also fails deployment.

### Deployment order and generated image commits

```text
push to main/staging
  -> validate-and-test
  -> build-docker (including smoke tests, artifact and image commit)
  -> deploy-vercel (main: homewise; staging: homewise-staging)
```

Deployment requires both previous jobs to succeed. It checks out the triggering
`github.sha`, so the exact tested source is deployed even after the Docker job
pushes its generated commit. Before deployment, CI checks that the branch still
points at that source or its immediate image-only child commit. Newer source
causes the old run's deployment to be skipped. Deploy jobs are serialized per
branch so an older deployment cannot finish after a newer deployment from this
workflow.

Image-only pushes are excluded by `paths-ignore: ci-images/**`. The existing
`[skip ci]` commit message and pushes using `GITHUB_TOKEN` also prevent recursive
Actions runs. Disabling Vercel's Git deployments prevents the image commit from
creating a second Vercel deployment independently of Actions. The CLI upload
excludes `ci-images`, local history/cache/log files, secrets and test fixtures
through `.vercelignore`; function exclusions add another bundle safeguard.

### Hosted history and cache

On Vercel, the bundled CSV is read from the deployed source, while JSON history,
AI cache and logs are written to a fresh temporary directory per function
instance. This avoids writing to Vercel's read-only deployment filesystem and
does not load the repository's local search history. The UI displays a notice
that hosted history/cache are temporary and shared by visitors using the same
instance. They may disappear on cold starts or redeployments and differ across
instances. Do not rely on them for durable or private records. Local CLI,
Flask server and Docker volume behavior are unchanged.

Durable, consistent hosted history requires an external database and a change
to the result/cache stores. This setup intentionally requires no paid storage
service. Gemini requests still use your Google API account and its quotas.

After deployment, open the URL in the GitHub Actions run summary, or open the
matching project in the Vercel dashboard and follow its deployment URL. Check
`/` and `/api/info`, then perform a real search to verify the Vercel runtime key.
