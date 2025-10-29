from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from datetime import datetime
import random

# -------------------------
# DATABASE CONFIG
# -------------------------
DB_URL = "postgresql+psycopg2://postgres:15369204@localhost:5432/syngrdatabase"

engine = create_engine(DB_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# -------------------------
# MODELS
# -------------------------
class Employee(Base):
    __tablename__ = "employees"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    role = Column(String)
    energy = Column(String)
    tasks_done = Column(Integer)
    tasks_total = Column(Integer)

class AIAssistant(Base):
    __tablename__ = "ai_assistants"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    purpose = Column(String)
    active = Column(Boolean)

class Activity(Base):
    __tablename__ = "activities"
    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String)
    action = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# -------------------------
# FASTAPI SETUP
# -------------------------
app = FastAPI(title="SYNRG Real-Time Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# -------------------------
# SCHEMAS
# -------------------------
class EmployeeSchema(BaseModel):
    id: int
    name: str
    role: str
    energy: str
    tasks_done: int
    tasks_total: int
    class Config:
        orm_mode = True

class AIAssistantSchema(BaseModel):
    id: int
    name: str
    purpose: str
    active: bool
    class Config:
        orm_mode = True

class ActivitySchema(BaseModel):
    actor: str
    action: str
    timestamp: datetime
    class Config:
        orm_mode = True

# -------------------------
# API ENDPOINTS
# -------------------------

@app.get("/employees", response_model=list[EmployeeSchema])
def get_employees(db: Session = Depends(get_db)):
    employees = db.query(Employee).all()
    if not employees:
        sample = [
            Employee(name="Aman", role="Designer", energy="High", tasks_done=4, tasks_total=6),
            Employee(name="Priya", role="Developer", energy="Moderate", tasks_done=3, tasks_total=5),
            Employee(name="Neha", role="Manager", energy="Low", tasks_done=7, tasks_total=9),
        ]
        db.add_all(sample)
        db.commit()
        employees = sample
    return employees

@app.get("/ai-assistants", response_model=list[AIAssistantSchema])
def get_ai_assistants(db: Session = Depends(get_db)):
    assistants = db.query(AIAssistant).all()
    if not assistants:
        sample = [
            AIAssistant(name="Atlas", purpose="Project Support", active=True),
            AIAssistant(name="Echo", purpose="Code Review", active=True),
            AIAssistant(name="Orba", purpose="Research Assistant", active=False),
        ]
        db.add_all(sample)
        db.commit()
        assistants = sample
    return assistants

@app.get("/insights")
def get_insights():
    return {
        "mood_index": random.randint(50, 95),
        "productivity": random.randint(60, 99),
        "insights": [
            "3 employees have low energy",
            "Productivity increased 10% from last week",
            "Team alignment is high",
        ],
    }

@app.get("/activities", response_model=list[ActivitySchema])
def get_activities(db: Session = Depends(get_db)):
    return db.query(Activity).order_by(Activity.id.desc()).limit(10).all()

@app.post("/activity")
def add_activity(actor: str, action: str, db: Session = Depends(get_db)):
    activity = Activity(actor=actor, action=action)
    db.add(activity)
    db.commit()
    db.refresh(activity)

    # Broadcast to WebSocket clients
    message = {"actor": actor, "action": action, "timestamp": activity.timestamp.isoformat()}
    for connection in manager.active_connections:
        try:
            import json
            import asyncio
            asyncio.create_task(connection.send_json(message))
        except Exception:
            pass

    return {"message": "Activity added!", "data": message}

# -------------------------
# REAL-TIME WEBSOCKET SYSTEM
# -------------------------

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        import json
        for connection in self.active_connections:
            await connection.send_json(message)

manager = ConnectionManager()

@app.websocket("/ws/activities")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # keep alive
    except WebSocketDisconnect:
        manager.disconnect(websocket)
