"""Seed demo data:  python seed.py   (admin@aquatrack.com / Admin@123, demo users / Demo@123)"""
import random
from datetime import datetime, date, timedelta
from app import create_app, db
from app.models import *

app = create_app()
with app.app_context():
    if User.query.first():
        print("Database already seeded."); raise SystemExit
    admin = User(name="Admin", email="admin@aquatrack.com", role="admin"); admin.set_password("Admin@123")
    db.session.add(admin)
    users = []
    for name, size in [("Asha Rao", 4), ("Ravi Kumar", 2), ("Meera Nair", 3), ("Hostel Block A", 20)]:
        u = User(name=name, email=name.split()[0].lower() + "@demo.com", household_size=size); u.set_password("Demo@123")
        db.session.add(u); users.append(u)
    db.session.flush()
    db.session.add(Tariff(rate_per_1000_litres=15.0, currency="INR"))
    db.session.add_all([Challenge(title="Save 500 litres this month", description="Cut usage vs your own average.", target_litres=500),
                        Challenge(title="Save 2000 litres in 30 days", description="Big conservation push.", target_litres=2000)])
    weights = {"Bathing/Showering": 60, "Toilet Flushing": 45, "Laundry": 35, "Dishwashing": 20, "Cooking": 10,
               "Drinking": 6, "Gardening": 25, "Cleaning": 12, "Other": 5}
    random.seed(6)
    for u in users:
        scale = u.household_size
        for d in range(30, -1, -1):
            day = datetime.combine(date.today() - timedelta(days=d), datetime.min.time())
            for cat, base in weights.items():
                if random.random() < .7:
                    db.session.add(WaterUsageLog(user_id=u.id, category=cat, litres=round(base * scale * random.uniform(.6, 1.2), 1),
                                                 logged_at=day.replace(hour=random.randint(6, 21), minute=random.randint(0, 59))))
        db.session.add(ConservationGoal(user_id=u.id, month=date.today().strftime("%Y-%m"), target_litres=scale * 3000))
        db.session.add(RainwaterHarvestLog(user_id=u.id, litres=random.randint(100, 800), source="Rainwater"))
    # demo anomaly: overnight usage for first user
    db.session.add(WaterUsageLog(user_id=users[0].id, category="Other", litres=40, note="Possible leak",
                                 logged_at=datetime.combine(date.today(), datetime.min.time()).replace(hour=2, minute=30)))
    db.session.add_all([WaterQualityReport(user_id=users[1].id, issue_type="Low pressure", location="Block C", description="Weak flow since Monday."),
                        WaterQualityReport(user_id=users[2].id, issue_type="Leakage", location="Main road pipe", description="Pipe leaking.", status="In Progress")])
    db.session.add(MeterReading(meter_id="MTR-001", user_id=users[0].id, previous_reading=1200, current_reading=1385.5, reading_date=date.today()))
    db.session.commit()
    print("Seeded. Login: admin@aquatrack.com / Admin@123  or  asha@demo.com / Demo@123")
