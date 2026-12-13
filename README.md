# Flask ML Backend

A reusable Flask backend for registering machine-learning models and serving predictions to web apps, mobile apps, desktop software, and other services. It supports scikit-learn, XGBoost, PyTorch (TorchScript), TensorFlow/Keras, and ONNX files.

Register multiple models and access each through its model ID. Clients send ordered numeric features over **HTTP** or a persistent **WebSocket** and receive JSON predictions. The backend is independent of any particular client language.

- REST API with Swagger UI
- WebSocket channel for `list`, `get`, and `predict`
- Framework detection from the model file extension
- SQLite by default, PostgreSQL optional
- CLI for registering and listing models
- Docker and local development setups
- Unit/integration tests

---

## 1. Clone the repository

```powershell
git clone https://github.com/kelopaksalak/ml-serve.git
cd ml-serve
```

Model files (`ml_models/*`) and the SQLite database (`instance/`) are gitignored, so a fresh clone starts empty. You will generate a demo model below, or add your own.

## 2. Requirements

Choose **one** setup:

| Option | Needs |
|---|---|
| Docker (Option A) | Docker Desktop (or Docker Engine + Compose) |
| Local Python (Option B) | Python 3.12+ and `pip` (3.14 is what the Docker image and tests use) |

Git is required for cloning. Commands below use PowerShell; macOS/Linux equivalents are shown where they differ.

---

## 3. Setup and run

### Option A — Docker (no local Python needed)

Build and start the container:

```powershell
docker compose up --build -d
```

Check that it is running:

```powershell
docker compose ps
docker compose logs -f web      # Ctrl+C to stop following logs
```

The API is now at http://localhost:5000.

Because the database and model folder are mounted from the host, generate and register the demo model **inside the running container**:

```powershell
docker compose exec web python test_model/generate_fake_model.py
docker compose exec web python cli.py create-model fake_model --desc "Two-input regression demo"
```

To stop the container:

```powershell
docker compose down
```

Rebuild after changing source files:

```powershell
docker compose up --build -d
```

### Option B — Local Python

**Windows (PowerShell):**

```powershell
python -m venv venv
./venv/Scripts/Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python test_model/generate_fake_model.py
python cli.py create-model fake_model --desc "Two-input regression demo"
python run.py
```

If PowerShell blocks activation, run once in the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python test_model/generate_fake_model.py
python cli.py create-model fake_model --desc "Two-input regression demo"
python run.py
```

The server listens on http://127.0.0.1:5000. The demo model predicts the sum of two inputs, so `[2, 3]` produces approximately `5`.

> `python test_model/generate_fake_model.py` creates `ml_models/fake_model.pkl`. Registration only records metadata; it does not upload or generate model files.

---

## 4. Verify it works

### Swagger UI

Open http://localhost:5000/swagger/

Expand an endpoint, click **Try it out**, fill in the parameters, and click **Execute**. No login or token is needed. The raw OpenAPI 3.0.3 spec is at http://localhost:5000/openapi.json.

### List registered models

PowerShell:

```powershell
Invoke-RestMethod http://localhost:5000/api/ml_model
```

Bash:

```bash
curl -s http://localhost:5000/api/ml_model
```

### Predict with the demo model

Use the `id` returned by the list call (`1` in a fresh database):

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:5000/api/ml_model/1/predict -ContentType 'application/json' -Body '{"features":[2,3]}'
```

Bash:

```bash
curl -s -X POST http://localhost:5000/api/ml_model/1/predict \
  -H 'Content-Type: application/json' \
  -d '{"features":[2,3]}'
```

Response:

```json
{"success": true, "data": {"prediction": 5.0}}
```

### WebSocket

