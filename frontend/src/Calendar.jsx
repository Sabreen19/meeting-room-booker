import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useBookings } from "./BookingsContext";
import "./Calendar.css";

const TIMES = [
  "09:00", "09:30", "10:00", "10:30",
  "11:00", "11:30", "12:00", "12:30",
  "13:00", "13:30", "14:00", "14:30",
  "15:00", "15:30", "16:00", "16:30",
  "17:00", "17:30"
];

function getIndiaDate() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata"
  }).format(new Date());
}

function getTime(value) {
  if (!value) return "";

  let date = String(value).replace(" ", "T");

  if (!date.endsWith("Z") && !date.includes("+")) {
    date += "Z";
  }

  return new Date(date).toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  });
}

function toMinutes(time) {
  const parts = time.split(":");
  const hours = Number(parts[0]);
  const minutes = Number(parts[1]);

  return hours * 60 + minutes;
}

function formatDate(date) {
  return new Date(date).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric"
  });
}

function Calendar() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const today = getIndiaDate();
  const urlDate = searchParams.get("date");

  const [selectedDate, setSelectedDate] = useState(
    urlDate || today
  );

  const [selectedBooking, setSelectedBooking] = useState(null);
  const [currentTime, setCurrentTime] = useState(new Date());

  const {
    rooms,
    bookings,
    loading,
    error,
    setError,
    deleteBooking,
    fetchBookings
  } = useBookings(selectedDate);

  useEffect(() => {
    if (urlDate) {
      setSelectedDate(urlDate);
    }
  }, [urlDate]);

  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(new Date());
    }, 60000);

    return () => clearInterval(timer);
  }, []);

  function changeDate(days) {
    const date = new Date(selectedDate);

    date.setDate(date.getDate() + days);

    const newDate = date.toLocaleDateString("en-CA");

    setSelectedDate(newDate);
    navigate(`/?date=${newDate}`);
  }

  function getBooking(roomId, time) {
    const slotStart = toMinutes(time);
    const slotEnd = slotStart + 30;

    return bookings.find((booking) => {
      if (Number(booking.room_id) !== Number(roomId)) {
        return false;
      }

      const bookingStart = toMinutes(
        getTime(booking.start_utc)
      );

      const bookingEnd = toMinutes(
        getTime(booking.end_utc)
      );

      return bookingStart < slotEnd && bookingEnd > slotStart;
    });
  }

  function getBookingHeight(booking) {
    const start = toMinutes(getTime(booking.start_utc));
    const end = toMinutes(getTime(booking.end_utc));

    return ((end - start) / 30) * 40 - 6;
  }

  function getNowPosition() {
    const time = currentTime.toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false
    });

    const minutes = toMinutes(time);

    if (minutes < 540 || minutes > 1080) {
      return null;
    }

    return ((minutes - 540) / 30) * 40;
  }

  function openBookingForm(roomId = "", startTime = "09:00") {
    if (selectedDate < today) {
      setError("You cannot create a booking for a past date.");
      return;
    }

    const params = new URLSearchParams();

    if (roomId) {
      params.set("room", roomId);
    }

    params.set("date", selectedDate);
    params.set("start", startTime);

    navigate(`/book?${params.toString()}`);
  }

  async function handleDelete(id) {
    if (!window.confirm("Delete this booking?")) {
      return;
    }

    try {
      await deleteBooking(id);
      setSelectedBooking(null);
      await fetchBookings(selectedDate);
    } catch (error) {
      setError(error.message);
    }
  }

  const isToday = selectedDate === today;

  const nowPosition = getNowPosition();

  // Today: rooms not in use right now. Other dates: rooms with no bookings.
  const nowMinutes = toMinutes(
    currentTime.toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false
    })
  );

  const availableCount = rooms.filter((room) => {
    const roomBookings = bookings.filter(
      (booking) => Number(booking.room_id) === Number(room.id)
    );

    if (!isToday) {
      return roomBookings.length === 0;
    }

    return !roomBookings.some(
      (booking) =>
        toMinutes(getTime(booking.start_utc)) <= nowMinutes &&
        toMinutes(getTime(booking.end_utc)) > nowMinutes
    );
  }).length;

  const showNowLine =
    selectedDate === today && nowPosition !== null;

  return (
    <div className="app">

      <div className="top-bar">

        <div className="heading">
          <h1>Meeting Room Booker</h1>
          <p>Times shown in India timezone</p>

          {!loading && (
            <span
              className={
                availableCount === 0
                  ? "available-badge none"
                  : "available-badge"
              }
              data-testid="available-rooms-badge"
            >
              {availableCount} of {rooms.length} rooms available
              {isToday ? " now" : ""}
            </span>
          )}
        </div>

        <div className="controls">

          <button
            className="nav-button"
            onClick={() => changeDate(-1)}
          >
            ‹ Prev
          </button>

          <strong>{formatDate(selectedDate)}</strong>

          <input
            type="date"
            value={selectedDate}
            onChange={(event) => {
              const newDate = event.target.value;

              setSelectedDate(newDate);
              navigate(`/?date=${newDate}`);
            }}
          />

          <button
            className="nav-button"
            onClick={() => changeDate(1)}
          >
            Next ›
          </button>

          <button
            className="new-button"
            onClick={() => openBookingForm()}
          >
            + New booking
          </button>

        </div>
      </div>

      {error && (
        <div className="error-message">
          <span>{error}</span>

          <button onClick={() => setError("")}>
            x
          </button>
        </div>
      )}

      {loading && (
        <div className="loading-message">
          Loading bookings...
        </div>
      )}

      {!loading && !error && bookings.length === 0 && (
        <div className="empty-message">
          No bookings for this day.
        </div>
      )}

      <div className="calendar">

        {showNowLine && (
          <div
            className="now-line"
            style={{ top: `${60 + nowPosition}px` }}
          >
            <span className="now-dot" />
          </div>
        )}

        <div className="time-column">

          <div className="corner">
            Time
          </div>

          {TIMES.map((time) => (
            <div
              className="time-cell"
              key={time}
            >
              {time}
            </div>
          ))}

        </div>

        {rooms.map((room) => (

          <div
            className="room-column"
            key={room.id}
          >

            <div className="room-header">
              <strong>{room.name}</strong>

              <span>
                Capacity {room.capacity}
              </span>
            </div>

            <div className="slots-container">

              {TIMES.map((time) => {

                const booking = getBooking(
                  room.id,
                  time
                );

                const bookingStartsHere =
                  booking &&
                  getTime(booking.start_utc) === time;

                return (
                  <div
                    className="slot"
                    key={time}
                    onClick={() => {
                      if (!booking) {
                        openBookingForm(
                          room.id,
                          time
                        );
                      }
                    }}
                  >

                    {!booking && (
                      <span className="slot-text">
                        + Book
                      </span>
                    )}

                    {bookingStartsHere && (
                      <div
                        className="booking blue"
                        style={{
                          height:
                            `${getBookingHeight(booking)}px`
                        }}
                        onClick={(event) => {
                          event.stopPropagation();
                          setSelectedBooking(booking);
                        }}
                      >

                        <strong>
                          {booking.title}
                        </strong>

                        <span>
                          {getTime(booking.start_utc)}
                          {" - "}
                          {getTime(booking.end_utc)}
                        </span>

                        <span>
                          {booking.booked_by}
                        </span>

                        <span>
                          {booking.attendees} people
                        </span>

                      </div>
                    )}

                  </div>
                );
              })}

            </div>
          </div>
        ))}

      </div>

      <p className="footer-text">
        Click an empty slot to create a booking.
        Click a booking to see details.
      </p>

      {selectedBooking && (

        <div className="form-overlay">

          <div className="details-card">

            <div className="form-header">

              <h2>Booking Details</h2>

              <button
                className="close-button"
                onClick={() => setSelectedBooking(null)}
              >
                ×
              </button>

            </div>

            <div className="booking-details">

              <div>
                <span>Title</span>

                <strong>
                  {selectedBooking.title}
                </strong>
              </div>

              <div>
                <span>Room</span>

                <strong>
                  {
                    rooms.find(
                      (room) =>
                        Number(room.id) ===
                        Number(selectedBooking.room_id)
                    )?.name
                  }
                </strong>
              </div>

              <div>
                <span>Booked By</span>

                <strong>
                  {selectedBooking.booked_by}
                </strong>
              </div>

              <div>
                <span>Attendees</span>

                <strong>
                  {selectedBooking.attendees}
                </strong>
              </div>

              <div>
                <span>Time</span>

                <strong>
                  {getTime(selectedBooking.start_utc)}
                  {" - "}
                  {getTime(selectedBooking.end_utc)}
                </strong>
              </div>

            </div>

            <div className="details-buttons">

              <button
                className="cancel-button"
                onClick={() => setSelectedBooking(null)}
              >
                Close
              </button>

              <button
                className="delete-button"
                onClick={() =>
                  handleDelete(selectedBooking.id)
                }
              >
                Delete Booking
              </button>

            </div>

          </div>

        </div>
      )}

    </div>
  );
}

export default Calendar;