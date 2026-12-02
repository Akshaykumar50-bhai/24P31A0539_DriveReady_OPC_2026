# Sri Sai Clinic – Multi-Agent AI System

## 1. Role Cards

**Sales & Support Agent**
- Job: Interact with patients and book appointments.
- Tools: `is_open`, `search_faq`, `clinic_information`.
- Reads: Patient messages and clinic information.
- Writes: Patient details and appointment requests.
- Approval: Sends completed appointments to the owner.
- Never: Invent doctor details, services or medical advice.

**Marketing Agent**
- Job: Create social media posts for Sri Sai Clinic.
- Tools: Groq LLM.
- Reads: Owner's instructions and clinic information.
- Writes: Social media post drafts.
- Approval: Owner reviews posts before publishing.
- Never: Invent medical claims or offers.

**Operations Agent**
- Job: Manage approved appointments.
- Tools: `save_appointment`.
- Reads: Appointment details and owner approval.
- Writes: Confirmed appointments to CSV.
- Approval: Requires owner approval.
- Never: Save unapproved appointments.

## 2. State Contract – TypedDict

```python
class TeamState(TypedDict, total=False):
    message: str       # app.py writes; supervisor reads
    history: list      # app.py writes; sales reads
    reply: str         # workers write; app.py reads
    appointment: dict  # sales writes; supervisor and operations read
    approved: bool     # owner approval writes; routing reads
    invoice: str       # operations writes; app.py reads
    post: str          # marketing writes; app.py reads
    done: list         # workers write; supervisor reads
    next: str          # supervisor writes; router reads
```

## 3. Team – Agents and Supervisor

- **Sales Agent:** Collects patient name, appointment date and time.
- **Marketing Agent:** Creates clinic-related social media posts.
- **Operations Agent:** Saves appointments after owner approval.
- **Supervisor:** Routes requests to the correct agent.
- Only one doctor is available: Dr. Ramesh (General Physician).
- Clinic is open Monday to Saturday; Sunday is a holiday.
- Code rules prevent repeated agent execution and unnecessary routing.
- LangGraph manages the complete workflow.

## 4. Break It on Purpose

- Removed the supervisor's execution rules intentionally.
- Set `recursion_limit` to 6.
- Ran an appointment request to test the workflow.
- Without routing rules, the supervisor may repeatedly select the same agent.
- LangGraph raises `GraphRecursionError` when the recursion limit is reached.
- `team.log` can show repeated supervisor and agent execution.
- **Observation:** This demonstrates why supervisor rules and recursion limits are important.

## 5. Sign-off – Five Test Cases

| Test | Expected result |
|---|---|
| Appointment booking | Collect details and request owner approval. |
| Missing details | Ask for missing patient information. |
| Sunday appointment | Inform patient that Sunday is a holiday. |
| Doctor information | Display Dr. Ramesh, General Physician. |
| Owner marketing request | Generate a social media post draft. |

**Final Checklist:**
- [ ] All five tests executed successfully.
- [ ] Owner approval verified.
- [ ] Appointment CSV verified.
- [ ] `.env` and `team.log` excluded from GitHub.

## Conclusion

Sri Sai Clinic's multi-agent AI system uses LangGraph, Groq and ChromaDB to automate patient interactions, appointment requests and clinic information management with human approval.
## Project Structure

```text
Sri-Sai-Clinic/
│
├── README.md
├── requirements.txt
├── .env
├── .gitignore
│
├── app.py
├── tools.py
├── agent.py
├── graph.py
│
├── data/
│   └── clinic_faq.csv
│
├── chroma_db/
│
└── team.log
```
