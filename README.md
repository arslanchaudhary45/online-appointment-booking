# Online Appointment Booking

Book available appointments and receive confirmations. Data is stored in `appointments.json` next to the code. Use it from the
command line or from the web app below.

## Web app

```bash
cd online-appointment-booking
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers booking a service at an available time slot, confirming or cancelling appointments, and viewing upcoming bookings with their confirmation codes. Set
the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd online-appointment-booking
python3 appointments.py --help
```

## Commands

### Add a record

```bash
python3 appointments.py add --customer "Arslan Nasir" --email arslan@example.com --service Consultation --date 2026-12-05 --time 10:00
```

### List records

```bash
python3 appointments.py list
python3 appointments.py list --search "keyword"
python3 appointments.py list --status confirmed
python3 appointments.py slots --service Haircut --date 2026-12-05
```

### Show one record

```bash
python3 appointments.py show 1
```

### Edit a record

```bash
python3 appointments.py edit 1 --time 11:00
```

### Delete a record

```bash
python3 appointments.py delete 1
```

### Statistics

```bash
python3 appointments.py stats
```

### Slots, confirm and cancel

```bash
python3 appointments.py slots --service Haircut --date 2026-12-05
python3 appointments.py confirm 1
python3 appointments.py cancel 2
```


## Data

Records are saved in `appointments.json` in this folder. Each record has an id,
the fields listed above, and a creation date. The file ships with a
small set of clearly-labelled demo records so the interface is not
empty on first run; delete them from the web UI or with
`python3 appointments.py delete <id>` to start fresh.
