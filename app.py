from flask import Flask, render_template, jsonify, request
import csv
import io
import urllib.request
from datetime import datetime, date
import json
import os
import re

app = Flask(__name__)

SHEET_URL = "https://docs.google.com/spreadsheets/d/1R88L6XORbD37-nrv1aIqbGLEGdBSnfJWdsFW_v6hqJ8/export?format=csv"
CACHE_FILE = os.path.join(os.path.dirname(__file__), "data_cache.json")
LOCAL_DATA_FILE = os.path.join(os.path.dirname(__file__), "local_data.json")

DAY_NAMES = {
    0: "الاثنين", 1: "الثلاثاء", 2: "الاربعاء",
    3: "الخميس", 4: "الجمعة", 5: "السبت", 6: "الاحد"
}

MONTH_NUM = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4,
    "مايو": 5, "يونيو": 6, "يوليو": 7, "اغسطس": 8,
    "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12
}

MONTH_AR = {v: k for k, v in MONTH_NUM.items()}

def load_local_data():
    if os.path.exists(LOCAL_DATA_FILE):
        with open(LOCAL_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"edits": {}, "notes": {}, "day_names": {}, "custom_days": {}, "deleted": []}

def save_local_data(data):
    with open(LOCAL_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_day_name(year, month, day):
    try:
        d = date(year, month, day)
        return DAY_NAMES[d.weekday()]
    except:
        return ""

def get_days_in_month(year, month):
    import calendar
    return calendar.monthrange(year, month)[1]

def fetch_sheet_data():
    try:
        if os.path.exists(CACHE_FILE):
            cache_age = os.path.getmtime(CACHE_FILE)
            if (datetime.now().timestamp() - cache_age) < 300:
                with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)

        req = urllib.request.Request(SHEET_URL)
        with urllib.request.urlopen(req) as response:
            data = response.read().decode('utf-8')

        reader = csv.reader(io.StringIO(data))
        rows = list(reader)

        result = process_sheet_data(rows)

        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False)

        return result
    except Exception as e:
        print(f"Error: {e}")
        return None

def parse_header_row(header_row):
    months_cols = {}
    for col_idx, cell in enumerate(header_row):
        cell = cell.strip()
        if not cell or cell in ["الاسماء", "Column 1", ""]:
            continue

        match_en = re.match(r'(\d+)-(\w+)', cell)
        if match_en:
            day_num = int(match_en.group(1))
            month_str = match_en.group(2)
            en_to_num = {
                'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4,
                'May': 5, 'Jun': 6, 'Jul': 7, 'Aug': 8,
                'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
            }
            month_num = en_to_num.get(month_str)
            if month_num:
                month_name = MONTH_AR[month_num]
                if month_name not in months_cols:
                    months_cols[month_name] = {}
                months_cols[month_name][col_idx] = day_num
            continue

        for ar_month, m_num in MONTH_NUM.items():
            if ar_month in cell:
                day_match = re.search(r'(\d+)', cell)
                if day_match:
                    day_num = int(day_match.group(1))
                    if ar_month not in months_cols:
                        months_cols[ar_month] = {}
                    months_cols[ar_month][col_idx] = day_num
                break

    return months_cols

def process_sheet_data(rows):
    employees = {}
    all_months = set()
    current_months_cols = None
    DATA_YEAR = 2026

    for row in rows:
        if not row or not row[0]:
            continue

        first_cell = row[0].strip()

        if first_cell in ["الاسماء", "Column 1"]:
            current_months_cols = parse_header_row(row)
            if current_months_cols:
                all_months.update(current_months_cols.keys())
            continue

        if all(cell.strip() == '' for cell in row):
            current_months_cols = None
            continue

        employee_name = first_cell
        if employee_name not in employees:
            employees[employee_name] = {}

        if current_months_cols:
            for month_name, cols in current_months_cols.items():
                if month_name not in employees[employee_name]:
                    employees[employee_name][month_name] = {}

                m_num = MONTH_NUM[month_name]

                for col_idx, day_num in cols.items():
                    if col_idx < len(row):
                        cell_value = row[col_idx].strip()
                        day_name = get_day_name(DATA_YEAR, m_num, day_num)

                        employees[employee_name][month_name][str(day_num)] = {
                            "day": day_num,
                            "day_name": day_name,
                            "date": f"{day_num} {month_name}",
                            "full_date": f"{day_name} {day_num} {month_name}",
                            "status": cell_value if cell_value else "-"
                        }

    months_order = ["يناير", "فبراير", "مارس", "ابريل", "مايو", "يونيو", "يوليو",
                    "اغسطس", "سبتمبر", "اكتوبر", "نوفمبر", "ديسمبر"]
    sorted_months = sorted(all_months, key=lambda m: months_order.index(m) if m in months_order else 99)
    sorted_months = [m for m in sorted_months if MONTH_NUM.get(m, 0) >= 3]

    return {
        "employees": employees,
        "months": sorted_months,
        "total_employees": len(employees),
        "last_updated": datetime.now().isoformat()
    }

