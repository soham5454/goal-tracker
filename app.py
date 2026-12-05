from datetime import datetime, timedelta, timezone
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///tracker.db"
db = SQLAlchemy(app)


def now_ist():
    """Current time in India (UTC+5:30), so 'today' matches your day."""
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=5, minutes=30)


def pct(done, total):
    return round(done / total * 100) if total else 0


class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    sections = db.relationship("Section", backref="goal", order_by="Section.id")
    tasks = db.relationship("Task", backref="goal", order_by="Task.id")

    @property
    def loose_tasks(self):
        return [t for t in self.tasks if t.section_id is None]

    @property
    def done_count(self):
        return sum(1 for t in self.tasks if t.done)

    @property
    def progress(self):
        return pct(self.done_count, len(self.tasks))


class Section(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("goal.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    tasks = db.relationship("Task", backref="section", order_by="Task.id")

    @property
    def done_count(self):
        return sum(1 for t in self.tasks if t.done)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("goal.id"), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey("section.id"))
    title = db.Column(db.String(200), nullable=False)
    done = db.Column(db.Boolean, default=False)
    done_at = db.Column(db.DateTime)


def activity(weeks=36):
    """Data for the heatmap: ticks per day, streaks, and a grid of weeks."""
    today = now_ist().date()
    rows = (
        db.session.query(func.date(Task.done_at), func.count(Task.id))
        .filter(Task.done.is_(True), Task.done_at.isnot(None))
        .group_by(func.date(Task.done_at))
        .all()
    )
    counts = {datetime.strptime(d, "%Y-%m-%d").date(): c for d, c in rows}

    # current streak: today counts if you ticked something, else we start from yesterday
    d = today if counts.get(today) else today - timedelta(days=1)
    streak = 0
    while counts.get(d):
        streak += 1
        d -= timedelta(days=1)

    best = run = 0
    prev = None
    for d in sorted(counts):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d

    week_start = today - timedelta(days=(today.weekday() + 1) % 7)  # Sunday
    start = week_start - timedelta(weeks=weeks - 1)
    cols, last_month, total = [], None, 0
    for w in range(weeks):
        first = start + timedelta(weeks=w)
        label = first.strftime("%b") if first.day <= 7 else ""
        last_month = first.month
        cells = []
        for i in range(7):
            day = first + timedelta(days=i)
            if day > today:
                cells.append(None)
                continue
            c = counts.get(day, 0)
            total += c
            level = 0 if c == 0 else 1 if c <= 2 else 2 if c <= 4 else 3 if c <= 6 else 4
            cells.append({"date": day.strftime("%d %b %Y"), "count": c, "level": level})
        cols.append({"label": label, "cells": cells})
    return {"cols": cols, "streak": streak, "best": best, "today": counts.get(today, 0), "total": total}


def back(goal_id=None, section_id=None, task_id=None):
    """Return to the page with the right goal and sub-goal still open."""
    url = url_for("index", g=goal_id, s=section_id)
    if task_id:
        url += f"#t{task_id}"
    return redirect(url)


@app.route("/")
def index():
    goals = Goal.query.order_by(Goal.id).all()
    return render_template(
        "index.html",
        goals=goals,
        act=activity(),
        open_goal=request.args.get("g", type=int),
        open_sec=request.args.get("s", type=int),
    )


@app.route("/goal", methods=["POST"])
def add_goal():
    title = request.form["title"].strip()
    if title:
        db.session.add(Goal(title=title))
        db.session.commit()
    return redirect(url_for("index"))


@app.route("/goal/<int:goal_id>/section", methods=["POST"])
def add_section(goal_id):
    title = request.form["title"].strip()
    if title:
        db.session.add(Section(goal_id=goal_id, title=title))
        db.session.commit()
    return back(goal_id)


@app.route("/section/<int:section_id>/task", methods=["POST"])
def add_section_task(section_id):
    section = db.get_or_404(Section, section_id)
    title = request.form["title"].strip()
    if title:
        db.session.add(Task(goal_id=section.goal_id, section_id=section.id, title=title))
        db.session.commit()
    return back(section.goal_id, section.id)


@app.route("/task/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    task = db.get_or_404(Task, task_id)
    task.done = not task.done
    task.done_at = now_ist() if task.done else None
    db.session.commit()
    return back(task.goal_id, task.section_id, task.id)


@app.route("/goal/<int:goal_id>/delete", methods=["POST"])
def delete_goal(goal_id):
    goal = db.get_or_404(Goal, goal_id)
    Task.query.filter_by(goal_id=goal.id).delete()
    Section.query.filter_by(goal_id=goal.id).delete()
    db.session.delete(goal)
    db.session.commit()
    return redirect(url_for("index"))


@app.route("/import", methods=["POST"])
def import_roadmap():
    existing = {g.title for g in Goal.query.all()}  # skip goals you already imported
    goal = section = None
    for line in request.form["roadmap"].splitlines():
        line = line.strip()
        if line.startswith("## ") and goal is not None:
            section = Section(title=line[3:].strip(), goal=goal)
            db.session.add(section)
        elif line.startswith("# "):
            title = line[2:].strip()
            section = None
            if title in existing:
                goal = None
                continue
            existing.add(title)
            goal = Goal(title=title)
            db.session.add(goal)
        elif line.startswith("- ") and goal is not None:
            db.session.add(Task(title=line[2:].strip(), goal=goal, section=section))
    db.session.commit()
    return redirect(url_for("index"))


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
