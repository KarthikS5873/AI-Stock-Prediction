import os
import uuid
from pathlib import Path
from datetime import datetime, timezone

from dotenv import dotenv_values, load_dotenv
from sqlalchemy.engine import URL
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def database_url():
    if os.getenv("FOLIO_SUPABASE") != "1":
        load_dotenv()
        return os.getenv("DATABASE_URL", "sqlite:///folio.db")
    config = dotenv_values(Path(__file__).with_name(".env.supabase"), interpolate=False)
    for name in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_JWKS_URL"):
        if not config.get(name):
            raise RuntimeError(f"Missing {name} in backend/.env.supabase")
        os.environ[name] = config[name]
    if not config.get("SUPABASE_DB_PASSWORD"):
        raise RuntimeError("Set SUPABASE_DB_PASSWORD in backend/.env.supabase first")
    return URL.create(
        "postgresql+psycopg",
        username=config["SUPABASE_DB_USER"],
        password=config["SUPABASE_DB_PASSWORD"],
        host=config["SUPABASE_DB_HOST"],
        port=5432,
        database="postgres",
        query={
            "sslmode": "verify-full",
            "sslrootcert": str(Path(__file__).resolve().parent / "certs" / "prod-ca-2021.crt"),
            "connect_timeout": "10",
        },
    )


url = database_url()
engine = create_engine(
    url,
    pool_pre_ping=True,
    **(
        {"connect_args": {"check_same_thread": False}}
        if isinstance(url, str) and url.startswith("sqlite")
        else {}
    ),
)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


Session = sessionmaker(engine, expire_on_commit=False)


def db():
    with Session() as session:
        yield session


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Record(Base):
    __abstract__ = True
    id = Column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    created_at = Column(
        DateTime(timezone=True), default=now, nullable=False, index=True
    )


class Investor(Record):
    __tablename__ = "investor_profiles"
    email = Column(String(320), unique=True, nullable=False)
    name = Column(String(80), nullable=False)
    password_hash = Column(String)


class Owned(Record):
    __abstract__ = True
    investor_id = Column(
        ForeignKey("investor_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class Login(Owned):
    __tablename__ = "local_sessions"
    digest = Column(String, unique=True, nullable=False)
    expires = Column(DateTime(timezone=True), nullable=False)


class Risk(Owned):
    __tablename__ = "risk_profiles"
    score = Column(Integer, nullable=False)
    category = Column(String, nullable=False)


class Response(Owned):
    __tablename__ = "risk_questionnaire_responses"
    risk_id = Column(ForeignKey("risk_profiles.id"), nullable=False, index=True)
    answers = Column(JSON, nullable=False)


class Prediction(Owned):
    __tablename__ = "prediction_logs"
    symbol = Column(String, index=True, nullable=False)
    result = Column(JSON, nullable=False)


class Portfolio(Owned):
    __tablename__ = "portfolios"
    name = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint("investor_id", "name"),)


class Position(Record):
    __abstract__ = True
    portfolio_id = Column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol = Column(String, nullable=False)
    quantity = Column(Float, nullable=False)
    cost = Column(Float, nullable=False)


class Holding(Position):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (UniqueConstraint("portfolio_id", "symbol"),)


class Transaction(Position):
    __tablename__ = "portfolio_transactions"
    action = Column(String, nullable=False)


class Watch(Owned):
    __tablename__ = "watchlists"
    symbol = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint("investor_id", "symbol"),)


class Cache(Record):
    __abstract__ = True
    key = Column(String, unique=True, nullable=False)
    source = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)
    fetched = Column(DateTime(timezone=True), nullable=False)


class Market(Cache):
    __tablename__ = "market_data"


class Fund(Cache):
    __tablename__ = "mutual_fund_data"


class News(Cache):
    __tablename__ = "news_data"


class Model(Cache):
    __tablename__ = "model_registry"


def owned(session, table, user):
    return (
        session.query(table)
        .filter_by(investor_id=user.id)
        .order_by(table.created_at.desc())
    )
