import socket
import threading

HOST = "0.0.0.0"
PORT = 5053

lock = threading.Lock()
clients = {}      # connection -> username (logged-in users only)
send_locks = {}   # connection -> lock, so two threads never send on one socket at once

trains = {
    "T101": {"status": "on time", "platform": "1"},
    "T102": {"status": "delayed", "platform": "2"},
    "T103": {"status": "on time", "platform": "3"},
    "T104": {"status": "cancelled", "platform": "-"},
}
VALID_STATUS = ["on time", "delayed", "cancelled"]

incidents = {}          # id -> details
next_incident_id = 1


def send_line(conn, text):
    send_lock = send_locks.get(conn)
    if send_lock is None:
        return
    with send_lock:
        conn.sendall((text + "\n").encode())


def broadcast(text, skip=None):
    # send NOTIFY to every logged-in client except the one who made the change
    with lock:
        targets = [c for c in clients if c is not skip]
    for c in targets:
        try:
            send_line(c, "NOTIFY|" + text)
        except OSError:
            pass  # that client is gone, its own thread will clean up


def process_command(conn, parts):
    global next_incident_id
    command = parts[0].upper()

    if command == "LOGIN":
        if len(parts) != 3:
            return "ERROR|usage LOGIN|name|role"
        with lock:
            clients[conn] = parts[1]
        return "OK|welcome " + parts[1]

    with lock:
        username = clients.get(conn)
    if username is None:
        return "ERROR|please LOGIN first"

    if command == "VIEW_TRAINS":
        with lock:
            items = [t + "," + d["status"] + "," + d["platform"]
                     for t, d in trains.items()]
        return "OK|" + ";".join(items)

    if command == "STATUS":
        if len(parts) != 3:
            return "ERROR|usage STATUS|train|status"
        train = parts[1].upper()
        status = parts[2].lower()
        if status not in VALID_STATUS:
            return "ERROR|status must be on time, delayed or cancelled"
        with lock:
            if train not in trains:
                return "ERROR|unknown train"
            trains[train]["status"] = status
        broadcast(train + " is now " + status, skip=conn)
        return "OK|" + train + " is now " + status

    if command == "PLATFORM":
        if len(parts) != 3:
            return "ERROR|usage PLATFORM|train|number"
        train = parts[1].upper()
        number = parts[2]
        if not number.isdigit():
            return "ERROR|platform must be a number"
        with lock:
            if train not in trains:
                return "ERROR|unknown train"
            trains[train]["platform"] = number
        broadcast(train + " is now on platform " + number, skip=conn)
        return "OK|" + train + " is now on platform " + number

    if command == "REPORT":
        if len(parts) != 4:
            return "ERROR|usage REPORT|train|type|description"
        train = parts[1].upper()
        incident_type = parts[2].lower().strip()
        description = parts[3].strip()
        if incident_type == "" or description == "":
            return "ERROR|type and description cannot be empty"
        with lock:
            if train not in trains:
                return "ERROR|unknown train"
            incident_id = next_incident_id
            next_incident_id += 1
            incidents[incident_id] = {
                "train": train,
                "type": incident_type,
                "description": description,
                "reporter": username,
                "status": "NEW",
            }
        broadcast("new incident " + str(incident_id) + " on " + train + ": "
                  + incident_type + " - " + description
                  + " (reported by " + username + ")", skip=conn)
        return "OK|incident " + str(incident_id) + " created"

    if command == "VIEW_INCIDENTS":
        with lock:
            items = [str(i) + "," + d["train"] + "," + d["type"] + "," + d["status"]
                     for i, d in incidents.items()]
        if not items:
            return "OK|no incidents"
        return "OK|" + ";".join(items)

    if command == "ACK":
        if len(parts) != 2 or not parts[1].isdigit():
            return "ERROR|usage ACK|incident_id"
        incident_id = int(parts[1])
        with lock:
            if incident_id not in incidents:
                return "ERROR|unknown incident"
            if incidents[incident_id]["status"] != "NEW":
                return "ERROR|incident already acknowledged"
            incidents[incident_id]["status"] = "ACKNOWLEDGED"
        broadcast("incident " + str(incident_id) + " acknowledged by " + username,
                  skip=conn)
        return "OK|incident " + str(incident_id) + " acknowledged"

    if command == "PROGRESS":
        if len(parts) != 3 or not parts[1].isdigit():
            return "ERROR|usage PROGRESS|incident_id|in progress/resolved"
        incident_id = int(parts[1])
        new_status = parts[2].lower()
        if new_status not in ["in progress", "resolved"]:
            return "ERROR|status must be in progress or resolved"
        with lock:
            if incident_id not in incidents:
                return "ERROR|unknown incident"
            if incidents[incident_id]["status"] == "NEW":
                return "ERROR|acknowledge the incident first"
            incidents[incident_id]["status"] = new_status.upper()
        broadcast("incident " + str(incident_id) + " is now " + new_status
                  + " (updated by " + username + ")", skip=conn)
        return "OK|incident " + str(incident_id) + " is now " + new_status

    return "ERROR|unknown command"


def handle_client(conn, addr):
    print("Connected:", addr)
    with lock:
        send_locks[conn] = threading.Lock()
    try:
        reader = conn.makefile("r", encoding="utf-8", errors="replace")
        for line in reader:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            if parts[0].upper() == "LOGOUT":
                send_line(conn, "OK|bye")
                break
            send_line(conn, process_command(conn, parts))
    except (ConnectionResetError, BrokenPipeError, OSError):
        print("Connection lost:", addr)
    finally:
        with lock:
            clients.pop(conn, None)
            send_locks.pop(conn, None)
        conn.close()
        print("Disconnected:", addr)


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print("RailOps server listening on port", PORT)
    try:
        while True:
            conn, addr = server.accept()
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("Server stopped")
    finally:
        server.close()


main()