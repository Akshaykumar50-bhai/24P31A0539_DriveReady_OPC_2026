
# import csv
# import os
# import chromadb

# from dotenv import load_dotenv
# from langchain_groq import ChatGroq
# from langchain.tools import tool

# load_dotenv()

# llm = ChatGroq(
#     model="openai/gpt-oss-120b",
#     temperature=0.2,
#     max_retries=3
# )

# # --------------------------------
# # CLINIC INFORMATION
# # --------------------------------

# CLINIC_NAME = "Sri Sai Clinic"

# # IMPORTANT: Update these with actual clinic timings.

# HOURS = {
#     "monday": "9 AM to 8 PM",
#     "tuesday": "9 AM to 8 PM",
#     "wednesday": "9 AM to 8 PM",
#     "thursday": "9 AM to 8 PM",
#     "friday": "9 AM to 8 PM",
#     "saturday": "9 AM to 8 PM",
#     "sunday": "Closed"
# }

# # --------------------------------
# # CLINIC FAQs
# # Replace example policies with
# # verified Sri Sai Clinic information.
# # --------------------------------

# FAQS = {
#     "appointment": "Patients can request appointments through our clinic receptionist. Appointments are confirmed after clinic approval.",

#     "consultation": "Please contact Sri Sai Clinic to confirm available consultation services.",

#     "timings": "The clinic is open Monday to Saturday from 9 AM to 8 PM. Sunday is closed. Please verify these timings with the clinic.",

#     "emergency": "For a medical emergency, do not wait for an appointment. Contact local emergency services or visit the nearest emergency department.",

#     "reports": "Please contact the clinic receptionist to ask about medical report collection.",

#     "payment": "Please contact the clinic receptionist for consultation fees and accepted payment methods.",

#     "cancellation": "Please contact the clinic receptionist if you need to cancel or reschedule an appointment.",

#     "doctor": "Please contact Sri Sai Clinic to confirm doctor availability.",

#     "location": "Please contact Sri Sai Clinic for its exact address and directions."
# }

# # --------------------------------
# # SAVE APPOINTMENT
# # --------------------------------

# def save_appointment(
#     appointment: dict,
#     path: str = "data/appointments.csv"
# ) -> None:

#     os.makedirs("data", exist_ok=True)

#     is_new = not os.path.exists(path)

#     with open(path, "a", newline="", encoding="utf-8") as f:

#         writer = csv.DictWriter(
#             f,
#             fieldnames=[
#                 "name",
#                 "appointment_type",
#                 "date",
#                 "time",
#                 "doctor"
#             ]
#         )

#         if is_new:
#             writer.writeheader()

#         writer.writerow(appointment)

# # --------------------------------
# # CHROMADB KNOWLEDGE BASE
# # --------------------------------

# client = chromadb.PersistentClient(
#     path="data/chroma"
# )

# faq = client.get_or_create_collection(
#     name="sri_sai_clinic_faq"
# )

# faq.upsert(
#     ids=list(FAQS.keys()),
#     documents=list(FAQS.values())
# )

# # --------------------------------
# # CLINIC TOOLS
# # --------------------------------

# @tool
# def is_open(day: str) -> str:
#     """Check Sri Sai Clinic opening hours for a weekday."""

#     hours = HOURS.get(day.lower().strip())

#     if hours:
#         return f"Sri Sai Clinic is open {hours} on {day}."

#     return f"'{day}' is not a valid day of the week."

# @tool
# def search_faq(question: str) -> str:
#     """Search clinic FAQs about appointments, doctors, payments,
#     reports, clinic location, emergencies and policies."""

#     results = faq.query(
#         query_texts=[question],
#         n_results=3
#     )

#     documents = results["documents"][0]

#     return "\n".join(documents)

# @tool
# def clinic_information() -> str:
#     """Get the name and basic information about the clinic."""

#     return f"Welcome to {CLINIC_NAME}."

import csv
import os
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

    "timings": "Sri Sai Clinic is open Monday to Saturday. Sunday is a holiday.",

    "appointment": "Patients can request an appointment by providing their name, preferred date and preferred time. The clinic confirms appointments after approval.",

    "booking": "To request an appointment, provide your name, appointment date and preferred time.",

    "emergency": "For medical emergencies, do not wait for an appointment. Contact emergency services or visit the nearest emergency department."
}

# --------------------------------
# APPOINTMENT STORAGE
# --------------------------------

def save_appointment(
    appointment: dict,
    path: str = "data/appointments.csv"
) -> None:

    os.makedirs("data", exist_ok=True)

    is_new = not os.path.exists(path)

    with open(path, "a", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "name",
                "date",
                "time",
                "doctor",
                "speciality"
            ]
        )

        if is_new:
            writer.writeheader()

        writer.writerow(appointment)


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
    """Search clinic FAQs about the doctor, appointments and clinic timings."""

    results = faq.query(
        query_texts=[question],
        n_results=3
    )

    return "\n".join(results["documents"][0])


@tool
def clinic_information() -> str:
    """Get Sri Sai Clinic and doctor information."""

    return (
        f"Clinic: {CLINIC_NAME}\n"
        f"Doctor: {DOCTOR_NAME}\n"
        f"Speciality: {DOCTOR_SPECIALITY}"
    )
