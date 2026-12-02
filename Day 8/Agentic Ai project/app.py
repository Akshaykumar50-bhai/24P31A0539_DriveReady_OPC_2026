
# import uuid
# from langgraph.types import Command
# from graph import graph

# while True:
#     msg = input("\nPatient (or 'quit'): ").strip()

#     if msg.lower() == "quit":
#         break

#     config = {
#         "configurable": {
#             "thread_id": str(uuid.uuid4())
#         }
#     }

#     try:
#         result = graph.invoke({"message": msg}, config)

#         if "__interrupt__" in result:
#             appointment = result["__interrupt__"][0].value["appointment"]

#             print("\n--- APPOINTMENT REQUEST ---")
#             print(f"Patient: {appointment['name']}")
#             print(f"Service: {appointment['appointment_type']}")
#             print(f"Date: {appointment['date']}")
#             print(f"Time: {appointment['time']}")
#             print(f"Doctor: {appointment['doctor']}")

#             answer = input("\nOwner approval (yes/no): ")

#             result = graph.invoke(
#                 Command(resume=answer),
#                 config
#             )

#         print("\nClinic Agent:", result["reply"])

#     except Exception as e:
#         print("\nClinic Agent: Sorry, I couldn't process your request.")
#         print("Please provide your name, appointment type, date and time.")
#         print("(Error:", e, ")")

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


print("\n===================================")
print("       SRI SAI CLINIC AI AGENT")
print("===================================")
print("Doctor: Dr. Ramesh")
print("Speciality: General Physician")
print("Working days: Monday - Saturday")
print("Sunday: Holiday")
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
            print(f"Date: {appointment['date']}")
            print(f"Time: {appointment['time']}")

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

        # Start fresh after a completed booking
        # or a completed owner marketing request.

        done = result.get("done", [])

        if (
            "operations" in done
            or "decline" in done
            or "marketing" in done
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
