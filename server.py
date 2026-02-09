from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel

from sqlalchemy import Column, Integer, String, DateTime, select
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

import os
from datetime import datetime, timedelta


Base = declarative_base()

class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, index=True)
    content = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

DATABASE_URL = "sqlite+aiosqlite:///./messages.db"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

app = FastAPI()

class Payload(BaseModel):
    message: str

@app.on_event("startup")
async def startup():
    await init_db()

@app.post("/logit")
async def logit(payload: Payload):
    async with AsyncSessionLocal() as session:
        msg = Message(content=payload.message)
        session.add(msg)
        await session.commit()
        await session.refresh(msg)
        return {"id": msg.id, "received": msg.content, "timestamp": msg.created_at.isoformat()}



@app.get("/messages/latest")
async def latest_messages(limit: int = 50):
    async with AsyncSessionLocal() as session:
        stmt = select(Message).order_by(Message.id.desc()).limit(limit)
        result = await session.execute(stmt)
        messages = result.scalars().all()  # <-- this works, scalars() is fine in async
        return [
            {
                "id": m.id,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ]

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/dashboard")
async def dashboard():
    return FileResponse(os.path.join("static", "dashboard.html"))

@app.get("/moods")
async def mood_stats(view: str = "daily"):
    """
    Returns a count of messages grouped by content (emoji) for the selected timeframe.
    view: daily, weekly, monthly, yearly
    """
    async with AsyncSessionLocal() as session:
        now = datetime.utcnow()
        if view == "daily":
            since = now - timedelta(days=1)
        elif view == "weekly":
            since = now - timedelta(weeks=1)
        elif view == "monthly":
            since = now - timedelta(days=30)
        elif view == "yearly":
            since = now - timedelta(days=365)
        else:
            since = now - timedelta(days=1)

        stmt = select(Message.content, func.count(Message.id)) \
               .where(Message.created_at >= since) \
               .group_by(Message.content)

        result = await session.execute(stmt)
        stats = result.all()

        # Return as {emoji: count}, fallback to ❓ if empty
        return {content if content else "❓": count for content, count in stats}

@app.get("/moods/aggregate")
async def mood_aggregate(view: str = "daily"):
    """
    Returns counts of messages grouped by content (emoji) for a timeframe
    """
    async with AsyncSessionLocal() as session:
        now = datetime.utcnow()
        if view == "daily":
            since = now - timedelta(days=1)
        elif view == "weekly":
            since = now - timedelta(weeks=1)
        elif view == "monthly":
            since = now - timedelta(days=30)
        elif view == "yearly":
            since = now - timedelta(days=365)
        else:
            since = now - timedelta(days=1)

        stmt = select(Message.content, func.count(Message.id)) \
               .where(Message.created_at >= since) \
               .group_by(Message.content)
        result = await session.execute(stmt)
        stats = result.all()

        return {content if content else "❓": count for content, count in stats}


@app.get("/moods/messages")
async def mood_messages(view: str = "daily", limit: int = 100):
    """
    Returns the latest messages with content and timestamp
    """
    async with AsyncSessionLocal() as session:
        now = datetime.utcnow()
        if view == "daily":
            since = now - timedelta(days=1)
        elif view == "weekly":
            since = now - timedelta(weeks=1)
        elif view == "monthly":
            since = now - timedelta(days=30)
        elif view == "yearly":
            since = now - timedelta(days=365)
        else:
            since = now - timedelta(days=1)

        stmt = select(Message).where(Message.created_at >= since).order_by(Message.created_at.desc()).limit(limit)
        result = await session.execute(stmt)
        messages = result.scalars().all()

        return [
            {
                "content": m.content,
                "created_at": m.created_at.isoformat()
            }
            for m in messages
        ]
