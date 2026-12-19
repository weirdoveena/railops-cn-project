import socket
import threading

SERVER_IP = "127.0.0.1"
PORT = 5053

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((SERVER_IP, PORT))
reader = sock.makefile("r", encoding="utf-8", errors="replace")


def listen():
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