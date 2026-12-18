import socket
import threading

HOST = "0.0.0.0"
PORT = 5053

clients = {}                    # connection -> username
clients_lock = threading.Lock() # protects the dictionary


def send_line(conn, text):
    conn.sendall((text + "\n").encode())


def handle_client(conn, addr):
    print("Connected:", addr)
    try:
        reader = conn.makefile("r", encoding="utf-8", errors="replace")
        for line in reader:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            command = parts[0].upper()

            if command == "LOGIN" and len(parts) == 3:
                with clients_lock:
                    clients[conn] = parts[1]
                send_line(conn, "OK|welcome " + parts[1])
            elif command == "LOGOUT":
                send_line(conn, "OK|bye")
                break
            else:
                send_line(conn, "ERROR|unknown or malformed command")
    except (ConnectionResetError, BrokenPipeError, OSError):
        print("Connection lost:", addr)
    finally:
        with clients_lock:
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