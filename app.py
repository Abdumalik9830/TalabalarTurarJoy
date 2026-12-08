
from flask import Flask, render_template, request, redirect, url_for, flash
from database import get_db_connection, create_tables

app = Flask(__name__)
app.secret_key = "talabalar_turar_joy_secret_key"

# Ma'lumotlar bazasi jadvallarini yaratish
create_tables()


# =========================
# BOSH SAHIFA
# =========================

@app.route("/")
def index():
    conn = get_db_connection()

    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    total_rooms = conn.execute(
        "SELECT COUNT(*) FROM rooms"
    ).fetchone()[0]

    total_capacity = conn.execute(
        "SELECT COALESCE(SUM(capacity), 0) FROM rooms"
    ).fetchone()[0]

    occupied_places = conn.execute(
        "SELECT COALESCE(SUM(occupied), 0) FROM rooms"
    ).fetchone()[0]

    free_places = max(0, total_capacity - occupied_places)

    total_paid = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments"
    ).fetchone()[0]

    conn.close()

    payment_percent = 0
    if total_students > 0:
        payment_percent = round(
            min(100, total_paid / max(total_students, 1)), 1
        )

    return render_template(
        "index.html",
        total_students=total_students,
        total_rooms=total_rooms,
        total_capacity=total_capacity,
        occupied_places=occupied_places,
        free_places=free_places,
        total_paid=total_paid,
        payment_percent=payment_percent
    )


# =========================
# TALABALAR
# =========================

@app.route("/students", methods=["GET", "POST"])
def students():
    conn = get_db_connection()

    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        student_id = request.form["student_id"].strip()
        faculty = request.form["faculty"].strip()
        phone = request.form["phone"].strip()

        try:
            conn.execute("""
                INSERT INTO students
                (full_name, student_id, faculty, phone)
                VALUES (?, ?, ?, ?)
            """, (full_name, student_id, faculty, phone))

            conn.commit()
            flash("Talaba muvaffaqiyatli qo‘shildi!", "success")

        except Exception:
            flash("Xatolik! Bu talaba ID raqami avval kiritilgan bo‘lishi mumkin.", "error")

        conn.close()
        return redirect(url_for("students"))

    students_list = conn.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "students.html",
        students=students_list
    )


@app.route("/students/delete/<int:id>", methods=["POST"])
def delete_student(id):
    conn = get_db_connection()

    allocation = conn.execute(
        "SELECT id FROM allocations WHERE student_id = ?",
        (id,)
    ).fetchone()

    if allocation:
        flash("Bu talabaga xona biriktirilgan. Avval joylashuvni bekor qiling.", "error")
    else:
        conn.execute(
            "DELETE FROM payments WHERE student_id = ?",
            (id,)
        )
        conn.execute(
            "DELETE FROM students WHERE id = ?",
            (id,)
        )
        conn.commit()
        flash("Talaba o‘chirildi!", "success")

    conn.close()
    return redirect(url_for("students"))


@app.route("/students/edit/<int:id>", methods=["GET", "POST"])
def edit_student(id):
    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE id = ?",
        (id,)
    ).fetchone()

    if student is None:
        conn.close()
        flash("Talaba topilmadi!", "error")
        return redirect(url_for("students"))

    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        student_id = request.form["student_id"].strip()
        faculty = request.form["faculty"].strip()
        phone = request.form["phone"].strip()

        try:
            conn.execute("""
                UPDATE students
                SET full_name = ?,
                    student_id = ?,
                    faculty = ?,
                    phone = ?
                WHERE id = ?
            """, (full_name, student_id, faculty, phone, id))

            conn.commit()
            flash("Talaba ma'lumotlari yangilandi!", "success")

        except Exception:
            flash("Xatolik! Talaba ID raqami takrorlangan bo‘lishi mumkin.", "error")

        conn.close()
        return redirect(url_for("students"))

    conn.close()

    return render_template(
        "edit_student.html",
        student=student
    )


# =========================
# XONALAR
# =========================

@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    conn = get_db_connection()

    if request.method == "POST":
        room_number = request.form["room_number"].strip()
        capacity = int(request.form["capacity"])
        monthly_fee = float(request.form["monthly_fee"])

        if capacity <= 0 or monthly_fee < 0:
            flash("Xona sig‘imi musbat, to‘lov esa manfiy bo‘lmasligi kerak!", "error")
        else:
            conn.execute("""
                INSERT INTO rooms
                (room_number, capacity, monthly_fee)
                VALUES (?, ?, ?)
            """, (room_number, capacity, monthly_fee))

            conn.commit()
            flash("Xona muvaffaqiyatli qo‘shildi!", "success")

        conn.close()
        return redirect(url_for("rooms"))

    rooms_list = conn.execute(
        "SELECT * FROM rooms ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "rooms.html",
        rooms=rooms_list
    )


@app.route("/rooms/delete/<int:id>", methods=["POST"])
def delete_room(id):
    conn = get_db_connection()

    room = conn.execute(
        "SELECT * FROM rooms WHERE id = ?",
        (id,)
    ).fetchone()

    if room is None:
        flash("Xona topilmadi!", "error")

    elif room["occupied"] > 0:
        flash("Bu xonada talabalar bor. Xonani o‘chirib bo‘lmaydi!", "error")

    else:
        conn.execute(
            "DELETE FROM rooms WHERE id = ?",
            (id,)
        )
        conn.commit()
        flash("Xona o‘chirildi!", "success")

    conn.close()
    return redirect(url_for("rooms"))


@app.route("/rooms/edit/<int:id>", methods=["GET", "POST"])
def edit_room(id):
    conn = get_db_connection()

    room = conn.execute(
        "SELECT * FROM rooms WHERE id = ?",
        (id,)
    ).fetchone()

    if room is None:
        conn.close()
        flash("Xona topilmadi!", "error")
        return redirect(url_for("rooms"))

    if request.method == "POST":
        room_number = request.form["room_number"].strip()
        capacity = int(request.form["capacity"])
        monthly_fee = float(request.form["monthly_fee"])

        if capacity < room["occupied"] or capacity <= 0 or monthly_fee < 0:
            flash("Sig‘im band joylar sonidan kam bo‘lmasligi kerak!", "error")
        else:
            conn.execute("""
                UPDATE rooms
                SET room_number = ?,
                    capacity = ?,
                    monthly_fee = ?
                WHERE id = ?
            """, (room_number, capacity, monthly_fee, id))

            conn.commit()
            flash("Xona ma'lumotlari yangilandi!", "success")

        conn.close()
        return redirect(url_for("rooms"))

    conn.close()

    return render_template(
        "edit_room.html",
        room=room
    )


# =========================
# JOY TAQSIMLASH
# =========================

@app.route("/allocation", methods=["GET", "POST"])
def allocation():
    conn = get_db_connection()

    if request.method == "POST":
        student_id = request.form["student_id"]
        room_id = request.form["room_id"]
        start_date = request.form["start_date"]

        existing = conn.execute(
            "SELECT id FROM allocations WHERE student_id = ?",
            (student_id,)
        ).fetchone()

        room = conn.execute(
            "SELECT * FROM rooms WHERE id = ?",
            (room_id,)
        ).fetchone()

        if existing:
            flash("Bu talaba allaqachon xonaga joylashtirilgan!", "error")

        elif room is None:
            flash("Tanlangan xona topilmadi!", "error")

        elif room["occupied"] >= room["capacity"]:
            flash("Bu xonada bo‘sh joy qolmagan!", "error")

        else:
            conn.execute("""
                INSERT INTO allocations
                (student_id, room_id, start_date)
                VALUES (?, ?, ?)
            """, (student_id, room_id, start_date))

            conn.execute("""
                UPDATE rooms
                SET occupied = occupied + 1
                WHERE id = ?
            """, (room_id,))

            conn.commit()
            flash("Talaba xonaga muvaffaqiyatli joylashtirildi!", "success")

        conn.close()
        return redirect(url_for("allocation"))

    students_list = conn.execute("""
        SELECT * FROM students
        ORDER BY full_name
    """).fetchall()

    rooms_list = conn.execute("""
        SELECT * FROM rooms
        WHERE occupied < capacity
        ORDER BY room_number
    """).fetchall()

    allocations_list = conn.execute("""
        SELECT
            allocations.id,
            students.full_name,
            students.student_id,
            rooms.room_number,
            allocations.start_date
        FROM allocations
        JOIN students ON allocations.student_id = students.id
        JOIN rooms ON allocations.room_id = rooms.id
        ORDER BY allocations.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "allocation.html",
        students=students_list,
        rooms=rooms_list,
        allocations=allocations_list
    )


# =========================
# TO‘LOVLAR
# =========================

@app.route("/payments", methods=["GET", "POST"])
def payments():
    conn = get_db_connection()

    if request.method == "POST":
        student_id = request.form["student_id"]
        amount = float(request.form["amount"])
        payment_date = request.form["payment_date"]

        if amount <= 0:
            flash("To‘lov summasi musbat bo‘lishi kerak!", "error")
        else:
            conn.execute("""
                INSERT INTO payments
                (student_id, amount, payment_date, status)
                VALUES (?, ?, ?, ?)
            """, (student_id, amount, payment_date, "To‘langan"))

            conn.commit()
            flash("To‘lov muvaffaqiyatli saqlandi!", "success")

        conn.close()
        return redirect(url_for("payments"))

    students_list = conn.execute("""
        SELECT * FROM students
        ORDER BY full_name
    """).fetchall()

    payments_list = conn.execute("""
        SELECT
            payments.id,
            students.full_name,
            payments.amount,
            payments.payment_date,
            payments.status
        FROM payments
        JOIN students ON payments.student_id = students.id
        ORDER BY payments.id DESC
    """).fetchall()

    total_paid = conn.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM payments
    """).fetchone()[0]

    conn.close()

    return render_template(
        "payments.html",
        students=students_list,
        payments=payments_list,
        total_paid=total_paid
    )


# =========================
# HISOBOTLAR
# =========================

@app.route("/reports")
def reports():
    conn = get_db_connection()

    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    total_rooms = conn.execute(
        "SELECT COUNT(*) FROM rooms"
    ).fetchone()[0]

    total_capacity = conn.execute(
        "SELECT COALESCE(SUM(capacity), 0) FROM rooms"
    ).fetchone()[0]

    occupied_places = conn.execute(
        "SELECT COALESCE(SUM(occupied), 0) FROM rooms"
    ).fetchone()[0]

    free_places = max(0, total_capacity - occupied_places)

    total_paid = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments"
    ).fetchone()[0]

    total_payments = conn.execute(
        "SELECT COUNT(*) FROM payments"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "reports.html",
        total_students=total_students,
        total_rooms=total_rooms,
        total_capacity=total_capacity,
        occupied_places=occupied_places,
        free_places=free_places,
        total_paid=total_paid,
        total_payments=total_payments
    )


# =========================
# DASTURNI ISHGA TUSHIRISH
# =========================

if __name__ == "__main__":
    app.run(debug=True)
