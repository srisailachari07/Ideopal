"""
fake_model.py - a stand-in for the AI, for testing the app's pipeline when no real model is available.

It reads the same prompts the app sends, and answers in the shape the app expects. The answers are realistic but also
deliberately MESSY, the way a real model's can be: difficulty written as "Hard (advanced)", durations outside the range,
a plan with an extra section. It proves the prompts, parsing, validation, downloads and screens work. It says nothing about
how good a real model's ideas or code are: only selftest.py with a real key can show that.
"""
import json
import re

HARDWARE_DOMAINS = ("embedded", "iot", "robot", "power", "electric", "renewable", "medical", "health", "farming", "agri",
                    "vlsi", "signal", "drive", "thermal", "3d printing", "mechatron")


def _is_hardware(text):
    t = text.lower()
    return any(w in t for w in HARDWARE_DOMAINS)


def _category(user):
    return "minor" if "MINOR PROJECT" in user else "major"


def ideas(user):
    n = int(re.search(r"Suggest (\d+) different", user).group(1))
    cat = _category(user)
    domain = re.search(r"Domain: (.*)", user).group(1)
    hw = _is_hardware(domain)
    levels = (["Hard (advanced)", "hard", "Hard", "Medium", "Easy"] if cat == "major" else ["Easy", "Easy", "Medium", "Medium", "Hard"])
    out = []
    for i in range(n):
        out.append({
            "title": f"{domain} idea {i + 1}: {'low-cost monitor' if hw else 'smart analyzer'} {i + 1}",
            "problem": "A real problem faced by users in India, described in one or two sentences.",
            "novelty": "Combines two common methods in a way that is not usually done.",
            "key_components": ["Component A", "Component B"], "difficulty": levels[i % len(levels)],
            "estimated_cost_inr": "2500-4000" if hw else "Software only",
            "outcome": "A working prototype that shows live results.",
            "materials_needed": ["ESP32 board (about Rs. 450)", "Sensor (about Rs. 150)"] if hw else [],
            "software_needed": ["Python 3 (free)"], "skills_needed": ["Basic programming"],
            "duration_weeks": "8-10 weeks" if cat == "major" and i % 2 == 0 else ("4 weeks" if cat == "minor" else "14-16"),
            "inspired_by": "original idea"})
    return {"ideas": out}


def _plan(user):
    cat = _category(user)
    hw = _is_hardware(re.search(r"Domain: (.*)", user).group(1)) or _is_hardware(user.split("Project idea:")[-1][:80])
    n = 7 if cat == "major" else 4
    if cat == "major":
        n += 0
    titles = ["Set up and plan", "Core feature", "Second feature", "Connect the parts", "User screen", "Testing", "Final integration",
              "Evaluation"][:n]
    structure = ([{"path": "firmware/main.ino", "purpose": "runs on the board"}, {"path": "dashboard/app.py", "purpose": "shows data"}]
                 if hw else [{"path": "app/main.py", "purpose": "starts the program"}, {"path": "app/core.py", "purpose": "main logic"},
                             {"path": "tests/test_core.py", "purpose": "checks the logic"}])
    return {
        "title_options": ["A clear title", "A technical title", "A catchy title"],
        "summary": "What the student builds and why it matters.", "how_it_works": "Simple explanation.",
        "materials": ([{"item": "ESP32 DevKit (compatible)", "quantity": "1", "approx_cost_inr": "400-500", "where_to_buy": "online",
                        "purpose": "main board", "budget_alternative": "Use an Arduino Uno clone if no WiFi is needed"},
                       {"item": "DHT22 sensor", "quantity": "2", "approx_cost_inr": "Rs. 250", "where_to_buy": "local market",
                        "purpose": "temperature", "budget_alternative": ""}]
                      if hw else [{"item": "Python 3", "quantity": "1", "approx_cost_inr": "free", "where_to_buy": "free download",
                                   "purpose": "language", "budget_alternative": ""}]),
        "software_tools": ["Python - language"], "project_type": "hardware" if hw else "software",
        "tech_stack": ["ESP32 - board", "Arduino IDE - firmware"] if hw else ["Python 3 - language"],
        "file_structure": structure, "tools_needed": ["Laptop"],
        "total_time": "12 to 16 weeks for a team of 3" if cat == "major" else "4 weeks for 2 students",
        "extra_diagrams": [], "blocks": [{"id": "b1", "label": "Input"}, {"id": "b2", "label": "Processor"}],
        "links": [{"from": "b1", "to": "b2", "label": "data"}],
        "expected_output": {"description": "It works.", "how_to_verify": ["Check 1"]},
        "sections": [{"title": t, "goal": f"{t} works"} for t in titles],
        "safety_notes": [], "upgrade_ideas": ["An upgrade"]}


