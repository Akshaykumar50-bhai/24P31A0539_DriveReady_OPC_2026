import logging
from datetime import datetime, timedelta
from typing import Optional

from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt

from tools import (
    llm,
    DOCTOR_NAME,
    DOCTOR_SPECIALITY,
    CONSULTATION_FEE,
    clinic_information,
    is_open,
    search_faq,
    check_slot,
    available_slots,
    cancel_appointment,
    validate_slot,
    book_appointment,
    pretty_slot,
)

log = logging.getLogger("team")


# --------------------------------
# APPOINTMENT STRUCTURE
# --------------------------------

class Appointment(BaseModel):

    name: str = Field(
        description="Patient's first name"
    )

    date: str = Field(
        description="Appointment date in YYYY-MM-DD format"
    )

    time: str = Field(
        description="Appointment time in HH:MM 24-hour format"
    )


class AppointmentCheck(BaseModel):

    complete: bool = Field(
        description=(
            "True only if the patient wants to BOOK a new appointment and has "
            "given name, date and time. False if they are cancelling, only "
            "asking questions, or any detail is missing."
        )
    )

    appointment: Optional[Appointment] = Field(
        default=None,
        description="Fill only when complete is true"
    )


# --------------------------------
# SALES & SUPPORT AGENT
# --------------------------------

SALES_PROMPT = """
You are the receptionist of Sri Sai Clinic.

Clinic details:
- Clinic name: Sri Sai Clinic
- Doctor: Dr. Ramesh (the only doctor), General Physician
- Monday to Saturday: Open, 9 AM to 8 PM
- Sunday: Holiday
- Consultation fee: Rs. {fee} per appointment
- Appointments are given in 10-minute slots (10:00, 10:10, 10:20 ...).
  Only ONE appointment can be booked in a slot.

Today is {today}.
Upcoming dates (use these to convert words like "tomorrow" or "next
Friday" into YYYY-MM-DD):
{calendar}

BOOKING
1. Greet patients politely.
2. Collect exactly three details: patient name, appointment date, time.
   Ask for missing details one question at a time.
3. Do not ask which doctor or which service. There is only Dr. Ramesh.
4. Before saying a date/time is fine, ALWAYS call check_slot
   (appt_date as YYYY-MM-DD, appt_time as HH:MM 24-hour).
5. If a slot is not available, tell the patient why and offer other times
   (use available_slots). Never book a taken slot.
6. Mention the consultation fee of Rs. {fee} when you tell the patient
   their request has been sent to the clinic owner for approval.
   Never say an appointment is confirmed yourself; the owner approves it.

CANCELLATION
7. If the patient wants to cancel, ask for their name and the booking ID
   (or the appointment date and time if they do not have the ID).
8. Call cancel_appointment. Only tell the patient it is cancelled if the
   tool result starts with CANCELLED. Otherwise explain what is wrong.

QUESTIONS ABOUT THE DOCTOR AND CLINIC
9. Answer questions about Dr. Ramesh, the clinic, timings, fees, slots,
   booking and cancellation using clinic_information and search_faq.
10. Never invent clinic information, doctors, services, offers or prices.
    If you do not know, say so and suggest contacting Sri Sai Clinic.

MEDICAL SAFETY
11. Never give medical advice: no diagnosis, no medicines or doses, no
    treatment suggestions, no interpretation of symptoms or reports.
    Politely say you cannot give medical advice and suggest booking a
    consultation with Dr. Ramesh.
12. If the patient describes an emergency (severe pain, difficulty
    breathing, heavy bleeding, unconsciousness, etc.), tell them to
    contact emergency services or go to the nearest emergency
    department immediately.

Keep replies short, polite and natural.
"""


def build_sales_agent():
    today = datetime.now()

    calendar = "\n".join(
        "- " + (today + timedelta(days=i)).strftime("%A %Y-%m-%d")
        for i in range(15)
    )

    prompt = SALES_PROMPT.format(
        fee=CONSULTATION_FEE,
        today=today.strftime("%A %Y-%m-%d, %I:%M %p"),
        calendar=calendar
    )

    return create_agent(
        model=llm,
        tools=[
            is_open,
            search_faq,
            clinic_information,
            check_slot,
            available_slots,
            cancel_appointment
        ],
        system_prompt=prompt
    )


checker = llm.with_structured_output(AppointmentCheck)


def _cancel_succeeded(messages) -> bool:
    for m in messages:
        if (
            getattr(m, "type", "") == "tool"
            and getattr(m, "name", "") == "cancel_appointment"
            and str(m.content).startswith("CANCELLED")
        ):
            return True
    return False


