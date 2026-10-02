# AI-HDB Resale Price Advisor

Static landing page skeleton for Team 8's HDB resale price advisor.

## Run locally

From the project folder, run `python app.py` (or `py app.py` on Windows), then open http://127.0.0.1:8000.

`app.py` is the entry point. It imports `serve_webpage` from `webpage_server.py`, which serves `index.html` and its linked `styles.css` and `background.js` files.

The buyer query and assessment preview are visual only. No analysis or submission is connected yet.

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
3. If validation and testing pass, build the Docker image and check that the
   running container serves the page and its assets.
4. Save the image as the `homewise-docker-image` artifact, retained for seven days.
   The image is tagged `homewise:latest` and `homewise:<commit SHA>`.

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