PY_MAIN = '''"""Entry point: reads values and prints a summary."""
from app.core import summarise


def main():
    values = [21.5, 22.0, 35.2, 21.8]
    print(summarise(values))


if __name__ == "__main__":
    main()
'''
PY_CORE = '''def summarise(values):
    """Return the average and the highest value."""
    if not values:
        raise ValueError("No values given")
    return {"average": round(sum(values) / len(values), 2), "highest": max(values)}
'''
INO = '''#include <DHT.h>

#define DHTPIN 4
#define DHTTYPE DHT22
DHT dht(DHTPIN, DHTTYPE);

void setup() {
  Serial.begin(115200);
  dht.begin();
}

void loop() {
  float t = dht.readTemperature();
  if (isnan(t)) {
    Serial.println("Sensor read failed");
  } else {
    Serial.print("Temperature: ");
    Serial.println(t);
  }
  delay(2000);
}
'''


def _section(user):
    sec = int(re.search(r"Write the guide for section (\d+)", user).group(1))
    hw = "Project type: hardware" in user
    steps = [{"do": f"Do thing {i}", "details": "Open the tool and do it.", "expect": "You see the result.", "why": "Needed."}
             for i in range(1, 7)]
    base = {"why": "It matters.", "time_needed": "2 hours", "prepare": ["Laptop"], "you_need": ["Laptop"],
            "learn_first": [{"concept": "Idea", "explain": "Simple."}], "steps": steps,
            "test_procedure": ["Run it and look at the output"], "check_output": ["The output appears"],
            "if_stuck": [{"problem": "Nothing prints", "fix": "Check the port"}], "recap": ["You built it"],
            "diagram": {"title": "This section", "kind": "blocks", "explain": "Follow arrows.",
                        "nodes": [{"id": "a", "label": "In"}, {"id": "b", "label": "Out"}], "edges": [{"from": "a", "to": "b", "label": ""}]},
            "video_searches": ["tutorial"]}
    if hw:
        base.update({"connections": [{"from": "DHT22 VCC", "to": "3.3V", "note": "power"},
                                     {"from": "DHT22 DATA", "to": "GPIO4", "note": "signal; check your board pinout"}],
                     "before_power_on": ["No loose wires touching"], "assembly_tips": ["Keep wires short"],
                     "setup_commands": ["Install the DHT sensor library from the Arduino Library Manager"],
                     "files": [{"filename": "firmware/main.ino", "language": "c", "purpose": "reads the sensor", "code": INO,
                                "explained": [{"part": "dht.readTemperature()", "meaning": "reads the temperature"}]}],
                     "run": {"command": "Upload from the Arduino IDE, open Serial Monitor at 115200", "expected_output": "Temperature: 24.5"},
                     "measurements": [{"what": "Voltage at VCC", "how": "multimeter, DC volts", "expected": "about 3.3 V"}]})
    else:
        files = [{"filename": "app/main.py", "language": "python", "purpose": "starts it", "code": PY_MAIN,
                  "explained": [{"part": "main()", "meaning": "runs the program"}]},
                 {"filename": "app/core.py", "language": "python", "purpose": "logic", "code": PY_CORE,
                  "explained": [{"part": "summarise", "meaning": "average and max"}]}]
        base.update({"connections": [], "before_power_on": [], "assembly_tips": [], "setup_commands": ["python -m pip install pytest"],
                     "files": files if sec > 1 else files[:1] + files[1:],
                     "run": {"command": "python -m app.main", "expected_output": "{'average': 25.12, 'highest': 35.2}"},
                     "measurements": []})
    return base


def ask_json(system, user, validate, max_tokens=3000, retries=1):
    """Same signature as llm.ask_json. Picks the answer by which prompt the app sent."""
    if "suggest NEW, achievable project ideas" in system:
        data = ideas(user)
    elif "write the plan for ONE project" in system:
        data = _plan(user)
    elif "build guide for ONE section" in system:
        data = _section(user)
    else:
        raise NotImplementedError("the stand-in model only covers ideas, plans and section guides")
    return validate(json.loads(json.dumps(data)))
