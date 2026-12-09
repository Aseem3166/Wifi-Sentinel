
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy.orm import Session
from sqlalchemy import text

from .database import Base, engine, get_db
from . import models
from .scanner import scan_wifi_networks


# Create database tables
Base.metadata.create_all(bind=engine)


# Initialize FastAPI
app = FastAPI(
    title="WiFi Sentinel API",
    description="Wi-Fi Network Security Analysis Platform",
    version="1.0.0"
)


# Allow React frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Welcome to WiFi Sentinel API",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    return {
        "application": "WiFi Sentinel",
        "status": "healthy",
        "version": "1.0.0"
    }


@app.get("/api/db-check")
def database_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        table_count = db.query(models.ScanSession).count()

        return {
            "database": "SQLite",
            "status": "connected",
            "table": "scan_sessions",
            "existing_records": table_count
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Database connection failed: {error}"
        )


# Wi-Fi Scanning API
@app.get("/api/scan")
def scan_networks():
    try:
        networks = scan_wifi_networks()

        return {
            "status": "success",
            "total_networks": len(networks),
            "networks": networks
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )


# Detailed Wi-Fi Network API
@app.get("/api/wifi/networks")
def get_wifi_networks():
    try:
        networks = scan_wifi_networks()

        connected_network = next(
            (
                network for network in networks
                if network.get("is_connected") is True
            ),
            None
        )

        return {
            "status": "success",
            "total_networks": len(networks),
            "connected_network": connected_network,
            "networks": networks
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )
