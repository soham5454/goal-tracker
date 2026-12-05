# Goal Tracker

A small Flask app for breaking big goals into tiny tasks, ticking them off,
and watching a progress bar and a GitHub-style activity heatmap fill up.

## Run it on your computer

Linux / macOS:

    git clone https://github.com/soham5454/goal-tracker.git
    cd goal-tracker
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    python app.py

Windows (PowerShell):

    git clone https://github.com/soham5454/goal-tracker.git
    cd goal-tracker
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.

Your goals are saved in instance/tracker.db on your own computer.

## Import a roadmap

Click "Import a roadmap" and paste text in this format:

    # Goal
    ## Sub-goal
    - task
    - another task

To get new changes later, run: git pull
