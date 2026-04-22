"""SMS templates — used only for warm leads (replied to email) for scheduling."""


def scheduling_prompt(contact_name: str, company: str, cal_link: str = "") -> str:
    link_part = f"\n{cal_link}" if cal_link else ""
    return (
        f"Hi {contact_name}, following up from our email — happy to keep it quick. "
        f"Would you have 30 min this week for a call about {company}? "
        f"Book a slot here:{link_part} — or just reply with a time that works."
    )


def confirmation(contact_name: str, time_str: str) -> str:
    return (
        f"Hi {contact_name}, confirmed — looking forward to speaking at {time_str}. "
        f"A calendar invite is on its way. Reply here if anything changes."
    )


def rescheduling(contact_name: str, cal_link: str = "") -> str:
    link_part = f" {cal_link}" if cal_link else ""
    return (
        f"Hi {contact_name}, no problem at all. Pick a new slot whenever works:{link_part}"
    )
