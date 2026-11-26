"""
Smart Study Planner — generates optimized study schedules.
Replaced LLM generation with deterministic algorithm.
"""

from datetime import date, timedelta
from typing import List, Dict, Any

WEEKDAYS_FR = [
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"
]
MONTHS_FR = {
    1:"Jan",2:"Fév",3:"Mar",4:"Avr",5:"Mai",6:"Jun",
    7:"Jul",8:"Aoû",9:"Sep",10:"Oct",11:"Nov",12:"Déc"
}

def calc_base(volume: float, td: float, niveau: int) -> float:
    return round(((volume * 1.5) + (td * 2.0)) * ((11 - niveau) / 5.0), 2)

def calc_urgency(exam_str: str, current: date) -> float:
    if not exam_str:
        return 1.0
    diff = (date.fromisoformat(exam_str) - current).days
    if diff > 0:   return round(1 + 1.0 / max(diff, 1), 3)
    if diff == 0:  return 2.0
    return 0.5

def run_algorithm(start_str: str, end_str: str, daily_hours: float, subjects: List[Dict[str, Any]]):
    start = date.fromisoformat(start_str)
    end   = date.fromisoformat(end_str)
    days  = (end - start).days + 1

    scored = []
    for s in subjects:
        base  = calc_base(float(s.get("volume", 0)), float(s.get("td", 0)), int(s.get("niveau", 5)))
        urg   = calc_urgency(s.get("exam_date", ""), start)
        final = round(base * urg, 2)
        scored.append({**s, "base_score": base, "urgency": round(urg, 2), "final_score": final})

    total_score = sum(x["final_score"] for x in scored) or 1
    total_hours = days * daily_hours
    for s in scored:
        s["allocated_hours"] = round(s["final_score"] / total_score * total_hours, 1)

    schedule = []
    cur = start
    while cur <= end:
        active = [s for s in subjects
                  if not s.get("exam_date") or date.fromisoformat(s["exam_date"]) >= cur]
        if active:
            day_scored = []
            for s in active:
                b = calc_base(float(s.get("volume", 0)), float(s.get("td", 0)), int(s.get("niveau", 5)))
                u = calc_urgency(s.get("exam_date", ""), cur)
                day_scored.append({"name": s["name"], "sc": round(b * u, 2)})
            tot = sum(d["sc"] for d in day_scored) or 1
            for d in day_scored:
                h = round(d["sc"] / tot * daily_hours, 2)
                if h > 0:
                    schedule.append({
                        "date":    cur.isoformat(),
                        "weekday": WEEKDAYS_FR[cur.weekday()],
                        "day":     cur.day,
                        "month":   MONTHS_FR[cur.month],
                        "year":    cur.year,
                        "subject": d["name"],
                        "hours":   h,
                        "minutes": int(h * 60)
                    })
        cur += timedelta(days=1)
    return scored, schedule

def build_stats(scored: List[Dict[str, Any]], progress: Dict[str, float]):
    total_alloc = sum(s.get("allocated_hours", 1) for s in scored) or 1
    total_done  = sum(progress.get(s["name"], 0) for s in scored)
    overall_pct = round(min(total_done / total_alloc * 100, 100), 1)

    per_subject = []
    messages = []
    for s in scored:
        alloc = s.get("allocated_hours", 1) or 1
        done  = progress.get(s["name"], 0)
        pct   = round(min(done / alloc * 100, 100), 1)
        per_subject.append({
            "subject": s["name"], 
            "allocated": alloc,
            "done": round(done, 2), 
            "percent": pct,
            "niveau": s.get("niveau", 5), 
            "urgency": s.get("urgency", 1),
            "score": s.get("final_score", 0)
        })
        if done > 0 and pct < 20:
            messages.append({"type":"alert","priority":5,"subject":s["name"],
                "text":f"⚠️ Danger — <b>{s['name']}</b> est à seulement {pct}% ! Reviens sur cette matière d'urgence."})
        elif done > 0 and pct < 50:
            messages.append({"type":"warning","priority":3,"subject":s["name"],
                "text":f"📚 <b>{s['name']}</b> à {pct}% — renforce encore ton effort, tu peux faire mieux !"})
        elif pct >= 90:
            messages.append({"type":"success","priority":2,"subject":s["name"],
                "text":f"🎉 <b>{s['name']}</b> : {pct}% accompli — excellent travail, tu maîtrises cette matière !"})
        elif pct >= 70:
            messages.append({"type":"good","priority":1,"subject":s["name"],
                "text":f"✅ <b>{s['name']}</b> : {pct}% — très bonne progression, continue sur cette lancée !"})

    if total_done == 0:
        messages.insert(0, {"type":"encouragement","priority":6,"subject":"global",
            "text":"🌱 C'est le moment de se lancer ! Saisis tes premières heures de révision dans l'onglet Statistiques."})
    elif overall_pct < 25:
        messages.insert(0, {"type":"encouragement","priority":6,"subject":"global",
            "text":f"💪 {overall_pct}% de l'objectif accompli — chaque heure compte, tu es sur la bonne voie !"})
    elif overall_pct < 55:
        messages.insert(0, {"type":"info","priority":4,"subject":"global",
            "text":f"📈 {overall_pct}% de l'objectif global atteint — bon rythme, maintiens cette cadence !"})
    elif overall_pct < 80:
        messages.insert(0, {"type":"info","priority":4,"subject":"global",
            "text":f"🚀 {overall_pct}% accompli — tu es bien lancé(e), la ligne d'arrivée est en vue !"})
    else:
        messages.insert(0, {"type":"success","priority":6,"subject":"global",
            "text":f"🏆 Remarquable ! {overall_pct}% de l'objectif global — performance de haut niveau !"})

    messages.sort(key=lambda x: -x["priority"])
    return {
        "per_subject": per_subject, 
        "messages": messages,
        "overall_percent": overall_pct,
        "total_allocated": round(total_alloc, 1),
        "total_done": round(total_done, 1),
        "alert_count": sum(1 for m in messages if m["type"] in ("alert","warning"))
    }
