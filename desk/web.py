"""The web pages. Start with: flask --app desk.web run --port 5050"""

import os

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

from desk import rules
from desk.database import Database, NotAllowed, from_text, now

app = Flask(__name__)
app.secret_key = os.urandom(16)  # only used for the short messages after a click
app.config["DATABASE"] = "tickets.db"


def database() -> Database:
    if "database" not in g:
        g.database = Database(app.config["DATABASE"])
    return g.database


@app.teardown_appcontext
def close_database(_error):
    if "database" in g:
        g.database.close()


@app.template_filter("moment")
def moment(text: str) -> str:
    return from_text(text).strftime("%a %d %b, %H:%M")


@app.get("/")
def ticket_list():
    database().escalate_overdue(now())
    in_time, solved = database().solved_in_time()
    return render_template("list.html", tickets=database().all_tickets(), levels=rules.LEVELS,
                           in_time=in_time, solved=solved)


@app.post("/tickets")
def open_ticket():
    form = {name: request.form.get(name, "").strip()
            for name in ("title", "reporter", "impact", "urgency")}
    if not form["title"] or not form["reporter"]:
        flash("Please fill in what is wrong and who reports it.")
        return redirect(url_for("ticket_list"))
    if (form["impact"], form["urgency"]) not in rules.PRIORITY:
        abort(400)
    ticket_id = database().open_ticket(**form, at=now())
    return redirect(url_for("ticket", ticket_id=ticket_id))


@app.get("/tickets/<int:ticket_id>")
def ticket(ticket_id: int):
    found = database().get(ticket_id) or abort(404)
    return render_template("ticket.html", ticket=found, history=database().history(ticket_id),
                           next_status=rules.NEXT_STATUS[found["status"]])


@app.post("/tickets/<int:ticket_id>/status")
def change_status(ticket_id: int):
    database().get(ticket_id) or abort(404)
    try:
        database().change_status(ticket_id, request.form.get("status", ""), now())
    except NotAllowed as error:
        flash(str(error))
    return redirect(url_for("ticket", ticket_id=ticket_id))
