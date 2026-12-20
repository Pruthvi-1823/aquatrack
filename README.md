# 💧 AquaTrack — Water Usage Tracking & Management System

*Track every drop. Save every drop.*
**DevOps Mini Project · 5th Sem, SNPSU · Project #25 · SDG 6: Clean Water and Sanitation**

AquaTrack lets households, hostels and colleges log water use, detect leaks, set conservation goals, reuse rainwater and report water-quality problems.

**Stack:** Python Flask · MySQL · HTML/CSS/JavaScript · Git & GitHub · GitHub Actions · Docker · Render (live deployment)
**Bonus (beyond the requirements):** Nginx, Prometheus, Grafana, security scans, backups, Kubernetes.

---

## 1. Assignment requirements → where we meet them

| Requirement (from the project sheet) | Tool | How we meet it | Demo part |
|---|---|---|---|
| Source code management | Git + GitHub | Branches, pull requests, protected `main`, commits by all 5 members | **B** |
| Application development | Flask / HTML / CSS / JS | Full app with user and admin roles (see §11) | **A** |
| Database management | MySQL | MySQL 8 (Docker locally, TiDB Cloud MySQL in production) | **A, C** |
| Continuous Integration | GitHub Actions | `.github/workflows/ci.yml`: lint → test → security scan → Docker build | **D** |
| Continuous Deployment | GitHub Actions → Render | Merge to `main` triggers a Render deploy, then a live health check | **D, E** |
| Containerisation | Docker | Multi-stage `Dockerfile` + `docker-compose.yml` | **C** |
| Application deployment | Render | Live public URL (`render.yaml`) | **E** |
| Documentation | GitHub README | This file | — |

## 2. Architecture

```mermaid
flowchart LR
    Dev[Developers x5] -->|push / PR| GH[GitHub repo]
    GH --> CI{{GitHub Actions: lint · test · scan · docker build}}
    CI -->|main only| DEP{{Deploy job}}
    DEP -->|deploy hook| R[Render: Docker web service]
    R -->|TLS :4000| T[(TiDB Cloud MySQL)]
    User((User)) -->|https| R

    subgraph Local - Docker Compose
      U2((User)) -->|:8080| NG[Nginx] --> WEB[Flask + Gunicorn] --> DB[(MySQL 8)]
      PROM[Prometheus] -->|/metrics| WEB
      GRAF[Grafana] --> PROM
    end
```

## 3. Prerequisites

| Tool | Check | Needed for |
|---|---|---|
| Git | `git --version` | everything |
| Docker Desktop (WSL2 on Windows) | `docker compose version` | local full stack |
| Make *(optional)* | `make --version` | shortcuts; Windows: Git Bash/WSL, or copy the commands from the `Makefile` |
| Python 3.11+ | `python --version` | tests and load generator |
| GitHub, Render and TiDB Cloud accounts | | CI/CD and deployment |

> **No Docker on your laptop?** Use **GitHub Codespaces** (Docker is preinstalled, runs in the browser), or run without Docker: `python -m venv venv`, `pip install -r requirements.txt`, set `DATABASE_URL=sqlite:///local.db`, then `python seed.py` and `flask --app wsgi run`. CI/CD and deployment need no local Docker at all.

---

## 4. Quick start (5 minutes)

```bash
git clone https://github.com/<your-username>/aquatrack.git
cd aquatrack
make up            # no make? ->  cp .env.example .env && docker compose up --build -d
make ps            # wait ~40 s until the containers are up
```

| What | URL | Login |
|---|---|---|
| **App** | http://localhost:8080 | `asha@demo.com` / `Demo@123` |
| **Admin** | http://localhost:8080/admin | `admin@aquatrack.com` / `Admin@123` |
| Grafana *(bonus)* | http://localhost:3000 → Dashboards → AquaTrack | `admin` / `admin` |
| Prometheus *(bonus)* | http://localhost:9090 | – |

Demo data loads automatically.

---

## 5. Deploy to Render with a live URL (do this once, ~20 min)

Render's free tier offers Postgres, and MySQL there is a paid service, so the database is **TiDB Cloud** (free, MySQL-compatible). Do **not** use Aiven's free MySQL: Aiven is deleting its free MySQL databases on 21 Dec 2026.

**Step 1 — Create the database (TiDB Cloud)**
1. Sign up at tidbcloud.com → create a free **Starter** cluster.
2. Click **Connect** and note the **host**, **port (4000)**, **username** (looks like `abc123.root`) and **password**.
3. Open the SQL editor and run: `CREATE DATABASE aquatrack;`
4. If connections are refused later, allow access from anywhere in the cluster's network settings (Render's free instances have no fixed IP).

**Step 2 — Create the web service (Render)**
1. Push the repo to GitHub first (see Part B).
2. Render dashboard → **New → Blueprint** → select the repo. Render reads `render.yaml`.
3. Fill in `DB_HOST`, `DB_USER`, `DB_PASSWORD` from Step 1 → **Apply**.
4. Wait ~5 min for the first build. Your URL looks like `https://aquatrack-xxxx.onrender.com`.
5. Open `<your-url>/health` → `{"status":"ok"}`, then `<your-url>/ready` → `{"database":"up"}`.