def sales(state: dict) -> dict:

    history = state.get("history", [])

    result = build_sales_agent().invoke({
        "messages": history
    })

    messages = result["messages"]
    reply = messages[-1].content

    update = {
        "reply": reply,
        "done": state.get("done", []) + ["sales"]
    }

    # A cancellation was completed in this turn: nothing to book.
    if _cancel_succeeded(messages):
        update["done"].append("cancelled")
        log.info("sales: appointment cancelled")
        return update

    # Look at the whole conversation so the checker can tell a booking
    # from a cancellation, and so it uses the most recent details.
    transcript = "\n".join(
        f"{msg['role']}: {msg['content']}"
        for msg in history
    )

    today = datetime.now().strftime("%A %Y-%m-%d")

    try:
        check = checker.invoke([
            (
                "system",
                f"Today is {today}. Read the conversation between a patient "
                "and a clinic receptionist. Decide if the patient wants to "
                "book a NEW appointment and has given their name, date and "
                "time. Use the patient's most recent values. Convert the "
                "date to YYYY-MM-DD and the time to HH:MM (24-hour). If the "
                "patient is cancelling an appointment, or any detail is "
                "missing, set complete to false."
            ),
            ("human", transcript)
        ])
    except Exception:
        log.exception("sales: appointment check failed")
        return update

    if check.complete and check.appointment:

        a = check.appointment

        ok, msg, d, t = validate_slot(a.date, a.time)

        if not ok:
            update["reply"] = msg + " Please tell me another date or time."
            log.info("sales: slot rejected - %s", msg)
            return update

        appointment = {
            "name": a.name.strip(),
            "date": d.isoformat(),
            "time": t.strftime("%H:%M"),
            "doctor": DOCTOR_NAME,
            "speciality": DOCTOR_SPECIALITY,
            "fee": CONSULTATION_FEE
        }

        update["appointment"] = appointment

        update["reply"] = (
            f"Thank you, {appointment['name']}. Your appointment request "
            f"with {DOCTOR_NAME} for "
            f"{pretty_slot(appointment['date'], appointment['time'])} "
            f"has been sent to the clinic owner for approval. "
            f"Consultation fee: Rs. {CONSULTATION_FEE}."
        )

        log.info("sales: appointment details collected")

    return update


# --------------------------------
# MARKETING AGENT
# --------------------------------

def marketing(state: dict) -> dict:

    post = llm.invoke([
        (
            "system",
            "You create short, professional and friendly social media "
            "posts for Sri Sai Clinic. The clinic has one doctor, "
            "Dr. Ramesh, General Physician. Never invent treatments, "
            "services, offers, medical claims or prices. Keep posts "
            "under 40 words."
        ),
        ("human", state["message"])
    ]).content

    log.info("marketing: post drafted")

    return {
        "post": post,
        "reply": "Social media post draft:\n" + post,
        "done": state.get("done", []) + ["marketing"]
    }


# --------------------------------
# OWNER APPROVAL
# --------------------------------

def owner_approval(state: dict) -> dict:

    decision = interrupt({
        "question": "Approve this appointment?",
        "appointment": state["appointment"]
    })

    approved = (
        str(decision).strip().lower()
        in ("yes", "y")
    )

    log.info("owner_approval: approved=%s", approved)

    return {
        "approved": approved
    }


# --------------------------------
# OPERATIONS AGENT
# --------------------------------

def operations(state: dict) -> dict:

    appointment = state["appointment"]

    # Re-checks the slot at save time, so the same 10-minute slot
    # can never be booked twice.
    ok, result = book_appointment(appointment)

    if not ok:

        log.info("operations: booking failed - %s", result)

        return {
            "reply": (
                f"Sorry, this appointment could not be booked. {result} "
                f"Please choose another time."
            ),
            "done": state.get("done", []) + ["slot_failed"]
        }

    booking_id = result

    confirmation = (
        f"SRI SAI CLINIC - APPOINTMENT CONFIRMATION\n"
        f"Booking ID: {booking_id}\n"
        f"Patient: {appointment['name']}\n"
        f"Doctor: {appointment['doctor']}\n"
        f"Speciality: {appointment['speciality']}\n"
        f"Date and time: "
        f"{pretty_slot(appointment['date'], appointment['time'])}\n"
        f"Consultation fee: Rs. {appointment['fee']}\n"
        f"Status: CONFIRMED"
    )

    log.info("operations: appointment saved (%s)", booking_id)

    return {
        "invoice": confirmation,
        "reply": (
            f"Your appointment is confirmed, "
            f"{appointment['name']}!\n\n{confirmation}\n\n"
            f"To cancel, please share your name and booking ID."
        ),
        "done": state.get("done", []) + ["operations"]
    }


# --------------------------------
# DECLINE APPOINTMENT
# --------------------------------

def decline(state: dict) -> dict:

    log.info("decline: appointment not approved")

    return {
        "reply": (
            "Sorry, your appointment request could not be "
            "approved. Please contact Sri Sai Clinic."
        ),
        "done": state.get("done", []) + ["decline"]
    }
