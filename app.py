import os
import re
import base64
import sqlite3
import requests
from flask import Flask, render_template, request, redirect, jsonify

app = Flask(__name__)

DB = "cars.db"
UPLOAD_FOLDER = "static/uploads"
OCR_API_KEY = "K89893550088957"


# =========================
# NORMALIZE PLATE
# =========================
def normalize_plate(text):
    if not text:
        return None

    text = text.upper()

    text = (
        text.replace("\n", " ")
        .replace("\r", " ")
        .replace("-", "")
        .replace("_", "")
        .replace(".", "")
        .replace(",", "")
    )

    patterns = [
        r"\b[A-Z]\s*\d\s*\d\s*\d\s*\d\s*[A-Z]\s*[A-Z]\b",
        r"\b\d\s*\d\s*[A-Z]\s*[A-Z]\s*[A-Z]\s*\d\s*\d\s*\d\b",
        r"\b\d\s*\d\s*\d\s*\d\s*\d\s*[A-Z]\s*[A-Z]\s*[A-Z]\b",
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)

        if matches:
            plate = matches[0]
            plate = "".join(ch for ch in plate if ch.isalnum())
            return plate

    cleaned = "".join(ch for ch in text if ch.isalnum())

    if len(cleaned) > 10:
        possible = re.findall(r"[A-Z]\d{4}[A-Z]{2}", cleaned)
        if possible:
            return possible[0]

        return cleaned[-8:]

    return cleaned


