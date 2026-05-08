# Local Print Service

A local Windows-based print service designed to modernize and stabilize shipping label printing workflows for Zebra GK420d printers.

## Overview

This project replaces a legacy Ruby/Apache-based local print service used across multiple shipping stations in a production fulfillment environment.

Each shipping station consisted of:

- A Windows laptop or desktop
- A Zebra GK420d thermal printer
- A locally hosted print service
- An Order Management System (OMS) that triggered shipping label printing

The legacy system relied on:

- Apache/XAMPP
- Ruby on Rails scripts
- Hardcoded printer network share names
- Fragile local service configuration

Frequent operational failures caused shipping interruptions and required manual work to restore printing services.

This project redesigns the local print pipeline using Python and Flask while improving reliability, deployment, and printer discovery.

This project was developed to support real-world shipping operations across multiple production workstations where reliability and uptime were critical.

---

# Business Problem

The previous printing pipeline experienced several recurring operational failures.

## Apache/XAMPP Reliability Issues

The original local print service depended on Apache/XAMPP running continuously on each shipping station.

Common failures included:

- Apache attempting to start multiple times
- Port conflicts on HTTPS/443
- 503 server errors
- Failed local API communication
- Service instability after workstation reboots

Because label printing was business-critical, these failures directly impacted shipping operations.

---

## Fragile Printer Name Dependencies

The legacy system relied on hardcoded printer share names such as:

```text
\\PC-Name\{share_name}  and  Zebra GK420d - ZPL
```

In production environments, Zebra printers were frequently:

- unplugged
- replaced
- reinstalled
- moved between stations

This caused Windows to generate duplicate printer names such as:

```text
Zebra GK420d - ZPL
Zebra GK420d - ZPL (Copy 1)
Zebra GK420d - ZPL (Copy 2)
```

Because the original scripts relied on fixed printer names, printing would fail whenever Windows generated duplicate printer instances (e.g. Copy 1, Copy 2). Print queue buildup would also occur on stale or disconnected printer instances.

---

# Solution

This project replaces the legacy stack with a lightweight Python-based local print service.

The new architecture:

- Removes Apache/XAMPP entirely
- Uses a local Flask HTTPS API
- Dynamically discovers Zebra printers
- Prints RAW ZPL directly to printers
- Supports PDF label printing through SumatraPDF
- Runs as a Windows service using NSSM
- Provides logging and health check endpoints

# Example API Request

```http
POST /print/shipping_label
Content-Type: application/json

{
  "file_path": "https://orders.example.com/labels/label_123.zpl",
  "file_name": "label_123.zpl"
}
```

---

# Architecture

```text
Order Management System
        ↓
HTTPS POST Request
        ↓
Local Flask Print Service
        ↓
Detect Active Zebra Printer
        ↓
RAW ZPL or PDF Print
        ↓
Zebra GK420d Printer
```

---

# Features

- Local HTTPS Flask API
- Automatic Zebra printer discovery
- RAW ZPL printing via Windows spooler
- PDF printing support via SumatraPDF
- Queue-based print processing
- Rotating application logs
- Health check endpoint
- Windows service support via NSSM
- Multi-station deployment support

---

# Tech Stack

- Python
- Flask
- pywin32
- WMI
- NSSM
- SumatraPDF
- Windows Print Spooler APIs

---

# Key Improvements

## Removed Apache/XAMPP Dependency

The new architecture removes the need for Apache/XAMPP entirely, reducing:

- startup conflicts
- service instability
- port collisions
- operational maintenance

---

## Dynamic Printer Discovery

Instead of relying on hardcoded printer names, the new system dynamically detects Zebra printers using Windows printer APIs and port metadata.

This allows the application to continue functioning even when:

- printers are swapped
- drivers are reinstalled
- Windows creates duplicate printer names (i.e Copy 1, Copy 2, ...)
- devices move between shipping stations

---

## Improved Operational Reliability

The new print service:

- starts automatically as a Windows service
- isolates print jobs through queue processing
- exposes health monitoring endpoints
- provides centralized logging for easier debugging
- reduces manual troubleshooting requirements

---

# Lessons Learned

This project involved solving several real-world operational and systems engineering problems, including:

- local HTTPS communication
- CORS handling
- Windows service management
- printer spooler APIs
- RAW ZPL printing
- concurrent print processing
- deployment automation
- legacy system migration

---

# Installation

## Requirements

- Windows 10/11
- Python 3.12+
- Zebra GK420d printer
- SumatraPDF
- NSSM (Non-Sucking Service Manager)

---

# Setup

## Clone Repository

```bash
git clone https://github.com/Lmorfin/print-service.git
cd print-service
```

---

## Create Virtual Environment

```bash
python -m venv venv
```

Activate the environment:

```bash
.\venv\Scripts\activate
```

---

## Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Configure Certificates

Place SSL certificate files inside:

```text
certs/
```

Expected files:

```text
gd_bundle.crt
example.com.key
```

---

## Run Locally

```bash
python server.py
```

---

# Installing as a Windows Service

This project uses NSSM to run the print service as a persistent Windows service.

## Install Service

```bash
.\nssm.exe install printservice
```

Use the following values inside NSSM:

### Application Path

```text
C:\printservice\venv\Scripts\python.exe
```

### Arguments

```text
C:\printservice\server.py
```

### Startup Directory

```text
C:\printservice
```

---

## Start Service

```bash
.\nssm.exe start printservice
```

---

## Stop Service

```bash
.\nssm.exe stop printservice
```

---

## Remove Service

```bash
.\nssm.exe remove printservice
```

# Disclaimer

This repository contains a generalized and sanitized version of an internal production tool. Proprietary business logic, credentials, domains, and company-specific implementation details have been removed or modified.
