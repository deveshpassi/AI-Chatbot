from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from dotenv import load_dotenv
from app.db_base import Base
from app.models import SessionTable, Message
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL, pool_size = 5, max_overflow = 10, pool_pre_ping = True)


def init_db():
    Base.metadata.create_all(engine, checkfirst=True)

def ensure_session_exists(session_id: str):
    
    with engine.begin() as conn:
        stmt = pg_insert(SessionTable).values(session_id=session_id)
        stmt = stmt.on_conflict_do_nothing(index_elements=["session_id"])
        conn.execute(stmt)


def save_message(session_id: str, role: str, content: str):

    with engine.begin() as conn:
        conn.execute(
            Message.__table__.insert().values(
                session_id=session_id,
                role=role,
                content=content,
            )
        )


def get_recent_message(session_id: str, limit: int = 10) -> list[dict]:

    with engine.connect() as conn:
        stmt = (
            select(Message.role, Message.content)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        result = conn.execute(stmt)
        rows = result.fetchall()

    return [
        {"role": row.role, "content": row.content}
        for row in reversed(rows)
    ]
