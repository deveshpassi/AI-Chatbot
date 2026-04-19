from sqlalchemy import Column, String, Integer, TIMESTAMP, text, Text

from app.db_base import Base

class SessionTable(Base):

    __tablename__ = "session"

    session_id = Column(String, primary_key= True)
    created_at = Column(TIMESTAMP, server_default= text("NOW()"))

class Message(Base):

    __tablename__ = "message"

    id = Column(Integer, primary_key= True, index = True)
    session_id = Column(String, nullable= False)
    role = Column(String(20), nullable= False)
    content = Column(Text, nullable= False)
    created_at = Column(TIMESTAMP, server_default= text("NOW()"))