cached_data = None

def get_data():
    global cached_data
    if cached_data is None:
        cached_data = fetch_sheet_data()
    return cached_data

def get_current_month():
    now = datetime.now()
    return MONTH_AR.get(now.month, "مارس")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data')
def api_data():
    data = get_data()
    local = load_local_data()
    current_month = get_current_month()
    DATA_YEAR = 2026

    if data:
        all_months = []
        months_order = ["مارس", "ابريل", "مايو", "يونيو", "يوليو",
                       "اغسطس", "سبتمبر", "اكتوبر", "نوفمبر", "ديسمبر"]

        for m_name in months_order:
            m_num = MONTH_NUM.get(m_name, 0)
            if m_num >= 3:
                all_months.append(m_name)

        data["months"] = all_months

        deleted_set = set(local.get("deleted", []))

        for emp_name, months in data["employees"].items():
            for month_name in all_months:
                if month_name not in months:
                    months[month_name] = {}

                m_num = MONTH_NUM[month_name]
                days_in_month = get_days_in_month(DATA_YEAR, m_num)

                for day_num in range(1, days_in_month + 1):
                    day_str = str(day_num)
                    del_key = f"{emp_name}_{month_name}_{day_num}"

                    if day_str not in months[month_name]:
                        day_name = get_day_name(DATA_YEAR, m_num, day_num)
                        months[month_name][day_str] = {
                            "day": day_num,
                            "day_name": day_name,
                            "date": f"{day_num} {month_name}",
                            "full_date": f"{day_name} {day_num} {month_name}",
                            "status": "-"
                        }

                    if del_key in deleted_set:
                        months[month_name][day_str]["status"] = "-"
                        months[month_name][day_str]["note"] = ""
                        continue

                    edit_key = f"{emp_name}_{month_name}_{day_num}"
                    
                    if edit_key in local.get("day_names", {}):
                        months[month_name][day_str]["day_name"] = local["day_names"][edit_key]
                    
                    if edit_key in local.get("edits", {}):
                        months[month_name][day_str]["status"] = local["edits"][edit_key]

                    if edit_key in local.get("notes", {}):
                        months[month_name][day_str]["note"] = local["notes"][edit_key]
                    else:
                        months[month_name][day_str]["note"] = ""

            for month_name in all_months:
                if month_name not in months:
                    months[month_name] = {}
                m_num = MONTH_NUM[month_name]
                days_in_month = get_days_in_month(DATA_YEAR, m_num)
                custom_key = f"{emp_name}_{month_name}_custom"
                if custom_key in local.get("custom_days", {}):
                    for day_num in local["custom_days"][custom_key]:
                        day_str = str(day_num)
                        if day_num <= days_in_month:
                            edit_key = f"{emp_name}_{month_name}_{day_num}"
                            note = local.get("notes", {}).get(edit_key, "")
                            status = local.get("edits", {}).get(edit_key, "-")
                            day_name = local.get("day_names", {}).get(edit_key, get_day_name(DATA_YEAR, m_num, day_num))
                            months[month_name][day_str] = {
                                "day": day_num,
                                "day_name": day_name,
                                "date": f"{day_num} {month_name}",
                                "full_date": f"{day_name} {day_num} {month_name}",
                                "status": status,
                                "note": note,
                                "custom": True
                            }

        data["current_month"] = current_month
        return jsonify(data)
    return jsonify({"error": "Failed to fetch data"}), 500

@app.route('/api/refresh')
def api_refresh():
    global cached_data
    cached_data = None
    data = get_data()
    if data:
        return jsonify({"status": "refreshed", "total_employees": data["total_employees"]})
    return jsonify({"error": "Failed to refresh"}), 500

@app.route('/api/edit', methods=['POST'])
def api_edit():
    req = request.get_json()
    emp_name = req.get('employee')
    month_name = req.get('month')
    day_num = req.get('day')
    day_name = req.get('day_name')
    status = req.get('status')
    note = req.get('note')

    if not all([emp_name, month_name, day_num is not None]):
        return jsonify({"error": "Missing parameters"}), 400

    local = load_local_data()
    key = f"{emp_name}_{month_name}_{day_num}"

    if day_name is not None:
        if "day_names" not in local:
            local["day_names"] = {}
        local["day_names"][key] = day_name

    if status is not None:
        if "edits" not in local:
            local["edits"] = {}
        if status.strip():
            local["edits"][key] = status.strip()
        else:
            local["edits"].pop(key, None)

    if note is not None:
        if "notes" not in local:
            local["notes"] = {}
        if note.strip():
            local["notes"][key] = note.strip()
        else:
            local["notes"].pop(key, None)

    if "deleted" in local:
        if key in local["deleted"]:
            local["deleted"].remove(key)

    save_local_data(local)
    return jsonify({"status": "saved"})

