import time
import requests
from requests.auth import HTTPDigestAuth
import xml.etree.ElementTree as ET
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

# Google Sheets Sozlamalari
SHEET_ID = '1cbs4i6yvVWgSPurvqz4JolXxhtzGm0PZA4OdTkinPvU'
SHEET_NAME = 'Davomat'

scopes = ["https://googleapis.com"]
creds = Credentials.from_service_account_file("credentials.json", scopes=scopes)
client = gspread.authorize(creds)
sheet = client.open_by_key(SHEET_ID).worksheet(SHEET_NAME)

# Hikvision Sozlamalari (Rasmizdagi IP bo'yicha)
HIK_IP = "192.168.1.116"
HIK_USER = "admin"
HIK_PASS = "SizningTurniketParolingiz"  # SHU YERGA TURNIKET LOGIN PAROLINI YOZING!

def get_latest_events():
    url = f"http://{HIK_IP}/ISAPI/AccessControl/AcsEvent?SearchID=1"
    today = datetime.now().strftime("%Y-%m-%dT00:00:00")
    now_str = datetime.now().strftime("%Y-%m-%dT23:59:59")
    
    xml_data = f"""<AcsEventCond version="2.0" xmlns="http://isapi.org">
        <searchID>1</searchID>
        <searchResultPosition>1</searchResultPosition>
        <maxResults>30</maxResults>
        <startTime>{today}</startTime>
        <endTime>{now_str}</endTime>
    </AcsEventCond>"""
    
    headers = {'Content-Type': 'application/xml'}
    try:
        response = requests.post(url, data=xml_data, headers=headers, auth=HTTPDigestAuth(HIK_USER, HIK_PASS), timeout=5)
        if response.status_code == 200:
            return response.text
    except Exception as e:
        print(f"Turniket bilan aloqa yo'q: {e}")
    return None

def parse_and_sync():
    xml_response = get_latest_events()
    if not xml_response: return
    
    try:
        root = ET.fromstring(xml_response)
        records = sheet.get_all_records()
        existing_times = [r.get("Sana va Vaqt") for r in records] if records else []
        
        namespaces = {'ns': 'http://isapi.org'}
        events = root.findall('.//ns:AcsEvent', namespaces)
        
        for event in reversed(events):
            employee_no = event.find('ns:employeeNoString', namespaces)
            name = event.find('ns:name', namespaces)
            event_time = event.find('ns:time', namespaces)
            
            if employee_no is not None and name is not None and event_time is not None:
                emp_id = employee_no.text
                emp_name = name.text
                # Vaqtni formatlash
                raw_time = event_time.text.split('+')[0].replace('T', ' ')
                
                if raw_time not in existing_times:
                    status = "Kirish"  # Hikvision avtomat o'qiydi
                    sheet.append_row([raw_time, emp_name, emp_id, status])
                    print(f"Jadvalga yozildi: {emp_name} - {raw_time}")
    except Exception as e:
        print(f"Xatolik: {e}")

if __name__ == "__main__":
    print("Sinxronizatsiya ishlamoqda...")
    while True:
        parse_and_sync()
        time.sleep(10)
