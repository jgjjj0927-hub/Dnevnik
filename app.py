import os
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)

app = Flask(__name__)
app.secret_key = "diary-secret-key-2026"

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

USERS_FILE = DATA_DIR / "users.json"
STUDENTS_FILE = DATA_DIR / "students.json"
GRADES_FILE = DATA_DIR / "grades.json"
SICK_FILE = DATA_DIR / "sick.json"

WORK_TYPES = ["Домашняя работа", "Контрольная", "Самостоятельная", "Устный ответ", "Тест", "Проект", "Диктант", "Сочинение"]

# ============================================================
# ИНИЦИАЛИЗАЦИЯ ДАННЫХ
# ============================================================
def init_data():
    if not USERS_FILE.exists():
        users = {
            "admin": {"password": "admin", "name": "Администратор", "role": "admin"},
            "teacher": {"password": "123", "name": "Петрова Мария", "role": "teacher"},
        }
        USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")

    if not STUDENTS_FILE.exists():
        students = [
            {"id": "s1", "name": "Иванов Иван", "class": "9А"},
            {"id": "s2", "name": "Смирнова Анна", "class": "9А"},
            {"id": "s3", "name": "Кузнецов Дмитрий", "class": "9Б"}
        ]
        STUDENTS_FILE.write_text(json.dumps(students, ensure_ascii=False, indent=2), encoding="utf-8")

    if not GRADES_FILE.exists():
        subjects = ["Математика", "Русский язык", "Литература", "Физика", "Химия", "История", "Английский", "Информатика"]
        grades = {"s1": {}, "s2": {}, "s3": {}}
        for sid in grades:
            for subj in subjects:
                grades[sid][subj] = []
                for _ in range(random.randint(2, 5)):
                    day = (datetime.now() - timedelta(days=random.randint(0, 30))).strftime("%Y-%m-%d")
                    grades[sid][subj].append({
                        "id": str(random.randint(10000, 99999)),
                        "date": day,
                        "grade": random.choice([2, 3, 4, 5]),
                        "work_type": random.choice(WORK_TYPES),
                        "comment": ""
                    })
        GRADES_FILE.write_text(json.dumps(grades, ensure_ascii=False, indent=2), encoding="utf-8")

    if not SICK_FILE.exists():
        SICK_FILE.write_text("[]", encoding="utf-8")

init_data()

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

