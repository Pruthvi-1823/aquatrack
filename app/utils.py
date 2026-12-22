from datetime import datetime, date, time, timedelta
from sqlalchemy import func
from . import db
from .models import (WaterUsageLog, Alert, ConservationGoal, Tariff,
                     RainwaterHarvestLog, User)

HIGH_DAILY_PER_PERSON = 300  # litres
TIPS = {
    "Bathing/Showering": ["Take 5-minute showers and fit a low-flow showerhead.", "Turn off the tap while soaping."],
    "Toilet Flushing": ["Use dual-flush cisterns or a displacement bag.", "Fix running toilets - they waste up to 200 L/day."],
    "Laundry": ["Run only full loads.", "Reuse final rinse water for floors or plants."],
    "Dishwashing": ["Fill a basin instead of running the tap.", "Scrape plates rather than pre-rinsing."],
    "Gardening": ["Water early morning or evening.", "Use harvested rainwater and mulch to hold moisture."],
    "Cleaning": ["Use a bucket instead of a hose.", "Reuse greywater for mopping."],
    "Cooking": ["Steam vegetables and reuse cooking water for plants.", "Thaw food in the fridge, not under running water."],
    "Drinking": ["Keep a jug in the fridge instead of running the tap until cold."],
    "Other": ["Check taps and pipes for hidden leaks regularly."],
}


def month_start(d=None):
    d = d or date.today()
    return datetime.combine(d.replace(day=1), time.min)


def next_month(dt):
    return (dt.replace(day=28) + timedelta(days=4)).replace(day=1)


def total(uid, start, end):
    v = db.session.query(func.coalesce(func.sum(WaterUsageLog.litres), 0)).filter(
        WaterUsageLog.user_id == uid, WaterUsageLog.logged_at >= start,
        WaterUsageLog.logged_at < end).scalar()
    return round(float(v or 0), 1)


def daily_map(uid, days=30):
    start = datetime.combine(date.today() - timedelta(days=days - 1), time.min)
    out = {}
    for l in WaterUsageLog.query.filter(WaterUsageLog.user_id == uid, WaterUsageLog.logged_at >= start):
        k = l.logged_at.date()
        out[k] = out.get(k, 0) + l.litres
    return out


def avg_daily(uid, days=30):
    m = daily_map(uid, days)
    return round(sum(m.values()) / len(m), 1) if m else 0.0


def current_tariff():
    return Tariff.query.filter_by(is_active=True).order_by(Tariff.id.desc()).first()


# BWSSB domestic (individual house) slabs: April 2025 rates + 3% from April 2026; excludes sanitary charges
SLABS = [(8000, 8.76), (25000, 14.42), (50000, 35.02), (float("inf"), 56.65)]  # (upto litres, INR per 1000 L)


def estimate_bill(litres):
    cost, low = 0.0, 0
    for high, rate in SLABS:
        cost += max(0, min(litres, high) - low) / 1000 * rate
        low = high
    return round(cost, 2), "INR"


def category_breakdown(uid, start=None):
    start = start or month_start()
    rows = db.session.query(WaterUsageLog.category, func.sum(WaterUsageLog.litres)).filter(
        WaterUsageLog.user_id == uid, WaterUsageLog.logged_at >= start).group_by(
        WaterUsageLog.category).all()
    return sorted([(c, round(float(s), 1)) for c, s in rows], key=lambda x: -x[1])


def monthly_series(uid, n=6):
    out, cur = [], month_start()
    for _ in range(n):
        out.append((cur.strftime("%b %Y"), total(uid, cur, next_month(cur))))
        cur = (cur - timedelta(days=1)).replace(day=1)
    return out[::-1]


def get_goal(uid):
    return ConservationGoal.query.filter_by(user_id=uid, month=date.today().strftime("%Y-%m")).first()


def goal_progress(uid):
    g = get_goal(uid)
    used = total(uid, month_start(), next_month(month_start()))
    if not g:
        return None, used, 0
    return g, used, round(used / g.target_litres * 100, 1)


