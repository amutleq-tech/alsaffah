from datetime import datetime, timedelta, timezone
from typing import List, Optional
import os

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship

# ---------------------------------------------------------
# إعداد قاعدة البيانات (SQLite محلياً أو PostgreSQL على Render)
# ---------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./alsaffah_auctions.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

ADMIN_SECRET_KEY = os.getenv("ADMIN_KEY", "alsaffah-admin-2026")


# ---------------------------------------------------------
# جداول قاعدة البيانات (Models)
# ---------------------------------------------------------
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=False)
    wallet_balance = Column(Float, default=0.0)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    bids = relationship("Bid", back_populates="user")
    transactions = relationship("WalletTransaction", back_populates="user")


class Auction(Base):
    __tablename__ = "auctions"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    category = Column(String, nullable=False)  # cars | plates | goods
    year = Column(String, nullable=True)
    description = Column(String, nullable=True)
    image_url = Column(String, nullable=True)
    start_price = Column(Float, nullable=False)
    current_price = Column(Float, nullable=False)
    min_increment = Column(Float, default=50.0)
    required_deposit = Column(Float, default=1.0)
    end_time = Column(DateTime, nullable=False)
    status = Column(String, default="active")  # active | ended
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    bids = relationship("Bid", back_populates="auction", order_by="desc(Bid.amount)")


class Bid(Base):
    __tablename__ = "bids"
    id = Column(Integer, primary_key=True, index=True)
    auction_id = Column(Integer, ForeignKey("auctions.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Float, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    auction = relationship("Auction", back_populates="bids")
    user = relationship("User", back_populates="bids")


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Float, nullable=False)
    method = Column(String, nullable=False)  # CliQ | OrangeMoney | Refund
    reference = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="transactions")


Base.metadata.create_all(bind=engine)


# ---------------------------------------------------------
# مخططات التحقق من البيانات (Pydantic Schemas)
# ---------------------------------------------------------
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2)
    phone: str = Field(..., min_length=9)


class DepositRequest(BaseModel):
    user_id: int
    amount: float = Field(..., gt=0)
    method: str = Field(..., description="CliQ أو OrangeMoney")
    reference: Optional[str] = None


class AuctionCreate(BaseModel):
    title: str
    category: str = Field(..., pattern="^(cars|plates|goods)$")
    year: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    start_price: float = Field(..., gt=0)
    min_increment: float = Field(50.0, gt=0)
    required_deposit: float = Field(1.0, ge=0)
    duration_hours: int = Field(24, gt=0)


class BidCreate(BaseModel):
    user_id: int
    amount: float = Field(..., gt=0)


# ---------------------------------------------------------
# تهيئة تطبيق FastAPI
# ---------------------------------------------------------
app = FastAPI(
    title="منصة السفاح للمزادات - Al-Saffah Auctions API",
    description="واجهة برمجة تطبيقات متكاملة لإدارة المزادات الحية، المزايدين، ومحفظة التأمين.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_initial_data():
    db = SessionLocal()
    try:
        if db.query(Auction).count() == 0:
            now = datetime.now(timezone.utc)
            sample_auctions = [
                Auction(
                    title="تويوتا كامري هايبرد فل كامل",
                    category="cars",
                    year="2023",
                    description="فحص كامل، عداد 28,000 كم، وارد الوكالة",
                    image_url="https://images.unsplash.com/photo-1621007947382-bb3c3994e3fb?auto=format&fit=crop&w=800&q=80",
                    start_price=14500,
                    current_price=14500,
                    min_increment=100,
                    required_deposit=50,
                    end_time=now + timedelta(hours=18),
                ),
                Auction(
                    title="رقم لوحة أردني مميز (10 - 5555)",
                    category="plates",
                    year="2026",
                    description="رقم رباعي مميز جاهز للتنازل الفوري",
                    image_url="https://images.unsplash.com/photo-1549317661-bd32c8ce0db2?auto=format&fit=crop&w=800&q=80",
                    start_price=2200,
                    current_price=2200,
                    min_increment=50,
                    required_deposit=1,
                    end_time=now + timedelta(hours=6),
                ),
                Auction(
                    title="مولد كهرباء كتربلر صناعي 100 KVA",
                    category="goods",
                    year="2022",
                    description="حالة ممتازة، ساعات تشغيل قليلة، جاهز للعمل",
                    image_url="https://images.unsplash.com/photo-1581092160562-40aa08e78837?auto=format&fit=crop&w=800&q=80",
                    start_price=3400,
                    current_price=3400,
                    min_increment=50,
                    required_deposit=10,
                    end_time=now + timedelta(hours=36),
                ),
            ]
            db.add_all(sample_auctions)
            db.commit()
    finally:
        db.close()


seed_initial_data()


# ---------------------------------------------------------
# نقاط النهاية (API Endpoints)
# ---------------------------------------------------------
@app.get("/")
def root():
    return {
        "platform": "السفاح للمزادات (Al-Saffah Auctions)",
        "status": "online",
        "docs": "/docs",
    }


@app.post("/api/users/register")
def register_user(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.phone == payload.phone).first()
    if existing:
        return {
            "user_id": existing.id,
            "full_name": existing.full_name,
            "phone": existing.phone,
            "wallet_balance": existing.wallet_balance,
            "is_verified": existing.is_verified,
            "message": "تم تسجيل الدخول لحسابك القائم",
        }
    user = User(full_name=payload.full_name, phone=payload.phone, wallet_balance=0.0, is_verified=False)
    db.add(user)
    db.commit()
    db.refresh(user)
    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "phone": user.phone,
        "wallet_balance": user.wallet_balance,
        "is_verified": user.is_verified,
        "message": "تم إنشاء الحساب بنجاح",
    }


