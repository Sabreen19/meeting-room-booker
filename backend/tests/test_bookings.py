import sys
import os
import pytest
from datetime import date, timedelta

sys.path.append(
    os.path.dirname(
        os.path.dirname(
            os.path.abspath(__file__)
        )
    )
)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db


TEST_DATABASE_URL = "sqlite://"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False
)

Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


def future_date(days=1):
    """Return a date relative to the day the tests are executed."""
    return (date.today() + timedelta(days=days)).isoformat()


@pytest.mark.parametrize("origin", [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
])
@pytest.mark.parametrize("path", [
    "/rooms",
    f"/bookings?date={future_date(0)}",
    f"/rooms/available?start={future_date(0)}T10:00:00%2B05:30"
    f"&end={future_date(0)}T11:00:00%2B05:30&attendees=1",
])
def test_cors_get_requests(origin, path):
    response = client.get(path, headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert isinstance(response.json(), list)


@pytest.mark.parametrize("origin", [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
])
@pytest.mark.parametrize("method,path", [
    ("POST", "/bookings"),
    ("DELETE", "/bookings/1"),
])
def test_cors_booking_preflight(origin, method, path):
    response = client.options(path, headers={
        "Origin": origin,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "content-type",
    })

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert method in response.headers["access-control-allow-methods"]
    assert "content-type" in response.headers["access-control-allow-headers"]


def test_cors_rejects_untrusted_origin():
    origin = "https://untrusted.example"
    response = client.get("/rooms", headers={"Origin": origin})

    assert "access-control-allow-origin" not in response.headers

    preflight = client.options("/bookings", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
    })

    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers


# T1 - Valid booking
def test_valid_booking():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T1 Room",
            "capacity": 4
        }
    )

    room_id = room_response.json()["id"]

    response = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Team Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(1)}T10:00:00+05:30",
            "end": f"{future_date(1)}T11:00:00+05:30"
        }
    )

    assert response.status_code == 201


# T2 - Overlapping booking
def test_overlapping_booking():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T2 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]

    first_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "First Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(2)}T10:00:00+05:30",
            "end": f"{future_date(2)}T11:00:00+05:30"
        }
    )

    assert first_booking.status_code == 201

    second_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Second Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(2)}T10:30:00+05:30",
            "end": f"{future_date(2)}T11:30:00+05:30"
        }
    )

    assert second_booking.status_code == 409

    data = second_booking.json()

    assert "conflict" in data["detail"]


# T3 - Back-to-back bookings
def test_back_to_back_booking():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T3 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]

    first_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "First Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(3)}T10:00:00+05:30",
            "end": f"{future_date(3)}T11:00:00+05:30"
        }
    )

    second_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Second Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(3)}T11:00:00+05:30",
            "end": f"{future_date(3)}T12:00:00+05:30"
        }
    )

    assert first_booking.status_code == 201
    assert second_booking.status_code == 201


# T4 - One minute overlap
def test_one_minute_overlap():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T4 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]

    first_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "First Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(4)}T10:00:00+05:30",
            "end": f"{future_date(4)}T11:00:00+05:30"
        }
    )

    assert first_booking.status_code == 201

    second_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "One Minute Overlap",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(4)}T10:59:00+05:30",
            "end": f"{future_date(4)}T11:59:00+05:30"
        }
    )

    assert second_booking.status_code == 409


# T5 - Outside office hours
def test_outside_office_hours():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T5 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]

    response = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Early Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(5)}T08:00:00+05:30",
            "end": f"{future_date(5)}T09:00:00+05:30"
        }
    )

    assert response.status_code == 400


# T6 - Duration validation
def test_duration_validation():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T6 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]
    short_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Short Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(6)}T10:00:00+05:30",
            "end": f"{future_date(6)}T10:10:00+05:30"
        }
    )

    assert short_booking.status_code == 400

    long_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Long Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(6)}T10:00:00+05:30",
            "end": f"{future_date(6)}T15:00:00+05:30"
        }
    )

    assert long_booking.status_code == 400


# T7 - Attendees exceed capacity
def test_attendees_exceed_capacity():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T7 Room",
            "capacity": 4
        }
    )

    room_id = room_response.json()["id"]

    response = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Large Meeting",
            "booked_by": "Deeksha",
            "attendees": 5,
            "start": f"{future_date(7)}T10:00:00+05:30",
            "end": f"{future_date(7)}T11:00:00+05:30"
        }
    )

    assert response.status_code == 400


# T8 - Timestamp without offset
def test_timestamp_without_offset():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T8 Room",
            "capacity": 5
        }
    )

    room_id = room_response.json()["id"]

    response = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "No Timezone Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(8)}T10:00:00",
            "end": f"{future_date(8)}T11:00:00"
        }
    )

    assert response.status_code == 400


# KAN-6 - Available rooms count changes with bookings
def test_available_rooms_count_drops_after_booking():
    day = future_date(40)
    params = {
        "start": f"{day}T10:00:00+05:30",
        "end": f"{day}T11:00:00+05:30",
        "attendees": 1
    }

    room = client.post(
        "/rooms", json={"name": "KAN-6 Room", "capacity": 5}
    ).json()

    before = client.get("/rooms/available", params=params).json()
    assert room["id"] in [r["id"] for r in before]

    client.post(
        "/bookings",
        json={
            "room_id": room["id"],
            "title": "KAN-6",
            "booked_by": "Tester",
            "attendees": 1,
            "start": params["start"],
            "end": params["end"]
        }
    )

    after = client.get("/rooms/available", params=params).json()
    assert len(after) == len(before) - 1
    assert room["id"] not in [r["id"] for r in after]


