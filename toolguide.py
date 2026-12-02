"""
toolguide.py - which software to install for each branch and domain, with the official link and short install steps.

Plain data, no network calls. Links go to each tool's official site or download page. Steps are written for Windows
(most students use it); Linux and macOS notes are given where the tool differs. If a vendor moves a page, the student
can still search the tool's name, so every entry also says what the tool is for.
"""
import re

FREE, STUDENT, COLLEGE = "Free", "Free for students", "Usually a college licence"


def T(name, url, what, steps, cost=FREE):
    return {"name": name, "url": url, "what": what, "steps": steps, "cost": cost}


TOOLS = {
    # ---- everyone ---------------------------------------------------------------------------------------------
    "python": T("Python 3.11 or newer", "https://www.python.org/downloads/", "Runs this app and most project code.",
                ["Download the Windows installer from the link.", "Tick 'Add python.exe to PATH' on the first screen, then Install Now.",
                 "Open PowerShell and check: python --version"]),
    "vscode": T("Visual Studio Code", "https://code.visualstudio.com/download", "The code editor for almost every project.",
                ["Download the User Installer for your system.", "Run it and keep 'Add to PATH' ticked.",
                 "Open VS Code, press Ctrl+Shift+X and install the 'Python' extension."]),
    "git": T("Git", "https://git-scm.com/downloads", "Saves versions of your code and lets the team work together.",
             ["Download Git for Windows and run the installer with the default options.",
              "Check in PowerShell: git --version", "Create a free account at github.com and keep your project there."]),
    "colab": T("Google Colab", "https://colab.research.google.com/", "Free notebooks in the browser with a GPU. No install.",
               ["Open the link and sign in with a Google account.", "File, New notebook. Runtime, Change runtime type, choose GPU for deep learning."]),
    "jupyter": T("Jupyter Notebook", "https://jupyter.org/install", "Notebooks for trying data and machine learning code step by step.",
                 ["In PowerShell: pip install notebook", "Start it with: jupyter notebook"]),
    "node": T("Node.js (LTS)", "https://nodejs.org/en/download", "Runs JavaScript tools, web frameworks and blockchain tools.",
              ["Download the LTS installer and run it with the defaults.", "Check: node --version and npm --version"]),
    # ---- electronics, embedded, IoT ----------------------------------------------------------------------------
    "arduino": T("Arduino IDE 2", "https://www.arduino.cc/en/software", "Programs Arduino, ESP32, ESP8266 and many other boards.",
                 ["Download the Windows installer and run it. Accept the driver prompts.", "Plug the board in with a data USB cable.",
                  "Tools, Board, Boards Manager: install 'esp32 by Espressif' if you use an ESP32.", "Open File, Examples, Basics, Blink and press Upload to test."]),
    "esp32doc": T("ESP32 board support guide", "https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html",
                  "Official steps to add ESP32 boards to the Arduino IDE.",
                  ["Follow the 'Installing using Boards Manager' section.", "If the port does not appear, install the CP210x or CH340 USB driver for your board."]),
    "platformio": T("PlatformIO", "https://platformio.org/install/ide?install=vscode", "Professional embedded builds inside VS Code.",
                    ["In VS Code open Extensions and search 'PlatformIO IDE'.", "Install it and restart VS Code.", "Use the PlatformIO home screen to start a project for your board."]),
    "wokwi": T("Wokwi simulator", "https://wokwi.com/", "Simulates Arduino, ESP32 and Raspberry Pi Pico in the browser. Test before you buy parts.",
               ["Open the link and sign in.", "Pick a board, drag in sensors and paste your code, then press Play."]),
    "tinkercad": T("Tinkercad Circuits", "https://www.tinkercad.com/", "Beginner circuit and Arduino simulator in the browser.",
                   ["Open the link and create a free Autodesk account.", "Circuits, Create new Circuit."]),
    "rpiimager": T("Raspberry Pi Imager", "https://www.raspberrypi.com/software/", "Writes the operating system to the SD card for a Raspberry Pi.",
                   ["Install Raspberry Pi Imager.", "Choose your Pi model and Raspberry Pi OS, pick the SD card and write it.",
                    "In the settings (gear icon) set the Wi-Fi and enable SSH before writing."]),
    "stm32": T("STM32CubeIDE", "https://www.st.com/en/development-tools/stm32cubeide.html", "Programs STM32 microcontrollers.",
               ["Create a free ST account and download the installer.", "Install with the defaults, including the ST-LINK driver.", "Create a project from your board and press Debug."]),
    "kicad": T("KiCad", "https://www.kicad.org/download/", "Free circuit schematic and PCB design.",
               ["Download the Windows installer and run it.", "Open KiCad, create a project, then draw the schematic and the PCB."]),
    "ltspice": T("LTspice", "https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html", "Free analog circuit simulator.",
                 ["Download the Windows installer from the link and run it.", "File, New Schematic, then Simulate."]),
    "proteus": T("Proteus Design Suite", "https://www.labcenter.com/downloads/", "Circuit and microcontroller simulation.",
                 ["Download the demo from the link.", "Ask your lab for the licensed copy to save and print the full design."], COLLEGE),
    "ngspice": T("ngspice", "https://ngspice.sourceforge.io/download.html", "Free open-source circuit simulator.",
                 ["Download the Windows package and unzip it.", "Run ngspice_con.exe, or use it through KiCad."]),
    "mqtt": T("Mosquitto MQTT broker", "https://mosquitto.org/download/", "Message broker that IoT devices use to send readings.",
              ["Download the Windows installer and run it.", "Check it is running: open Services and look for 'Mosquitto Broker'."]),
    "mqttx": T("MQTT Explorer", "https://mqtt-explorer.com/", "See the messages your IoT devices publish.",
               ["Install it and click Connect to localhost, or to your cloud broker."]),
    "nodered": T("Node-RED", "https://nodered.org/docs/getting-started/local", "Drag-and-drop dashboards and flows for IoT.",
                 ["Install Node.js first.", "In PowerShell: npm install -g --unsafe-perm node-red", "Run: node-red and open http://localhost:1880"]),
    "thingspeak": T("ThingSpeak", "https://thingspeak.com/", "Free cloud charts for sensor readings.",
                    ["Sign up with a free MathWorks account.", "Create a channel and copy its Write API key into your device code."]),
    "blynk": T("Blynk", "https://blynk.io/", "Phone app dashboards for IoT boards.",
               ["Create a free account.", "Create a template and device, then copy the auth token into your code."]),
    # ---- maths, signal, communication --------------------------------------------------------------------------
    "matlab": T("MATLAB and Simulink", "https://www.mathworks.com/products/get-matlab.html", "Signals, control, power, image and many simulations.",
                ["Sign in with your college email: many colleges hold a campus licence.", "Download the installer and tick Simulink and the toolboxes your project needs.",
                 "No licence? Use Octave (below) for most basic work."], COLLEGE),
    "octave": T("GNU Octave", "https://octave.org/download", "Free MATLAB-like tool for most course-level maths.",
                ["Download the Windows installer and run it.", "Start it and type: disp(2+2)"]),
    "scilab": T("Scilab and Xcos", "https://www.scilab.org/download", "Free alternative to MATLAB and Simulink.",
                ["Download the Windows installer and run it.", "Use Xcos for block-diagram simulation."]),
    "gnuradio": T("GNU Radio", "https://wiki.gnuradio.org/index.php/InstallingGR", "Software radio, communication and signal chains.",
                  ["Follow the Windows (Radioconda) or Linux steps on the page.", "Open GNU Radio Companion and build a flowgraph."]),
    "audacity": T("Audacity", "https://www.audacityteam.org/download/", "Record and inspect audio and speech.",
                  ["Download and install.", "Record or import a file and use Analyze, Plot Spectrum."]),
    "opencv": T("OpenCV for Python", "https://opencv.org/get-started/", "Image and video processing.",
                ["In PowerShell: pip install opencv-python numpy matplotlib", "Test: python -c \"import cv2; print(cv2.__version__)\""]),
    "openems": T("openEMS", "https://www.openems.de/", "Free electromagnetic simulation for antennas and RF.",
                 ["Download the Windows package from the site.", "Use the Octave or Python examples as your starting point."]),
    "ansys": T("Ansys Student", "https://www.ansys.com/academic/students", "Simulation for structures, flow, heat and electromagnetics.",
               ["Open the link and choose Ansys Student.", "Download the installer and sign in. Free student version has size limits."], STUDENT),
    "stk": T("Ansys STK", "https://www.ansys.com/products/missions/ansys-stk", "Satellite orbits, passes and links.",
             ["Open the link and see the free or student options.", "Ask your department whether a licence exists."], COLLEGE),
    "gpredict": T("Gpredict", "http://gpredict.oz9aec.net/", "Track satellites and predict passes.", ["Download the Windows installer and run it.", "Add your city, then add satellites."]),
    "optics": T("Python for optics and photonics", "https://scipy.org/install/", "Free route for fibre and link calculations when OptiSystem is not available.",
                ["In PowerShell: pip install numpy scipy matplotlib", "Ask your lab whether OptiSystem or Lumerical is installed for the final design."]),
    # ---- VLSI / FPGA ---------------------------------------------------------------------------------------------
    "vivado": T("AMD Vivado", "https://www.amd.com/en/products/software/adaptive-socs-and-fpgas/vivado.html", "FPGA design for Xilinx boards (Basys, Nexys, Zynq, Artix).",
                ["Create a free AMD account.", "Download the Vivado installer, choose the free ML Standard edition and select your device family.", "It needs about 40 GB of disk. Install on a drive with space."]),
    "quartus": T("Intel Quartus Prime Lite", "https://www.intel.com/content/www/us/en/products/details/fpga/development-tools/quartus-prime.html", "FPGA design for Intel (Altera) boards such as DE10.",
                 ["Open the link, choose the Lite edition and download with Questa/ModelSim and your device support.", "Install, then open Quartus and create a project."]),
    "iverilog": T("Icarus Verilog and GTKWave", "https://bleyer.org/icarus/", "Free Verilog simulator and waveform viewer.",
                  ["Download the Windows installer. Tick GTKWave and 'Add to PATH'.", "Run: iverilog -o sim design.v tb.v then vvp sim, then gtkwave dump.vcd"]),
    "edaplayground": T("EDA Playground", "https://www.edaplayground.com/", "Run Verilog and SystemVerilog in the browser. No install.", ["Sign in, paste design and testbench, choose a simulator, then Run."]),
    "openlane": T("OpenLane and Magic (open-source chip flow)", "https://openlane2.readthedocs.io/en/latest/getting_started/index.html", "Free RTL-to-layout flow, for physical design practice.",
                  ["Needs Linux or WSL2 on Windows.", "Follow the installation page, using the Nix or Docker route."]),
    "cadence": T("Cadence or Synopsys tools", "https://www.cadence.com/", "Industry design tools for ASIC and analog layout.",
                 ["These run in the college lab on Linux. Ask your lab incharge for access and a login.", "Practice the same ideas on ngspice, Magic and OpenLane at home."], COLLEGE),
    # ---- robotics / drones ---------------------------------------------------------------------------------------
    "ros2": T("ROS 2", "https://docs.ros.org/en/jazzy/Installation.html", "Robot software framework.",
              ["Use Ubuntu 24.04 (or WSL2 on Windows).", "Follow the Jazzy installation page step by step.", "Check: ros2 run demo_nodes_cpp talker"]),
    "gazebo": T("Gazebo simulator", "https://gazebosim.org/docs/latest/getstarted/", "Simulate robots and drones before building.",
                ["Follow the install steps for your system.", "Run the example world to check it works."]),
    "missionplanner": T("Mission Planner (ArduPilot)", "https://ardupilot.org/planner/docs/mission-planner-installation.html", "Set up and fly ArduPilot drones, plan missions.",
                        ["Download the installer from the page and run it.", "Connect the flight controller by USB and select its COM port."]),
    "qgc": T("QGroundControl", "https://qgroundcontrol.com/", "Ground station for PX4 and ArduPilot drones.", ["Download the Windows installer.", "Connect the controller by USB or telemetry."]),
    "betaflight": T("Betaflight Configurator", "https://betaflight.com/", "Tune and set up FPV drone flight controllers.", ["Install the configurator.", "Connect over USB and set the receiver and motor order, with props removed."]),
    # ---- power and electrical -----------------------------------------------------------------------------------
    "psim": T("PSIM", "https://altair.com/psim", "Power electronics and motor drive simulation.",
              ["Look for the free student version on the page.", "Or use Simulink or LTspice if your lab has no licence."], STUDENT),
    "powerworld": T("PowerWorld Simulator", "https://www.powerworld.com/", "Load flow and power system studies.", ["Open the site and find the free student simulator.", "Download, install and open the sample cases."], STUDENT),
    "pandapower": T("pandapower", "https://www.pandapower.org/start/", "Free Python tool for power system analysis.", ["In PowerShell: pip install pandapower", "Run the tutorial from the page."]),
    "opendss": T("OpenDSS", "https://www.epri.com/pages/sa/opendss", "Distribution network and feeder studies.", ["Open the page and download OpenDSS (free).", "Or use Python: pip install opendssdirect.py"]),
    "sam": T("System Advisor Model (NREL)", "https://sam.nrel.gov/", "Free solar, wind and battery performance and cost model.", ["Download SAM from the site and install.", "Pick a location, then PV or wind and run the model."]),
    "openplc": T("OpenPLC Editor", "https://openplcproject.com/", "Free PLC ladder programming and simulation.", ["Download the Editor (and Runtime if you use a Pi).", "Write a ladder program and simulate it."]),
    "codesys": T("CODESYS", "https://www.codesys.com/download/", "PLC programming with a free simulator.", ["Create a free account and download the development system.", "Use the soft PLC to test your programs."]),
    # ---- mechanical, 3D printing --------------------------------------------------------------------------------
    "fusion": T("Autodesk Fusion", "https://www.autodesk.com/products/fusion-360/personal", "CAD, simulation and CAM in one tool.",
                ["Create an Autodesk account. Students can use the educational licence from autodesk.com/education.", "Download and sign in."], STUDENT),
    "freecad": T("FreeCAD", "https://www.freecad.org/downloads.php", "Free parametric 3D CAD.", ["Download the Windows installer and run it.", "Start with the Part Design workbench."]),
    "onshape": T("Onshape", "https://www.onshape.com/en/education", "CAD in the browser with a free education plan.", ["Sign up with your college email and pick the Education plan."], STUDENT),
    "solidworks": T("SolidWorks", "https://www.solidworks.com/", "Industry CAD. Student editions exist.", ["Ask your college for the campus licence and installer."], COLLEGE),
    "cura": T("UltiMaker Cura", "https://ultimaker.com/software/ultimaker-cura/", "Slices 3D models for printing.", ["Install Cura.", "Add your printer, load an STL, slice, save to SD card."]),
    "prusaslicer": T("PrusaSlicer", "https://www.prusa3d.com/page/prusaslicer_424/", "Another free slicer with good supports.", ["Install, run the configuration wizard, load an STL and slice."]),
    "blender": T("Blender", "https://www.blender.org/download/", "Free 3D modelling, rendering and animation.", ["Download the Windows installer and run it."]),
    "openfoam": T("OpenFOAM", "https://www.openfoam.com/download", "Free CFD (fluid flow and heat) solver.", ["On Windows use WSL2 with Ubuntu.", "Follow the install page, then run a tutorial case."]),
    "paraview": T("ParaView", "https://www.paraview.org/download/", "View CFD and FEA results.", ["Download and install, then open the result files."]),
    "gmsh": T("Gmsh", "https://gmsh.info/", "Free meshing for FEA and CFD.", ["Download and unzip, then run gmsh.exe."]),
    # ---- civil, GIS -------------------------------------------------------------------------------------------
    "autocad": T("AutoCAD and Revit (student)", "https://www.autodesk.com/education/edu-software/overview", "Drawings and BIM for buildings.",
                 ["Create an Autodesk account with your college email.", "Verify as a student, then download AutoCAD and Revit."], STUDENT),
    "staad": T("ETABS and SAP2000 (also STAAD.Pro)", "https://www.csiamerica.com/products/etabs", "Structural analysis and design.",
               ["These are licensed. Use the computer lab or your department's licence.", "Practise first with OpenSees (below)."], COLLEGE),
    "opensees": T("OpenSees", "https://opensees.berkeley.edu/", "Free structural and earthquake analysis.", ["Download the Tcl or Python version.", "Or in PowerShell: pip install openseespy"]),
    "qgis": T("QGIS", "https://qgis.org/download/", "Free GIS for maps, remote sensing and farm or city layers.", ["Download the Long Term Release installer.", "Open QGIS and add a layer from Layer, Add Layer."]),
    "epanet": T("EPANET", "https://www.epa.gov/water-research/epanet", "Water supply network simulation.", ["Download from the page, install and open the example networks."]),
    "swmm": T("EPA SWMM", "https://www.epa.gov/water-research/storm-water-management-model-swmm", "Storm water and drainage modelling.", ["Download from the page and install."]),
    "hecras": T("HEC-RAS", "https://www.hec.usace.army.mil/software/hec-ras/", "River and flood modelling.", ["Download from the page (free) and install."]),
    "sketchup": T("SketchUp", "https://www.sketchup.com/", "Quick 3D building models.", ["Use SketchUp Free in the browser after signing in."]),
    "sumo": T("SUMO traffic simulator", "https://eclipse.dev/sumo/", "Free traffic simulation.", ["Download the Windows installer from the page.", "Run the tutorials in the docs."]),
    "bim": T("BlenderBIM", "https://blenderbim.org/", "Free open BIM modelling in Blender.", ["Install Blender first.", "Follow the BlenderBIM install page to add the add-on."]),
    "earthengine": T("Google Earth Engine", "https://earthengine.google.com/", "Satellite images for farms, land and water.", ["Sign up for free non-commercial access.", "Use the Code Editor in the browser."]),
    # ---- chemical, bio -----------------------------------------------------------------------------------------
    "dwsim": T("DWSIM", "https://dwsim.org/", "Free chemical process simulator.", ["Download the Windows installer and run it.", "Build a flowsheet from the examples."]),
    "coco": T("COCO simulator", "https://www.cocosimulator.org/", "Free steady-state process simulation.", ["Download and install, then open a sample flowsheet."]),
    "aspen": T("Aspen Plus and HYSYS", "https://www.aspentech.com/", "Industry process simulators.", ["Ask your department for the academic licence."], COLLEGE),
    "cantera": T("Cantera", "https://cantera.org/install/", "Chemistry, reaction and thermodynamics in Python.", ["In PowerShell: pip install cantera"]),
    "avogadro": T("Avogadro", "https://avogadro.cc/", "Draw and view molecules.", ["Download and install, then draw a molecule."]),
    "imagej": T("Fiji (ImageJ)", "https://imagej.net/software/fiji/downloads", "Measure and analyse microscope and sample images.", ["Download the zip, unzip it and run the program."]),
    "r": T("R and RStudio", "https://posit.co/download/rstudio-desktop/", "Statistics and bioinformatics.", ["Install R from cran.r-project.org first.", "Then install RStudio Desktop from the link."]),
    "bioconductor": T("Bioconductor", "https://www.bioconductor.org/install/", "R packages for gene and sequence data.", ["Open R and run the two lines shown on the install page."]),
    "biopython": T("Biopython", "https://biopython.org/wiki/Download", "Sequences and structures in Python.", ["In PowerShell: pip install biopython"]),
    "blast": T("NCBI BLAST", "https://blast.ncbi.nlm.nih.gov/Blast.cgi", "Compare DNA and protein sequences online.", ["Open the page, paste a sequence and run BLAST."]),
    "galaxy": T("Galaxy", "https://usegalaxy.org/", "Run bioinformatics pipelines in the browser.", ["Create a free account and upload data."]),
    "pymol": T("UCSF ChimeraX", "https://www.cgl.ucsf.edu/chimerax/download.html", "View and study protein structures.", ["Download the Windows installer. Free for academic use."]),
    "vina": T("AutoDock Vina", "https://vina.scripps.edu/downloads/", "Molecular docking.", ["Download from the page.", "Or: pip install vina"]),
    "slicer": T("3D Slicer", "https://download.slicer.org/", "View and process medical scans (CT, MRI).", ["Download the stable release and install."]),
    "eeglab": T("EEGLAB", "https://sccn.ucsd.edu/eeglab/download.php", "Brain signal (EEG) processing. Needs MATLAB.", ["Fill the download form.", "Unzip, then add the folder to the MATLAB path."]),
    "physionet": T("PhysioNet and wfdb", "https://physionet.org/", "Free ECG and other medical signal datasets.", ["Browse the databases such as MIT-BIH.", "In PowerShell: pip install wfdb"]),
    "dssat": T("DSSAT crop models", "https://dssat.net/", "Crop growth and yield simulation.", ["Register on the site and download the Windows version."]),
    "aquacrop": T("FAO AquaCrop", "https://www.fao.org/aquacrop/en/", "Crop yield and irrigation planning.", ["Open the page and download the Windows program."]),
    "labelimg": T("Label Studio", "https://labelstud.io/guide/install", "Label images for plant disease and other detectors.", ["In PowerShell: pip install label-studio", "Run: label-studio"]),
    # ---- AI, data ---------------------------------------------------------------------------------------------
    "pytorch": T("PyTorch", "https://pytorch.org/get-started/locally/", "Deep learning.", ["Choose your system on the page and copy the pip command it shows.", "Run it in PowerShell. A GPU is optional."]),
    "tensorflow": T("TensorFlow", "https://www.tensorflow.org/install", "Deep learning, TensorFlow Lite for edge boards.", ["In PowerShell: pip install tensorflow", "Test: python -c \"import tensorflow as tf; print(tf.__version__)\""]),
    "sklearn": T("scikit-learn, pandas, matplotlib", "https://scikit-learn.org/stable/install.html", "Classic machine learning and charts.", ["In PowerShell: pip install scikit-learn pandas matplotlib seaborn"]),
    "hf": T("Hugging Face Transformers", "https://huggingface.co/docs/transformers/installation", "Ready-made language, vision and audio models.", ["In PowerShell: pip install transformers datasets", "Create a free account if you need gated models."]),
    "ultralytics": T("Ultralytics YOLO", "https://docs.ultralytics.com/quickstart/", "Object detection.", ["In PowerShell: pip install ultralytics", "Test: yolo predict model=yolo11n.pt source=your_image.jpg"]),
    "aistudio": T("Google AI Studio and Gemini API key", "https://aistudio.google.com/apikey", "Free Gemini key for this app and for LLM projects.", ["Sign in and create an API key.", "Never put the key in a public GitHub repository."]),
    "ollama": T("Ollama", "https://ollama.com/download", "Run small language models on your own computer.", ["Install it.", "In PowerShell: ollama run llama3.2"]),
    "tflite": T("TensorFlow Lite and Edge Impulse", "https://edgeimpulse.com/", "Models that run on small boards.", ["Create a free Edge Impulse account.", "Collect data from your board and deploy a model."]),
    "powerbi": T("Power BI Desktop", "https://www.microsoft.com/power-platform/products/power-bi/desktop", "Dashboards for data projects (Windows).", ["Install from the Microsoft Store, or download from the link.", "Sign in with a college Microsoft account."]),
    "tableau": T("Tableau Public", "https://public.tableau.com/app/discover", "Free public dashboards.", ["Download Tableau Public and create a free profile."]),
    "spark": T("Apache Spark", "https://spark.apache.org/downloads.html", "Large-scale data processing.", ["Easiest: pip install pyspark", "It needs Java: install a JDK (Temurin 17) first."]),
    "kafka": T("Apache Kafka", "https://kafka.apache.org/downloads", "Streaming data.", ["Download the binary and unzip it.", "Follow the quickstart on the same site (WSL2 on Windows)."]),
    "mongodb": T("MongoDB Community", "https://www.mongodb.com/try/download/community", "Document database.", ["Download the installer and install MongoDB Compass as well."]),
    "mysql": T("MySQL Community", "https://dev.mysql.com/downloads/installer/", "Relational database.", ["Download the MySQL Installer and choose Developer Default.", "Set a root password and remember it."]),
    "postgres": T("PostgreSQL", "https://www.postgresql.org/download/", "Powerful relational database.", ["Download the Windows installer, keep pgAdmin ticked.", "Set a password for the postgres user."]),
    # ---- web, mobile, cloud, game ------------------------------------------------------------------------------
    "androidstudio": T("Android Studio", "https://developer.android.com/studio", "Android apps and the phone emulator.", ["Download and install with the defaults.", "Open Device Manager and create a virtual phone."]),
    "flutter": T("Flutter", "https://docs.flutter.dev/get-started/install", "One code base for Android, iOS and web apps.", ["Follow the Windows page. Install Android Studio first.", "Check: flutter doctor"]),
    "postman": T("Postman", "https://www.postman.com/downloads/", "Test your APIs.", ["Install and sign in, then send a GET request."]),
    "docker": T("Docker Desktop", "https://www.docker.com/products/docker-desktop/", "Runs your app and its services in containers.", ["Install, turn on WSL 2 when asked and restart.", "Check: docker run hello-world"]),
    "minikube": T("Minikube and kubectl", "https://minikube.sigs.k8s.io/docs/start/", "A small Kubernetes on your laptop.", ["Install Docker first.", "Follow the Windows tab and run: minikube start"]),
    "terraform": T("Terraform", "https://developer.hashicorp.com/terraform/install", "Create cloud resources from code.", ["Download the Windows zip, put terraform.exe in a folder on your PATH.", "Check: terraform -version"]),
    "awscli": T("AWS CLI and free tier", "https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html", "Use Amazon cloud from the command line.", ["Install the MSI.", "Create a free AWS account and run: aws configure"]),
    "gcloud": T("Google Cloud CLI", "https://cloud.google.com/sdk/docs/install", "Use Google Cloud from the command line.", ["Run the installer.", "Run: gcloud init"]),
    "azurecli": T("Azure CLI", "https://learn.microsoft.com/cli/azure/install-azure-cli", "Use Microsoft Azure from the command line.", ["Install the MSI and run: az login"]),
    "selenium": T("Selenium and pytest", "https://www.selenium.dev/downloads/", "Automatic website testing.", ["In PowerShell: pip install selenium pytest"]),
    "jmeter": T("Apache JMeter", "https://jmeter.apache.org/download_jmeter.cgi", "Load and performance testing.", ["Install a Java JDK, download the zip and run jmeter.bat."]),
    "unity": T("Unity Hub", "https://unity.com/download", "Games, AR and VR.", ["Install Unity Hub, sign in with a free Personal licence.", "Install a current LTS editor with Android Build Support for AR."]),
    "unreal": T("Unreal Engine", "https://www.unrealengine.com/en-US/download", "High-end games and visuals.", ["Install the Epic Games Launcher and sign in.", "Needs a strong PC and a lot of disk."]),
    "godot": T("Godot", "https://godotengine.org/download", "Light free game engine.", ["Download the zip and run the program. No installation."]),
    "hardhat": T("Hardhat", "https://hardhat.org/", "Build and test smart contracts.", ["Install Node.js first.", "In a new folder: npm init -y then npm install --save-dev hardhat", "Run: npx hardhat init"]),
    "remix": T("Remix IDE", "https://remix.ethereum.org/", "Write and test Solidity in the browser.", ["Open the link, create a file, write a contract and Compile."]),
    "metamask": T("MetaMask", "https://metamask.io/download/", "Wallet for test networks.", ["Install the browser extension.", "Use a test network and free test coins only. Never use real funds for practice."]),
    "foundry": T("Foundry", "https://book.getfoundry.sh/getting-started/installation", "Fast smart contract toolkit.", ["Follow the install page (use WSL2 on Windows).", "Check: forge --version"]),
    # ---- networks and security ----------------------------------------------------------------------------------
    "packettracer": T("Cisco Packet Tracer", "https://www.netacad.com/", "Network simulation for CCNA-style projects.", ["Create a free Cisco Networking Academy account.", "Find Packet Tracer in the resources, download and install."]),
    "gns3": T("GNS3", "https://www.gns3.com/software/download", "Real router images in a simulated network.", ["Create a free account and run the all-in-one installer."]),
    "ns3": T("ns-3", "https://www.nsnam.org/releases/", "Network simulator used in research papers.", ["Use Ubuntu or WSL2.", "Follow the 'Installation' page of the release you choose."]),
    "mininet": T("Mininet", "http://mininet.org/download/", "Software-defined networking tests.", ["Use Ubuntu or WSL2.", "Follow the 'Option 2: native install' steps."]),
    "wireshark": T("Wireshark", "https://www.wireshark.org/download.html", "See the network packets.", ["Install it with Npcap when asked.", "Pick your network and press the blue fin to capture."]),
    "virtualbox": T("VirtualBox", "https://www.virtualbox.org/wiki/Downloads", "A safe virtual computer for security practice.", ["Install it and restart.", "Create a virtual machine from an ISO file."]),
    "kali": T("Kali Linux (virtual machine)", "https://www.kali.org/get-kali/", "Security testing tools in one system.", ["Download the ready-made VirtualBox image.", "Import it, then practise only on machines you own or on legal labs."]),
    "nmap": T("Nmap", "https://nmap.org/download.html", "Find what is open on a network.", ["Download the Windows installer.", "Use it only on your own network or lab machines."]),
    "burp": T("Burp Suite Community", "https://portswigger.net/burp/communitydownload", "Test your own web apps.", ["Download the installer and run it.", "Practise on the free PortSwigger Web Security Academy labs."]),
    "ghidra": T("Ghidra", "https://ghidra-sre.org/", "Take apart programs to study malware.", ["Install a JDK 17 or newer.", "Unzip Ghidra and run ghidraRun.bat. Analyse only inside a virtual machine."]),
    "autopsy": T("Autopsy", "https://www.autopsy.com/download/", "Digital forensics on disk images.", ["Download the Windows installer.", "Use sample disk images, not real personal data."]),
    "volatility": T("Volatility 3", "https://github.com/volatilityfoundation/volatility3", "Memory forensics.", ["In PowerShell: pip install volatility3"]),
    "suricata": T("Suricata", "https://suricata.io/download/", "Intrusion detection engine.", ["Use the Windows installer or Ubuntu packages.", "Test with sample pcap files."]),
    "graphviz": T("Graphviz", "https://graphviz.org/download/", "Draws the diagrams into your Word paper and project book.", ["Download the Windows installer and tick 'Add Graphviz to the system PATH'.", "Close and reopen PowerShell, then check: dot -V"]),
    "snort": T("Snort", "https://www.snort.org/downloads", "Intrusion detection rules and engine.", ["Follow the install guide for your system (Ubuntu is easiest)."]),
}

