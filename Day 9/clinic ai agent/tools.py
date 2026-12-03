import csv
import os
import threading
from datetime import datetime, time as dtime, timedelta

import chromadb

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool

load_dotenv()

# --------------------------------
# LLM CONFIGURATION
# --------------------------------

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.2,
    max_retries=3
)

# --------------------------------
# CLINIC DETAILS
# --------------------------------

CLINIC_NAME = "Sri Sai Clinic"
DOCTOR_NAME = "Dr. Ramesh"
DOCTOR_SPECIALITY = "General Physician"

CONSULTATION_FEE = 300          # Rs. per appointment
SLOT_MINUTES = 10               # one appointment per 10-minute slot
OPEN_TIME = dtime(9, 0)         # 9 AM
CLOSE_TIME = dtime(20, 0)       # 8 PM (last slot starts 7:50 PM)

HOURS = {
    "monday": "9 AM to 8 PM",
    "tuesday": "9 AM to 8 PM",
    "wednesday": "9 AM to 8 PM",
    "thursday": "9 AM to 8 PM",
    "friday": "9 AM to 8 PM",
    "saturday": "9 AM to 8 PM",
    "sunday": "Holiday"
}

# --------------------------------
# CLINIC FAQs
# Only verified clinic information
# --------------------------------

FAQS = {
    "clinic": "Sri Sai Clinic is a clinic attended by Dr. Ramesh, General Physician.",

    "doctor": "Sri Sai Clinic has one doctor: Dr. Ramesh, General Physician.",

    "timings": "Sri Sai Clinic is open Monday to Saturday, 9 AM to 8 PM. Sunday is a holiday.",

    "appointment": "Patients can request an appointment by providing their name, preferred date and preferred time. The clinic confirms appointments after approval.",

    "booking": "To request an appointment, provide your name, appointment date and preferred time.",

    "fees": f"The consultation fee at Sri Sai Clinic is Rs. {CONSULTATION_FEE} per appointment.",

    "slots": "Appointments are given in 10-minute slots (for example 10:00, 10:10, 10:20). Only one appointment is booked for each slot.",

    "cancellation": "An appointment can be cancelled by giving the patient name and either the booking ID or the appointment date and time.",

    "medical": "The receptionist cannot give medical advice, diagnosis or medicines. Please consult Dr. Ramesh during your appointment.",

    "emergency": "For medical emergencies, do not wait for an appointment. Contact emergency services or visit the nearest emergency department."
}

# --------------------------------
# DATE / TIME HELPERS
# --------------------------------

def parse_date(text):
    text = str(text).strip()

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass

    return None


def parse_time(text):
    text = str(text).strip().upper()

    for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            pass

    return None


def fmt_time(t) -> str:
    return t.strftime("%I:%M %p").lstrip("0")


def fmt_date(d) -> str:
    return d.strftime("%A, %d %B %Y")


def pretty_slot(date_iso: str, time_hhmm: str) -> str:
    """'2026-12-07', '10:30' -> 'Monday, 07 December 2026 at 10:30 AM'"""
    d = parse_date(date_iso)
    t = parse_time(time_hhmm)

    if d and t:
        return f"{fmt_date(d)} at {fmt_time(t)}"

    return f"{date_iso} at {time_hhmm}"


# --------------------------------
# APPOINTMENT STORAGE (CSV)
# --------------------------------

APPOINTMENT_FILE = "data/appointments.csv"

FIELDS = [
    "booking_id",
    "name",
    "date",
    "time",
    "doctor",
    "speciality",
    "fee",
    "status"
]

_lock = threading.RLock()


