
# from typing import TypedDict

# from pydantic import BaseModel, Field
# from langgraph.graph import StateGraph, START, END
# from langgraph.checkpoint.memory import InMemorySaver
# from langgraph.types import interrupt

# from tools import llm, save_appointment

# # --------------------------------
# # APPOINTMENT DATA STRUCTURE
# # --------------------------------

# class Appointment(BaseModel):
#     """Extract appointment details from a patient's message."""

#     name: str = Field(
#         description="Patient's first name"
#     )

#     appointment_type: str = Field(
#         description="Requested consultation or clinic service"
#     )

#     date: str = Field(
#         description="Preferred appointment date as stated by patient"
#     )

#     time: str = Field(
#         description="Preferred appointment time as stated by patient"
#     )

#     doctor: str = Field(
#         default="Not specified",
#         description="Preferred doctor, if mentioned"
#     )

# # --------------------------------
# # LANGGRAPH STATE
# # --------------------------------

# class ClinicState(TypedDict, total=False):

#     message: str
#     appointment: dict
#     approved: bool
#     reply: str

# extractor = llm.with_structured_output(Appointment)

# # --------------------------------
# # NODE 1: RECEPTION / SALES
# # --------------------------------

# def reception(state: ClinicState) -> dict:

#     appointment = extractor.invoke(
#         state["message"]
#     )

#     return {
#         "appointment": appointment.model_dump()
#     }

# # --------------------------------
# # NODE 2: OWNER APPROVAL
# # --------------------------------

# def owner_approval(state: ClinicState) -> dict:

#     decision = interrupt({
#         "question": "Approve this appointment?",
#         "appointment": state["appointment"]
#     })

#     approved = (
#         str(decision).strip().lower()
#         in ("yes", "y")
#     )

#     return {
#         "approved": approved
#     }

# # --------------------------------
# # NODE 3: OPERATIONS
# # --------------------------------

# def operations(state: ClinicState) -> dict:

#     appointment = state["appointment"]

#     save_appointment(appointment)

#     return {
#         "reply": (
#             f"Your appointment request is confirmed, "
#             f"{appointment['name']}! "
#             f"Service: {appointment['appointment_type']}. "
#             f"Date: {appointment['date']}. "
#             f"Time: {appointment['time']}. "
#             f"Thank you for choosing Sri Sai Clinic."
#         )
#     }

# # --------------------------------
# # NODE 4: DECLINE
# # --------------------------------

# def decline(state: ClinicState) -> dict:

#     return {
#         "reply": (
#             "Sorry, your appointment request could not "
#             "be approved. Please contact Sri Sai Clinic "
#             "for further assistance."
#         )
#     }

# # --------------------------------
# # CONDITIONAL ROUTING
# # --------------------------------

# def after_approval(state: ClinicState) -> str:

#     if state["approved"]:
#         return "operations"

#     return "decline"

# # --------------------------------
# # BUILD GRAPH
# # --------------------------------

# builder = StateGraph(ClinicState)

# builder.add_node("reception", reception)
# builder.add_node("owner_approval", owner_approval)
# builder.add_node("operations", operations)
# builder.add_node("decline", decline)

# builder.add_edge(START, "reception")

# builder.add_edge(
#     "reception",
#     "owner_approval"
# )

# builder.add_conditional_edges(
#     "owner_approval",
#     after_approval,
#     {
#         "operations": "operations",
#         "decline": "decline"
#     }
# )

# builder.add_edge("operations", END)
# builder.add_edge("decline", END)

# # --------------------------------
# # COMPILE GRAPH
# # --------------------------------

# graph = builder.compile(
#     checkpointer=InMemorySaver()
# )

import logging
from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from agent import (
    sales,
    marketing,
    owner_approval,
    operations,
    decline
)

log = logging.getLogger("team")


# --------------------------------
# TEAM STATE
# --------------------------------

class TeamState(TypedDict, total=False):

    message: str
    history: list
    reply: str

    appointment: dict
    approved: bool

    invoice: str
    post: str

    done: list
    next: str


# --------------------------------
# SUPERVISOR
# --------------------------------

def supervisor(state: TeamState) -> dict:

    done = state.get("done", [])

    # Appointment decision has been completed
    if "approved" in state:
        nxt = "FINISH"

    elif "operations" in done or "decline" in done:
        nxt = "FINISH"

    # Owner marketing request
    elif state["message"].lower().startswith("owner:"):
        if "marketing" in done:
            nxt = "FINISH"
        else:
            nxt = "marketing"

    # Complete appointment waiting for approval
    elif state.get("appointment") and "sales" in done:
        nxt = "operations"

    # Sales already handled an incomplete request
    elif "sales" in done:
        nxt = "FINISH"

    else:
        nxt = "sales"

    log.info("supervisor -> %s", nxt)

    return {"next": nxt}


# --------------------------------
# ROUTING
# --------------------------------

def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:

    return (
        "operations"
        if state["approved"]
        else "decline"
    )


# --------------------------------
# BUILD GRAPH
# --------------------------------

builder = StateGraph(TeamState)

builder.add_node("supervisor", supervisor)
builder.add_node("sales", sales)
builder.add_node("marketing", marketing)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)


# --------------------------------
# GRAPH CONNECTIONS
# --------------------------------

builder.add_edge(START, "supervisor")

builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",
        "FINISH": END
    }
)

builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {
        "operations": "operations",
        "decline": "decline"
    }
)

# Workers report back to supervisor

for name in [
    "sales",
    "marketing",
    "operations",
    "decline"
]:
    builder.add_edge(name, "supervisor")


# --------------------------------
# COMPILE
# --------------------------------

graph = builder.compile(
    checkpointer=InMemorySaver()
)
