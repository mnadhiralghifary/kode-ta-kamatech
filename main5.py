from fastapi import FastAPI, WebSocket
from typing import List
import json
import mysql.connector
from mysql.connector import Error
from starlette.websockets import WebSocketDisconnect
import asyncio

app = FastAPI()

dashboard_clients: List[WebSocket] = []
raspi_clients: List[WebSocket] = []

# ================= DATABASE CONFIG =================
DB_CONFIG = {
    "host": "localhost",
    "user": "user_kamatech",  # Sesuaikan dengan user MariaDB Anda
    "password": "Kamalogis123!",  # Sesuaikan dengan password MariaDB Anda
    "database": "db_kamatech"
}

def get_db_connection():
    """Create database connection"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"❌ Database connection error: {e}")
        return None

def insert_water_data(data):
    """Insert water quality data to database"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        query = """
        INSERT INTO maindata_kamatech 
        (sample_date, sample_time, site, area, depth, water_flow, ph, tds, turbidity, 
         volt_ph, volt_tds, volt_turbidity, latitude, longitude)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        values = (
            data.get("sample_date"),
            data.get("sample_time"),
            data.get("site"),
            data.get("area"),
            data.get("depth"),
            data.get("water_flow", 1),  # Default: 1 (water flowing)
            data.get("ph"),
            data.get("tds"),
            data.get("turbidity"),
            data.get("volt_ph"),
            data.get("volt_tds"),
            data.get("volt_turbidity"),
            data.get("latitude"),
            data.get("longitude")
        )
        
        cursor.execute(query, values)
        conn.commit()
        print(f"✅ Data saved to database: {data}")
        return True
        
    except Error as e:
        print(f"❌ Database insert error: {e}")
        return False
        
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()


@app.websocket("/ws/dashboard")
async def dashboard_ws(ws: WebSocket):
    await ws.accept()
    dashboard_clients.append(ws)
    print("🔌 Dashboard connected")

    # Create background task for keepalive
    async def keepalive():
        try:
            while True:
                await asyncio.sleep(30)
                if ws in dashboard_clients:
                    try:
                        await ws.send_json({"type": "ping"})
                    except:
                        break
        except:
            pass

    keepalive_task = asyncio.create_task(keepalive())

    try:
        while True:
            data = await ws.receive_text()
            print("📩 Dari Dashboard:", data)

            # Forward ke Raspi
            for raspi in raspi_clients:
                try:
                    await raspi.send_text(data)
                except Exception as e:
                    print(f"⚠️ Error sending to raspi: {e}")
                
    except WebSocketDisconnect:
        print("❌ Dashboard disconnected")
    except Exception as e:
        print(f"❌ Dashboard error: {e}")
    finally:
        keepalive_task.cancel()
        if ws in dashboard_clients:
            dashboard_clients.remove(ws)



@app.websocket("/ws/raspi")
async def raspi_ws(ws: WebSocket):
    await ws.accept()
    raspi_clients.append(ws)
    print("🤖 Raspi connected")

    # Create background task for keepalive
    async def keepalive():
        try:
            while True:
                await asyncio.sleep(30)
                if ws in raspi_clients:
                    try:
                        await ws.send_json({"type": "ping"})
                    except:
                        break
        except:
            pass

    keepalive_task = asyncio.create_task(keepalive())

    try:
        while True:
            data = await ws.receive_text()
            print("📩 Dari Raspi:", data)
            
            # Parse JSON message
            try:
                message = json.loads(data)
                msg_type = message.get("type")
                
                # Handle save to database
                if msg_type == "save_to_db":
                    db_data = message.get("data")
                    success = insert_water_data(db_data)
                    
                    # Send confirmation to dashboard
                    if success:
                        confirmation_msg = json.dumps({
                            "type": "db_save_success",
                            "message": "Data successfully saved to database"
                        })
                        for dashboard in dashboard_clients[:]:
                            try:
                                await dashboard.send_text(confirmation_msg)
                                print("✅ Database save confirmation sent to dashboard")
                            except Exception as e:
                                print(f"⚠️ Error sending confirmation to dashboard: {e}")
                
                # Handle real-time water quality data - forward to dashboard
                elif msg_type == "water_quality":
                    print(f"📊 Water quality data: {message.get('data')}")
                    for dashboard in dashboard_clients[:]:  # Use slice to avoid modification during iteration
                        try:
                            await dashboard.send_text(data)
                        except Exception as e:
                            print(f"⚠️ Error sending to dashboard: {e}")
                
                # Handle real-time GPS data - forward to dashboard
                elif msg_type == "gps_realtime":
                    gps_info = {
                        "lat": message.get("latitude"),
                        "lon": message.get("longitude"),
                        "elev": message.get("elevation")
                    }
                    print(f"🌍 GPS realtime: {gps_info}")
                    for dashboard in dashboard_clients[:]:  # Use slice to avoid modification during iteration
                        try:
                            await dashboard.send_text(data)
                        except Exception as e:
                            print(f"⚠️ Error sending to dashboard: {e}")
                
                # Handle calibration output - forward to dashboard
                elif msg_type == "calibration_output":
                    calib_msg = message.get("message", "")
                    print(f"🔧 Calibration output: {calib_msg}")
                    for dashboard in dashboard_clients[:]:
                        try:
                            await dashboard.send_text(data)
                        except Exception as e:
                            print(f"⚠️ Error sending to dashboard: {e}")
                        
            except json.JSONDecodeError:
                print("⚠️ Invalid JSON from Raspi")
                
    except WebSocketDisconnect:
        print("❌ Raspi disconnected")
    except Exception as e:
        print(f"❌ Raspi error: {e}")
    finally:
        keepalive_task.cancel()
        if ws in raspi_clients:
            raspi_clients.remove(ws)