See the [WebSocket channel](#websocket-channel) section. Quick check with Postman: **New → WebSocket**, connect to `ws://localhost:5000/ws/ml_model`, choose **JSON** or **Text**, send `{"action":"list"}`, and click **Send**.

---

## 5. CLI commands

The CLI is `cli.py` (click). Run it from the project root, or with `docker compose exec web` in Docker.

| Command | Purpose |
|---|---|
| `python cli.py create-model NAME --desc "Description"` | Register an existing model file in `ml_models/` |
| `python cli.py list-models` | List registered models as `id. name (type, framework)` |

```powershell
python cli.py create-model fake_model --desc "Two-input regression demo"
python cli.py list-models
```

Docker:

```powershell
docker compose exec web python cli.py create-model fake_model --desc "Demo"
docker compose exec web python cli.py list-models
```

`create-model` only registers metadata for a file that already exists in `ml_models/`. It finds the file by name with one of the supported extensions (`.pkl`, `.joblib`, `.pt`, `.pth`, `.h5`, `.keras`, `.onnx`), detects the framework, validates names with the same rules as the API (letters, numbers, `_`, `-`), and rejects duplicates. If two supported files share a name (for example `model.pkl` and `model.joblib`), registration fails; keep exactly one.

---

## 6. HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/ml_model` | List models |
| GET | `/api/ml_model/<id>` | Read model metadata |
| POST | `/api/ml_model` | Register an existing local model |
| POST | `/api/ml_model/<id>/predict` | Predict from an ordered numeric list |
| GET | `/api/health` | Database and model-file health |

All model endpoints are public, including health.

Errors on `/api/*` paths are JSON: `{"success": false, "message": ...}` for `400`, `404`, `405`, and `500`. Non-API paths keep the default HTML pages.

### Health

`GET /api/health` reports whether the database is reachable and whether each registered model file still exists. It stats the files instead of loading them, so it stays cheap with large models.

```json
{"success": true, "data": {"status": "healthy", "database": "ok", "models": {"fake_model": "available"}}}
```

If the database check fails it returns `503` with `"status": "unhealthy"` and `"database": "error"`.

### Register a model

```json
{"name": "fake_model", "description": "Demo", "model_type": "regressor"}
```

`model_type` is optional (`classifier` or `regressor`); scikit-learn and XGBoost types are detected automatically, while other frameworks store `unknown` unless you send a type. `framework` is detected by the server and cannot be set by the client. `features` metadata is a JSON-encoded string of feature names, or `"[]"` when the estimator has no feature names. Send prediction inputs in the training feature order.

### Predict

```json
{"features": [2.0, 3.0]}
```

```json
{"success": true, "data": {"prediction": 5.0}}
```

The API returns the model's raw prediction, which may be a number, a class label, or an array depending on the estimator. Invalid payloads and model-processing errors return `400`; missing model IDs return `404`.

### Calling it from JavaScript

```javascript
const modelId = 1; // Replace with an ID from GET /api/ml_model.
const response = await fetch(`http://localhost:5000/api/ml_model/${modelId}/predict`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ features: [2.0, 3.0] }),
});

const result = await response.json();
if (!response.ok) {
  throw new Error(JSON.stringify(result.message ?? result));
}
console.log(result.data.prediction);
```

This works in a JavaScript server runtime with `fetch`, or in a browser using the same origin as the API. A browser on another origin needs CORS: set `CORS_ORIGINS` (see [Configuration](#configuration)) to the page's origin, or to `*`. This matters for a Unity **WebGL** build, which runs in the browser and enforces CORS; native builds do not.

---

## WebSocket channel

Endpoint: `ws://localhost:5000/ws/ml_model`

It serves the same operations as the read/predict HTTP endpoints over one persistent connection. Send one JSON object per message and receive one JSON envelope back, in order.

| Request | Response `data` |
|---|---|
| `{"action": "list"}` | Array of model metadata |
| `{"action": "get", "id": 1}` | Model metadata |
| `{"action": "predict", "id": 1, "features": [2.0, 3.0]}` | `{"prediction": 5.0}` |

Successful replies use `{"success": true, "data": ...}`. Errors use `{"success": false, "message": ...}` and keep the connection open, so a client can correct the request and continue. Unknown `id` values return `{"success": false, "message": "Model not found"}`.

### JavaScript

```javascript
const socket = new WebSocket("ws://localhost:5000/ws/ml_model");
socket.addEventListener("open", () => {
  socket.send(JSON.stringify({ action: "predict", id: 1, features: [2.0, 3.0] }));
});
socket.addEventListener("message", (event) => {
  const result = JSON.parse(event.data);
  if (!result.success) {
    throw new Error(JSON.stringify(result.message));
  }
  console.log(result.data.prediction);
});
```

### Python

`simple-websocket` is installed with `flask-sock`, so it is available in the same environment:

```python
import json
from simple_websocket import Client

ws = Client.connect("ws://localhost:5000/ws/ml_model")
ws.send(json.dumps({"action": "list"}))
print(ws.receive(timeout=5))

ws.send(json.dumps({"action": "predict", "id": 1, "features": [2.0, 3.0]}))
print(ws.receive(timeout=5))
ws.close()
```

### Postman

**New → WebSocket**, URL `ws://localhost:5000/ws/ml_model`, click **Connect**, select **JSON** (or **Text**) as the message format, paste a request, and click **Send**.

### Notes

- The WebSocket is not shown in Swagger/OpenAPI: OpenAPI 3.0 cannot describe `ws://` endpoints. Use Postman or a client library.
- To keep idle connections alive, set the optional app config:
  ```python
  app.config['SOCK_SERVER_OPTIONS'] = {'ping_interval': 25}
  ```
