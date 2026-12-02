import logging
from typing import Optional

from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt

from tools import (
    llm,
    DOCTOR_NAME,
    DOCTOR_SPECIALITY,
    clinic_information,
    is_open,
    search_faq,
    save_appointment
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
        description="Preferred appointment date"
    )

    time: str = Field(
        description="Preferred appointment time"
    )


class AppointmentCheck(BaseModel):

    complete: bool = Field(
        description="True only if patient name, date and time are all provided"
    )

    appointment: Optional[Appointment] = Field(
        default=None,
        description="Fill only when all three details are available"
    )


# --------------------------------
# SALES & SUPPORT AGENT
# --------------------------------

SALES_PROMPT = """
You are the Sales and Support receptionist of Sri Sai Clinic.

Clinic details:
- Clinic name: Sri Sai Clinic
- Doctor: Dr. Ramesh
- Speciality: General Physician
- Monday to Saturday: Open
- Sunday: Holiday

Your responsibilities:

1. Greet patients politely.
2. Help patients book appointments.
3. Collect exactly these three details:
   - Patient name
   - Appointment date
   - Preferred appointment time
4. Ask for missing information one question at a time.
5. If the patient gives all details, tell them their appointment
   request has been sent to the clinic owner for approval.
6. Use is_open to check clinic working days.
7. Use search_faq for clinic questions.
8. Never invent clinic information.
9. Never provide medical diagnosis or prescribe medicines.
10. Never invent additional doctors or services.

Important:
- There is only one doctor, Dr. Ramesh.
- Do not ask which doctor the patient wants.
- Do not ask the patient to choose a service.
- If the requested date is Sunday, politely explain that
  the clinic is closed and ask for another date.

Keep replies short, polite and natural.
"""


sales_agent = create_agent(
    model=llm,
    tools=[is_open, search_faq, clinic_information],
    system_prompt=SALES_PROMPT
)

checker = llm.with_structured_output(AppointmentCheck)


def sales(state: dict) -> dict:

    history = state.get("history", [])

    result = sales_agent.invoke({
        "messages": history
    })

    reply = result["messages"][-1].content

    # Extract only the patient's messages for structured extraction.
    patient_text = "\n".join(
        msg["content"]
        for msg in history
        if msg["role"] == "user"
    )

    check = checker.invoke(patient_text)

    update = {
        "reply": reply,
        "done": state.get("done", []) + ["sales"]
    }

    if check.complete and check.appointment:

        appointment = check.appointment.model_dump()

        appointment["doctor"] = DOCTOR_NAME
        appointment["speciality"] = DOCTOR_SPECIALITY

        update["appointment"] = appointment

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

    save_appointment(appointment)

    confirmation = (
        f"SRI SAI CLINIC - APPOINTMENT CONFIRMATION\n"
        f"Patient: {appointment['name']}\n"
        f"Doctor: {appointment['doctor']}\n"
        f"Speciality: {appointment['speciality']}\n"
        f"Date: {appointment['date']}\n"
        f"Time: {appointment['time']}\n"
        f"Status: CONFIRMED"
    )

    log.info("operations: appointment saved")

    return {
        "invoice": confirmation,
        "reply": (
            f"Your appointment is confirmed, "
            f"{appointment['name']}!\n\n{confirmation}"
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
