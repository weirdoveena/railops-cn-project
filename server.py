import socket
import threading

HOST = "0.0.0.0"
PORT = 5053

lock = threading.Lock()
clients = {}  # connection -> username

trains = {
    "T101": {"status": "on time", "platform": "1"},
    "T102": {"status": "delayed", "platform": "2"},
    "T103": {"status": "on time", "platform": "3"},
    "T104": {"status": "cancelled", "platform": "-"},
}
VALID_STATUS = ["on time", "delayed", "cancelled"]


def send_line(conn, text):
    conn.sendall((text + "\n").encode())


def process_command(conn, parts):
    command = parts[0].upper()

    if command == "LOGIN":
        if len(parts) != 3:
            return "ERROR|usage LOGIN|name|role"
        with lock:
            clients[conn] = parts[1]
        return "OK|welcome " + parts[1]

    with lock:
        logged_in = conn in clients
    if not logged_in:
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
        return "OK|" + train + " is now on platform " + number

    return "ERROR|unknown command"


def handle_client(conn, addr):
    print("Connected:", addr)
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