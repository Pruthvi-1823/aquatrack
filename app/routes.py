import csv, io
from datetime import datetime, date, timedelta
from functools import wraps
from flask import (Blueprint, render_template, request, redirect, url_for, flash,
                   jsonify, abort, Response)
from flask_login import login_user, logout_user, login_required, current_user
from . import db
from .models import *
from . import utils as U

bp = Blueprint("main", __name__)


def admin_required(f):
    @wraps(f)
    def w(*a, **k):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*a, **k)
    return login_required(w)


def num(name, minimum=0.0):
    try:
        v = float(request.form.get(name, ""))
    except ValueError:
        return None
    return v if v > minimum else None


@bp.route("/")
def index():
    return render_template("landing.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        email = f.get("email", "").strip().lower()
        if not f.get("name") or "@" not in email or len(f.get("password", "")) < 6:
            flash("Enter a name, valid email and a password of 6+ characters.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
        else:
            u = User(name=f["name"].strip(), email=email, household_size=max(int(f.get("household_size") or 1), 1))
            u.set_password(f["password"])
            db.session.add(u)
            db.session.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("main.login"))
    return render_template("auth.html", mode="register")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
        if u and u.check_password(request.form.get("password", "")):
            login_user(u)
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") else url_for("main.dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("auth.html", mode="login")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.index"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        f = request.form
        current_user.name = f.get("name", current_user.name).strip() or current_user.name
        current_user.household_size = max(int(f.get("household_size") or 1), 1)
        if f.get("password"):
            if len(f["password"]) < 6:
                flash("Password must be 6+ characters.", "danger")
                return redirect(url_for("main.profile"))
            current_user.set_password(f["password"])
        db.session.commit()
        flash("Profile updated.", "success")
    return render_template("profile.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    U.check_alerts(current_user)
    db.session.commit()
    g, used, pct = U.goal_progress(current_user.id)
    alerts = Alert.query.filter_by(user_id=current_user.id, is_active=True).order_by(Alert.id.desc()).limit(6).all()
    return render_template("dashboard.html", s=U.stats(current_user), goal=g, used=used, pct=pct,
                           alerts=alerts, tips=U.recommendations(current_user.id))


@bp.route("/api/dashboard")
@login_required
def api_dashboard():
    dm = U.daily_map(current_user.id, 30)
    days = [date.today() - timedelta(days=i) for i in range(29, -1, -1)]
    cats = U.category_breakdown(current_user.id)
    mon = U.monthly_series(current_user.id)
    return jsonify(categories={"labels": [c for c, _ in cats], "data": [v for _, v in cats]},
                   daily={"labels": [d.strftime("%d %b") for d in days], "data": [round(dm.get(d, 0), 1) for d in days]},
                   monthly={"labels": [m for m, _ in mon], "data": [v for _, v in mon]})


@bp.route("/alerts/<int:aid>/dismiss", methods=["POST"])
@login_required
def dismiss_alert(aid):
    a = Alert.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
    a.is_active = False
    db.session.commit()
    return redirect(request.referrer or url_for("main.dashboard"))


@bp.route("/usage", methods=["GET", "POST"])
@login_required
def usage():
    if request.method == "POST":
        litres, cat = num("litres"), request.form.get("category")
        try:
            when = datetime.strptime(f"{request.form['date']} {request.form['time']}", "%Y-%m-%d %H:%M")
        except (KeyError, ValueError):
            when = None
        if litres is None or cat not in CATEGORIES or when is None:
            flash("Please provide valid litres, category, date and time.", "danger")
        else:
            db.session.add(WaterUsageLog(user_id=current_user.id, category=cat, litres=litres,
                                         logged_at=when, note=request.form.get("note", "")[:255]))
            db.session.commit()
            flash("Usage logged.", "success")
        return redirect(url_for("main.usage"))
    logs = WaterUsageLog.query.filter_by(user_id=current_user.id).order_by(WaterUsageLog.logged_at.desc()).limit(50).all()
    return render_template("usage.html", logs=logs, cats=CATEGORIES, now=datetime.now())


@bp.route("/usage/<int:lid>/delete", methods=["POST"])
@login_required
def delete_usage(lid):
    db.session.delete(WaterUsageLog.query.filter_by(id=lid, user_id=current_user.id).first_or_404())
    db.session.commit()
    return redirect(url_for("main.usage"))


@bp.route("/goal", methods=["POST"])
@login_required
def set_goal():
    t = num("target")
    if t is None:
        flash("Enter a valid target in litres.", "danger")
    else:
        g = U.get_goal(current_user.id)
        if g:
            g.target_litres = t
        else:
            db.session.add(ConservationGoal(user_id=current_user.id, month=date.today().strftime("%Y-%m"), target_litres=t))
        db.session.commit()
        flash("Monthly target saved.", "success")
    return redirect(url_for("main.dashboard"))


@bp.route("/challenges")
@login_required
def challenges():
    joined = {uc.challenge_id: U.challenge_progress(uc) for uc in UserChallenge.query.filter_by(user_id=current_user.id)}
    return render_template("challenges.html", challenges=Challenge.query.all(), joined=joined)


@bp.route("/challenges/<int:cid>/join", methods=["POST"])
@login_required
def join_challenge(cid):
    Challenge.query.get_or_404(cid)
    if not UserChallenge.query.filter_by(user_id=current_user.id, challenge_id=cid).first():
        db.session.add(UserChallenge(user_id=current_user.id, challenge_id=cid, baseline_daily=U.avg_daily(current_user.id)))
        db.session.commit()
        flash("Challenge joined!", "success")
    return redirect(url_for("main.challenges"))


@bp.route("/harvest", methods=["GET", "POST"])
@login_required
def harvest():
    if request.method == "POST":
        l = num("litres")
        if l is None:
            flash("Enter valid litres.", "danger")
        else:
            db.session.add(RainwaterHarvestLog(user_id=current_user.id, litres=l, note=request.form.get("note", "")[:255],
                           source=request.form.get("source") if request.form.get("source") in ("Rainwater", "Greywater") else "Rainwater",
                           logged_on=datetime.strptime(request.form.get("date") or date.today().isoformat(), "%Y-%m-%d").date()))
            db.session.commit()
            flash("Harvest logged.", "success")
        return redirect(url_for("main.harvest"))
    logs = RainwaterHarvestLog.query.filter_by(user_id=current_user.id).order_by(RainwaterHarvestLog.logged_on.desc()).all()
    tot, (money, cur) = U.harvest_summary(current_user.id)
    return render_template("harvest.html", logs=logs, tot=tot, money=money, cur=cur, today=date.today())


def _extra():
    f = request.form
    try:
        lat, lng = float(f["lat"]), float(f["lng"])
    except (KeyError, ValueError):
        lat = lng = None
    photo = f.get("photo", "")
    if not photo.startswith("data:image/jpeg;base64,") or len(photo) > 1_500_000:
        photo = None
    return ReportExtra(lat=lat, lng=lng, ward=f.get("ward", "")[:80], photo=photo)


@bp.route("/quality", methods=["GET", "POST"])
@login_required
def quality():
    if request.method == "POST":
        if request.form.get("issue_type") in ISSUES:
            db.session.add(WaterQualityReport(user_id=current_user.id, issue_type=request.form["issue_type"],
                           location=request.form.get("location", "")[:150], description=request.form.get("description", ""), extra=_extra()))
            db.session.commit()
            flash("Report submitted. Thank you!", "success")
        return redirect(url_for("main.quality"))
    reps = WaterQualityReport.query.filter_by(user_id=current_user.id).order_by(WaterQualityReport.id.desc()).all()
    return render_template("quality.html", reports=reps, issues=ISSUES)


@bp.route("/leaderboard")
@login_required
def leaderboard():
    return render_template("leaderboard.html", rows=U.leaderboard())


@bp.route("/report")
@login_required
def report():
    try:
        start = datetime.strptime(request.args.get("month", date.today().strftime("%Y-%m")), "%Y-%m")
    except ValueError:
        start = U.month_start()
    end = U.next_month(start)
    tot = U.total(current_user.id, start, end)
    days = max((min(end, datetime.now() + timedelta(days=1)) - start).days, 1)
    return render_template("report.html", start=start, total=tot, avg=round(tot / days, 1),
                           cats=U.category_breakdown(current_user.id, start), bill=U.estimate_bill(tot),
                           month=start.strftime("%Y-%m"))


@bp.route("/export.csv")
@login_required
def export_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Time", "Category", "Litres", "Note"])
    for l in WaterUsageLog.query.filter_by(user_id=current_user.id).order_by(WaterUsageLog.logged_at):
        w.writerow([l.logged_at.date(), l.logged_at.strftime("%H:%M"), l.category, l.litres, l.note or ""])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=aquatrack_usage.csv"})


# ---------------- Admin ----------------
@bp.route("/admin")
@admin_required
def admin():
    cats = db.session.query(WaterUsageLog.category, db.func.sum(WaterUsageLog.litres)).group_by(
        WaterUsageLog.category).order_by(db.func.sum(WaterUsageLog.litres).desc()).all()
    return render_template("admin.html", users=User.query.all(), total_users=User.query.count(),
                           total_litres=round(float(db.session.query(db.func.coalesce(db.func.sum(WaterUsageLog.litres), 0)).scalar()), 1),
                           cats=cats, alerts=Alert.query.filter_by(is_active=True).order_by(Alert.id.desc()).limit(20).all(),
                           readings=MeterReading.query.order_by(MeterReading.id.desc()).limit(15).all(),
                           tariff=U.current_tariff(), reports=WaterQualityReport.query.order_by(WaterQualityReport.id.desc()).all(),
                           statuses=STATUSES, challenges=Challenge.query.all())


@bp.route("/admin/users/<int:uid>/<action>", methods=["POST"])
@admin_required
def admin_user(uid, action):
    u = db.get_or_404(User, uid)
    if u.id == current_user.id:
        flash("You can't modify your own account here.", "danger")
    elif action == "role":
        u.role = "user" if u.is_admin else "admin"
        flash("Role updated.", "success")
    elif action == "delete":
        db.session.delete(u)
        flash("User deleted.", "success")
    db.session.commit()
    return redirect(url_for("main.admin"))


@bp.route("/admin/meter", methods=["POST"])
@admin_required
def admin_meter():
    f = request.form
    try:
        prev, cur = float(f["previous"]), float(f["current"])
        d = datetime.strptime(f["date"], "%Y-%m-%d")
        assert cur >= prev and f["meter_id"].strip()
    except (KeyError, ValueError, AssertionError):
        flash("Invalid meter reading (current must be >= previous).", "danger")
        return redirect(url_for("main.admin"))
    owner = User.query.filter_by(email=f.get("email", "").strip().lower()).first() if f.get("email") else None
    db.session.add(MeterReading(meter_id=f["meter_id"].strip(), user_id=owner.id if owner else None,
                                previous_reading=prev, current_reading=cur, reading_date=d.date()))
    if owner and cur > prev:
        db.session.add(WaterUsageLog(user_id=owner.id, category="Other", litres=cur - prev,
                                     logged_at=d.replace(hour=12), note=f"Smart meter {f['meter_id']}"))
    db.session.commit()
    flash(f"Reading saved. Consumption: {cur - prev:.1f} L", "success")
    return redirect(url_for("main.admin"))


@bp.route("/admin/tariff", methods=["POST"])
@admin_required
def admin_tariff():
    r = num("rate")
    if r is None:
        flash("Invalid rate.", "danger")
    else:
        Tariff.query.update({"is_active": False})
        db.session.add(Tariff(rate_per_1000_litres=r, currency=request.form.get("currency", "INR")[:5]))
        db.session.commit()
        flash("Tariff updated.", "success")
    return redirect(url_for("main.admin"))


@bp.route("/admin/reports/<int:rid>", methods=["POST"])
@admin_required
def admin_report(rid):
    r = db.get_or_404(WaterQualityReport, rid)
    if request.form.get("status") in STATUSES:
        r.status = request.form["status"]
        db.session.commit()
    return redirect(url_for("main.admin"))


@bp.route("/admin/challenges", methods=["POST"])
@admin_required
def admin_challenge():
    t = num("target")
    if t and request.form.get("title"):
        db.session.add(Challenge(title=request.form["title"], description=request.form.get("description", ""), target_litres=t))
        db.session.commit()
        flash("Challenge created.", "success")
    return redirect(url_for("main.admin"))


@bp.errorhandler(403)
def forbidden(e):
    return render_template("auth.html", mode="login", forbidden=True), 403