# =========================
# INIT DATABASE
# =========================
def init_db():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS cars (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plate TEXT UNIQUE,
        brand TEXT,
        model TEXT,
        color TEXT,
        engine TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS fines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plate TEXT,
        description TEXT,
        amount REAL,
        violation_datetime TEXT
    )
    """)

    conn.commit()
    conn.close()


# =========================
# OCR SPACE
# =========================
def ocr_space(image_path):
    url = "https://api.ocr.space/parse/image"

    try:
        with open(image_path, "rb") as f:
            response = requests.post(
                url,
                files={"file": f},
                data={
                    "apikey": OCR_API_KEY,
                    "language": "eng",
                    "OCREngine": 2,
                    "scale": True,
                    "detectOrientation": True,
                    "isOverlayRequired": False,
                    "isTable": False
                }
            )

        data = response.json()

        print("OCR RAW:", data)

        if "ParsedResults" not in data:
            return None

        parsed = data["ParsedResults"]

        if not parsed:
            return None

        text = parsed[0].get("ParsedText", "")

        print("OCR TEXT:", text)

        plate = normalize_plate(text)

        print("FINAL PLATE:", plate)

        return plate

    except Exception as e:
        print("OCR ERROR:", e)
        return None


# =========================
# GET CAR INFO
# =========================
def get_car_info(plate):
    plate = normalize_plate(plate)

    if not plate:
        return {
            "status": "NOT FOUND",
            "plate": "UNKNOWN"
        }

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("SELECT * FROM cars WHERE plate=?", (plate,))
    car = cur.fetchone()

    if not car:
        conn.close()
        return {
            "status": "NOT FOUND",
            "plate": plate
        }

    cur.execute("""
    SELECT description, amount, violation_datetime
    FROM fines
    WHERE plate=?
    ORDER BY violation_datetime DESC
    """, (plate,))

    fines = cur.fetchall()
    conn.close()

    return {
        "status": "FOUND",
        "plate": car[1],
        "brand": car[2],
        "model": car[3],
        "color": car[4],
        "engine": car[5],
        "fines_count": len(fines),
        "total_fines_amount": sum(float(f[1]) for f in fines),
        "has_fines": len(fines) > 0,
        "fines": [
            {
                "description": f[0],
                "amount": f[1],
                "violation_datetime": f[2]
            }
            for f in fines
        ]
    }


# =========================
# HOME
# =========================
@app.route("/")
def home():
    return render_template("home.html")


# =========================
# ADD CAR
# =========================
@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        plate = normalize_plate(request.form.get("plate"))
        brand = request.form.get("brand")
        model = request.form.get("model")
        color = request.form.get("color")
        engine = request.form.get("engine")

        fine_descriptions = request.form.getlist("fine_description")
        fine_amounts = request.form.getlist("fine_amount")
        fine_datetimes = request.form.getlist("fine_datetime")

        conn = sqlite3.connect(DB)
        cur = conn.cursor()

        cur.execute("""
        INSERT OR REPLACE INTO cars
        (plate, brand, model, color, engine)
        VALUES (?, ?, ?, ?, ?)
        """, (plate, brand, model, color, engine))

        cur.execute("DELETE FROM fines WHERE plate=?", (plate,))

        for description, amount, violation_datetime in zip(
            fine_descriptions,
            fine_amounts,
            fine_datetimes
        ):
            if description.strip() and amount.strip() and violation_datetime.strip():
                cur.execute("""
                INSERT INTO fines
                (plate, description, amount, violation_datetime)
                VALUES (?, ?, ?, ?)
                """, (
                    plate,
                    description,
                    float(amount),
                    violation_datetime
                ))

        conn.commit()
        conn.close()

        return redirect("/list")

    return render_template("add.html")


# =========================
# CHECK MANUAL
# =========================
@app.route("/check", methods=["GET", "POST"])
def check():
    result = None

    if request.method == "POST":
        plate = normalize_plate(request.form.get("plate"))
        result = get_car_info(plate)

    return render_template("check.html", result=result)


# =========================
# CHECK API
# =========================
@app.route("/check_api", methods=["POST"])
def check_api():
    data = request.json

    plate = normalize_plate(data.get("plate"))

    result = get_car_info(plate)

    return jsonify(result)


# =========================
# OCR IMAGE FROM WEBSITE
# =========================
@app.route("/check_image", methods=["POST"])
def check_image():
    file = request.files.get("image")

    if not file:
        return render_template("check.html", result={
            "status": "NO IMAGE"
        })

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    path = os.path.join(UPLOAD_FOLDER, "website_plate.jpg")
    file.save(path)

    plate = ocr_space(path)
    result = get_car_info(plate)

    return render_template("check.html", result=result)


# =========================
# OCR IMAGE API FOR MOBILE
# =========================
@app.route("/api/check_image", methods=["POST"])
def api_check_image():
    file = request.files.get("image")

    if not file:
        return jsonify({
            "status": "NO IMAGE"
        })

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    path = os.path.join(UPLOAD_FOLDER, "camera_plate.jpg")
    file.save(path)

    print("IMAGE SAVED:", path)

    plate = ocr_space(path)
    result = get_car_info(plate)

    return jsonify(result)


# =========================
# CAMERA PAGE
# =========================
@app.route("/camera")
def camera():
    return render_template("camera.html")


# =========================
# REALTIME CAMERA FRAME
# =========================
@app.route("/scan_frame", methods=["POST"])
def scan_frame():
    data = request.json.get("image")

    if not data:
        return jsonify({
            "status": "NO IMAGE"
        })

    try:
        header, encoded = data.split(",", 1)

        image_data = base64.b64decode(encoded)

        os.makedirs(UPLOAD_FOLDER, exist_ok=True)

        path = os.path.join(
            UPLOAD_FOLDER,
            "camera_frame.jpg"
        )

        with open(path, "wb") as f:
            f.write(image_data)

        plate = ocr_space(path)

        result = get_car_info(plate)

        return jsonify(result)

    except Exception as e:
        print("SCAN ERROR:", e)

        return jsonify({
            "status": "SCAN ERROR"
        })


# =========================
# LIST CARS WEBSITE
# =========================
@app.route("/list")
def list_cars():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    SELECT * FROM cars
    ORDER BY id DESC
    """)

    cars_raw = cur.fetchall()

    cars = []

    for car in cars_raw:
        plate = car[1]

        cur.execute("""
        SELECT description, amount, violation_datetime
        FROM fines
        WHERE plate=?
        ORDER BY violation_datetime DESC
        """, (plate,))

        fines = cur.fetchall()

        cars.append({
            "id": car[0],
            "plate": car[1],
            "brand": car[2],
            "model": car[3],
            "color": car[4],
            "engine": car[5],
            "fines_count": len(fines),
            "total_fines_amount": sum(float(f[1]) for f in fines),
            "fines": [
                {
                    "description": f[0],
                    "amount": f[1],
                    "violation_datetime": f[2]
                }
                for f in fines
            ]
        })

    conn.close()

    return render_template(
        "list.html",
        cars=cars
    )


