# Sri Sai Clinic AI Agent

An AI receptionist for **Sri Sai Clinic** that books and cancels doctor appointments, answers questions about the doctor and clinic, and sends every booking to the clinic owner for approval. It never gives medical advice.

Built with a multi-agent workflow using LangGraph and LangChain, with Groq as the LLM provider.

## Clinic details

| Item | Value |
|------|-------|
| Doctor | Dr. Ramesh (only doctor) |
| Speciality | General Physician |
| Working days | Monday to Saturday, 9 AM to 8 PM |
| Holiday | Sunday |
| Consultation fee | Rs. 300 per appointment |
| Appointment slots | One appointment per 10-minute slot |

## Features

- **Appointment booking:** collects the patient's name, date and time, one question at a time.
- **10-minute slots:** appointments start on a 10-minute mark (10:00, 10:10, 10:20, ...). A slot can only be booked once. It is checked when the patient asks and checked again when the owner approves, so double booking cannot happen.
- **Smart validation:** rejects Sundays, past dates and times, times outside clinic hours, and taken slots, and suggests free times instead.
- **Owner approval:** every booking request pauses for the owner to approve or decline (human-in-the-loop).
- **Booking ID and fee:** each confirmed booking gets an ID such as `SSC0001`, and the confirmation shows the Rs. 300 fee.
- **Cancellation:** patients cancel using their name plus the booking ID (or the appointment date and time). The slot becomes free again.
- **Doctor and clinic FAQs:** answers questions about Dr. Ramesh, timings, fees, slots and cancellation from a ChromaDB knowledge base.
- **No medical advice:** declines diagnosis, medicines and symptom advice, and directs patients to consult Dr. Ramesh. For emergencies it tells them to contact emergency services.
- **Marketing helper:** the owner can ask for short social media post drafts by starting a message with `Owner:`.

## How it works

```mermaid
flowchart TD
    START --> supervisor
    supervisor -->|patient message| sales
    supervisor -->|"Owner:" message| marketing
    supervisor -->|complete booking| owner_approval
    supervisor -->|finished| END
    sales --> supervisor
    marketing --> supervisor
    owner_approval -->|approved| operations
    owner_approval -->|declined| decline
    operations --> supervisor
    decline --> supervisor
```

- **supervisor:** decides which worker runs next.
- **sales:** the receptionist agent. It uses tools to check slots and clinic info, and handles cancellation.
- **marketing:** drafts social media posts for the owner.
- **owner_approval:** pauses the workflow until the owner answers yes or no.
- **operations:** saves the appointment to CSV and creates the confirmation.
- **decline:** informs the patient that the request was not approved.

## Project structure

```
.
├── app.py       # Command-line chat interface and owner approval prompt
├── graph.py     # LangGraph workflow (supervisor, routing, state)
├── agent.py     # Sales, marketing, owner approval, operations and decline nodes
├── tools.py     # Clinic data, FAQs, slot validation, CSV storage and agent tools
└── data/        # Created at runtime (appointments.csv and the ChromaDB store)
```

## Tech stack

- Python
- [LangGraph](https://github.com/langchain-ai/langgraph) and [LangChain](https://github.com/langchain-ai/langchain)
- [Groq](https://groq.com/) (`openai/gpt-oss-120b`) through `langchain-groq`
- [ChromaDB](https://www.trychroma.com/) for the FAQ knowledge base
- Pydantic for structured extraction
- python-dotenv for configuration

## Setup

1. **Clone the repository**

   ```bash
   git clone <your-repo-url>
   cd <your-repo-folder>
   ```

2. **Install dependencies**

   ```bash
   pip install langchain langgraph langchain-groq chromadb python-dotenv pydantic
   ```

3. **Add your Groq API key.** Create a `.env` file in the project folder:

   ```
   GROQ_API_KEY=your_api_key_here
   ```

4. **Run the agent**

   ```bash
   python app.py
   ```

## Usage

Type as the patient. When a booking request is complete, the console shows an **OWNER APPROVAL** screen where you answer `yes` or `no`.

Example:

```
Patient / Owner: I want to book an appointment
Clinic Agent: Sure! May I have your name, please?
Patient / Owner: Ravi
Clinic Agent: Thank you, Ravi. Which date would you like?
...
========== OWNER APPROVAL ==========
Approve appointment? (yes/no): yes

Clinic Agent: Your appointment is confirmed, Ravi!
Booking ID: SSC0001 ...
```

To cancel, say you want to cancel and give your name and booking ID.

To generate a social media post as the owner:

```
Patient / Owner: Owner: write a post about our clinic timings
```

Type `quit` to exit.

## Configuration

Change these in `tools.py`:

| Setting | Variable |
|---------|----------|
| Consultation fee | `CONSULTATION_FEE` |
| Slot length | `SLOT_MINUTES` |
| Opening and closing time | `OPEN_TIME`, `CLOSE_TIME` |
| Working days | `HOURS` |
| Doctor details | `DOCTOR_NAME`, `DOCTOR_SPECIALITY` |
| FAQ answers | `FAQS` |

## Data storage

Appointments are saved to `data/appointments.csv` with these columns: `booking_id`, `name`, `date`, `time`, `doctor`, `speciality`, `fee`, `status` (`CONFIRMED` or `CANCELLED`). If a CSV from an older version is found, it is backed up and a new file is created.

## Recommended `.gitignore`

```
.env
data/
team.log
__pycache__/
```

## Disclaimer

This agent only handles appointment booking and clinic information. It does not provide medical advice, diagnosis or prescriptions.
