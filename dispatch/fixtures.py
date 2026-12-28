"""One service zone. All technicians are qualified for all four windows."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TECHS = {"T1": "Asha", "T2": "Dev", "T3": "Kabir"}
WINDOWS = ("09-11", "11-13", "14-16", "16-18")
# id, mock name, original technician, window, simulated touchtone, subsequent turns
BOOKINGS = [
    ("V01", "Kiran", "T1", "09-11", "7", []),
    ("V02", "Nitin", "T2", "09-11", None, []),
    ("V03", "Riya", "T1", "11-13", "1", ["Actually, I will not be home"]),
    ("V04", "Zoya", "T2", "11-13", "1", ["Come sometime after lunch, maybe"]),
    ("V05", "Ravi", "T1", "16-18", "3", ["Fridge leaking, near City Park, 09-11"]),
    ("V06", "Tara", "T3", "11-13", "1", ["There is a burning smell from the washer"]),
    ("V07", "Isha", "T1", "14-16", "1", ["How much will the repair cost?"]),
    ("V08", "Arun", "T2", "14-16", "Do not call me again", []),
    (
        "V09",
        "Neha",
        "T3",
        "09-11",
        "1",
        ["What is the visit fee?", "फ्रिज ठंडा नहीं हो रहा, पास मेट्रो गेट, सुबह 9 से 11"],
    ),
    ("V10", "Sam", "T2", "16-18", "2", []),
]
# Pre-confirmed standby customers gave explicit consent for the listed windows.
STANDBY = [
    ("W01", "Maya", ["16-18"], "AC leaking", "Mall gate"),
    ("W02", "Noor", ["11-13", "16-18"], "Fan noisy", "Blue tower"),
    ("W03", "Hari", ["11-13"], "Washer stuck", "Post office"),
    ("W04", "Sara", ["09-11"], "Oven cold", "Museum"),
]


def tomorrow():
    return (
        datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
    ).isoformat()