# ---------------------------------------------------------------------------
# What to install for everyone, then for each branch group, then for each domain by keywords.
# ---------------------------------------------------------------------------
EVERYONE = ["python", "vscode", "git", "colab"]

BRANCH_TOOLS = {
    "ECE": ["arduino", "kicad", "ltspice", "wokwi", "matlab", "octave", "opencv"],
    "CSE / IT": ["jupyter", "node", "docker", "postman", "sklearn"],
    "CSE (AI&ML / Data Science / Cyber Security / IoT)": ["jupyter", "sklearn", "pytorch", "wireshark"],
    "EEE": ["matlab", "ltspice", "arduino", "pandapower", "kicad"],
    "Mechanical": ["freecad", "fusion", "ansys", "matlab", "cura"],
    "Civil": ["autocad", "qgis", "opensees", "sketchup", "epanet"],
    "Chemical": ["dwsim", "matlab", "octave", "cantera"],
    "Biotechnology / Biomedical": ["r", "biopython", "imagej", "arduino"],
    "Agricultural Engineering": ["qgis", "arduino", "thingspeak", "earthengine"],
    "Cross-branch (team projects)": ["arduino", "wokwi", "jupyter", "node", "thingspeak"],
}

# (regex on the domain name, tools). Every domain in branches.json must match at least one rule (a test checks this).
DOMAIN_RULES = [
    (r"edge computing", ["tflite", "arduino", "rpiimager", "docker", "mqtt"]),
    (r"embedded|edge devices|smart devices|sensor|instrumentation|iot|internet of things", ["arduino", "esp32doc", "platformio", "wokwi", "rpiimager", "mqtt", "mqttx", "nodered", "thingspeak", "blynk"]),
    (r"vlsi|fpga|digital design", ["vivado", "quartus", "iverilog", "edaplayground", "openlane", "ngspice", "cadence"]),
    (r"fpga", ["vivado", "quartus", "iverilog", "edaplayground"]),
    (r"signal|speech|audio|image and video", ["matlab", "octave", "scilab", "opencv", "audacity", "sklearn"]),
    (r"radar|microwave|antenna|\brf\b", ["matlab", "openems", "ansys", "gnuradio"]),
    (r"wireless|mobile communications|5g|6g|satellite", ["matlab", "gnuradio", "ns3", "stk", "gpredict"]),
    (r"optical|fiber", ["optics", "matlab", "scilab"]),
    (r"robot|mechatronic|automation|drone|uav|aerospace", ["ros2", "gazebo", "missionplanner", "qgc", "betaflight", "arduino", "fusion"]),
    (r"ai/ml|machine learning|deep learning|computer vision|reinforcement|explainable|recommender|forecasting|analytics|data science|big data", ["pytorch", "tensorflow", "sklearn", "ultralytics", "hf", "tflite", "powerbi", "tableau", "spark"]),
    (r"natural language|generative|llm", ["hf", "aistudio", "ollama", "pytorch"]),
    (r"cyber|ethical hacking|malware|intrusion|forensic", ["wireshark", "virtualbox", "kali", "nmap", "burp", "ghidra", "autopsy", "volatility", "suricata", "snort"]),
    (r"cloud|devops", ["docker", "minikube", "terraform", "awscli", "gcloud", "azurecli"]),
    (r"web", ["node", "postman", "docker", "mysql", "mongodb"]),
    (r"mobile app", ["androidstudio", "flutter", "postman"]),
    (r"blockchain", ["node", "hardhat", "remix", "metamask", "foundry"]),
    (r"database|information systems|big data", ["mysql", "postgres", "mongodb", "spark", "kafka"]),
    (r"software engineering|testing", ["selenium", "jmeter", "postman", "docker"]),
    (r"game|ar/vr", ["unity", "unreal", "godot", "blender"]),
    (r"network|distributed", ["packettracer", "gns3", "ns3", "mininet", "wireshark", "docker"]),
    (r"power systems|smart grid|power quality|protection|energy management|conservation", ["matlab", "powerworld", "pandapower", "opendss", "sam"]),
    (r"electric vehicle|charging|battery|energy storage|automotive|evs", ["matlab", "psim", "ltspice", "sam", "fusion"]),
    (r"renewable|solar|wind|biofuel", ["sam", "matlab", "psim", "pandapower"]),
    (r"power electronics|drives|electrical machines|control systems|high voltage", ["matlab", "psim", "ltspice", "scilab", "ansys"]),
    (r"plc|scada|industrial", ["openplc", "codesys", "matlab"]),
    (r"3d printing|additive|cad|cam|simulation|fea|cfd|design optim", ["fusion", "freecad", "solidworks", "ansys", "openfoam", "paraview", "gmsh", "cura", "prusaslicer", "blender"]),
    (r"thermal|hvac|manufacturing|production|material|composite", ["ansys", "openfoam", "fusion", "solidworks", "freecad", "cura"]),
    (r"structural|geotechnical|concrete", ["staad", "opensees", "autocad", "ansys"]),
    (r"smart and sustainable cities|green building|construction|bim", ["autocad", "bim", "sketchup", "qgis"]),
    (r"water resources|irrigation|environmental|waste|disaster", ["epanet", "swmm", "hecras", "qgis", "earthengine"]),
    (r"transportation|traffic", ["sumo", "qgis", "autocad"]),
    (r"surveying|gis|remote sensing", ["qgis", "earthengine", "autocad"]),
    (r"process|chemistry|polymer|nano|pollution|wastewater|water and", ["dwsim", "coco", "aspen", "cantera", "avogadro", "imagej", "matlab"]),
    (r"bioinformatics", ["r", "bioconductor", "biopython", "blast", "galaxy", "pymol", "vina"]),
    (r"medical|health", ["slicer", "eeglab", "physionet", "arduino", "opencv", "imagej"]),
    (r"farming|agricultur", ["qgis", "earthengine", "dssat", "aquacrop", "labelimg", "arduino", "esp32doc", "thingspeak"]),
    (r"agri|healthcare devices|electric vehicles \(|smart", ["arduino", "esp32doc", "wokwi", "thingspeak", "mqtt"]),
]
DEFAULT_DOMAIN_TOOLS = ["jupyter", "sklearn", "matlab"]