@app.route('/api/add-day', methods=['POST'])
def api_add_day():
    req = request.get_json()
    emp_name = req.get('employee')
    month_name = req.get('month')
    day_num = req.get('day')
    day_name = req.get('day_name', '')
    status = req.get('status', '-')
    note = req.get('note', '')

    if not all([emp_name, month_name, day_num]):
        return jsonify({"error": "Missing parameters"}), 400

    local = load_local_data()
    key = f"{emp_name}_{month_name}_{day_num}"

    if "edits" not in local:
        local["edits"] = {}
    if "notes" not in local:
        local["notes"] = {}
    if "day_names" not in local:
        local["day_names"] = {}
    if "custom_days" not in local:
        local["custom_days"] = {}
    if "deleted" not in local:
        local["deleted"] = []

    local["edits"][key] = status
    if note:
        local["notes"][key] = note
    if day_name:
        local["day_names"][key] = day_name

    custom_key = f"{emp_name}_{month_name}_custom"
    if custom_key not in local["custom_days"]:
        local["custom_days"][custom_key] = []
    if day_num not in local["custom_days"][custom_key]:
        local["custom_days"][custom_key].append(day_num)

    if key in local["deleted"]:
        local["deleted"].remove(key)

    save_local_data(local)
    return jsonify({"status": "added"})

@app.route('/api/delete-day', methods=['POST'])
def api_delete_day():
    req = request.get_json()
    emp_name = req.get('employee')
    month_name = req.get('month')
    day_num = req.get('day')

    if not all([emp_name, month_name, day_num is not None]):
        return jsonify({"error": "Missing parameters"}), 400

    local = load_local_data()
    key = f"{emp_name}_{month_name}_{day_num}"

    if "deleted" not in local:
        local["deleted"] = []
    if "edits" not in local:
        local["edits"] = {}
    if "notes" not in local:
        local["notes"] = {}
    if "day_names" not in local:
        local["day_names"] = {}

    if key not in local["deleted"]:
        local["deleted"].append(key)

    local["edits"].pop(key, None)
    local["notes"].pop(key, None)
    local["day_names"].pop(key, None)

    custom_key = f"{emp_name}_{month_name}_custom"
    if "custom_days" in local and custom_key in local["custom_days"]:
        if day_num in local["custom_days"][custom_key]:
            local["custom_days"][custom_key].remove(day_num)

    save_local_data(local)
    return jsonify({"status": "deleted"})

@app.route('/api/bulk-edit', methods=['POST'])
def api_bulk_edit():
    req = request.get_json()
    emp_name = req.get('employee')
    month_name = req.get('month')
    edits = req.get('edits', {})

    if not emp_name or not month_name:
        return jsonify({"error": "Missing parameters"}), 400

    local = load_local_data()

    for day_num, data in edits.items():
        key = f"{emp_name}_{month_name}_{day_num}"

        if "status" in data:
            if "edits" not in local:
                local["edits"] = {}
            if data["status"].strip():
                local["edits"][key] = data["status"].strip()
            else:
                local["edits"].pop(key, None)

        if "note" in data:
            if "notes" not in local:
                local["notes"] = {}
            if data["note"].strip():
                local["notes"][key] = data["note"].strip()
            else:
                local["notes"].pop(key, None)

        if "deleted" in local and key in local["deleted"]:
            local["deleted"].remove(key)

    save_local_data(local)
    return jsonify({"status": "saved"})

@app.route('/api/employee/<name>')
def api_employee(name):
    data = get_data()
    local = load_local_data()

    if data and name in data["employees"]:
        emp_data = {"name": name, "months": data["employees"][name]}

        for month_name, days in emp_data["months"].items():
            for day_key, day in days.items():
                key = f"{name}_{month_name}_{day['day']}"
                if key in local.get("day_names", {}):
                    day["day_name"] = local["day_names"][key]
                if key in local.get("edits", {}):
                    day["status"] = local["edits"][key]
                if key in local.get("notes", {}):
                    day["note"] = local["notes"][key]
                else:
                    day["note"] = ""

        return jsonify(emp_data)
    return jsonify({"error": "Employee not found"}), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
