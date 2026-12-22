"""Smart features: IoT meter sync and PDF / CSV impact reports."""
import csv
import io
import random
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, flash, redirect, request, url_for
from flask_login import current_user, login_required
from prometheus_client import Counter

from . import db
from . import utils as U
from .models import MeterReading, RainwaterHarvestLog, WaterUsageLog

bp = Blueprint("smart", __name__)
SYNCS = Counter("aquatrack_meter_syncs_total", "Simulated smart meter syncs")
NOTE = "IoT sync"
# share of a day's use by hour (morning and evening peaks)
PROFILE = [1, 0, 0, 0, 1, 4, 12, 15, 11, 7, 5, 4, 5, 4, 3, 3, 4, 6, 9, 10, 8, 6, 3, 1]


@bp.route("/meter/sync", methods=["POST"])
@login_required
def sync():
    """Fill 14 days of history once, then add the hours not yet synced today."""
    uid, now = current_user.id, datetime.now()
    mine = WaterUsageLog.query.filter_by(user_id=uid, note=NOTE)
    have = {row.logged_at for row in mine}
    daily = 120 * current_user.household_size
    total = 0.0
    for back in range(14 if not have else 0, -1, -1):
        day = (now - timedelta(days=back)).replace(minute=0, second=0, microsecond=0)
        for hour in range(now.hour + 1 if back == 0 else 24):
            at = day.replace(hour=hour)
            litres = round(daily * PROFILE[hour] / 122 * random.uniform(.8, 1.2), 1)  # nosec B311
            if at in have or not litres:
                continue
            cat = "Bathing/Showering" if 5 <= hour <= 9 else random.choice(  # nosec B311
                ["Cooking", "Toilet Flushing", "Laundry", "Dishwashing", "Cleaning"])
            db.session.add(WaterUsageLog(user_id=uid, category=cat, litres=litres, logged_at=at, note=NOTE))
            total += litres
    if request.form.get("spike"):
        extra = round(daily * 1.5, 1)
        db.session.add(WaterUsageLog(user_id=uid, category="Other", litres=extra, logged_at=now, note=NOTE))
        total += extra
    if total:
        meter = f"SIM-{uid}"
        last = MeterReading.query.filter_by(meter_id=meter).order_by(MeterReading.id.desc()).first()
        start = last.current_reading if last else 0
        db.session.add(MeterReading(meter_id=meter, user_id=uid, previous_reading=start,
                                    current_reading=round(start + total, 1), reading_date=date.today()))
    db.session.commit()
    SYNCS.inc()
    flash(f"Smart meter synced: {total:.0f} L of simulated readings." if total else "Meter is already up to date.", "success")
    return redirect(url_for("main.dashboard"))


def impact():
    start, uid = U.month_start(), current_user.id
    logs = WaterUsageLog.query.filter(WaterUsageLog.user_id == uid, WaterUsageLog.logged_at >= start).all()
    used = sum(row.litres for row in logs)
    days = len({row.logged_at.date() for row in logs})
    saved = max(0, 135 * current_user.household_size * days - used)
    harvested = sum(h.litres for h in RainwaterHarvestLog.query.filter(
        RainwaterHarvestLog.user_id == uid, RainwaterHarvestLog.logged_on >= start.date()))
    return [("Month", start.strftime("%B %Y")), ("Water used (L)", round(used)),
            ("Water saved vs 135 L/person/day (L)", round(saved)), ("Water harvested / reused (L)", round(harvested)),
            ("Estimated CO2 avoided (kg)", round((saved + harvested) * 0.0007, 2)),
            ("Harvesting credits (1 per 100 L)", int(harvested // 100))]


@bp.route("/impact.csv")
@login_required
def impact_csv():
    out = io.StringIO()
    csv.writer(out).writerows([("Metric", "Value"), *impact()])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=sdg6_impact.csv"})


@bp.route("/certificate.pdf")
@login_required
def certificate():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setStrokeColorRGB(.04, .35, .61)
    c.setLineWidth(6)
    c.rect(24, 24, w - 48, h - 48)
    c.setFillColorRGB(.02, .2, .36)
    c.setFont("Helvetica-Bold", 28)
    c.drawCentredString(w / 2, h - 100, "SDG 6 Water Footprint Certificate")
    c.setFont("Helvetica", 16)
    c.drawCentredString(w / 2, h - 135, f"AquaTrack impact record for {current_user.name}")
    for i, (label, value) in enumerate(impact()):
        c.drawString(180, h - 200 - i * 34, label)
        c.drawRightString(w - 180, h - 200 - i * 34, str(value))
    c.setFont("Helvetica-Oblique", 10)
    c.drawCentredString(w / 2, 55, "Self-reported and simulated data. Savings and CO2 figures are estimates.")
    c.save()
    return Response(buf.getvalue(), mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=sdg6_certificate.pdf"})