def for_domain(domain):
    """Tool ids that suit one domain name, in a sensible order and without repeats."""
    d = (domain or "").lower()
    out = []
    for pattern, ids in DOMAIN_RULES:
        if re.search(pattern, d):
            out += [i for i in ids if i not in out]
    return out


def matches_any_rule(domain):
    d = (domain or "").lower()
    return any(re.search(p, d) for p, _ in DOMAIN_RULES)


def plan_for(branch, domain=None):
    """(everyone, branch tools, domain tools) as lists of tool dicts. A tool never appears twice."""
    seen = set()

    def take(ids):
        res = []
        for i in ids:
            if i in TOOLS and i not in seen:
                seen.add(i)
                res.append({**TOOLS[i], "id": i})
        return res
    first = take(EVERYONE)
    second = take(BRANCH_TOOLS.get(branch, []))
    third = take(for_domain(domain)) if domain else []
    return first, second, third


CHECK_COMMANDS = ["python --version", "pip --version", "git --version", "code --version"]
TIPS = [
    "Install Python and VS Code first. Everything else can wait until your plan needs it.",
    "Prefer the free or student version. Do not download cracked software: it often carries malware and your college can check.",
    "Keep each project in its own Python environment: python -m venv .venv, then .venv\\Scripts\\activate",
    "If a download is slow or blocked at college, use the cloud or browser option (Colab, Wokwi, Tinkercad, EDA Playground).",
    "Big tools (Vivado, Unreal, Ansys) need 30 to 80 GB of disk. Check free space before you start.",
]


