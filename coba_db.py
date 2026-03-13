import mysql.connector

conn = mysql.connector.connect(
    host="localhost",
    user="user_kamatech",
    password="passwordkuat123",
    database="db_kamatech"
)

cursor = conn.cursor()

query = """
INSERT INTO maindata_kamatech
(sample_date, sample_time, site, area, depth, ph, tds, turbidity, latitude, longitude, elevation)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
"""

values = (
    "2026-02-04",
    "21:45:00",
    "Test Site",
    2,
    1.0,
    7.0,
    400,
    10.0,
    -6.21,
    106.82,
    12
)

cursor.execute(query, values)
conn.commit()

print("✅ INSERT OK")

cursor.close()
conn.close()
