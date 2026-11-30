# 💧 AquaTrack - Smart Water Usage Tracking & Conservation Management System
*Track Every Drop. Save Every Drop.*  
DevOps Mini Project (SNPSU 5th Sem) - **SDG 6: Clean Water and Sanitation**

## Overview
AquaTrack helps households, hostels, colleges and communities monitor water use, detect leaks, set conservation goals and reuse water.

## Features
- Register/login/logout, profile, hashed passwords; roles: **user** and **admin**
- Manual usage logging (9 categories, litres, date, time, note)
- Admin smart-meter readings (consumption = current - previous)
- Dashboard: today/week/month/average, goal progress bar, donut, line and bar charts
- Monthly goals with 80% / 100% alerts
- Leak detection: high daily usage, overnight (12-5 AM) usage, sudden spikes
- Personalised tips, water footprint score (0-100), leaderboard, challenges
- Rainwater/greywater tracker, water-quality reports (Pending / In Progress / Resolved)
- Monthly report (printable), CSV export, tariff-based bill estimate
- Admin: users, meters, tariffs, reports, challenges, alerts, top categories

## SDG 6 relevance
Supports targets 6.3 (water quality reporting), 6.4 (water-use efficiency) and 6.b (community participation).

## Tech stack
Python Flask · MySQL · Flask-SQLAlchemy · Flask-Login · HTML/CSS/JS · Chart.js · Docker · GitHub Actions

## Project structure
```
aquatrack/
├── app/ (__init__, models, routes, utils, templates/, static/)
├── tests/test_app.py   ├── seed.py   ├── wsgi.py
├── Dockerfile  ├── docker-compose.yml  ├── requirements.txt
└── .github/workflows/ci.yml
```

## Local installation
```bash
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # then export the variables (or set them in your shell)
```
### Database setup (MySQL)
```sql
CREATE DATABASE aquatrack CHARACTER SET utf8mb4;
CREATE USER 'aquatrack'@'%' IDENTIFIED BY 'aquatrack_pw';
GRANT ALL ON aquatrack.* TO 'aquatrack'@'%';
```
Tables are created automatically on first start. Load demo data and run:
```bash
python seed.py
flask --app wsgi run --debug       # http://127.0.0.1:5000
```
Demo logins: `admin@aquatrack.com / Admin@123` · `asha@demo.com / Demo@123`

## Environment variables
| Variable | Purpose | Default |
|---|---|---|
| SECRET_KEY | Flask session key | dev-secret-change-me |
| DB_HOST / DB_PORT | MySQL host / port | localhost / 3306 |
| DB_USER / DB_PASSWORD / DB_NAME | MySQL credentials | aquatrack / aquatrack_pw / aquatrack |
| DATABASE_URL | Optional full URL override (tests use SQLite) | - |

## Docker
```bash
docker compose up --build -d
docker compose exec web python seed.py
# open http://localhost:5000
docker compose down        # add -v to wipe the database
```

## GitHub Actions workflow (`.github/workflows/ci.yml`)
On every push/PR to `main`: checkout → set up Python 3.12 → install dependencies → run `pytest` (uses in-memory SQLite) → build the Docker image.

## Deployment
Deploy the Docker image to Render or AWS with a managed MySQL instance and the env vars above.

## Screenshots
_Landing page:_ `docs/landing.png` · _Dashboard:_ `docs/dashboard.png` · _Admin:_ `docs/admin.png`

## Notes
Add Flask-WTF CSRF protection and migrations (Flask-Migrate) before real production use.
