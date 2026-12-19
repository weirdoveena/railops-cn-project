import socket
import threading

# Ask for the server address; pressing Enter uses this same laptop
SERVER_IP = input("Server IP (press Enter for this laptop): ").strip() or "127.0.0.1"
PORT = 5053

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    sock.connect((SERVER_IP, PORT))
except OSError as e:
    print("Could not connect to", SERVER_IP, "port", PORT, "-", e)
    raise SystemExit
reader = sock.makefile("r", encoding="utf-8", errors="replace")


def listen():
    # background thread: prints everything the server sends (replies and notifications)
    for line in reader:
        print("\n<<", line.strip())
        print("> ", end="", flush=True)
    print("\nServer closed the connection")


threading.Thread(target=listen, daemon=True).start()

print("Connected. Type commands like LOGIN|staff1|staff  (type quit to exit)")
while True:
    text = input("> ")
    if text.lower() == "quit":
        break
    sock.sendall((text + "\n").encode())

sock.close()