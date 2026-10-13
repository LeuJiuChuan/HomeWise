# AI-HDB Resale Price Advisor

Team 8's command line HDB resale price advisor. `main.py` coordinates
`io_manager`, `ai_manager`, `data_manager` and `logic_manager` for new searches
and saved search history. The detailed flow is in
[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Run locally

Use Python 3.14 (the same version used in CI and Docker):

```sh
python -m pip install -r requirements.txt
python main.py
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

## Validate and test locally

```sh
python -m compileall -q main.py docker_entrypoint.py io_manager.py ai_manager.py data_manager.py logic_manager.py io_manager_testscript.py tests
python -m tests.test_scripts
```

The test runner discovers function-based manager tests. The logic tests require
`tests/ai_test_results.json`, which must be supplied before running the full
suite. Run the I/O checks separately with `python io_manager_testscript.py`.
Project code and tests use functions without defining custom classes.

## Run with Docker

With Docker running, build and start the CLI from this folder:

```sh
docker build -t homewise:latest .
docker run --rm -it -e GEMINI_API_KEY homewise:latest
```

Set `GEMINI_API_KEY` in your host environment first; `-e GEMINI_API_KEY` passes
it into the container. Local builds omit the key by default. To embed the host
environment key in a local build, use:

```sh
docker build --no-cache --secret id=GEMINI_API_KEY,env=GEMINI_API_KEY -t homewise:latest .
```

Images built by CI already include the repository secret and can run without
`-e GEMINI_API_KEY`. A runtime key overrides the embedded key.
To override the AI model, also pass `-e GEMINI_MODEL`
after setting it on the host. The image includes the CLI managers, Gemini SDK
and transaction CSV. Use menu option 3 to quit.

The container runs as a non-root user with a writable `/app/data` directory.
To keep search history, cached responses and logs between runs, use a named
volume:

```sh
docker run --rm -it -e GEMINI_API_KEY -v homewise-data:/app/data homewise:latest
```

Docker initializes a new named volume with the image's bundled CSV. Existing
volumes retain their own dataset and saved files.

## CI/CD workflow

`.github/workflows/ci.yml` runs on pushes to `main`, `JunFeng-2602376` and
`JunFeng-2602376-Integration`,
including merges. It validates Python syntax and runs the manager tests, then
builds the CLI image and checks that it starts and exits through menu option 3.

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
docker run --rm -it -v homewise-data:/app/data homewise:latest
```

The old landing page image has been removed. The CLI archive will be generated
by the next successful workflow run.

Alternatively, download `homewise-docker-image` from a successful GitHub
Actions run, extract the ZIP, and run:

```sh
docker load -i homewise-image.tar
docker run --rm -it -v homewise-data:/app/data homewise:latest
```

The build job uses `GITHUB_TOKEN` with `contents: write`. Repository policies
must permit the bot to push. GitHub blocks files larger than 100 MiB; if the
compressed image reaches that limit, publication fails and the downloadable
artifact remains available. Running the container locally is a manual step.