# ============================================================
# АВТОРИЗАЦИЯ
# ============================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        users = load_json(USERS_FILE)
        if username in users and users[username]["password"] == password:
            session["user"] = username
            session["name"] = users[username]["name"]
            session["role"] = users[username]["role"]
            return redirect(url_for("dashboard"))
        flash("Неверный логин или пароль", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ============================================================
# ГЛАВНАЯ (СПИСОК УЧЕНИКОВ)
# ============================================================
@app.route("/")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    students = load_json(STUDENTS_FILE)
    grades = load_json(GRADES_FILE)
    
    # Собираем средний балл для каждого ученика
    for s in students:
        s_grades = grades.get(s["id"], {})
        all_g = [g["grade"] for subj in s_grades.values() for g in subj]
        s["avg"] = round(sum(all_g) / len(all_g), 2) if all_g else 0

    return render_template(
        "dashboard.html",
        students=students,
        role=session["role"],
        name=session["name"],
    )

@app.route("/student/add", methods=["POST"])
def add_student():
    if session.get("role") not in ("admin", "teacher"):
        return redirect(url_for("dashboard"))
    
    name = request.form.get("name", "").strip()
    class_name = request.form.get("class", "").strip()
    if name and class_name:
        students = load_json(STUDENTS_FILE)
        students.append({"id": "s" + str(random.randint(1000, 9999)), "name": name, "class": class_name})
        save_json(STUDENTS_FILE, students)
        
        # Сразу создаем пустой профиль оценок
        grades = load_json(GRADES_FILE)
        grades[students[-1]["id"]] = {}
        save_json(GRADES_FILE, grades)
        flash("Ученик добавлен", "success")
        
    return redirect(url_for("dashboard"))

@app.route("/student/delete/<sid>")
def delete_student(sid):
    if session.get("role") not in ("admin", "teacher"):
        return redirect(url_for("dashboard"))
    
    students = load_json(STUDENTS_FILE)
    students = [s for s in students if s["id"] != sid]
    save_json(STUDENTS_FILE, students)
    
    grades = load_json(GRADES_FILE)
    if sid in grades:
        del grades[sid]
        save_json(GRADES_FILE, grades)
        
    flash("Ученик удален", "success")
    return redirect(url_for("dashboard"))

@app.route("/students/delete_all", methods=["POST"])
def delete_all_students():
    if session.get("role") not in ("admin", "teacher"):
        return redirect(url_for("dashboard"))
    
    save_json(STUDENTS_FILE, [])
    save_json(GRADES_FILE, {})
    flash("Все ученики удалены", "success")
    return redirect(url_for("dashboard"))

# ============================================================
# ОЦЕНКИ УЧЕНИКА
# ============================================================
@app.route("/student/<sid>", methods=["GET", "POST"])
def student_grades(sid):
    if "user" not in session:
        return redirect(url_for("login"))

    students = load_json(STUDENTS_FILE)
    student = next((s for s in students if s["id"] == sid), None)
    if not student:
        return "Ученик не найден", 404

    grades = load_json(GRADES_FILE)
    s_grades = grades.get(sid, {})

    if request.method == "POST" and session["role"] in ("admin", "teacher"):
        subject = request.form.get("subject")
        grade_val = int(request.form.get("grade"))
        date = request.form.get("date") or datetime.now().strftime("%Y-%m-%d")
        work_type = request.form.get("work_type")
        comment = request.form.get("comment", "")

        if subject not in s_grades:
            s_grades[subject] = []
        s_grades[subject].append({
            "id": str(random.randint(10000, 99999)),
            "date": date, "grade": grade_val, "work_type": work_type, "comment": comment
        })
        grades[sid] = s_grades
        save_json(GRADES_FILE, grades)
        flash("Оценка добавлена", "success")
        return redirect(url_for("student_grades", sid=sid))

    # Сбор статистики
    all_g = [g["grade"] for subj in s_grades.values() for g in subj]
    avg = round(sum(all_g) / len(all_g), 2) if all_g else 0

    return render_template(
        "grades.html",
        student=student,
        grades=s_grades,
        avg=avg,
        work_types=WORK_TYPES,
        role=session["role"],
        name=session["name"],
    )

@app.route("/grade/edit/<sid>/<subject>/<gid>", methods=["GET", "POST"])
def edit_grade(sid, subject, gid):
    if "user" not in session or session["role"] not in ("admin", "teacher"):
        return redirect(url_for("login"))

    grades = load_json(GRADES_FILE)
    s_grades = grades.get(sid, {})
    subj_grades = s_grades.get(subject, [])
    grade = next((g for g in subj_grades if g["id"] == gid), None)

    if not grade:
        return "Оценка не найдена", 404

    if request.method == "POST":
        grade["grade"] = int(request.form.get("grade"))
        grade["date"] = request.form.get("date")
        grade["work_type"] = request.form.get("work_type")
        grade["comment"] = request.form.get("comment", "")
        save_json(GRADES_FILE, grades)
        flash("Оценка изменена", "success")
        return redirect(url_for("student_grades", sid=sid))

    students = load_json(STUDENTS_FILE)
    student = next((s for s in students if s["id"] == sid), None)
    return render_template("edit_grade.html", student=student, subject=subject, grade=grade, work_types=WORK_TYPES, role=session["role"], name=session["name"])

@app.route("/grade/delete/<sid>/<subject>/<gid>")
def delete_grade(sid, subject, gid):
    if "user" not in session or session["role"] not in ("admin", "teacher"):
        return redirect(url_for("login"))

    grades = load_json(GRADES_FILE)
    if sid in grades and subject in grades[sid]:
        grades[sid][subject] = [g for g in grades[sid][subject] if g["id"] != gid]
        save_json(GRADES_FILE, grades)
        flash("Оценка удалена", "success")
    return redirect(url_for("student_grades", sid=sid))

# ============================================================
# СПИСОК БОЛЕВШИХ
# ============================================================
@app.route("/sick", methods=["GET", "POST"])
def sick_list():
    if "user" not in session:
        return redirect(url_for("login"))

    sick = load_json(SICK_FILE)

    if request.method == "POST" and session["role"] in ("admin", "teacher"):
        sick.append({
            "name": request.form.get("name", "").strip(),
            "date_from": request.form.get("date_from", ""),
            "date_to": request.form.get("date_to", ""),
            "reason": request.form.get("reason", ""),
        })
        save_json(SICK_FILE, sick)
        flash("Запись добавлена", "success")
        return redirect(url_for("sick_list"))

    return render_template("sick_list.html", sick=sick, role=session["role"], name=session["name"])

@app.route("/sick/delete/<int:index>")
def delete_sick(index):
    if "user" not in session or session["role"] not in ("admin", "teacher"):
        return redirect(url_for("login"))

    sick = load_json(SICK_FILE)
    if 0 <= index < len(sick):
        sick.pop(index)
        save_json(SICK_FILE, sick)
        flash("Запись удалена", "success")
    return redirect(url_for("sick_list"))

if __name__ == "__main__":
    print("[worm shadow] Запуск на http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
