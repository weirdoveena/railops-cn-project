# RailOps server - TCP server for the railway operations application
# Port 5053 (5000 + X, X = 53). Messages are text lines with | between fields.

import socket
import threading

HOST = "0.0.0.0"   # accept connections from any device on the network
PORT = 5053

# One lock protects the shared data (clients, trains, incidents),
# because every client runs in its own thread.
lock = threading.Lock()
clients = {}      # connection -> username (only logged-in users)
send_locks = {}   # connection -> lock, so two threads never send on one socket at once

# Demo train data kept in memory
trains = {
    "T101": {"status": "on time", "platform": "1"},
    "T102": {"status": "delayed", "platform": "2"},
    "T103": {"status": "on time", "platform": "3"},
    "T104": {"status": "cancelled", "platform": "-"},
}
VALID_STATUS = ["on time", "delayed", "cancelled"]

incidents = {}          # incident id -> details
next_incident_id = 1    # counter that gives each incident a unique number


def send_line(conn, text):
    # Send one message: add the newline that ends every message and encode to bytes
    send_lock = send_locks.get(conn)
    if send_lock is None:
        return
    with send_lock:
        conn.sendall((text + "\n").encode())


def broadcast(text, skip=None):
    # Send NOTIFY to every logged-in client except the one who made the change
    # (that client already gets an OK reply)
    with lock:
        targets = [c for c in clients if c is not skip]
    for c in targets:
        try:
            send_line(c, "NOTIFY|" + text)
        except OSError:
            pass  # that client is gone, its own thread will clean up


def process_command(conn, parts):
    # parts is the received line split on | (for example ["STATUS", "T101", "delayed"])
    # Returns the reply text for this client
    global next_incident_id
    command = parts[0].upper()

    # LOGIN is the only command allowed before logging in
    if command == "LOGIN":
        if len(parts) != 3:
            return "ERROR|usage LOGIN|name|role"
        with lock:
            clients[conn] = parts[1]
        return "OK|welcome " + parts[1]

    # Every other command needs a logged-in user
    with lock:
        username = clients.get(conn)
    if username is None:
        return "ERROR|please LOGIN first"

    # View the status and platform of all trains
    if command == "VIEW_TRAINS":
        with lock:
            items = [t + "," + d["status"] + "," + d["platform"]
                     for t, d in trains.items()]
        return "OK|" + ";".join(items)

    # Update a train's status, then notify the other clients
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
        # broadcast is called outside the lock block (the lock is not re-entrant)
        broadcast(train + " is now " + status, skip=conn)
        return "OK|" + train + " is now " + status

    # Assign or update a train's platform, then notify the other clients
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

    # Report a delay or technical problem: creates a new incident with status NEW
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

    # List all incidents as id,train,type,status
    if command == "VIEW_INCIDENTS":
        with lock:
            items = [str(i) + "," + d["train"] + "," + d["type"] + "," + d["status"]
                     for i, d in incidents.items()]
        if not items:
            return "OK|no incidents"
        return "OK|" + ";".join(items)

    # Staff acknowledge a new incident: NEW -> ACKNOWLEDGED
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

    # Track progress: ACKNOWLEDGED -> IN PROGRESS -> RESOLVED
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
    # Runs in its own thread, one per connected client
    print("Connected:", addr)
    with lock:
        send_locks[conn] = threading.Lock()
    try:
        # makefile lets us read one line at a time (TCP is a stream, so every
        # message ends with a newline to mark where it stops)
        reader = conn.makefile("r", encoding="utf-8", errors="replace")
        for line in reader:
            line = line.strip()
            if not line:
                continue  # ignore empty lines
            parts = line.split("|")
            if parts[0].upper() == "LOGOUT":
                send_line(conn, "OK|bye")
                break
            send_line(conn, process_command(conn, parts))
    except (ConnectionResetError, BrokenPipeError, OSError):
        # client disappeared suddenly: log it and carry on, the server keeps running
        print("Connection lost:", addr)
    finally:
        # always clean up, whether the client logged out or vanished
        with lock:
            clients.pop(conn, None)
            send_locks.pop(conn, None)
        conn.close()
        print("Disconnected:", addr)


def main():
    # Create the TCP socket, bind it to the port and wait for clients
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # allow quick restart
    server.bind((HOST, PORT))
    server.listen()
    print("RailOps server listening on port", PORT)
    try:
        while True:
            conn, addr = server.accept()  # waits until a client connects
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("Server stopped")
    finally:
        server.close()


main()