# T9 - Same time, different rooms
def test_same_time_different_rooms():

    room1_response = client.post(
        "/rooms",
        json={
            "name": "T9 Room A",
            "capacity": 5
        }
    )

    room2_response = client.post(
        "/rooms",
        json={
            "name": "T9 Room B",
            "capacity": 5
        }
    )

    room1_id = room1_response.json()["id"]
    room2_id = room2_response.json()["id"]

    first_booking = client.post(
        "/bookings",
        json={
            "room_id": room1_id,
            "title": "Room A Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(9)}T10:00:00+05:30",
            "end": f"{future_date(9)}T11:00:00+05:30"
        }
    )

    second_booking = client.post(
        "/bookings",
        json={
            "room_id": room2_id,
            "title": "Room B Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(9)}T10:00:00+05:30",
            "end": f"{future_date(9)}T11:00:00+05:30"
        }
    )

    assert first_booking.status_code == 201
    assert second_booking.status_code == 201


# T10 - Available rooms
def test_available_rooms():

    booked_room_response = client.post(
        "/rooms",
        json={
            "name": "T10 Booked Room",
            "capacity": 10
        }
    )

    small_room_response = client.post(
        "/rooms",
        json={
            "name": "T10 Small Room",
            "capacity": 2
        }
    )

    available_room_response = client.post(
        "/rooms",
        json={
            "name": "T10 Available Room",
            "capacity": 10
        }
    )

    booked_room_id = booked_room_response.json()["id"]
    available_room_id = available_room_response.json()["id"]

    booking = client.post(
        "/bookings",
        json={
            "room_id": booked_room_id,
            "title": "Existing Meeting",
            "booked_by": "Deeksha",
            "attendees": 5,
            "start": f"{future_date(10)}T10:00:00+05:30",
            "end": f"{future_date(10)}T11:00:00+05:30"
        }
    )

    assert booking.status_code == 201

    response = client.get(
        "/rooms/available",
        params={
            "start": f"{future_date(10)}T10:00:00+05:30",
            "end": f"{future_date(10)}T11:00:00+05:30",
            "attendees": 5
        }
    )

    assert response.status_code == 200

    rooms = response.json()

    room_ids = []

    for room in rooms:
        room_ids.append(room["id"])

    assert booked_room_id not in room_ids

    assert small_room_response.json()["id"] not in room_ids

    assert available_room_id in room_ids

def test_rooms_include_capacity_and_filter_by_min_capacity():
    small = client.post("/rooms", json={"name": "KAN3 Small", "capacity": 3}).json()
    large = client.post("/rooms", json={"name": "KAN3 Large", "capacity": 30}).json()

    all_rooms = client.get("/rooms")
    assert all_rooms.status_code == 200
    by_id = {room["id"]: room for room in all_rooms.json()}
    assert by_id[small["id"]]["capacity"] == 3
    assert by_id[large["id"]]["capacity"] == 30

    filtered = client.get("/rooms", params={"min_capacity": 10})
    assert filtered.status_code == 200
    ids = [room["id"] for room in filtered.json()]
    assert large["id"] in ids
    assert small["id"] not in ids
    assert all(room["capacity"] >= 10 for room in filtered.json())

    exact = client.get("/rooms", params={"min_capacity": 3}).json()
    assert small["id"] in [room["id"] for room in exact]

    assert client.get("/rooms", params={"min_capacity": 1000}).json() == []
    assert client.get("/rooms", params={"min_capacity": 0}).status_code == 422


    # T11 - Get bookings by date
def test_get_bookings_by_date():

    room_response = client.post(
        "/rooms",
        json={
            "name": "T11 Room",
            "capacity": 5
        }
    )

    assert room_response.status_code == 201

    room_id = room_response.json()["id"]

    first_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Later Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(11)}T14:00:00+05:30",
            "end": f"{future_date(11)}T15:00:00+05:30"
        }
    )

    assert first_booking.status_code == 201

    second_booking = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "title": "Earlier Meeting",
            "booked_by": "Deeksha",
            "attendees": 2,
            "start": f"{future_date(11)}T10:00:00+05:30",
            "end": f"{future_date(11)}T11:00:00+05:30"
        }
    )

    assert second_booking.status_code == 201

    response = client.get(
        "/bookings",
        params={
            "date": f"{future_date(11)}"
        }
    )

    assert response.status_code == 200

    bookings = response.json()

    assert len(bookings) == 2

    assert bookings[0]["title"] == "Earlier Meeting"
    assert bookings[1]["title"] == "Later Meeting"


# T12 - Available rooms without timezone
def test_available_rooms_without_timezone():

    response = client.get(
        "/rooms/available",
        params={
            "start": f"{future_date(12)}T10:00:00",
            "end": f"{future_date(12)}T11:00:00",
            "attendees": 2
        }
    )

    assert response.status_code == 400