from flask import Flask, render_template, request, redirect, session
import csv
import time
import pickle
import os

app = Flask(__name__)
app.secret_key = "complaint_secret"

ADMIN_USERNAME = "hod"
ADMIN_PASSWORD = "admin123"

# ---------------- LOAD COMPLAINTS ----------------
complaints = []
if os.path.exists("data/complaints.csv"):
    with open("data/complaints.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            complaints.append({
                "id": row["id"],
                "year": row["year"],
                "branch": row["branch"],
                "section": row["section"],
                "text": row["text"],
                "priority": row["priority"],
                "status": row["status"],
                "created_time": float(row["created_time"])
            })

# ---------------- LOAD FEEDBACKS ----------------
feedbacks = []
if os.path.exists("data/feedbacks.csv"):
    with open("data/feedbacks.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            feedbacks.append(row)

# ---------------- LOAD MODEL ----------------
MODEL_PATH = "model/model.pkl"
with open(MODEL_PATH, "rb") as f:
    model, vectorizer = pickle.load(f)

# ---------------- WELCOME PAGE ----------------
@app.route("/", methods=["GET"])
def welcome():
    return render_template("home.html")

@app.route("/select", methods=["POST"])
def select_branch_section():
    session["year"] = request.form["year"]
    session["branch"] = request.form["branch"]
    session["section"] = request.form["section"]
    return render_template(
        "dashboard.html",
        year=session["year"],
        branch=session["branch"],
        section=session["section"]
    )

# ---------------- FILE COMPLAINT ----------------
@app.route("/file", methods=["GET", "POST"])
def file_complaint():
    priority = None
    status = None
    message = None
    complaint_id = None

    if request.method == "POST":
        complaint = request.form["complaint"]
        complaint_lower = complaint.lower()

        # ML Prediction
        vec = vectorizer.transform([complaint])
        prediction = model.predict(vec)[0]

        # Override with rule-based critical words
        if any(word in complaint_lower for word in ["abuse", "harassment", "violence"]):
            priority = "High"
        elif any(word in complaint_lower for word in ["syllabus", "exam", "faculty", "results"]):
            priority = "Medium"
        elif any(word in complaint_lower for word in ["lost", "pencil", "pen", "book"]):
            priority = "Low"
        else:
            priority = prediction

        status_map = {
            "High": "🚨 Assigned to authorities | ETA: 1 Day",
            "Medium": "⏳ Under Review | ETA: 3 Days",
            "Low": "📌 Logged | ETA: 5 Days"
        }
        status = status_map[priority]
        complaint_id = str(len(complaints) + 1001)

        # Save complaint in memory and CSV
        complaints.append({
            "id": complaint_id,
            "year": session.get("year"),
            "branch": session.get("branch"),
            "section": session.get("section"),
            "priority": priority,
            "status": status,
            "text": complaint,
            "created_time": time.time()
        })
        with open("data/complaints.csv", "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                complaint_id,
                session.get("year"),
                session.get("branch"),
                session.get("section"),
                complaint,
                priority,
                status,
                time.time()
            ])
        message = "✅ Your complaint has been registered!"

    return render_template(
        "index.html",
        priority=priority,
        message=message,
        status=status,
        complaint_id=complaint_id
    )

# ---------------- TRACK COMPLAINT ----------------
@app.route("/track", methods=["GET", "POST"])
def track_complaint():
    complaint = None
    error = None
    progress = 0

    if request.method == "POST":
        cid = request.form["cid"]
        for c in complaints:
            if c["id"] == cid and c["branch"] == session.get("branch") and c["section"] == session.get("section"):
                time_passed = time.time() - c["created_time"]
                if c["priority"] == "High" and time_passed > 86400:
                    c["status"] = "✅ Solved"
                elif c["priority"] == "Medium" and time_passed > 259200:
                    c["status"] = "✅ Solved"
                elif c["priority"] == "Low" and time_passed > 432000:
                    c["status"] = "✅ Solved"

                complaint = c
                if "Assigned" in c["status"]:
                    progress = 33
                elif "Under Review" in c["status"]:
                    progress = 66
                elif "Solved" in c["status"]:
                    progress = 100
                break

        if complaint is None:
            error = "❌ Complaint ID not found"

    return render_template("track.html", complaint=complaint, error=error, progress=progress)

# ---------------- SOLVED COMPLAINTS ----------------
@app.route("/solved")
def solved_complaints():
    solved = [c for c in complaints if "Solved" in c["status"]]
    return render_template("solved.html", solved=solved)

# ---------------- FEEDBACK ----------------
@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    message = None
    if request.method == "POST":
        cid = request.form["cid"]
        rating = request.form["rating"]
        comment = request.form["comment"]
        found = any(c["id"] == cid for c in complaints)
        if not found:
            message = "❌ Invalid Complaint ID"
        else:
            with open("data/feedbacks.csv", "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([cid, rating, comment, time.ctime()])
            message = "✅ Thank you for your feedback!"
    return render_template("feedback.html", message=message)

# ---------------- ADMIN LOGIN ----------------
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        if request.form["username"] == ADMIN_USERNAME and request.form["password"] == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/admin/dashboard")
        else:
            error = "❌ Invalid credentials"
    return render_template("admin_login.html", error=error)

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"):
        return redirect("/admin")
    return render_template("admin_dashboard.html", complaints=complaints)

# ---------------- ADMIN CHARTS ----------------
@app.route("/admin/charts")
def charts():
    if not session.get("admin"):
        return redirect("/admin")
    branch_count = {}
    year_count = {}
    for c in complaints:
        branch_count[c["branch"]] = branch_count.get(c["branch"], 0) + 1
        year_count[c["year"]] = year_count.get(c["year"], 0) + 1
    return render_template(
        "charts.html",
        branch_labels=list(branch_count.keys()),
        branch_values=list(branch_count.values()),
        year_labels=list(year_count.keys()),
        year_values=list(year_count.values())
    )

import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