@app.post("/api/wallet/deposit")
def deposit_wallet(payload: DepositRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")

    user.wallet_balance += payload.amount
    if user.wallet_balance >= 1.0:
        user.is_verified = True

    tx = WalletTransaction(
        user_id=user.id,
        amount=payload.amount,
        method=payload.method,
        reference=payload.reference or f"TX-{int(datetime.now().timestamp())}",
    )
    db.add(tx)
    db.commit()
    db.refresh(user)
    return {
        "message": f"تم شحن {payload.amount} دينار عبر {payload.method} بنجاح",
        "wallet_balance": user.wallet_balance,
        "is_verified": user.is_verified,
    }


@app.get("/api/auctions")
def list_auctions(
    category: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Auction)
    if category and category != "all":
        query = query.filter(Auction.category == category)
    if search:
        query = query.filter(Auction.title.contains(search))

    auctions = query.order_by(Auction.end_time.asc()).all()
    now = datetime.now(timezone.utc)
    result = []
    for a in auctions:
        end_dt = a.end_time if a.end_time.tzinfo else a.end_time.replace(tzinfo=timezone.utc)
        remaining = max(0, int((end_dt - now).total_seconds()))
        status = "ended" if remaining == 0 else "active"
        result.append({
            "id": a.id,
            "title": a.title,
            "category": a.category,
            "year": a.year,
            "description": a.description,
            "image_url": a.image_url,
            "start_price": a.start_price,
            "current_price": a.current_price,
            "min_increment": a.min_increment,
            "required_deposit": a.required_deposit,
            "end_time": end_dt.isoformat(),
            "remaining_seconds": remaining,
            "status": status,
            "bids_count": len(a.bids),
        })
    return result


@app.get("/api/auctions/{auction_id}")
def get_auction_details(auction_id: int, db: Session = Depends(get_db)):
    auction = db.query(Auction).filter(Auction.id == auction_id).first()
    if not auction:
        raise HTTPException(status_code=404, detail="المزاد غير موجود")

    end_dt = auction.end_time if auction.end_time.tzinfo else auction.end_time.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    remaining = max(0, int((end_dt - now).total_seconds()))

    bid_history = [
        {
            "bid_id": b.id,
            "bidder": b.user.full_name[:2] + "***",
            "amount": b.amount,
            "time": b.created_at.isoformat(),
        }
        for b in auction.bids[:15]
    ]

    return {
        "id": auction.id,
        "title": auction.title,
        "category": auction.category,
        "year": auction.year,
        "description": auction.description,
        "image_url": auction.image_url,
        "start_price": auction.start_price,
        "current_price": auction.current_price,
        "min_increment": auction.min_increment,
        "required_deposit": auction.required_deposit,
        "end_time": end_dt.isoformat(),
        "remaining_seconds": remaining,
        "bids": bid_history,
    }


@app.post("/api/auctions")
def create_auction(
    payload: AuctionCreate,
    x_admin_key: str = Header(..., description="مفتاح الإدارة"),
    db: Session = Depends(get_db),
):
    if x_admin_key != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="مفتاح الإدارة غير صحيح")

    auction = Auction(
        title=payload.title,
        category=payload.category,
        year=payload.year,
        description=payload.description,
        image_url=payload.image_url,
        start_price=payload.start_price,
        current_price=payload.start_price,
        min_increment=payload.min_increment,
        required_deposit=payload.required_deposit,
        end_time=datetime.now(timezone.utc) + timedelta(hours=payload.duration_hours),
    )
    db.add(auction)
    db.commit()
    db.refresh(auction)
    return {"message": "تم نشر المزاد بنجاح", "auction_id": auction.id}


@app.post("/api/auctions/{auction_id}/bid")
def place_bid(auction_id: int, payload: BidCreate, db: Session = Depends(get_db)):
    auction = db.query(Auction).filter(Auction.id == auction_id).first()
    if not auction:
        raise HTTPException(status_code=404, detail="المزاد غير موجود")

    user = db.query(User).filter(User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="يجب تسجيل الدخول أولاً")

    now = datetime.now(timezone.utc)
    end_dt = auction.end_time if auction.end_time.tzinfo else auction.end_time.replace(tzinfo=timezone.utc)
    if now >= end_dt:
        raise HTTPException(status_code=400, detail="انتهى وقت هذا المزاد")

    if user.wallet_balance < auction.required_deposit:
        raise HTTPException(
            status_code=400,
            detail=f"رصيد التأمين غير كافٍ. المطلوب {auction.required_deposit} دينار على الأقل في المحفظة.",
        )

    min_allowed = auction.current_price + auction.min_increment
    if payload.amount < min_allowed:
        raise HTTPException(
            status_code=400,
            detail=f"الحد الأدنى للمزايدة المقبولة هو {min_allowed} دينار",
        )

    # ميزة منع القنص (Anti-Sniping): تمديد دقيقتين إذا تمت المزايدة في آخر دقيقتين
    extended = False
    if (end_dt - now).total_seconds() <= 120:
        end_dt = end_dt + timedelta(minutes=2)
        auction.end_time = end_dt
        extended = True

    auction.current_price = payload.amount
    new_bid = Bid(auction_id=auction.id, user_id=user.id, amount=payload.amount)
    db.add(new_bid)
    db.commit()

    return {
        "message": "تم تسجيل مزايدتك بنجاح!",
        "current_price": auction.current_price,
        "end_time": end_dt.isoformat(),
        "time_extended": extended,
    }
