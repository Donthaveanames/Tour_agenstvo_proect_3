
from fastapi import FastAPI, HTTPException, Request, Depends,  Response
import time

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

#vremeno
from jose import jwt, JWTError
import os
from datetime import datetime, timedelta, timezone

from passlib.context import CryptContext

from sqlalchemy.orm import Session
from sqlalchemy import func

from datetime import date

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from database import engine, Base, SessionLocal, get_db
from models import Tour, Booking, Person
from base import TourCreate, TourUpdate, TourRead, BookingCreate, BookingRead, BookingUpdate, PersonCreate, PersonRead
#from auth import ensure_owner

app = FastAPI(title="Tours", version="3.0.0",)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

limiter = Limiter(
    key_func=get_remote_address,
    headers_enabled=True,
    )

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.get("/health", status_code=200)
def health():
    return {"status": "ok"}


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000

    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path == "/" or request.url.path.endswith(".html"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none'"
        )

    print(f"{request.method} {request.url.path} "
          f"{response.status_code} {elapsed_ms:.1f}ms")
    return response


def check_get_tour(db: Session, tour_id: int) -> Tour:
    tour = db.get(Tour, tour_id)
    if tour is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    return tour


#========================#

def ensure_owner(obj, user: Person) -> None:
    if user.is_admin:
        return
    if obj.owner_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="You can modify only your own records",
        )

def ensure_booking_owner(booking, user: Person) -> None:
    if user.is_admin:
        return
    if booking.person_id is None or booking.person_id != user.id:
        raise HTTPException(
            status_code=403, 
            detail="You can modify only your own bookings",
            )


import secrets

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

COOKIE_NAME = "access_token"
CSRF_COOKIE_NAME = "csrf_token"
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


oauth2_cheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
SECRET_KEY = os.environ["JWT_SECRET"]
ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "30"))

def verify_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    if not request.cookies.get(COOKIE_NAME):
        return
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("X-CSRF-Token")
    if (
        not csrf_cookie
        or not csrf_header
        or not secrets.compare_digest(csrf_cookie, csrf_header)
    ):
        raise HTTPException(status_code=403, detail="CSRF token missing or invalid")



def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Person:
    raw_token = token or request.cookies.get(COOKIE_NAME)
    credentials_exc = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not raw_token:
        raise credentials_exc
    try:
        payload = jwt.decode(raw_token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise credentials_exc

    user = db.get(Person, user_id)
    if user is None:
        raise credentials_exc
    return user


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

#========================#

@app.post("/api/tours", status_code=201, response_model=TourRead)
def create_tour(item: TourCreate, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)):
    tour = Tour(**item.model_dump(),  owner_id=current_user.id)
    db.add(tour)
    db.commit()
    db.refresh(tour)
    return tour


@app.get("/api/tours")
def tours_list(
    request: Request,
    q: str | None = None,
    country: str | None = None,
    date_in: date | None = None,
    date_out: date | None = None,
    places: int | None = None,
    price: float | None = None,
    db: Session = Depends(get_db),
):
    valid = {"country", "date_in", "date_out", "places", "price", "q"}
    unknown = set(request.query_params) - valid
    if unknown:
        raise HTTPException(
            status_code=400,
            detail={"error": f"Unknown filter fields: {sorted(unknown)}",
                    "field": sorted(unknown)[0]},
        )

    query = db.query(Tour)

    if q is not None:
        query = query.filter(Tour.country.ilike(f"%{q}%"))

    if country is not None:
        query = query.filter(Tour.country == country)
    if date_in is not None:
        query = query.filter(Tour.date_in == date_in)
    if date_out is not None:
        query = query.filter(Tour.date_out == date_out)
    if places is not None:
        query = query.filter(Tour.places == places)
    if price is not None:
        query = query.filter(Tour.price == price)

    return  query.all()


@app.get("/api/tours/{id}")
def get_tour(id: int, db: Session = Depends(get_db)):
    return check_get_tour(db, id)

@app.put("/api/tours/{id}", response_model=TourRead)
def tour_full_update(item: TourCreate, id: int, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)):
    tour = check_get_tour(db, id)
    ensure_owner(tour, current_user)

    for field, value in item.model_dump().items():
        setattr(tour, field, value)
   

    db.commit()
    db.refresh(tour)
    return tour

