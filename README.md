# IT service desk

A small web app for an IT helpdesk. People report a problem, and the app works out how important it is and by when it has to be solved. Built with Flask and SQLite.

![List of tickets](docs/list.png)

## Run it

Needs Python 3.12 or newer.

```
pip install -r requirements.txt
python demo.py                  # optional, adds a few invented tickets
flask --app desk.web run --port 5050
```

Then open http://127.0.0.1:5050

## The rules

They follow the usual ITSM (IT service management) ideas. The exact hours are only an example and easy to change in `desk/rules.py`.

- **Priority** comes from impact (how many people are affected) and urgency. High and high gives priority 1, low and low gives priority 5.
- **Deadline (SLA)**: priority 1 has to be solved within 4 hours, day or night. The others only count working time, Monday to Friday from 8 to 17. A two hour ticket opened on Friday at 16:00 is due on Monday at 9:00.
- **Waiting**: if the desk needs an answer from the reporter, the clock stops and the deadline moves.
- **Escalation**: a ticket that misses its deadline is marked red once and gets a line in its history.
- **Status**: new, in progress, waiting, resolved, closed. Steps can't be skipped, but a resolved ticket can be reopened.

## The code

- `desk/rules.py`: all of the rules above, without any database or web code
- `desk/database.py`: the SQL
- `desk/web.py` and `desk/templates/`: the pages

The working time calculation is the easiest part to get wrong, so it has the most tests: nights, weekends, and the night when the clocks change. Run them with `pytest`.

## Limits

No login and no emails, so it is for your own computer only. Public holidays count as normal working days, and overdue tickets are only noticed when somebody opens the list.
