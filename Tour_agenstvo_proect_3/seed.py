import os
from datetime import date

from passlib.context import CryptContext

from database import SessionLocal
from models import Person, Tour, Booking


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change_me_please")

# Тестовые пользователи (email, имя, телефон, пароль, дата рождения)
USERS = [
    ("ivan@example.com",   "Иван Иванов",   "+79001234567", "password123", date(1995, 3, 14)),
    ("maria@example.com",  "Мария Петрова", "+79007654321", "password123", date(1998, 7, 22)),
    ("petr@example.com",   "Пётр Сидоров",  "+79005553322", "password123", date(1992, 11, 5)),
]


TOURS = [
    {"country": "Китай",    "date_in": date(2027, 4, 12), "date_out": date(2027, 4, 20), "places": 5, "price": 150000},
    {"country": "Германия", "date_in": date(2027, 5, 12), "date_out": date(2027, 5, 26), "places": 3, "price": 70000},
    {"country": "Франция",  "date_in": date(2027, 6, 1),  "date_out": date(2027, 6, 10), "places": 2, "price": 200000},
]

# (индекс тура, email пользователя-владельца брони, кол-во мест)
BOOKINGS = [
    (0, "ivan@example.com",  2),
    (0, "maria@example.com", 1),
    (1, "petr@example.com",  2),
]


def get_or_create_admin(db) -> Person:
    admin = db.query(Person).filter(Person.email == ADMIN_EMAIL).first()
    if admin:
        if not admin.is_admin:
            admin.is_admin = True
            db.flush()
            print(f"Пользователь {ADMIN_EMAIL} повышен до админа.")
        else:
            print(f"Админ {ADMIN_EMAIL} уже существует.")
        return admin

    admin = Person(
        email=ADMIN_EMAIL,
        name="Admin",
        phone_number="+70000000000",
        birthday=date(1990, 1, 1),
        password_hash=pwd_context.hash(ADMIN_PASSWORD),
        is_admin=True,
    )
    db.add(admin)
    db.flush()
    print(f"Создан админ {ADMIN_EMAIL} (id={admin.id}).")
    return admin


def get_or_create_users(db) -> dict[str, Person]:
    """Создаёт/находит тестовых пользователей, возвращает {email: Person}."""
    result: dict[str, Person] = {}
    for email, name, phone, password, birthday in USERS:
        user = db.query(Person).filter(Person.email == email).first()
        if user is None:
            user = Person(
                email=email,
                name=name,
                phone_number=phone,
                birthday=birthday,
                password_hash=pwd_context.hash(password),
                is_admin=False,
            )
            db.add(user)
            print(f"Создан пользователь {email}.")
        else:
            print(f"Пользователь {email} уже существует.")
        result[email] = user
    db.flush()   # получить id для всех новых
    return result


def seed() -> None:
    db = SessionLocal()
    try:
        # 1. Админ — до туров (tours.owner_id NOT NULL)
        admin = get_or_create_admin(db)

        # 2. Пользователи — до броней (bookings.person_id)
        users = get_or_create_users(db)

        # 3. Туры — только если таблица пуста
        if db.query(Tour).count() > 0:
            print("Туры уже есть — пропускаем создание туров и броней.")
            db.commit()
            return

        tours: list[Tour] = []
        for data in TOURS:
            tour = Tour(**data, owner_id=admin.id)
            db.add(tour)
            tours.append(tour)
        db.flush()

        # 4. Брони — привязаны к пользователям
        for tour_idx, email, places in BOOKINGS:
            user = users[email]           # гарантированно есть
            db.add(Booking(
                tour_id=tours[tour_idx].id,
                customer_name=user.name,
                customer_phone=user.phone_number,
                places=places,
                person_id=user.id,         # ← зарегистрированный пользователь
            ))

        db.commit()
        print(f"Загружено: админ 1, пользователей {len(USERS)}, туров {len(TOURS)}, броней {len(BOOKINGS)}.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()