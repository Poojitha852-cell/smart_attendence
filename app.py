from flask import Flask, render_template, request, redirect, session, Response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
import csv

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")

# Database Configuration (PostgreSQL for Prod, SQLite for Local)
database_url = os.environ.get('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url or 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ------------------ MODELS ------------------

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    roll = db.Column(db.String(20))
    engagement = db.Column(db.Integer, default=5)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer)
    date = db.Column(db.String(20))
    status = db.Column(db.String(10))

# ------------------ HELPER ------------------

def calculate_percentage(student_id):
    total = Attendance.query.filter_by(student_id=student_id).count()
    present = Attendance.query.filter_by(student_id=student_id, status="Present").count()
    if total == 0:
        return 0
    return round((present / total) * 100, 2)

# ------------------ LOGIN ------------------

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == "admin" and password == "admin123":
            session['user'] = username
            return redirect('/')
        else:
            return render_template("login.html", error="Invalid Credentials")

    return render_template("login.html")

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')

# ------------------ DASHBOARD ------------------

@app.route('/')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    students = Student.query.all()
    student_data = []

    for student in students:
        percentage = calculate_percentage(student.id)
        student_data.append({
            "student": student,
            "percentage": percentage
        })

    return render_template("dashboard.html", student_data=student_data)

# ------------------ ADD STUDENT ------------------

@app.route('/add', methods=['GET', 'POST'])
def add_student():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        name = request.form['name']
        roll = request.form['roll']
        engagement = request.form['engagement']

        existing = Student.query.filter_by(roll=roll).first()
        if existing:
            return render_template("add_student.html", error="Student with this roll number already exists!")

        new_student = Student(
            name=name,
            roll=roll,
            engagement=int(engagement)
        )
        db.session.add(new_student)
        db.session.commit()

        return redirect('/')

    return render_template("add_student.html")

# ------------------ MARK ATTENDANCE ------------------

@app.route('/mark/<int:student_id>', methods=['GET', 'POST'])
def mark_attendance(student_id):
    if 'user' not in session:
        return redirect('/login')

    student = Student.query.get_or_404(student_id)

    if request.method == 'POST':
        status = request.form['status']
        today = datetime.now().strftime("%Y-%m-%d")

        new_attendance = Attendance(
            student_id=student_id,
            date=today,
            status=status
        )
        db.session.add(new_attendance)
        db.session.commit()

        return redirect('/')

    return render_template("mark_attendance.html", student=student)

# ------------------ STUDENT ANALYTICS ------------------

@app.route('/student/<int:student_id>')
def student_analytics(student_id):
    if 'user' not in session:
        return redirect('/login')

    student = Student.query.get_or_404(student_id)

    total = Attendance.query.filter_by(student_id=student_id).count()
    present = Attendance.query.filter_by(student_id=student_id, status="Present").count()
    absent = Attendance.query.filter_by(student_id=student_id, status="Absent").count()

    percentage = calculate_percentage(student_id)

    return render_template(
        "student_analytics.html",
        student=student,
        total=total,
        present=present,
        absent=absent,
        percentage=percentage
    )

# ------------------ EXPORT CSV ------------------

@app.route('/export')
def export_csv():
    if 'user' not in session:
        return redirect('/login')

    students = Student.query.all()

    def generate():
        yield "Name,Roll,Attendance %,Engagement\n"
        for student in students:
            percentage = calculate_percentage(student.id)
            yield f'"{student.name}","{student.roll}",{percentage},{student.engagement}\n'

    return Response(
        generate(),
        mimetype='text/csv',
        headers={"Content-Disposition": "attachment;filename=attendance.csv"}
    )

# ------------------ RUN ------------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
