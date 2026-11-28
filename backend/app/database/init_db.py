"""
FloodGuard AI - Database Initialization & Seed Script
Creates all tables and pre-populates default monitoring stations and initial alerts.
"""

from datetime import datetime, timedelta
from backend.app.database.session import engine, Base, SessionLocal
from backend.app.database.models import Location, Alert, PredictionHistory
from backend.app.services.weather_service import PREDEFINED_LOCATIONS

def init_db():
    print("[*] Creating database tables...")
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Check if locations already seeded
        existing_loc_count = db.query(Location).count()
        if existing_loc_count == 0:
            print("[*] Seeding default Indian hydrological monitoring stations...")
            for loc in PREDEFINED_LOCATIONS:
                location = Location(
                    id=loc["id"],
                    name=loc["name"],
                    state=loc["state"],
                    river_basin=loc["basin"],
                    latitude=loc["latitude"],
                    longitude=loc["longitude"],
                    elevation=loc["elevation"],
                    slope=loc.get("slope", 2.0),
                    distance_to_river=loc.get("distance_to_river", 0.5),
                    drainage_capacity_index=loc.get("drainage_capacity_index", 0.45),
                    urban_density_imperviousness=loc.get("urban_density_imperviousness", 0.65),
                    historical_flood_frequency=loc.get("historical_flood_frequency", 6)
                )
                db.add(location)
            db.commit()
            print(f"[+] Successfully seeded {len(PREDEFINED_LOCATIONS)} locations.")
            
        # Seed sample alerts if empty
        if db.query(Alert).count() == 0:
            print("[*] Seeding initial alerts...")
            sample_alerts = [
                {
                    "location_id": "IND_AS_01",
                    "location_name": "Guwahati, Assam",
                    "risk_level": "Critical",
                    "flood_probability": 0.88,
                    "message": "Brahmaputra stage 1.4m above danger level; excessive catchment runoff detected.",
                    "recommendation": "Activate emergency municipal flood gates; issue flood warning in downstream embankments.",
                    "status": "active",
                    "hours_ago": 2
                },
                {
                    "location_id": "IND_KL_01",
                    "location_name": "Kochi - Aluva, Kerala",
                    "risk_level": "High",
                    "flood_probability": 0.68,
                    "message": "Periyar River reservoir inflows surging; 72h precipitation exceeded 180mm.",
                    "recommendation": "Coordinate dam spillway regulation; alert flood relief camps in Ernakulam lowlands.",
                    "status": "active",
                    "hours_ago": 6
                },
                {
                    "location_id": "IND_MH_01",
                    "location_name": "Mumbai, Maharashtra",
                    "risk_level": "Moderate",
                    "flood_probability": 0.42,
                    "message": "High tide confluence with monsoon squall line; Mithi river discharge elevated.",
                    "recommendation": "Deploy dewatering pumps in Kurla and Hindmata; monitor high tide gauge.",
                    "status": "acknowledged",
                    "hours_ago": 14
                }
            ]
            for a in sample_alerts:
                alert = Alert(
                    location_id=a["location_id"],
                    location_name=a["location_name"],
                    risk_level=a["risk_level"],
                    flood_probability=a["flood_probability"],
                    message=a["message"],
                    recommendation=a["recommendation"],
                    status=a["status"],
                    timestamp=datetime.utcnow() - timedelta(hours=a["hours_ago"]),
                    notification_dispatched=True
                )
                db.add(alert)
            db.commit()
            print("[+] Seeded initial alerts.")
            
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