- Same-origin rules apply as for HTTP.

---

## Using your own models

### Where model files live

All model files must be stored in the `ml_models/` folder at the project root. The folder is gitignored, so it may be empty or missing after a fresh clone; create it if needed.

The server only reads from `ml_models/`. A model file anywhere else (for example `test_model/fake_model.pkl`, which ships as a sample) is ignored.

The filename must be `<name><extension>`, where `<name>` is exactly the name you register and `<extension>` is one of the supported formats:

| Extension | Framework | Export with |
|---|---|---|
| `.pkl`, `.joblib` | scikit-learn or XGBoost | `joblib.dump(model, path)` |
| `.pt`, `.pth` | PyTorch | `torch.jit.script(model).save(path)` or `torch.jit.trace(...)` |
| `.h5`, `.keras` | TensorFlow / Keras | `model.save(path)` |
| `.onnx` | ONNX Runtime | `torch.onnx.export(...)` or another ONNX exporter |

Registration reads the extension, loads the file once to validate it, and records the detected `framework` (`scikit-learn`, `xgboost`, `pytorch`, `tensorflow`, or `onnx`). Prediction then uses the same loader.

| You register with | The file must be |
|---|---|
| `python cli.py create-model price_predictor` | `ml_models/price_predictor.pkl`, `.joblib`, `.pt`, `.pth`, `.h5`, `.keras`, or `.onnx` |
| `POST /api/ml_model` with `{"name": "price_predictor"}` | the same, with exactly one matching file |

Keep exactly one supported file per name: `price_predictor.pkl` and `price_predictor.joblib` together are rejected as ambiguous.

Registration does **not** copy, move, or upload the file. It records the file's absolute path in the database and serves predictions from that path.

The server keeps each loaded model in memory, so the load cost is paid once instead of on every request. An entry is reused only while the file's modification time and size are unchanged, so replacing a model file is picked up on the next request without a restart. The cache belongs to the process: with multiple gunicorn workers, each worker loads its own copy.

That path differs between a local run and Docker (`/app/ml_models/...` inside the container), which is why the Docker setup generates and registers the demo model inside the container.

### Framework notes

- **PyTorch:** the file must be a TorchScript export (`torch.jit.script` or `torch.jit.trace`). Weights-only checkpoints require the original model class and are rejected.
- **TensorFlow/Keras:** models load with `compile=False` and `safe_mode=True`; prediction calls `model.predict(...)`.
- **ONNX:** runs on ONNX Runtime's CPU execution provider.
- **XGBoost:** use the scikit-learn-compatible `XGBRegressor`/`XGBClassifier` and save with `joblib`; the framework is detected from the class, not the extension.

### Steps

1. Train and export the model in the format for your framework (see the table).
2. Place the trusted file in `ml_models/`, for example `ml_models/price_predictor.pkl` or `ml_models/classifier.onnx`.
3. Register it with `python cli.py create-model price_predictor` or `POST /api/ml_model`.
4. Find its ID with `GET /api/ml_model`, then send requests to its prediction endpoint (HTTP or WebSocket).

Each request supplies one sample. scikit-learn and XGBoost models receive one feature list; TensorFlow, ONNX, and TorchScript models receive a float32 array/tensor of shape `(1, feature_count)`. Match the feature count, ordering, and preprocessing used during training — export a pipeline that includes preprocessing when needed, and keep the serving library versions compatible with the training environment.

### Optional dependencies

`scikit-learn` and `joblib` are installed by default. Install the package for any other framework you serve:

```bash
pip install xgboost
pip install torch
pip install tensorflow
pip install onnxruntime
```

Registering a model whose framework package is missing fails with a message naming the missing dependency.

---

## Project structure