@app.patch("/api/tours/{id}", response_model=TourRead)
def tour_update(id: int, item: TourUpdate, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)):
    tour = check_get_tour(db, id)
    ensure_owner(tour, current_user)
    
    for field, value in item.model_dump(exclude_unset=True).items():
        setattr(tour, field, value)

    if tour.date_in > tour.date_out:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail={"error": "date_in must be earlier than date_out", "field": "date_in"},
        )

    db.commit()
    db.refresh(tour)
    return tour


@app.delete("/api/tours/{id}", status_code=204)
def delete_tour(id: int, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)) -> None:
    tour = check_get_tour(db, id)

    ensure_owner(tour, current_user)

    db.delete(tour)
    db.commit()


###=============Booking================###

@app.post("/api/tours/{id}/bookings", status_code=201, response_model=BookingRead)
def booking_create(id: int, item: BookingCreate, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)):
    tour = check_get_tour(db, id)
    booked = (
        db.query(func.coalesce(func.sum(Booking.places), 0))
        .filter(Booking.tour_id == id)
        .scalar()
    )
    if booked + item.places > tour.places:
        raise HTTPException(
            status_code=409,
            detail={"error": "Not enough places", "field": "places"},
        )

    booking = Booking(tour_id=id, person_id=current_user.id, **item.model_dump())
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


@app.get("/api/tours/{id}/bookings", response_model=list[BookingRead])
def get_bookings_list(
    id: int,
    db: Session = Depends(get_db),
    current_user: Person = Depends(get_current_user),
):
    tour = check_get_tour(db, id)
    if tour.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(403, "Only the tour owner can view bookings")
    return (
        db.query(Booking)
        .filter(Booking.tour_id == id)
        .order_by(Booking.created_at.desc())
        .all()
    )


@app.delete("/api/tours/{id}/bookings/{b_id}", status_code=204)
def booking_delete(id: int, b_id: int, db: Session = Depends(get_db), current_user: Person = Depends(get_current_user), _: None = Depends(verify_csrf)) -> None:
    booking = db.get(Booking, b_id)
    if booking is None or booking.tour_id != id:
        raise HTTPException(
            status_code=404, 
            detail={"error":"Booking not found"}
            )

    ensure_booking_owner(booking, current_user)

    db.delete(booking)
    db.commit()

###=============Auth================###

@app.post("/api/auth/register", response_model=PersonRead, status_code=201)
def create_person(item: PersonCreate, db: Session = Depends(get_db)):
    existing = db.query(Person).filter(Person.email == item.email).first()
    if existing:
        raise HTTPException(
            status_code=409, 
            detail={"error":"Email already registered"}
            )
    password_hash = pwd_context.hash(item.password)
    person = Person(
        **item.model_dump(exclude={"password"}),
        password_hash=password_hash,
    )
    db.add(person)
    db.commit()
    db.refresh(person)
    return person


@app.get("/api/auth/me", response_model=PersonRead)
def get_me(current_user: Person = Depends(get_current_user)):
    return current_user

@app.post("/api/auth/login")
@limiter.limit("5/minute")
def login(
    request: Request,
    response: Response,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(Person).filter(Person.email == form.username).first()
    if user is None or not pwd_context.verify(form.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token({"sub": str(user.id)})
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return {"access_token": token, "token_type": "bearer", "csrf_token": csrf_token}

@app.post("/api/auth/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


###=============JSON_Error================###

@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = jsonable_encoder(exc.errors())
    first = errors[0] if errors else {}
    loc = first.get("loc", [])
    field = loc[-1] if len(loc) > 1 else "body"

    if first.get("type") == "json_invalid":
        field = "body"
        message = "Malformed JSON"
    else:
        message = first.get("msg", "Validation error")
    return JSONResponse(status_code=400, content={"error": message, "field": field})


##==============Client==================###

app.mount("/static", StaticFiles(directory="client"), name="static")

@app.get("/")
def index():
    return FileResponse("client/index.html")