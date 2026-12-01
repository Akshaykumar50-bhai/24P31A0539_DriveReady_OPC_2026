# import logging, uuid
# from langgraph.types import Command
# from langgraph.errors import GraphRecursionError

# logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
#                     handlers=[logging.FileHandler("team.log"), logging.StreamHandler()])
# from team import graph

# print("Type a customer message, or start with 'Owner:' for owner requests. 'quit' to stop.")
# while True:
#     msg = input("\n> ").strip()
#     if msg.lower() == "quit":
#         break
#     config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
#     try:
#         result = graph.invoke({"message": msg, "done": []}, config)
#         if "__interrupt__" in result:
#             o = result["__interrupt__"][0].value["order"]
#             print(f"OWNER, approve? {o['name']} · {o['qty']} x {o['item']} · {o['date']} · Rs {o['total']}")
#             result = graph.invoke(Command(resume=input("yes / no: ")), config)
#         print("Bot:", result["reply"])
#     except GraphRecursionError:
#         print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
#     except Exception as e:
#         logging.getLogger("team").exception("error")
#         print("Bot: Sorry, something went wrong. Please try again.")
import uuid
from langgraph.types import Command
from graph import graph

while True:
    msg = input("\nCustomer (or 'quit'): ").strip()
    if msg.lower() == "quit":
        break
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}   # one thread per order
    try:
        result = graph.invoke({"message": msg}, config)
        if "__interrupt__" in result:
            order = result["__interrupt__"][0].value["order"]
            print(f"OWNER, approve? {order['name']} · {order['qty']} x {order['item']} · "
                  f"{order['date']} · eggless={order['eggless']} · Rs {order['total']}")
            answer = input("yes / no: ")
            result = graph.invoke(Command(resume=answer), config)
        print("Bot:", result["reply"])
    except Exception as e:
        print("Bot: Sorry, I couldn't read that order. Please send name, item, quantity and date.")
        print("   (error:", e, ")")