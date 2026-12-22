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
from .models import Alert, MeterReading, RainwaterHarvestLog, WaterUsageLog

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


@bp.route("/reset-data", methods=["POST"])
@login_required
def reset():
    if request.form.get("confirm") != "RESET" or request.headers.get("Sec-Fetch-Site") == "cross-site":
        flash("Nothing was deleted. Type RESET to confirm.", "danger")
    else:
        for model in (WaterUsageLog, RainwaterHarvestLog, MeterReading, Alert):
            model.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash("Your water data has been reset.", "success")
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


def make_pdf(lines):
    """Minimal one-page landscape PDF. lines = [(x, y, size, text)]."""
    def esc(t):
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    body = "0.04 0.35 0.61 RG 6 w 24 24 794 547 re S 0.02 0.2 0.36 rg\n" + "".join(
        f"BT /F1 {size} Tf {x} {y} Td ({esc(text)}) Tj ET\n" for x, y, size, text in lines)
    stream = body.encode("cp1252", "replace")
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 842 595]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream)]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for n, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, obj)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


@bp.route("/certificate.pdf")
@login_required
def certificate():
    lines = [(180, 500, 28, "SDG 6 Water Footprint Certificate"),
             (180, 462, 16, f"AquaTrack impact record for {current_user.name}")]
    for i, (label, value) in enumerate(impact()):
        lines += [(180, 400 - i * 34, 14, label), (560, 400 - i * 34, 14, str(value))]
    lines.append((180, 55, 10, "Self-reported and simulated data. Savings and CO2 figures are estimates."))
    return Response(make_pdf(lines), mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=sdg6_certificate.pdf"})
