from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="Al-Saffah Auctions API", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AuctionCreate(BaseModel):
    title: str = Field(..., min_length=1)
    category: str = Field(default="vehicles")
    starting_price: float = Field(..., gt=0)
    deposit_amount: float = Field(default=0, ge=0)
    min_increment: float = Field(default=25, gt=0)
    duration_minutes: int = Field(default=60, ge=1, le=10080)


class BidCreate(BaseModel):
    bidder_name: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0)


class AuctionStatusUpdate(BaseModel):
    status: Optional[str] = None
    is_closed: Optional[bool] = None


AUCTIONS_DB: list[dict] = []
BIDS_DB: list[dict] = []
NEXT_AUCTION_ID = 1
NEXT_BID_ID = 1


def _find_auction(auction_id: int) -> dict:
    for auction in AUCTIONS_DB:
        if auction["id"] == auction_id:
            return auction
    raise HTTPException(status_code=404, detail="المزاد غير موجود")


@app.get("/")
def root():
    return {
        "platform": "السفاح للمزادات (Al-Saffah Auctions)",
        "status": "online",
        "docs": "/docs",
    }


@app.get("/auctions")
def list_auctions(category: Optional[str] = None):
    if category and category != "all":
        return [a for a in AUCTIONS_DB if a["category"].lower() == category.lower()]
    return AUCTIONS_DB


@app.post("/auctions", status_code=201)
def create_auction(payload: AuctionCreate):
    global NEXT_AUCTION_ID
    now = datetime.now(timezone.utc)
    auction = {
        "id": NEXT_AUCTION_ID,
        "title": payload.title.strip(),
        "category": payload.category.strip().lower(),
        "starting_price": payload.starting_price,
        "current_price": payload.starting_price,
        "deposit_amount": payload.deposit_amount,
        "min_increment": payload.min_increment,
        "highest_bidder": None,
        "status": "open",
        "is_closed": False,
        "created_at": now.isoformat(),
        "end_time": (now + timedelta(minutes=payload.duration_minutes)).isoformat(),
    }
    NEXT_AUCTION_ID += 1
    AUCTIONS_DB.append(auction)
    return auction


@app.post("/auctions/{auction_id}/bid", status_code=201)
def place_bid(auction_id: int, payload: BidCreate):
    global NEXT_BID_ID
    auction = _find_auction(auction_id)
    if auction["is_closed"] or auction["status"] == "closed":
        raise HTTPException(status_code=400, detail="المزاد مغلق ولا يقبل مزايدات جديدة")

    min_allowed = auction["current_price"] + auction["min_increment"]
    if payload.amount < min_allowed:
        raise HTTPException(
            status_code=400,
            detail=f"الحد الأدنى للمزايدة هو {min_allowed}",
        )

    auction["current_price"] = payload.amount
    auction["highest_bidder"] = payload.bidder_name.strip()

    bid_record = {
        "id": NEXT_BID_ID,
        "auction_id": auction_id,
        "auction_title": auction["title"],
        "bidder_name": payload.bidder_name.strip(),
        "amount": payload.amount,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    NEXT_BID_ID += 1
    BIDS_DB.insert(0, bid_record)
    return {"auction": auction, "bid": bid_record}


@app.post("/auctions/{auction_id}/close")
def close_auction(auction_id: int):
    auction = _find_auction(auction_id)
    auction["status"] = "closed"
    auction["is_closed"] = True
    return auction


@app.patch("/auctions/{auction_id}")
def update_auction(auction_id: int, payload: AuctionStatusUpdate):
    auction = _find_auction(auction_id)
    if payload.is_closed is not None:
        auction["is_closed"] = payload.is_closed
        auction["status"] = "closed" if payload.is_closed else "open"
    if payload.status:
        auction["status"] = payload.status.lower()
        auction["is_closed"] = auction["status"] in {"closed", "ended", "finished"}
    return auction


@app.delete("/auctions/{auction_id}")
def delete_auction(auction_id: int):
    auction = _find_auction(auction_id)
    AUCTIONS_DB.remove(auction)
    return {"deleted": True, "id": auction_id}


@app.get("/bids")
def list_bids():
    return BIDS_DB
