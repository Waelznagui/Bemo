from robot_assistant.planner.planner import run_algorithm
from datetime import date

subjects = [
    {"name": "Math", "volume": 10, "td": 4, "niveau": 5, "exam_date": None}
]

try:
    scored, schedule = run_algorithm(
        start_str="2026-05-29",
        end_str="2026-06-05",
        daily_hours=6.0,
        subjects=subjects
    )
    print("Success!")
    print(schedule)
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
