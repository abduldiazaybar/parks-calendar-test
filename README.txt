NYC Parks headless-browser probe

Use this first. It only checks whether a real headless browser can open the Parks schedule pages and see program entries.

Local run:

python -m pip install -r requirements.txt
python -m playwright install chromium
python parks_headless_probe.py

GitHub run:

1. Upload these files to a GitHub repo.
2. Go to Actions.
3. Run: NYC Parks Headless Probe.
4. Download the artifact: parks-headless-probe-output.
5. Open probe_report.txt.

PASS means we can build the calendar updater on top of this.
FAIL means the headless browser is blocked too.