def as_text(branch, domain=None):
    """The same guide as a plain text file the student can keep."""
    first, second, third = plan_for(branch, domain)
    lines = [f"Software to install: {branch}" + (f", {domain}" if domain else ""), ""]
    for title, group in (("Everyone", first), (f"For {branch}", second), (f"For {domain}" if domain else "", third)):
        if not group:
            continue
        lines += [title.upper(), ""]
        for t in group:
            lines += [f"{t['name']}  [{t['cost']}]", f"  {t['what']}", f"  Link: {t['url']}"]
            lines += [f"  {n}. {step}" for n, step in enumerate(t["steps"], 1)]
            lines.append("")
    lines += ["CHECK YOUR SETUP (PowerShell)", ""] + [f"  {c}" for c in CHECK_COMMANDS] + ["", "TIPS", ""] + [f"  - {t}" for t in TIPS]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Match a tool named by the AI in a project plan ("Arduino IDE - for flashing ESP32") to an entry above.
# ---------------------------------------------------------------------------
ALIASES = {
    "python": r"\bpython\b|\bpip\b", "vscode": r"vs ?code|visual studio code", "git": r"\bgit\b|github",
    "colab": r"colab", "jupyter": r"jupyter", "node": r"node\.?js|\bnpm\b", "arduino": r"arduino", "esp32doc": r"esp32|esp-idf",
    "platformio": r"platformio", "wokwi": r"wokwi", "tinkercad": r"tinkercad", "rpiimager": r"raspberry pi (os|imager)|raspbian",
    "stm32": r"stm32|cubeide", "kicad": r"kicad", "ltspice": r"ltspice", "proteus": r"proteus", "ngspice": r"ngspice",
    "mqtt": r"mosquitto|mqtt broker", "mqttx": r"mqtt explorer|mqttx", "nodered": r"node-?red", "thingspeak": r"thingspeak",
    "blynk": r"blynk", "matlab": r"matlab|simulink", "octave": r"octave", "scilab": r"scilab|xcos", "gnuradio": r"gnu ?radio",
    "audacity": r"audacity", "opencv": r"opencv", "openems": r"openems", "ansys": r"ansys", "stk": r"\bstk\b",
    "gpredict": r"gpredict", "vivado": r"vivado", "quartus": r"quartus", "iverilog": r"icarus|iverilog|gtkwave",
    "edaplayground": r"eda playground", "openlane": r"openlane|magic vlsi", "cadence": r"cadence|synopsys",
    "ros2": r"\bros ?2?\b", "gazebo": r"gazebo", "missionplanner": r"mission planner", "qgc": r"qgroundcontrol",
    "betaflight": r"betaflight", "psim": r"\bpsim\b", "powerworld": r"powerworld", "pandapower": r"pandapower", "opendss": r"opendss",
    "sam": r"system advisor model|\bsam\b nrel", "openplc": r"openplc", "codesys": r"codesys", "fusion": r"fusion ?360|autodesk fusion",
    "freecad": r"freecad", "onshape": r"onshape", "solidworks": r"solidworks", "cura": r"\bcura\b", "prusaslicer": r"prusaslicer",
    "blender": r"blender", "openfoam": r"openfoam", "paraview": r"paraview", "gmsh": r"gmsh", "autocad": r"autocad|revit",
    "staad": r"staad|etabs|sap2000", "opensees": r"opensees", "qgis": r"qgis|arcgis", "epanet": r"epanet", "swmm": r"swmm",
    "hecras": r"hec-?ras", "sketchup": r"sketchup", "sumo": r"\bsumo\b", "bim": r"blenderbim", "earthengine": r"earth engine",
    "dwsim": r"dwsim", "coco": r"coco simulator", "aspen": r"aspen|hysys", "cantera": r"cantera", "avogadro": r"avogadro",
    "imagej": r"imagej|fiji", "r": r"rstudio|\br language\b|\br programming\b", "bioconductor": r"bioconductor",
    "biopython": r"biopython", "blast": r"\bblast\b", "galaxy": r"galaxy", "pymol": r"pymol|chimera", "vina": r"autodock",
    "slicer": r"3d slicer", "eeglab": r"eeglab", "physionet": r"physionet|wfdb", "dssat": r"dssat", "aquacrop": r"aquacrop",
    "labelimg": r"label studio|labelimg", "pytorch": r"pytorch|torch\b", "tensorflow": r"tensorflow|keras",
    "sklearn": r"scikit|sklearn|pandas|matplotlib", "hf": r"hugging ?face|transformers", "ultralytics": r"yolo|ultralytics",
    "aistudio": r"gemini|ai studio", "ollama": r"ollama", "tflite": r"tflite|tensorflow lite|edge impulse",
    "powerbi": r"power ?bi", "tableau": r"tableau", "spark": r"\bspark\b", "kafka": r"kafka", "mongodb": r"mongo",
    "mysql": r"mysql", "postgres": r"postgres", "androidstudio": r"android studio", "flutter": r"flutter", "postman": r"postman",
    "docker": r"docker", "minikube": r"minikube|kubernetes|kubectl", "terraform": r"terraform", "awscli": r"\baws\b",
    "gcloud": r"google cloud|gcloud", "azurecli": r"azure", "selenium": r"selenium", "jmeter": r"jmeter", "unity": r"unity",
    "unreal": r"unreal", "godot": r"godot", "hardhat": r"hardhat|truffle", "remix": r"remix", "metamask": r"metamask",
    "foundry": r"foundry|forge", "packettracer": r"packet tracer", "gns3": r"gns3", "ns3": r"\bns-?3\b", "mininet": r"mininet",
    "wireshark": r"wireshark", "virtualbox": r"virtualbox|vmware", "kali": r"kali", "nmap": r"nmap", "burp": r"burp",
    "ghidra": r"ghidra", "autopsy": r"autopsy", "volatility": r"volatility", "suricata": r"suricata", "snort": r"\bsnort\b",
    "graphviz": r"graphviz",
}


def match(text, limit=3):
    """Tool ids the line mentions, in the order they are listed above. Empty when nothing is recognised."""
    t = str(text or "").lower()
    hits = [i for i, p in ALIASES.items() if i in TOOLS and re.search(p, t)]
    return hits[:limit]


def search_url(text):
    """A web search for a tool we do not know. A search page can never be a dead or invented link."""
    import urllib.parse
    name = re.split(r"\s[-:\u2013\u2014]\s|\(", str(text or ""), maxsplit=1)[0].strip() or str(text)
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(name + " official download")


def short_name(text):
    return re.split(r"\s[-:\u2013\u2014]\s|\(", str(text or ""), maxsplit=1)[0].strip() or str(text)
