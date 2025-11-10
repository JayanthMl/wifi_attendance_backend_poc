from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# ----------------------------
# Database setup
# ----------------------------
DATABASE_URL = "sqlite:///./attendance.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ----------------------------
# Database Models
# ----------------------------
class Heartbeat(Base):
    __tablename__ = "heartbeats"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    device_id = Column(String)
    ssid = Column(String)
    timestamp = Column(Float)

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    in_time = Column(DateTime)
    out_time = Column(DateTime, nullable=True)

Base.metadata.create_all(bind=engine)

# ----------------------------
# FastAPI app
# ----------------------------
app = FastAPI(title="Wi-Fi Attendance POC")

# Configurable threshold (in seconds)
THRESHOLD = 5 * 60

# ----------------------------
# Pydantic Model
# ----------------------------
class HeartbeatRequest(BaseModel):
    user_id: str
    device_id: str
    ssid: str
    timestamp: float


# ----------------------------
# Helper Functions
# ----------------------------
def get_last_heartbeat(db, user_id):
    return (
        db.query(Heartbeat)
        .filter(Heartbeat.user_id == user_id)
        .order_by(Heartbeat.timestamp.desc())
        .first()
    )

def get_active_attendance(db, user_id):
    """Return open attendance record (IN but no OUT)"""
    return (
        db.query(Attendance)
        .filter(Attendance.user_id == user_id, Attendance.out_time == None)
        .order_by(Attendance.in_time.desc())
        .first()
    )


# ----------------------------
# API Endpoints
# ----------------------------
@app.post("/heartbeat")
def receive_heartbeat(data: HeartbeatRequest):
    db = SessionLocal()
    try:
        last = get_last_heartbeat(db, data.user_id)

        # Save new heartbeat
        hb = Heartbeat(
            user_id=data.user_id,
            device_id=data.device_id,
            ssid=data.ssid,
            timestamp=data.timestamp,
        )
        db.add(hb)
        db.commit()

        # Attendance logic
        if not last:
            # First record
            if data.ssid == "Office_Network":
                db.add(
                    Attendance(
                        user_id=data.user_id,
                        in_time=datetime.utcfromtimestamp(data.timestamp),
                    )
                )
                db.commit()
            return {"status": "first record saved"}

        prev_ssid = last.ssid
        prev_ts = last.timestamp

        # Case 1: Not Office → Office
        if prev_ssid != "Office_Network" and data.ssid == "Office_Network":
            db.add(
                Attendance(
                    user_id=data.user_id,
                    in_time=datetime.utcfromtimestamp(data.timestamp),
                )
            )
            db.commit()
            return {"status": "IN marked"}

        # Case 2: Office → Not Office
        if prev_ssid == "Office_Network" and data.ssid != "Office_Network":
            time_diff = data.timestamp - prev_ts
            if time_diff >= THRESHOLD:
                record = get_active_attendance(db, data.user_id)
                if record:
                    record.out_time = datetime.utcfromtimestamp(data.timestamp)
                    db.commit()
                    return {"status": "OUT marked"}
            return {"status": "short disconnect ignored"}

        return {"status": "no change"}

    finally:
        db.close()


@app.get("/attendance/{user_id}")
def get_attendance(user_id: str):
    db = SessionLocal()
    try:
        records = db.query(Attendance).filter(Attendance.user_id == user_id).all()
        if not records:
            raise HTTPException(status_code=404, detail="No attendance found")

        return [
            {
                "in_time": r.in_time,
                "out_time": r.out_time,
                "status": "IN" if not r.out_time else "OUT",
            }
            for r in records
        ]
    finally:
        db.close()
