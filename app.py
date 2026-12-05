from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///tracker.db"
db = SQLAlchemy(app)


class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tasks = db.relationship("Task", backref="goal", cascade="all, delete-orphan")

    @property
    def progress(self):
        if not self.tasks:
            return 0
        done = sum(1 for t in self.tasks if t.done)
        return round(done / len(self.tasks) * 100)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("goal.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    done = db.Column(db.Boolean, default=False)
    done_at = db.Column(db.DateTime)


@app.route("/")
def index():
    goals = Goal.query.order_by(Goal.id).all()
    return render_template("index.html", goals=goals)


@app.route("/goal", methods=["POST"])
def add_goal():
    title = request.form["title"].strip()
    if title:
        db.session.add(Goal(title=title))
        db.session.commit()
    return redirect(url_for("index"))


@app.route("/goal/<int:goal_id>/task", methods=["POST"])
def add_task(goal_id):
    title = request.form["title"].strip()
    if title:
        db.session.add(Task(goal_id=goal_id, title=title))
        db.session.commit()
    return redirect(url_for("index"))


@app.route("/task/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    task = db.get_or_404(Task, task_id)
    task.done = not task.done
    task.done_at = datetime.utcnow() if task.done else None
    db.session.commit()
    return redirect(url_for("index"))


@app.route("/goal/<int:goal_id>/delete", methods=["POST"])
def delete_goal(goal_id):
    db.session.delete(db.get_or_404(Goal, goal_id))
    db.session.commit()
    return redirect(url_for("index"))


@app.route("/import", methods=["POST"])
def import_roadmap():
    goal = None
    for line in request.form["roadmap"].splitlines():
        line = line.strip()
        if line.startswith("# "):
            goal = Goal(title=line[2:].strip())
            db.session.add(goal)
        elif line.startswith("- ") and goal is not None:
            goal.tasks.append(Task(title=line[2:].strip()))
    db.session.commit()
    return redirect(url_for("index"))


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
