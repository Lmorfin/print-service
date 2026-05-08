import os
import wmi
import logging
import threading
import tempfile
import traceback
import requests
import subprocess
import win32print
import pythoncom  


from flask import Flask, request, jsonify
from flask_cors import CORS
from logging.handlers import RotatingFileHandler
from collections import deque
from queue import Queue



# Configs & Paths 
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERT_DIR = os.path.join(BASE_DIR, "certs")
LOG_DIR = os.path.join(BASE_DIR, "logs")
SUMATRA_PATH = os.path.join(BASE_DIR, "SumatraPDF-3.5.2-64.exe")


# Ensure required directories exist
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(CERT_DIR, exist_ok=True)


LOG_FILE = os.path.join(LOG_DIR, "printer-service.log")


ERROR_BUFFER_SIZE = 20
recent_errors = deque(maxlen=ERROR_BUFFER_SIZE)



# Logging setup safe for windows services, using RotatingFileHandler to avoid file locks and keeping recent errors in memory for API access
logger = logging.getLogger("print_service")
logger.setLevel(logging.INFO)


file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=5 * 1024 * 1024,
    backupCount=5,
    encoding="utf-8"
)


formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s"
)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)


_errors_lock = threading.Lock()


def log_error(msg, exc=None):
    logger.error(msg)
    tb = traceback.format_exc() if exc else None
    if tb:
        logger.error(tb)
    with _errors_lock:
        recent_errors.append({
            "message": msg,
            "exception": str(exc) if exc else None,
            "traceback": tb
        })



# Printer Discovery, using WMI to find printers with "Zebra" in their name and check if they are online
def find_zebra_printer():
    """
    Detects Zebra printers using WMI.
    Returns (active_printer_name, list_of_all_zebra_names)
    """
    pythoncom.CoInitialize()
    try:
        c = wmi.WMI()
        printers = c.query(
            "SELECT Name, WorkOffline FROM Win32_Printer WHERE Name LIKE '%Zebra%'"
        )


        all_names = [p.Name for p in printers]
        active_names = [p.Name for p in printers if not p.WorkOffline]


        if not active_names:
            return None, all_names


        return active_names[0], all_names


    except Exception as e:
        log_error("WMI printer discovery failed", e)
        return None, []


    finally:
        pythoncom.CoUninitialize()




# Printing Engines ZPL format or PDF
def print_zpl_raw(printer_name, zpl_bytes):
    hPrinter = win32print.OpenPrinter(printer_name)
    try:
        hJob = win32print.StartDocPrinter(
            hPrinter, 1, ("ZPL Label", None, "RAW")
        )
        win32print.StartPagePrinter(hPrinter)
        win32print.WritePrinter(hPrinter, zpl_bytes)
        win32print.EndPagePrinter(hPrinter)
        win32print.EndDocPrinter(hPrinter)
    finally:
        win32print.ClosePrinter(hPrinter)



def print_pdf_sumatra(pdf_path, printer_name):
    try:
        cmd = [SUMATRA_PATH, "-print-to", printer_name, "-silent", pdf_path]
        logger.info("Executing: " + " ".join(cmd))
        subprocess.run(cmd, check=True)
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)




# Print queue and worker thread
print_queue = Queue()


def print_worker():
    while True:
        job = print_queue.get()
        if job is None:
            break


        try:
            printer_name, all_detected = find_zebra_printer()


            if not printer_name:
                log_error(
                    f"Cannot print '{job['file_name']}': "
                    f"No active Zebra printer found."
                )
                continue


            ext = os.path.splitext(job["file_name"].lower())[1]


            if ext in [".zpl", ".zpl2", ".epl", ".epl2"]:
                print_zpl_raw(printer_name, job["content"])
                logger.info(f"Printed ZPL: {job['file_name']}")


            elif ext == ".pdf":
                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".pdf"
                ) as f:
                    f.write(job["content"])
                    pdf_path = f.name


                print_pdf_sumatra(pdf_path, printer_name)
                logger.info(f"Printed PDF: {job['file_name']}")


            else:
                log_error(f"Unsupported file type: {job['file_name']}")


        except Exception as e:
            log_error(f"Worker failed on job {job.get('file_name')}", e)


        finally:
            print_queue.task_done()



threading.Thread(target=print_worker, daemon=True).start()




# Flask API
app = Flask(__name__)
CORS(app, resources={r"/print/*": {"origins": "*"}}, supports_credentials=True)


@app.route("/", methods=["GET"])
def index():
    return """
    <html>
      <head><title>Print Service</title></head>
      <body style="font-family: Arial;">
        <h1>🟢 Local Print Service RUNNING</h1>
        <p>local.example.com</p>
        <ul>
          <li><a href="/health">Health Check</a></li>
        </ul>
      </body>
    </html>
    """


@app.route("/health", methods=["GET"])
def health():
    status = {
        "status": "ok",
        "active_printer": None,
        "all_printers": [],
        "recent_errors": list(recent_errors),
    }


    active, all_found = find_zebra_printer()
    status["active_printer"] = active
    status["all_printers"] = all_found


    if not active:
        status["status"] = "warning"
        status["message"] = "No online Zebra printer detected."


    return jsonify(status)


@app.route("/print/shipping_label", methods=["POST", "OPTIONS"])
def print_shipping_label():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200


    try:
        payload = request.form or request.json
        file_url = payload.get("file_path")
        file_name = payload.get("file_name", "label.zpl")


        if not file_url:
            return jsonify({"error": "Missing file_path"}), 400


        logger.info(f"Downloading: {file_url}")
        r = requests.get(file_url, timeout=15)
        r.raise_for_status()


        print_queue.put({
            "file_name": file_name,
            "content": r.content
        })


        return jsonify({"status": "queued", "file": file_name})


    except Exception as e:
        log_error("Failed to queue print job", e)
        return jsonify({"error": "Print failed"}), 500
    

# Driver
if __name__ == "__main__":
    logger.info("Starting Print Service on port 443")
    app.run(
        host="0.0.0.0",
        port=443,
        ssl_context=(
            os.path.join(CERT_DIR, "server.crt"),
            os.path.join(CERT_DIR, "server.com.key"),
        )
    )