def _alert(uid, kind, msg, sev="warning"):
    today = datetime.combine(date.today(), time.min)
    if not Alert.query.filter(Alert.user_id == uid, Alert.type == kind, Alert.created_at >= today).first():
        db.session.add(Alert(user_id=uid, type=kind, message=msg, severity=sev))


def check_alerts(user):
    """Create alerts for high usage, overnight usage, spikes and goal thresholds."""
    uid, today = user.id, date.today()
    dm = daily_map(uid, 15)
    t = dm.get(today, 0)
    if t > HIGH_DAILY_PER_PERSON * user.household_size:
        _alert(uid, "high_usage", f"Unusually high usage today: {t:.0f} L.", "danger")
    night = db.session.query(func.coalesce(func.sum(WaterUsageLog.litres), 0)).filter(
        WaterUsageLog.user_id == uid,
        WaterUsageLog.logged_at >= datetime.combine(today, time.min),
        WaterUsageLog.logged_at < datetime.combine(today, time(5))).scalar() or 0
    if night >= 15:
        _alert(uid, "overnight", f"{night:.0f} L used between 12 AM-5 AM - possible leak!", "danger")
    prev = [v for k, v in dm.items() if today - timedelta(days=7) <= k < today]
    if len(prev) >= 3 and t > 1.3 * (sum(prev) / len(prev)):
        _alert(uid, "spike", f"Unusual spike: {t:.0f} L today is 30%+ above your 7-day average. "
               "Check for running taps or toilet leaks.")
    g, used, pct = goal_progress(uid)
    if g and pct >= 100:
        _alert(uid, "goal_100", f"You exceeded your monthly target ({pct:.0f}%).", "danger")
    elif g and pct >= 80:
        _alert(uid, "goal_80", f"You have used {pct:.0f}% of your monthly target.", "warning")


def recommendations(uid):
    out = []
    for cat, _ in category_breakdown(uid, datetime.combine(date.today() - timedelta(days=30), time.min))[:3]:
        out += [(cat, t) for t in TIPS.get(cat, [])[:2]]
    return out or [("General", "Log your usage to receive personalised tips.")]


def footprint_score(user):
    avg = avg_daily(user.id)
    if not avg:
        return 50
    per_person = avg / max(user.household_size, 1)
    eff = 100 if per_person <= 50 else max(0, 100 - (per_person - 50) / 150 * 100)
    g, used, pct = goal_progress(user.id)
    goal = 50 if not g else 100 if pct <= 80 else 70 if pct <= 100 else max(0, 100 - (pct - 100))
    alerts = Alert.query.filter_by(user_id=user.id, is_active=True).count()
    return round(.5 * eff + .3 * goal + .2 * max(0, 100 - 10 * alerts))


def stats(user):
    d0 = datetime.combine(date.today(), time.min)
    w0 = d0 - timedelta(days=d0.weekday())
    m0 = month_start()
    month = total(user.id, m0, next_month(m0))
    return dict(today=total(user.id, d0, d0 + timedelta(days=1)), week=total(user.id, w0, w0 + timedelta(days=7)),
                month=month, avg=avg_daily(user.id), bill=estimate_bill(month), score=footprint_score(user))


def leaderboard(limit=10):
    rows = []
    for u in User.query.filter_by(role="user"):
        a = avg_daily(u.id)
        if a:
            rows.append((u, round(a / max(u.household_size, 1), 1)))
    return sorted(rows, key=lambda r: r[1])[:limit]


def challenge_progress(uc):
    days = max((datetime.utcnow() - uc.joined_at).days + 1, 1)
    used = total(uc.user_id, uc.joined_at.replace(hour=0, minute=0, second=0), datetime.now() + timedelta(days=1))
    saved = max(0.0, uc.baseline_daily * days - used)
    return round(saved), min(100, round(saved / uc.challenge.target_litres * 100))


def harvest_summary(uid):
    tot = db.session.query(func.coalesce(func.sum(RainwaterHarvestLog.litres), 0)).filter_by(user_id=uid).scalar()
    tot = round(float(tot or 0), 1)
    return tot, estimate_bill(tot)
