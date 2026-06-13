from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.database import create_db_and_tables
from backend.routers import auth, agents, knowledge_base, marketplace, projects, jobs, wallet, dashboard

app = FastAPI(title="Skills Marketplace", version="0.1.0")


@app.on_event("startup")
def on_startup():
    create_db_and_tables()


app.include_router(auth.router, prefix="/api/v1/auth")
app.include_router(wallet.router, prefix="/api/v1/wallet")
app.include_router(agents.router, prefix="/api/v1/agents")
app.include_router(knowledge_base.router, prefix="/api/v1/agents")
app.include_router(marketplace.router, prefix="/api/v1/marketplace")
app.include_router(projects.router, prefix="/api/v1/projects")
app.include_router(jobs.router, prefix="/api/v1/jobs")
app.include_router(dashboard.router, prefix="/api/v1/dashboard")

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
