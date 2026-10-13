# AI-HDB Resale Price Advisor

Static landing page skeleton for Team 8's HDB resale price advisor.

## Run locally

From the project folder, run `python app.py` (or `py app.py` on Windows), then open http://127.0.0.1:8000.

`app.py` is the entry point. It imports `serve_webpage` from `webpage_server.py`, which serves `index.html` and its linked `styles.css` and `background.js` files.

The buyer query and assessment preview are visual only. No analysis or submission is connected yet.

## Run the command line advisor

`main.py` coordinates `io_manager`, `ai_manager`, `data_manager` and
`logic_manager` for new searches and saved search history. The detailed flow is
in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

Place the resale transaction CSV at `data/resale_flat_prices.csv`. Its required
columns are listed in `data_manager.REQUIRED_COLUMNS`. You can set `HDB_DATA_PATH`
to use another CSV and `HDB_DATA_DIR` to choose where results, the AI cache and
logs are saved. Searches use the latest 12 months available in the CSV.

Install the Gemini dependency with `python -m pip install google-genai`, set
`GEMINI_API_KEY` in your environment, then run `python main.py` (or `py main.py`
on Windows). `GEMINI_MODEL` optionally overrides the AI manager's default model.
The menu offers new searches, past searches and quit. Confirm the parsed criteria
before a search runs. Results and cached AI responses are saved as
`results.json` and `ai_cache.json` in the data directory.

Run the command line integration checks with `python -m tests.test_main`.
They use temporary data and simulated AI responses without contacting Gemini.

## Validate and test locally

Use Python 3.14 (the same version used in CI and Docker) and Node.js 22:

```sh
python -m compileall -q app.py webpage_server.py logic_manager.py tests
node --check background.js
python -m tests.test_scripts
```

On Windows, you can replace `python` with `py`. For now, the test script only
prints `1 Smoke test passed`. Future tests will check app functions using
hardcoded data. No additional Python packages are needed.
Project code and tests use functions without defining custom classes.

## Run the entire web app with Docker

With Docker running, build and start the app from this folder:

```sh
docker build -t homewise:latest .
docker run --rm -p 127.0.0.1:8000:8000 homewise:latest
```

Open http://127.0.0.1:8000. The image includes the Python server, HTML, CSS, and
JavaScript. Press Ctrl+C to stop it. Docker sets `HOST=0.0.0.0` so the server
is reachable through the published port; running `python app.py` directly
continues to listen on `127.0.0.1` by default.

## CI/CD workflow

`.github/workflows/ci.yml` runs whenever `main` receives a push, including merges
from another branch using merge commits, squash merges, or rebase merges. Direct
pushes to `main` also trigger it.

Pushes to `JunFeng-2602376` also run the full workflow, including the Docker
build and image artifact upload after validation and testing pass.

1. Validate Python and JavaScript syntax.
2. Run the single smoke test.
3. If validation and testing pass, build the Docker image.
4. Save the image as the `homewise-docker-image` artifact, retained for seven days.
   The image is tagged `homewise:latest`.
5. Compress the image and commit `ci-images/homewise-image.tar.gz` to the branch
   that triggered the build. The generated commit includes `[skip ci]` to avoid
   another CI run. If the branch already has newer commits, this run leaves
   publication to the newer workflow run.

After pulling the generated commit, run the image directly from the repository:

```sh
docker load -i ci-images/homewise-image.tar.gz
docker run --rm -p 127.0.0.1:8000:8000 homewise:latest
```

The build job uses `GITHUB_TOKEN` with `contents: write`. Branch protection or
repository policies must permit the bot to push; the workflow does not bypass
those rules. GitHub blocks files larger than 100 MiB, so publication fails with
a clear message if the compressed image reaches that limit. The downloadable
artifact remains available in that case.

To run an image built by CI, open the successful workflow run in GitHub's
**Actions** tab, download `homewise-docker-image`, and extract the ZIP. From the
extracted folder run:

```sh
docker load -i homewise-image.tar
docker run --rm -p 127.0.0.1:8000:8000 homewise:latest
```

The workflow builds and provides a downloadable image; running the container
locally is a manual step. No registry credentials or deployment secrets are
required. Commit and push these files to enable the workflow in GitHub.
