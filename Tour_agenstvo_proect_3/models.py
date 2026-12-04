from datetime import date, datetime
from sqlalchemy import String, Date, Integer, Float, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import Optional

from database import Base


class Tour(Base):
    __tablename__ = "tours"

    id: Mapped[int] = mapped_column(primary_key=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    date_in: Mapped[date] = mapped_column(Date, nullable=False)
    date_out: Mapped[date] = mapped_column(Date, nullable=False)
    places: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="tour", cascade="all, delete-orphan"
    )

    owner_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    owner: Mapped["Person"] = relationship(back_populates="tours")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id"), nullable=False)
    customer_name: Mapped[str] = mapped_column(nullable=False)
    customer_phone: Mapped[str] = mapped_column(nullable=False)
    places: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    tour: Mapped["Tour"] = relationship(back_populates="bookings")

    person_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("persons.id"), nullable=True, index=True
    )
    person: Mapped[Optional["Person"]] = relationship(back_populates="bookings")




class Person(Base):
    __tablename__ = "persons"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    name: Mapped[str]
    phone_number: Mapped[str]
    birthday: Mapped[date]
    password_hash: Mapped[str]

    tours: Mapped[list["Tour"]] = relationship(back_populates="owner")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="person")

    is_admin: Mapped[bool] = mapped_column(default=False, server_default="false")