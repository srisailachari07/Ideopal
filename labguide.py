"""
labguide.py - "Lab 0": the learning environment a student sets up before building.

Pure data and text, no network. Combines the software list (toolguide), the hardware list (hardware_guide) and a
check script the student runs on their own computer to see what is already installed.
"""
import toolguide
import hardware_guide as hw

COMPUTER_STEPS = [
    ("Make one folder for the whole project",
     "Open PowerShell and run:  mkdir D:\\MyProject  then  cd D:\\MyProject . Keep code, photos, screenshots and notes in this folder. "
     "Do not use a folder on the Desktop or in OneDrive: sync can lock files.",
     "mkdir D:\\MyProject\ncd D:\\MyProject"),
    ("Check free disk space and internet",
     "Open File Explorer, This PC. You need at least 10 GB free for Python projects and 40 GB or more for Vivado, Quartus, Unreal or Ansys. "
     "A mobile hotspot works if the college Wi-Fi blocks downloads.",
     ""),
    ("Install Python and check it",
     "Use the Software list in this app. On the first screen of the Python installer tick Add python.exe to PATH. Then close and reopen PowerShell.",
     "python --version\npip --version"),
    ("Make a private Python environment for this project",
     "An environment keeps this project's libraries apart from every other project, so one install can never break another.",
     "python -m venv .venv\n.venv\\Scripts\\activate"),
    ("Install your libraries inside it",
     "The prompt now starts with (.venv). Install libraries only while you see this. Ideopal's build steps name the libraries you need.",
     "python -m pip install --upgrade pip\npip install numpy pandas matplotlib"),
    ("Install VS Code and open the folder",
     "In VS Code choose File, Open Folder, and pick your project folder. Press Ctrl+Shift+X and install the Python extension. "
     "Press Ctrl+Shift+P, type Python: Select Interpreter, and choose the one inside .venv.",
     "code ."),
    ("Set up Git and GitHub",
     "Create a free account at github.com. In the project folder run the commands below, then create an empty repository on GitHub and follow the two lines it shows.",
     "git init\ngit config user.name \"Your Name\"\ngit config user.email \"you@example.com\"\ngit add .\ngit commit -m \"First commit\""),
    ("Make a Proof folder",
     "Inside the project folder make a folder called proof. Every time a section works, save a screenshot there (Windows key + Shift + S). "
     "These screenshots are what you upload to Ideopal as evidence and what the Results chapter uses.",
     "mkdir proof"),
    ("Run the setup check",
     "Download check_my_setup.py from this page, save it in your project folder and run it. It lists what is installed and what is missing.",
     "python check_my_setup.py"),
]

HARDWARE_COMMON = [
    "Keep a small box for loose parts and a written list of every part with where it was bought and the price.",
    "Take a photo of each circuit before and after you connect it. These photos are your hardware proof.",
    "Always: connect GND first, power last; disconnect power before changing wires; never connect 5 V to a 3.3 V pin.",
    "If a part does not work, test it alone with the short test in this guide before you blame your code.",
]

SAFETY = [
    "Never work on mains (230 V AC) wiring on a breadboard. Use batteries or a USB adapter.",
    "A battery, Li-ion cell or capacitor can burn if shorted. Keep leads short and insulated.",
    "Do not touch the tip of a soldering iron or a motor driver chip after it has been running.",
    "Tell your lab in-charge before you power any circuit for the first time.",
]

CHECK_SCRIPT = r'''"""check_my_setup.py - made by Ideopal. Run it with:  python check_my_setup.py
It only reads version numbers. It changes nothing on your computer."""
import platform, shutil, subprocess, sys

def run(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20, shell=False)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except Exception:
        return None

print("Computer:", platform.system(), platform.release(), "| Python", sys.version.split()[0])
total, used, free = shutil.disk_usage(".")
print(f"Free disk space here: {free // 2**30} GB")
print("Inside a virtual environment:", "YES" if sys.prefix != getattr(sys, "base_prefix", sys.prefix) else "NO (run .venv\\Scripts\\activate)")
print()
TOOLS = __TOOLS__
missing = 0
for name, cmd in TOOLS:
    found = shutil.which(cmd[0])
    ver = run(cmd) if found else None
    if ver:
        print(f"[ OK ] {name:<28} {ver}")
    else:
        missing += 1
        print(f"[MISSING] {name:<25} install it from the Ideopal Software tools page")
print()
LIBS = __LIBS__
for lib, pip_name in LIBS:
    try:
        mod = __import__(lib)
        print(f"[ OK ] python library {pip_name:<14} {getattr(mod, '__version__', '')}")
    except Exception:
        missing += 1
        print(f"[MISSING] python library {pip_name:<11} pip install {pip_name}")
print()
print("Everything needed is installed." if not missing else f"{missing} item(s) missing. Install them, then run this check again.")
'''