def _ensure_file() -> None:
    os.makedirs("data", exist_ok=True)

    if os.path.exists(APPOINTMENT_FILE):

        with open(APPOINTMENT_FILE, newline="", encoding="utf-8") as f:
            header = next(csv.reader(f), None)

        if header == FIELDS:
            return

        # Old file from a previous version: keep a backup, start fresh.
        backup = "data/appointments_old_" + datetime.now().strftime("%Y%m%d%H%M%S") + ".csv"
        os.replace(APPOINTMENT_FILE, backup)

    with open(APPOINTMENT_FILE, "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=FIELDS).writeheader()


def _read_rows() -> list:
    _ensure_file()

    with open(APPOINTMENT_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_rows(rows: list) -> None:
    with open(APPOINTMENT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def booked_times(d) -> set:
    """Times ('HH:MM') already booked (CONFIRMED) on date d."""
    iso = d.isoformat()

    with _lock:
        return {
            row["time"]
            for row in _read_rows()
            if row["date"] == iso and row["status"] == "CONFIRMED"
        }


def _all_slots(d) -> list:
    slots = []
    current = datetime.combine(d, OPEN_TIME)
    end = datetime.combine(d, CLOSE_TIME)

    while current < end:
        slots.append(current)
        current += timedelta(minutes=SLOT_MINUTES)

    return slots


def free_slots(d, after=None) -> list:
    """Free future slots on date d (optionally at/after a time)."""
    now = datetime.now()
    taken = booked_times(d)
    result = []

    for slot in _all_slots(d):

        if slot <= now:
            continue

        if after and slot.time() < after:
            continue

        if slot.strftime("%H:%M") in taken:
            continue

        result.append(slot)

    return result


def _suggest(d, after=None, limit=4) -> str:
    free = free_slots(d, after)

    if not free:
        return f" No free slots are left on {fmt_date(d)}."

    times = ", ".join(fmt_time(s) for s in free[:limit])

    return f" Available times: {times}."


def validate_slot(date_text, time_text):
    """
    Returns (ok, message, date, time).
    Checks: valid date/time, not in the past, not a holiday,
    inside clinic hours, on a 10-minute boundary, and not already booked.
    """

    d = parse_date(date_text)

    if d is None:
        return False, "I couldn't understand that date. Please give it like 12 December 2026.", None, None

    t = parse_time(time_text)

    if t is None:
        return False, "I couldn't understand that time. Please give it like 10:30 AM.", d, None

    now = datetime.now()

    if d < now.date():
        return False, "That date has already passed.", d, t

    if HOURS.get(d.strftime("%A").lower()) == "Holiday":
        return False, (
            f"The clinic is closed on {d.strftime('%A')}s (holiday). "
            f"It is open Monday to Saturday."
        ), d, t

    if not (OPEN_TIME <= t < CLOSE_TIME):
        return False, (
            "The clinic is open from 9 AM to 8 PM, so the last "
            "appointment is at 7:50 PM." + _suggest(d)
        ), d, t

    if t.minute % SLOT_MINUTES != 0:
        return False, (
            "Appointments are given in 10-minute slots "
            "(for example 10:00, 10:10, 10:20)." + _suggest(d, after=t)
        ), d, t

    if datetime.combine(d, t) <= now:
        return False, "That time has already passed today." + _suggest(d), d, t

    if t.strftime("%H:%M") in booked_times(d):
        return False, (
            f"{fmt_time(t)} on {fmt_date(d)} is already booked." + _suggest(d, after=t)
        ), d, t

    return True, "OK", d, t


def book_appointment(appointment: dict):
    """
    Saves an appointment if (and only if) the slot is still free.
    Returns (True, booking_id) or (False, reason).
    """

    with _lock:

        ok, msg, d, t = validate_slot(
            appointment["date"],
            appointment["time"]
        )

        if not ok:
            return False, msg

        rows = _read_rows()

        booking_id = f"SSC{len(rows) + 1:04d}"

        rows.append({
            "booking_id": booking_id,
            "name": appointment["name"],
            "date": d.isoformat(),
            "time": t.strftime("%H:%M"),
            "doctor": appointment.get("doctor", DOCTOR_NAME),
            "speciality": appointment.get("speciality", DOCTOR_SPECIALITY),
            "fee": appointment.get("fee", CONSULTATION_FEE),
            "status": "CONFIRMED"
        })

        _write_rows(rows)

        return True, booking_id


# --------------------------------
# CHROMADB
# --------------------------------

client = chromadb.PersistentClient(
    path="data/chroma"
)

faq = client.get_or_create_collection(
    name="sri_sai_clinic_faq"
)

faq.upsert(
    ids=list(FAQS.keys()),
    documents=list(FAQS.values())
)


# --------------------------------
# CLINIC TOOLS
# --------------------------------

@tool
def is_open(day: str) -> str:
    """Check whether Sri Sai Clinic is open on a particular weekday."""

    hours = HOURS.get(day.lower().strip())

    if hours == "Holiday":
        return "Sri Sai Clinic is closed on Sunday."

    if hours:
        return f"Sri Sai Clinic is open {hours} on {day}."

    return "Please provide a valid day of the week."


@tool
def search_faq(question: str) -> str:
    """Search clinic FAQs about the doctor, appointments, fees, cancellation and clinic timings."""

    results = faq.query(
        query_texts=[question],
        n_results=3
    )

    return "\n".join(results["documents"][0])


@tool
def clinic_information() -> str:
    """Get Sri Sai Clinic, doctor and fee information."""

    return (
        f"Clinic: {CLINIC_NAME}\n"
        f"Doctor: {DOCTOR_NAME}\n"
        f"Speciality: {DOCTOR_SPECIALITY}\n"
        f"Consultation fee: Rs. {CONSULTATION_FEE}\n"
        f"Appointment slots: every {SLOT_MINUTES} minutes, one patient per slot"
    )


@tool
def check_slot(appt_date: str, appt_time: str) -> str:
    """Check whether an appointment slot can be booked.
    appt_date must be YYYY-MM-DD and appt_time must be HH:MM (24-hour)."""

    ok, msg, d, t = validate_slot(appt_date, appt_time)

    if ok:
        return f"Slot AVAILABLE: {fmt_date(d)} at {fmt_time(t)}."

    return "Slot NOT available: " + msg


@tool
def available_slots(appt_date: str, after_time: str = "") -> str:
    """List free appointment times on a date.
    appt_date must be YYYY-MM-DD. after_time (optional) is HH:MM (24-hour)
    to only list times at or after it."""

    d = parse_date(appt_date)

    if d is None:
        return "Please provide a valid date."

    if HOURS.get(d.strftime("%A").lower()) == "Holiday":
        return f"The clinic is closed on {d.strftime('%A')}s."

    after = parse_time(after_time) if after_time else None

    free = free_slots(d, after)

    if not free:
        return f"No free slots on {fmt_date(d)}."

    return (
        f"Free times on {fmt_date(d)}: "
        + ", ".join(fmt_time(s) for s in free[:8])
    )


@tool
def cancel_appointment(
    name: str,
    booking_id: str = "",
    appt_date: str = "",
    appt_time: str = ""
) -> str:
    """Cancel a patient's confirmed appointment. Needs the patient's name
    AND either the booking ID, or the appointment date (YYYY-MM-DD) and
    time (HH:MM, 24-hour)."""

    name_l = name.strip().lower()

    if not name_l:
        return "NEED_INFO: ask for the patient's name."

    d = parse_date(appt_date) if appt_date else None
    t = parse_time(appt_time) if appt_time else None

    if not booking_id.strip() and not (d and t):
        return "NEED_INFO: ask for the booking ID, or the appointment date and time."

    with _lock:

        rows = _read_rows()
        match = None

        for row in rows:

            if row["status"] != "CONFIRMED":
                continue

            if row["name"].strip().lower() != name_l:
                continue

            if booking_id.strip():
                if row["booking_id"].upper() == booking_id.strip().upper():
                    match = row
                    break

            elif row["date"] == d.isoformat() and row["time"] == t.strftime("%H:%M"):
                match = row
                break

        if match is None:
            return (
                "NOT_FOUND: no confirmed appointment matches these details. "
                "Ask the patient to check the name and booking ID."
            )

        slot_dt = datetime.strptime(
            match["date"] + " " + match["time"],
            "%Y-%m-%d %H:%M"
        )

        if slot_dt <= datetime.now():
            return "NOT_ALLOWED: that appointment time has already passed."

        match["status"] = "CANCELLED"
        _write_rows(rows)

    return (
        f"CANCELLED: booking {match['booking_id']} for {match['name']} on "
        f"{pretty_slot(match['date'], match['time'])} has been cancelled."
    )
