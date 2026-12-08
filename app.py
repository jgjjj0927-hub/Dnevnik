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
GRADES_FILE = DATA_DIR / "grades.json"
SICK_FILE = DATA_DIR / "sick.json"

# ============================================================
# ИНИЦИАЛИЗАЦИЯ ДАННЫХ
# ============================================================
def init_data():
    if not USERS_FILE.exists():
        users = {
            "admin": {"password": "admin", "name": "Администратор", "role": "admin", "class": "-"},
            "student": {"password": "123", "name": "Иванов Иван", "role": "student", "class": "9А"},
            "teacher": {"password": "123", "name": "Петрова Мария", "role": "teacher", "class": "-"},
        }
        USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")

    if not GRADES_FILE.exists():
        subjects = ["Математика", "Русский язык", "Литература", "Физика", "Химия", "История", "Английский", "Информатика"]
        grades = {}
        for subj in subjects:
            grades[subj] = []
            for _ in range(random.randint(3, 8)):
                day = (datetime.now() - timedelta(days=random.randint(0, 60))).strftime("%Y-%m-%d")
                grades[subj].append({
                    "date": day,
                    "grade": random.choice([2, 3, 4, 5]),
                    "comment": random.choice(["", "", "", "ДЗ", "Контрольная", "Устный ответ"])
                })
        GRADES_FILE.write_text(json.dumps({"student": grades}, ensure_ascii=False, indent=2), encoding="utf-8")

    if not SICK_FILE.exists():
        SICK_FILE.write_text("[]", encoding="utf-8")

init_data()

def load_users():
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))

def save_users(users):
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")

def load_grades(username):
    data = json.loads(GRADES_FILE.read_text(encoding="utf-8"))
    return data.get(username, {})

def save_grades(username, grades):
    data = json.loads(GRADES_FILE.read_text(encoding="utf-8"))
    data[username] = grades
    GRADES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def calculate_avg(grades):
    all_g = []
    for items in grades.values():
        for g in items:
            all_g.append(g["grade"])
    if not all_g:
        return 0
    return round(sum(all_g) / len(all_g), 2)

# ============================================================
# АВТОРИЗАЦИЯ
# ============================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        users = load_users()
        if username in users and users[username]["password"] == password:
            session["user"] = username
            session["name"] = users[username]["name"]
            session["role"] = users[username]["role"]
            session["class"] = users[username]["class"]
            return redirect(url_for("dashboard"))
        flash("Неверный логин или пароль", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ============================================================
# ГЛАВНАЯ (ДАШБОРД)
# ============================================================
@app.route("/")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    grades = load_grades(session["user"])
    today_grades = []
    
    if session["role"] == "student":
        today = datetime.now().strftime("%Y-%m-%d")
        for subj, items in grades.items():
            for g in items:
                if g["date"] == today:
                    today_grades.append({"subject": subj, **g})

    return render_template(
        "dashboard.html",
        grades=grades,
        today_grades=today_grades,
        avg=calculate_avg(grades),
        role=session["role"],
        name=session["name"],
        class_name=session["class"],
    )

# ============================================================
# ОЦЕНКИ
# ============================================================
@app.route("/grades", methods=["GET", "POST"])
def grades():
    if "user" not in session:
        return redirect(url_for("login"))

    if request.method == "POST" and session["role"] in ("admin", "teacher"):
        subject = request.form.get("subject")
        grade = int(request.form.get("grade"))
        date = request.form.get("date") or datetime.now().strftime("%Y-%m-%d")
        comment = request.form.get("comment", "")

        student_grades = load_grades("student")
        if subject not in student_grades:
            student_grades[subject] = []
        student_grades[subject].append({"date": date, "grade": grade, "comment": comment})
        save_grades("student", student_grades)
        flash(f"Оценка {grade} добавлена по предмету {subject}", "success")
        return redirect(url_for("grades"))

    data = load_grades(session["user"]) if session["role"] == "student" else load_grades("student")
    return render_template(
        "grades.html",
        grades=data,
        avg=calculate_avg(data),
        role=session["role"],
        name=session["name"],
        class_name=session["class"],
    )

@app.route("/grades/delete/<subject>/<int:index>")
def delete_grade(subject, index):
    if "user" not in session or session["role"] not in ("admin", "teacher"):
        return redirect(url_for("login"))

    student_grades = load_grades("student")
    if subject in student_grades and 0 <= index < len(student_grades[subject]):
        student_grades[subject].pop(index)
        save_grades("student", student_grades)
        flash("Оценка удалена", "success")
    return redirect(url_for("grades"))

# ============================================================
# ПРОФИЛЬ
# ============================================================
@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user" not in session:
        return redirect(url_for("login"))

    users = load_users()
    user = users[session["user"]]

    if request.method == "POST":
        new_name = request.form.get("name", "").strip()
        new_password = request.form.get("password", "").strip()
        if new_name:
            user["name"] = new_name
            session["name"] = new_name
        if new_password:
            user["password"] = new_password
        save_users(users)
        flash("Профиль обновлён", "success")
        return redirect(url_for("profile"))

    return render_template("profile.html", user=user, role=session["role"], name=session["name"], class_name=session["class"])

# ============================================================
# СПИСОК БОЛЕВШИХ
# ============================================================
@app.route("/sick", methods=["GET", "POST"])
def sick_list():
    if "user" not in session:
        return redirect(url_for("login"))

    sick = json.loads(SICK_FILE.read_text(encoding="utf-8"))

    if request.method == "POST" and session["role"] in ("admin", "teacher"):
        sick.append({
            "name": request.form.get("name", "").strip(),
            "date_from": request.form.get("date_from", ""),
            "date_to": request.form.get("date_to", ""),
            "reason": request.form.get("reason", ""),
        })
        SICK_FILE.write_text(json.dumps(sick, ensure_ascii=False, indent=2), encoding="utf-8")
        flash("Запись добавлена", "success")
        return redirect(url_for("sick_list"))

    return render_template("sick_list.html", sick=sick, role=session["role"], name=session["name"], class_name=session["class"])

@app.route("/sick/delete/<int:index>")
def delete_sick(index):
    if "user" not in session or session["role"] not in ("admin", "teacher"):
        return redirect(url_for("login"))

    sick = json.loads(SICK_FILE.read_text(encoding="utf-8"))
    if 0 <= index < len(sick):
        sick.pop(index)
        SICK_FILE.write_text(json.dumps(sick, ensure_ascii=False, indent=2), encoding="utf-8")
        flash("Запись удалена", "success")
    return redirect(url_for("sick_list"))

# ============================================================
# ЗАПУСК
# ============================================================
if __name__ == "__main__":
    print("[worm shadow] Запуск электронного дневника на http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