```text
ml-serve/
├── app/
│   ├── __init__.py              # Application factory
│   ├── routes.py                # Registers HTTP blueprints
│   ├── openapi.py               # OpenAPI spec + Swagger UI
│   ├── errors.py                # JSON error handlers for /api/*
│   ├── cors.py                  # Optional CORS for browser clients
│   ├── websocket.py             # flask-sock setup
│   ├── controllers/             # HTTP and WebSocket handlers
│   ├── services/                # Model registration and prediction logic
│   ├── utils/
│   │   └── model_loader.py      # Framework detection, loading, and inference
│   ├── dto/                     # Marshmallow request/response schemas
│   ├── models/                  # SQLAlchemy models
│   └── database.py              # SQLAlchemy extension
├── tests/                       # unittest suite
├── test_model/
│   └── generate_fake_model.py   # Creates the demo .pkl
├── ml_models/                   # Model files (gitignored)
├── instance/                    # SQLite database (gitignored)
├── migrations/                  # Alembic schema revisions
├── cli.py                       # create-model / list-models
├── config.py                    # development / production config
├── run.py                       # Development entry point
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

Request flow: controller → Marshmallow schema → service → SQLAlchemy model. WebSocket messages use the same service layer.

---

## Configuration

Local configuration is read from `.env` (copy `.env.example`):

```dotenv
FLASK_ENV=development
DATABASE_URL=sqlite:///ml_backend.db
CORS_ORIGINS=
```

- `FLASK_ENV`: `development` (debug on) or `production` (debug off).
- `DATABASE_URL`: SQLAlchemy URL. The default SQLite file is `instance/ml_backend.db`.
- `CORS_ORIGINS`: comma-separated browser origins allowed to call `/api/*`, or `*`. Empty disables CORS.
- PostgreSQL is optional and requires an installed driver plus a matching `DATABASE_URL`. The default requirements do not include that driver.
- The app calls `db.create_all()` at startup so a fresh development database needs no extra step. Schema changes are managed with Flask-Migrate (Alembic):

```powershell
flask --app run:app db upgrade                           # apply pending migrations
flask --app run:app db migrate -m "describe the change"  # after changing a model
flask --app run:app db current                           # show the applied revision
```

The shipped revisions are idempotent, so `db upgrade` adopts a database created before migrations existed without touching its data. The container runs the same command before gunicorn starts.

### Docker deployment

`docker-compose.yml` runs:

```text
flask --app run:app db upgrade && gunicorn --bind 0.0.0.0:5000 --threads 100 run:app
```

The base image is `python:3.14-slim`, matching the pinned requirements and the interpreter the tests run on. The threads let multiple HTTP and WebSocket clients be served at once; each open WebSocket holds one thread. Compose mounts `ml_models/` and `instance/` from the host. Keep model files and their registered paths accessible in the deployment environment, and register models there when moving between machines.

```powershell
docker compose up --build -d     # build and start
docker compose logs -f web       # follow logs
docker compose down              # stop
```

---

## Tests

Local:

```powershell
python -m unittest discover -s tests -v
```

In Docker (tests are excluded from the image by `.dockerignore`, so mount them):

```powershell
docker compose run --rm -v "${PWD}/tests:/app/tests" web python -m unittest discover -s tests -v
```

The suite uses an in-memory or temporary database and a temporary trained model. It does not modify your existing database or model files. It covers HTTP routes, health, JSON error responses, CORS, migrations, the OpenAPI/Swagger contract, and the WebSocket protocol (list, get, predict, and error handling).

Tests for optional frameworks skip when the package is not installed. Install `torch`, `tensorflow`, `onnx` with `onnxruntime`, or `xgboost` to run them.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python` opens the Microsoft Store or is not found (Windows) | Install Python 3.11+ and disable the App Execution Alias for `python.exe`, or use the `py` launcher. |
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` then activate again. |
| `Model file not found in ml_models/` | Run `python test_model/generate_fake_model.py` or place your model file there; register using the file's base name without the extension. |
| `Multiple model files found` | Two supported files share the registered name. Delete all but one, then register again. |
| `Could not load model file` for a `.pt`, `.h5`, `.keras`, or `.onnx` file | Install the matching optional package (`torch`, `tensorflow`, `onnxruntime`) and restart the server. |
| `no such column: ml_models.framework` | Apply migrations: `flask --app run:app db upgrade`. If it still fails, delete `instance/ml_backend.db` and re-register your models. |
| `/api/ml_model` returns an empty list | No model is registered yet. Generate the demo and run `create-model`, or `POST /api/ml_model`. |
| Port 5000 already in use | Stop the conflicting process, or change the published port in `docker-compose.yml` / the port in `run.py`. |
| Swagger page is blank | Use the trailing slash `http://localhost:5000/swagger/` and check `http://localhost:5000/openapi.json`. |
| WebSocket connects but closes immediately | Send **text/JSON** messages (not binary). Ensure the server is the Flask dev server or the thread-based gunicorn command above. |
| Source changes do not appear in Docker | Rebuild: `docker compose up --build -d`. |

---

## Security

Only load trusted model files. `.pkl` and `.joblib` use joblib/pickle, which can execute arbitrary code when loaded; Keras `safe_mode` reduces but does not remove that risk. Do not accept model files from untrusted sources.

---

## Current scope

The backend provides model registration, metadata lookup, and single-sample inference over HTTP and WebSocket for scikit-learn, XGBoost, PyTorch (TorchScript), TensorFlow/Keras, and ONNX models. Model training and application-specific interpretation of predictions belong to the integrating project. File uploads, update/delete endpoints, batch prediction, confidence scores, and model versioning are not currently implemented.
