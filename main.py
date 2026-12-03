import os
import hashlib
import asyncio
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

load_dotenv()

# Configuración de DB
DEFAULT_DB = "sqlite:////app/data/usuarios.db"
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DB)
connect_args = {"check_same_thread": False} if "sqlite" in SQLALCHEMY_DATABASE_URL else {}

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Credenciales
ADMIN_USER = os.getenv("ADMIN_USER")
ADMIN_PASS = os.getenv("ADMIN_PASS")
SECRET_TOKEN = os.getenv("SECRET_TOKEN")
if not (ADMIN_USER and ADMIN_PASS and SECRET_TOKEN):
    raise RuntimeError("Faltan ADMIN_USER, ADMIN_PASS o SECRET_TOKEN en el entorno")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)

Base.metadata.create_all(bind=engine)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")
app = FastAPI()

# --- SEMÁFORO DE CONTROL ---
# Solo permitimos 10 tareas pesadas simultáneas para no matar el CPU
cpu_semaphore = asyncio.Semaphore(10)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/")
async def read_root():
    return {"status": "Dueño de sí", "mode": "Async Stabilized"}

@app.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    if form_data.username == ADMIN_USER and form_data.password == ADMIN_PASS:
        return {"access_token": SECRET_TOKEN, "token_type": "bearer"}
    raise HTTPException(status_code=401, detail="Credenciales incorrectas")

@app.post("/create-user/{name}")
async def create_user(name: str, db: Session = Depends(get_db)):
    # El semáforo asegura que no se sature el procesador
    async with cpu_semaphore:
        loop = asyncio.get_event_loop()
        
        def calculate_hash(n):
            h = n
            # Bajamos a 100k para balancear carga vs capacidad
            for _ in range(100_000): 
                h = hashlib.sha256(h.encode()).hexdigest()
            return h

        # Procesamiento pesado fuera del hilo principal
        heavy_hash = await loop.run_in_executor(None, calculate_hash, name)
        
        # Latencia mínima para simular I/O real
        await asyncio.sleep(0.02)
        
        # Persistencia en SQLite
        new_user = User(name=f"{name}_{heavy_hash[:5]}")
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
    
    return {"status": "Stabilized Success", "id": new_user.id}

def verify_token(token: str = Depends(oauth2_scheme)):
    if token != SECRET_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    return token


@app.get("/users")
def list_users(limit: int = 50, db: Session = Depends(get_db), _: str = Depends(verify_token)):
    limit = min(limit, 500)
    ids = [row[0] for row in db.query(User.id).order_by(User.id).limit(limit).all()]
    result = []
    for uid in ids:
        u = db.query(User).filter(User.id == uid).first()
        result.append({"id": u.id, "name": u.name})
    return result
