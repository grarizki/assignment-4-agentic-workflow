"""
ICS Meal Plan Calendar Generator

Produces meal_plan.ics with one event per meal (breakfast/lunch/dinner)
for easy import into Google Calendar, Apple Calendar, Outlook, etc.
"""

import os
from datetime import datetime, timedelta, date

from icalendar import Calendar, Event


def generate_ics(meal_plan: dict, artifact_dir: str) -> str:
    """
    Generate an ICS calendar file from the meal plan.

    Meals are scheduled starting from next Monday.
    Returns the path to the generated .ics file.
    """
    cal = Calendar()
    cal.add("prodid", "-//Smart Grocery Optimizer//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("x-wr-calname", "Weekly Meal Plan")
    cal.add("x-wr-timezone", "UTC")

    # Start from next Monday
    today = date.today()
    days_until_monday = (7 - today.weekday()) % 7 or 7
    start_date = today + timedelta(days=days_until_monday)

    meal_times = {
        "Breakfast": (7, 30),
        "Lunch":     (12, 0),
        "Dinner":    (18, 30),
    }
    meal_duration = {
        "Breakfast": 30,
        "Lunch":     45,
        "Dinner":    60,
    }

    for day_offset, day_data in enumerate(meal_plan.get("days", [])):
        event_date = start_date + timedelta(days=day_offset)

        for meal in day_data.get("meals", []):
            meal_name = meal.get("name", "Meal")
            hour, minute = meal_times.get(meal_name, (12, 0))
            duration_min = meal_duration.get(meal_name, 30)

            dt_start = datetime(
                event_date.year, event_date.month, event_date.day,
                hour, minute, 0
            )
            dt_end = dt_start + timedelta(minutes=duration_min)

            ingredients_text = ", ".join(
                i["name"] for i in meal.get("ingredients", [])
            )

            event = Event()
            event.add("summary", f"{meal_name}: {meal.get('description', '')}")
            event.add("dtstart", dt_start)
            event.add("dtend", dt_end)
            event.add("description", f"Ingredients: {ingredients_text}")
            event.add("categories", ["Meal Plan", meal_name])
            cal.add_component(event)

    ics_path = os.path.join(artifact_dir, "meal_plan.ics")
    with open(ics_path, "wb") as f:
        f.write(cal.to_ical())

    return ics_path
