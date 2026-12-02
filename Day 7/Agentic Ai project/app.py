
import uuid
from langgraph.types import Command
from graph import graph

while True:
    msg = input("\nPatient (or 'quit'): ").strip()

    if msg.lower() == "quit":
        break

    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4())
        }
    }

    try:
        result = graph.invoke({"message": msg}, config)

        if "__interrupt__" in result:
            appointment = result["__interrupt__"][0].value["appointment"]

            print("\n--- APPOINTMENT REQUEST ---")
            print(f"Patient: {appointment['name']}")
            print(f"Service: {appointment['appointment_type']}")
            print(f"Date: {appointment['date']}")
            print(f"Time: {appointment['time']}")
            print(f"Doctor: {appointment['doctor']}")

            answer = input("\nOwner approval (yes/no): ")

            result = graph.invoke(
                Command(resume=answer),
                config
            )

        print("\nClinic Agent:", result["reply"])

    except Exception as e:
        print("\nClinic Agent: Sorry, I couldn't process your request.")
        print("Please provide your name, appointment type, date and time.")
        print("(Error:", e, ")")