# =========================
# API GET CARS
# =========================
@app.route("/api/cars", methods=["GET"])
def api_cars():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    SELECT * FROM cars
    ORDER BY id DESC
    """)

    cars_raw = cur.fetchall()

    cars = []

    for car in cars_raw:
        plate = car[1]

        cur.execute("""
        SELECT description, amount, violation_datetime
        FROM fines
        WHERE plate=?
        ORDER BY violation_datetime DESC
        """, (plate,))

        fines = cur.fetchall()

        cars.append({
            "id": car[0],
            "plate": car[1],
            "brand": car[2],
            "model": car[3],
            "color": car[4],
            "engine": car[5],
            "fines_count": len(fines),
            "total_fines_amount": sum(float(f[1]) for f in fines),
            "fines": [
                {
                    "description": f[0],
                    "amount": f[1],
                    "violation_datetime": f[2]
                }
                for f in fines
            ]
        })

    conn.close()

    return jsonify(cars)


# =========================
# API ADD CAR
# =========================
@app.route("/api/add_car", methods=["POST"])
def api_add_car():
    data = request.json

    plate = normalize_plate(data.get("plate"))

    brand = data.get("brand")
    model = data.get("model")
    color = data.get("color")
    engine = data.get("engine")

    fine_description = data.get("fine_description")
    fine_amount = data.get("fine_amount")
    fine_datetime = data.get("fine_datetime")

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    INSERT OR REPLACE INTO cars
    (plate, brand, model, color, engine)
    VALUES (?, ?, ?, ?, ?)
    """, (
        plate,
        brand,
        model,
        color,
        engine
    ))

    if (
        fine_description
        and fine_amount
        and fine_datetime
    ):
        cur.execute("""
        INSERT INTO fines
        (plate, description, amount, violation_datetime)
        VALUES (?, ?, ?, ?)
        """, (
            plate,
            fine_description,
            float(fine_amount),
            fine_datetime
        ))

    conn.commit()
    conn.close()

    return jsonify({
        "status": "OK"
    })


# =========================
# DELETE CAR WEBSITE
# =========================
@app.route("/delete_car/<plate>")
def delete_car(plate):
    plate = normalize_plate(plate)

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    DELETE FROM cars
    WHERE plate=?
    """, (plate,))

    cur.execute("""
    DELETE FROM fines
    WHERE plate=?
    """, (plate,))

    conn.commit()
    conn.close()

    return redirect("/list")


# =========================
# DELETE CAR API
# =========================
@app.route("/api/delete_car/<plate>", methods=["DELETE"])
def api_delete_car(plate):
    plate = normalize_plate(plate)

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    cur.execute("""
    DELETE FROM cars
    WHERE plate=?
    """, (plate,))

    cur.execute("""
    DELETE FROM fines
    WHERE plate=?
    """, (plate,))

    conn.commit()
    conn.close()

    return jsonify({
        "status": "DELETED"
    })


# =========================
# START
# =========================
if __name__ == "__main__":
    init_db()

    os.makedirs(
        UPLOAD_FOLDER,
        exist_ok=True
    )

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )