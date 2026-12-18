import os
from flask import Flask, render_template, request, redirect, flash
import mysql.connector

app = Flask(__name__)
app.secret_key = "hostel"

def get_db():
    host = os.environ.get("DB_HOST", "localhost")
    config = dict(
        host=host,
        port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "hostel_db"),
    )
    if host != "localhost":
        config["ssl_disabled"] = False
    return mysql.connector.connect(**config)

def run(query, args=(), fetch=False):
    db = get_db()
    cur = db.cursor()
    cur.execute(query, args)
    data = cur.fetchall() if fetch else None
    db.commit()
    cur.close()
    db.close()
    return data

def room_is_full(room_id, exclude=None):
    cap = run("SELECT capacity FROM rooms WHERE room_id=%s", (room_id,), True)[0][0]
    q = "SELECT COUNT(*) FROM residents WHERE room_id=%s"
    args = [room_id]
    if exclude:
        q += " AND resident_id<>%s"
        args.append(exclude)
    return run(q, args, True)[0][0] >= cap

@app.route("/")
def index():
    rooms = run("""SELECT r.room_id, r.room_no, r.floor, r.capacity,
                   COUNT(s.resident_id)
                   FROM rooms r LEFT JOIN residents s ON r.room_id = s.room_id
                   GROUP BY r.room_id, r.room_no, r.floor, r.capacity""", fetch=True)
    residents = run("""SELECT s.resident_id, s.name, s.usn, s.phone, s.room_id
                       FROM residents s""", fetch=True)
    return render_template("index.html", rooms=rooms, residents=residents)

@app.route("/add_room", methods=["POST"])
def add_room():
    try:
        run("INSERT INTO rooms (room_no, floor, capacity) VALUES (%s,%s,%s)",
            (request.form["room_no"], request.form["floor"], request.form["capacity"]))
        flash("Room added")
    except mysql.connector.Error as e:
        flash("Error: " + str(e))
    return redirect("/")

@app.route("/add_resident", methods=["POST"])
def add_resident():
    room_id = request.form["room_id"] or None
    if room_id and room_is_full(room_id):
        flash("That room is full!")
        return redirect("/")
    try:
        run("INSERT INTO residents (name, usn, phone, room_id) VALUES (%s,%s,%s,%s)",
            (request.form["name"], request.form["usn"], request.form["phone"], room_id))
        flash("Resident allocated")
    except mysql.connector.Error as e:
        flash("Error: " + str(e))
    return redirect("/")

@app.route("/update/<int:rid>", methods=["POST"])
def update(rid):
    room_id = request.form["room_id"] or None
    if room_id and room_is_full(room_id, exclude=rid):
        flash("That room is full!")
        return redirect("/")
    try:
        run("UPDATE residents SET name=%s, usn=%s, phone=%s, room_id=%s WHERE resident_id=%s",
            (request.form["name"], request.form["usn"], request.form["phone"], room_id, rid))
        flash("Resident updated")
    except mysql.connector.Error as e:
        flash("Error: " + str(e))
    return redirect("/")

@app.route("/delete/<int:rid>", methods=["POST"])
def delete(rid):
    run("DELETE FROM residents WHERE resident_id=%s", (rid,))
    flash("Resident removed")
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)