**Step 3 — Connect the pipeline (continuous deployment)**
1. Render → your service → **Settings → Deploy Hook** → copy the URL.
2. GitHub repo → **Settings → Secrets and variables → Actions**:
   - *Secrets* tab → New secret `RENDER_DEPLOY_HOOK_URL` = the hook URL
   - *Variables* tab → New variable `APP_URL` = your Render URL (no trailing slash)
3. Push any change to `main`. In **Actions** the `Deploy to Render (CD)` job triggers the deploy and waits until `/health` answers.

**Free-tier behaviour to know:** the site sleeps after 15 minutes without traffic and takes about a minute to wake up, so open the URL a few minutes before presenting. The data lives in TiDB, so it survives sleeps and redeploys.

---

## 6. Demo script (≈ 15 min), in the order the sheet expects

### Part A — Working application (3 min)
1. Log in as `asha@demo.com`. Show the **dashboard**: totals, goal bar, charts, red **leak alert**.
2. **Usage** → log *Laundry · 120 L* and watch the totals change.
3. Show **Challenges**, **Rainwater tracker**, **Report water problem**, **Leaderboard**, **Monthly report**, **CSV export**.
4. Log in as **admin**: users, meter readings, tariff, quality reports (move one *Pending → In Progress*).

> *Say:* "Supports SDG 6.3 (water-quality reporting), 6.4 (water-use efficiency) and 6.b (community participation)."

### Part B — GitHub: commits and collaboration (2 min)
```bash
git log --oneline --graph --decorate -15     # history with branches and merges
git shortlog -sn                             # commits per team member
```
On GitHub show: **Pull requests** (a merged PR with review), **Insights → Contributors**, **Settings → Branches** (protected `main`).
Each member commits their own part (§8) through a PR so every name appears.

### Part C — Docker (2 min)
```bash
docker build -t aquatrack:local .             # build the image
docker run --rm -p 5000:5000 -e DATABASE_URL=sqlite:////tmp/a.db -e SEED_DEMO=true aquatrack:local   # run it alone: http://localhost:5000
make up && make ps                            # or the full stack: app + MySQL + Nginx (+ monitoring)
docker compose exec web whoami                # non-root user
curl localhost:8080/health ; curl localhost:8080/ready
```
> *Say:* "Multi-stage build, non-root user, health check. Compose runs the app with MySQL behind Nginx."

### Part D — CI/CD pipeline (4 min)
```bash
git checkout -b feature/new-tip
# edit app/utils.py: add a new tip to TIPS["Laundry"]
git commit -am "feat: add laundry tip" && git push -u origin feature/new-tip
```
1. Open a PR → **Actions** runs `lint → test (3.11 & 3.12) → security → docker`.
2. Merge when green → the pipeline also runs **Deploy to Render (CD)** → refresh the live URL to see the change.
3. **Show a failure:** break a test on a branch (e.g. make `test_health_endpoint` expect 500), push, show the red ✗ blocking the merge, then revert.
4. Locally: `make lint`, `make cov` (19 tests, ~85% coverage), `make security`.

### Part E — Live deployment (1 min)
Open the Render URL on a phone or another laptop. Log in, add a usage entry, and show `<url>/ready` → `{"database":"up"}`. Mention the TiDB database.

### Part F — Monitoring and alerting *(bonus, 3 min)*
```bash
make load      # traffic -> Grafana graphs move (Dashboards -> AquaTrack -> Overview)
make leak      # simulated 2:30 AM leak -> red alert in the app and in Grafana
make chaos     # stop the app -> Prometheus alert "AquaTrackDown" fires, Nginx shows 502
make recover   # start it again -> alert clears
```

### Part G — Backup and restore *(bonus, 1 min)*
```bash
make backup                                     # backups/aquatrack-<time>.sql
make restore FILE=backups/aquatrack-<time>.sql
```

### Part H — Kubernetes *(bonus, optional)*
```bash
kind create cluster --name aquatrack
docker build -t aquatrack:local . && kind load docker-image aquatrack:local --name aquatrack
kubectl apply -f k8s/aquatrack.yaml
kubectl -n aquatrack get pods -w
kubectl -n aquatrack exec deploy/aquatrack-web -- python seed.py
kubectl -n aquatrack port-forward svc/aquatrack-web 8081:80      # http://localhost:8081
kind delete cluster --name aquatrack
```

### Wrap-up
`make down` (keeps data) · `make reset` (wipes data)

---

## 7. Command cheat-sheet

| Command | What it does |
|---|---|
| `make up` / `make down` / `make reset` | Start / stop / stop and wipe data |
| `make ps` / `make logs` | Container status / app logs (JSON) |
| `make test` / `make cov` / `make lint` / `make security` | Quality checks |
| `make load` / `make leak` | Generate traffic / simulate a leak |
| `make chaos` / `make recover` | Stop / start the app container |
| `make backup` / `make restore FILE=…` | Database backup / restore |

