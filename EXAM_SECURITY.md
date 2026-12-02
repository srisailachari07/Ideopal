# Exam security guide

## What the app does by itself (no plugin needed)
- Questions stay hidden until the student reads the rules and presses **Start the exam**.
- Copy, cut, paste, text selection, right-click, drag, print, F12 and Ctrl+C/X/V/A/S/P/U are switched off.
- The exam opens in **full screen**. Leaving full screen, switching tab or window, or losing focus **covers the
  questions** and counts as a violation. After 3 violations (config.py: EXAM_MAX_VIOLATIONS) the exam is submitted.
- A timer runs (90 seconds per question). When it ends the exam is submitted automatically.
- Name, roll number and exam ID are drawn faintly across the whole screen, so a photo or screenshot identifies the student.
- Every attempt stores violations, auto-submit and supervised flags. The Invigilator panel (sidebar) shows them.

## What no website can do
- Stop a **phone camera** photographing the screen, or a **second device** (a phone running Gemini).
- Fully stop a determined student using browser extensions or remote tools.
So the app is a strong deterrent, not a guarantee. For a real exam use the lab procedure below.

## Lab procedure (recommended for marks that count)
1. Create `admin_key.txt` (one line, your invigilator password) in the project folder.
2. Start the app with the code switched on. In Windows Command Prompt:
   `set PMAI_REQUIRE_EXAM_CODE=1` then `streamlit run app.py`
3. Phones are collected or kept in bags at the front. Students sit in the lab on lab PCs.
4. Open the sidebar **Invigilator** panel, enter the password, press **Make a new exam code**. Announce the 6-digit code
   (valid 15 minutes). Students cannot start without it.
5. After the exam, the Invigilator table lists each attempt with violations and auto-submitted flags.

## Optional: Safe Exam Browser (free, safeexambrowser.org)
Locks the whole PC (no other apps, no task switching, no screenshots). Install it on the lab PCs, create a config with
the start URL of your app, and require students to open the exam only in it.