_TOOL_CHECKS = {
    "python": ("Python", ["python", "--version"]),
    "git": ("Git", ["git", "--version"]),
    "vscode": ("VS Code", ["code", "--version"]),
    "node": ("Node.js", ["node", "--version"]),
    "arduino": ("Arduino CLI", ["arduino-cli", "version"]),
    "jupyter": ("Jupyter", ["jupyter", "--version"]),
}
_LIB_FOR_WORDS = [(("numpy", "numpy"), r"numpy|data|ml|machine|learning|signal|image|vision"),
                  (("pandas", "pandas"), r"pandas|data|ml|machine"),
                  (("matplotlib", "matplotlib"), r"plot|graph|data|signal|result|analysis|ml"),
                  (("cv2", "opencv-python"), r"opencv|vision|image|camera|video|face"),
                  (("serial", "pyserial"), r"serial|arduino|embedded|iot|sensor|uart")]


def check_script(branch, domain, plan=None):
    """check_my_setup.py text, with the checks that matter for this branch and domain."""
    import re
    text = f"{branch} {domain} " + " ".join(str(t) for t in (plan or {}).get("tech_stack") or [])
    text = text.lower()
    tools = [_TOOL_CHECKS["python"], _TOOL_CHECKS["git"], _TOOL_CHECKS["vscode"]]
    if re.search(r"web|app|cloud|devops|mobile|blockchain", text):
        tools.append(_TOOL_CHECKS["node"])
    libs = [pair for pair, pat in _LIB_FOR_WORDS if re.search(pat, text)]
    return CHECK_SCRIPT.replace("__TOOLS__", repr(tools)).replace("__LIBS__", repr(libs))


def hardware_ids(branch, domain, plan=None):
    """Hardware to set up: the student's own parts first, then what the domain usually needs. No repeats."""
    ids = hw.for_plan(plan) if plan else []
    for i in hw.for_domain(branch, domain):
        if i not in ids:
            ids.append(i)
    return ids


def needs_hardware(branch, domain, plan=None):
    return bool(hardware_ids(branch, domain, plan))


def learning_path(branch, domain, plan=None):
    """The ordered Lab 0 checklist as a list of (title, detail) pairs."""
    first, second, third = toolguide.plan_for(branch, domain)
    path = [(f"Computer: {t}", d) for t, d, _ in COMPUTER_STEPS]
    sw = [t["name"] for t in first + second + third]
    path.append(("Software for your domain", "Install in this order: " + ", ".join(sw[:12]) + ("." if len(sw) <= 12 else ", and the rest as your plan needs them.")))
    ids = hardware_ids(branch, domain, plan)
    if ids:
        path.append(("Hardware for your domain", "Set up and test in this order: " + ", ".join(hw.HW[i]["name"] for i in ids) + "."))
    path.append(("First practice", "Run the first test of each tool or part, take a screenshot, and save it in your proof folder."))
    return path


def as_text(branch, domain, plan=None):
    lines = [f"LAB 0: LEARNING ENVIRONMENT FOR {branch.upper()} / {domain.upper()}", "=" * 60, "", "PART 1. YOUR COMPUTER", ""]
    for n, (t, d, cmd) in enumerate(COMPUTER_STEPS, 1):
        lines += [f"Step {n}. {t}", f"  {d}"]
        if cmd:
            lines += ["  Commands:"] + ["    " + c for c in cmd.splitlines()]
        lines.append("")
    lines += ["PART 2. SOFTWARE", "", toolguide.as_text(branch, domain), ""]
    ids = hardware_ids(branch, domain, plan)
    if ids:
        lines += ["PART 3. HARDWARE", ""] + ["  - " + x for x in HARDWARE_COMMON] + [""] + [hw.as_text(ids)]
        lines += ["SAFETY RULES"] + ["  - " + s for s in SAFETY]
    return "\n".join(lines)
