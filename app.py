from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from bson.errors import InvalidId
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

# Local MongoDB default. Set MONGO_URI if your MongoDB uses another address.
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
db = client["CollegeDB"]
students = db["students"]


def mongo_ready():
    """Return True when MongoDB responds to a ping."""
    try:
        client.admin.command("ping")
        return True
    except (ConnectionFailure, ServerSelectionTimeoutError):
        return False


def student_from_form(form):
    """Validate and convert submitted form fields into a MongoDB document."""
    student_id = form.get("student_id", "").strip()
    name = form.get("name", "").strip()
    gender = form.get("gender", "").strip()
    department = form.get("department", "").strip()

    if not all([student_id, name, gender, department]):
        raise ValueError("Please complete all fields.")

    try:
        age = int(form.get("age", ""))
        marks = float(form.get("marks", ""))
    except ValueError:
        raise ValueError("Age must be a whole number and marks must be numeric.")

    if age < 1 or age > 120:
        raise ValueError("Enter a valid age.")
    if marks < 0 or marks > 100:
        raise ValueError("Marks must be between 0 and 100.")

    return {
        "student_id": student_id,
        "name": name,
        "age": age,
        "gender": gender,
        "department": department,
        "marks": marks,
    }


@app.route("/")
def home():
    count = students.count_documents({}) if mongo_ready() else 0
    return render_template("index.html", count=count, connected=mongo_ready())


@app.route("/add", methods=["GET", "POST"])
def add_student():
    if request.method == "POST":
        try:
            document = student_from_form(request.form)
            if students.find_one({"student_id": document["student_id"]}):
                flash("That Student ID already exists.", "error")
            else:
                students.insert_one(document)
                flash("Student added successfully.", "success")
                return redirect(url_for("view_students"))
        except ValueError as error:
            flash(str(error), "error")
        except (ConnectionFailure, ServerSelectionTimeoutError):
            flash("Cannot connect to MongoDB. Check that MongoDB Server is running.", "error")
    return render_template("add_student.html")


@app.route("/students")
def view_students():
    records = list(students.find({}, {"_id": 0}).sort("student_id", 1))
    return render_template("view_students.html", students=records)


@app.route("/search", methods=["GET", "POST"])
def search_student():
    result = None
    searched = False
    if request.method == "POST":
        searched = True
        student_id = request.form.get("student_id", "").strip()
        result = students.find_one({"student_id": student_id}, {"_id": 0})
        if not result:
            flash("No student found with that Student ID.", "error")
    return render_template("search_student.html", student=result, searched=searched)


@app.route("/update", methods=["GET", "POST"])
def update_student():
    student = None
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        if request.form.get("action") == "find":
            student = students.find_one({"student_id": student_id}, {"_id": 0})
            if not student:
                flash("Student not found.", "error")
        else:
            try:
                updated = student_from_form(request.form)
                # Student ID is the lookup key; the requested editable fields are updated.
                result = students.update_one(
                    {"student_id": student_id},
                    {"$set": {
                        "name": updated["name"],
                        "age": updated["age"],
                        "department": updated["department"],
                        "marks": updated["marks"],
                    }}
                )
                if result.matched_count:
                    flash("Student record updated successfully.", "success")
                    return redirect(url_for("view_students"))
                flash("Student not found.", "error")
            except ValueError as error:
                flash(str(error), "error")
            student = students.find_one({"student_id": student_id}, {"_id": 0})
    return render_template("update_student.html", student=student)


@app.route("/delete", methods=["GET", "POST"])
def delete_student():
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        result = students.delete_one({"student_id": student_id})
        if result.deleted_count:
            flash("Student deleted successfully.", "success")
        else:
            flash("No student found with that Student ID.", "error")
        return redirect(url_for("delete_student"))
    return render_template("delete_student.html")


@app.route("/filters")
def filter_students():
    department = request.args.get("department", "").strip()
    filter_type = request.args.get("type", "all")
    query = {}

    if filter_type == "department" and department:
        query = {"department": {"$regex": f"^{department}$", "$options": "i"}}
    elif filter_type == "above75":
        query = {"marks": {"$gt": 75}}
    elif filter_type == "between50and80":
        query = {"marks": {"$gte": 50, "$lte": 80}}
    elif filter_type == "older20":
        query = {"age": {"$gt": 20}}

    records = list(students.find(query, {"_id": 0}).sort("student_id", 1))
    return render_template("filter_students.html", students=records,
                           filter_type=filter_type, department=department)


@app.route("/health")
def health():
    return {"mongodb": "connected" if mongo_ready() else "not connected"}


if __name__ == "__main__":
    print("Starting Student Record Management System...")
    print("MongoDB connection:", "successful" if mongo_ready() else "not available")
    app.run(debug=True)
