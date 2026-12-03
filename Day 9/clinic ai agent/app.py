import logging
import uuid

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler("team.log"),
        logging.StreamHandler()
    ]
)

from graph import graph
from tools import CONSULTATION_FEE, pretty_slot


print("\n===================================")
print("       SRI SAI CLINIC AI AGENT")
print("===================================")
print("Doctor: Dr. Ramesh")
print("Speciality: General Physician")
print("Working days: Monday - Saturday")
print("Sunday: Holiday")
print(f"Consultation fee: Rs. {CONSULTATION_FEE}")
print("Appointments: one patient per 10-minute slot")
print("-----------------------------------")
print("Enter 'quit' to exit.")
print("Use 'Owner:' for owner requests.")
print("-----------------------------------")


# Maintain conversation history
history = []


while True:

    msg = input("\nPatient / Owner: ").strip()

    if msg.lower() == "quit":
        break

    if not msg:
        continue

    history.append({
        "role": "user",
        "content": msg
    })

    # One execution thread per message.
    # Same config is used when resuming approval.
    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4())
        },
        "recursion_limit": 15
    }

    try:

        result = graph.invoke(
            {
                "message": msg,
                "history": history,
                "done": []
            },
            config
        )

        # --------------------------------
        # OWNER APPROVAL
        # --------------------------------

        if "__interrupt__" in result:

            appointment = (
                result["__interrupt__"][0].value["appointment"]
            )

            print("\n========== OWNER APPROVAL ==========")

            print(f"Patient: {appointment['name']}")
            print(f"Doctor: {appointment['doctor']}")
            print(f"Speciality: {appointment['speciality']}")
            print(
                "When: "
                + pretty_slot(appointment["date"], appointment["time"])
            )
            print(f"Fee: Rs. {appointment['fee']}")

            answer = input(
                "\nApprove appointment? (yes/no): "
            ).strip()

            result = graph.invoke(
                Command(resume=answer),
                config
            )

        # --------------------------------
        # BOT RESPONSE
        # --------------------------------

        reply = result.get(
            "reply",
            "Please contact Sri Sai Clinic for assistance."
        )

        print("\nClinic Agent:", reply)

        history.append({
            "role": "assistant",
            "content": reply
        })

        # Start fresh after a completed booking, a declined booking,
        # a cancellation, or a completed owner marketing request.

        done = result.get("done", [])

        if (
            "operations" in done
            or "decline" in done
            or "marketing" in done
            or "cancelled" in done
        ):
            history = []

    except GraphRecursionError:

        print(
            "\nClinic Agent: Sorry, something took "
            "longer than expected. Please try again."
        )

    except Exception:

        logging.getLogger("team").exception(
            "Agent execution error"
        )

        print(
            "\nClinic Agent: Sorry, something went wrong. "
            "Please try again."
        )