## 8. Team of 5: who owns what

| Member | Owns | Demos |
|---|---|---|
| 1 | Flask app features and MySQL models | Part A |
| 2 | GitHub workflow (branches, PRs, protection) and README/docs | Part B |
| 3 | Docker, Compose, Nginx | Part C |
| 4 | CI/CD pipeline, tests, security scans | Part D |
| 5 | Render + TiDB deployment, monitoring, backups (and Kubernetes bonus) | Parts E–H |

**Rules:** no direct pushes to `main` (enable branch protection: require a PR and the CI checks); branches `feature/…`, `fix/…`, `docs/…`; commit messages `feat:`, `fix:`, `docs:`, `ci:`, `chore:`.

## 9. Configuration

Copy `.env.example` to `.env`. Change every secret for real use.

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Flask session signing | `change-me` |
| `DB_HOST` `DB_PORT` `DB_USER` `DB_PASSWORD` `DB_NAME` | MySQL connection | `db` in Docker / 3306 / `aquatrack` / `aquatrack_pw` / `aquatrack` |
| `DB_SSL` | `true` for cloud MySQL (TiDB) | `false` |
| `DB_ROOT_PASSWORD` | MySQL root, used by backups | `rootpw` |
| `SEED_DEMO` | Load demo data on start (only if the DB is empty) | `true` |
| `DATABASE_URL` | Full DB URL override (tests use SQLite) | – |
| `PORT` | Listening port (Render sets it) | `5000` |

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `port is already allocated` | Free 8080/3000/9090 or edit the left-hand port in `docker-compose.yml`. |
| 502 right after `make up` | MySQL is still starting; wait ~40 s. |
| `Cannot connect to the Docker daemon` | Start Docker Desktop. |
| Fresh start | `make reset && make up` |
| `python: not found` on `make load` | Use `python3 scripts/loadgen.py …`. |
| Grafana "No data" | Run `make load`, set the range to *Last 15 minutes*. |
| Render deploy shows "Exited" with a database error | Re-check `DB_HOST`, `DB_USER` (full `xxx.root`), `DB_PASSWORD`; make sure `CREATE DATABASE aquatrack;` was run and `DB_SSL=true`. |
| Render site is slow on first open | Free instance waking up (~1 min). |
| Deploy job says "no deploy hook configured" | Add the `RENDER_DEPLOY_HOOK_URL` secret (Step 3). |
| Actions cannot push image to GHCR | Repo → Settings → Actions → Workflow permissions → *Read and write*. |

## 11. Application features

- Register / login, hashed passwords, roles: **user** and **admin**
- Manual usage logging (9 categories); admin smart-meter readings
- Dashboard: today / week / month / average, goal progress, donut, line and bar charts
- Monthly goals with 80% / 100% alerts
- Leak detection: high daily usage, overnight (12–5 AM) usage, sudden spikes
- Personalised tips, footprint score (0–100), leaderboard, challenges
- Rainwater / greywater tracker, water-quality reports (Pending → In Progress → Resolved)
- Monthly printable report, CSV export, tariff-based bill estimate
- Admin: users, meters, tariffs, reports, challenges, alerts

## 12. Project structure

```
aquatrack/
├── app/                    Flask app (models, routes, utils, observability, templates, static)
├── tests/test_app.py       19 tests
├── seed.py                 demo data
├── Dockerfile              multi-stage, non-root, healthcheck, honours $PORT
├── docker-compose.yml      app + MySQL + Nginx + Prometheus + Grafana
├── render.yaml             Render Blueprint (live deployment)
├── .github/workflows/      ci.yml (CI + deploy), release.yml (tagged releases), dependabot.yml
├── nginx/  monitoring/  k8s/  scripts/    bonus: proxy, metrics and alerts, Kubernetes, backup and load scripts
├── Makefile                one-word commands
└── pyproject.toml          ruff + pytest config
```

## 13. Viva questions

- **CI vs CD?** CI automatically lints, tests and scans every change. CD automatically deploys what passed CI (merge to `main` → Render).
- **Why Docker?** Same environment everywhere; the image built in CI is what runs in production.
- **Why a multi-stage image and a non-root user?** Smaller image, smaller attack surface.
- **Why TiDB for production but MySQL in Compose?** Render has no free MySQL; TiDB speaks the MySQL protocol, so the same code runs on both. Only the connection settings differ (`DB_SSL`, host, port).
- **Liveness vs readiness?** `/health` says the process is alive; `/ready` also checks the database.
- **How does this relate to SDG 6?** Leak detection and tracking reduce waste (6.4); quality reports with status tracking speed up response (6.3); challenges and the leaderboard drive community participation (6.b).

## 14. Known limitations

- No CSRF protection yet → add Flask-WTF.
- Tables are created with `db.create_all()`; use Flask-Migrate for real migrations.
- Demo secrets in `.env.example` and `k8s/`; use a secret manager in production.
- The Render free tier sleeps when idle; the monitoring stack runs locally, not on Render.
