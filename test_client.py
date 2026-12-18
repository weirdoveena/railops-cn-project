import socket

SERVER_IP = "127.0.0.1"
PORT = 5053

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((SERVER_IP, PORT))
reader = sock.makefile("r", encoding="utf-8", errors="replace")
print("Connected. Type commands like LOGIN|staff1|staff  (type quit to exit)")

while True:
    text = input("> ")
    if text.lower() == "quit":
        break
    sock.sendall((text + "\n").encode())
    reply = reader.readline()
    if not reply:
        print("Server closed the connection")
        break
    print("Server:", reply.strip())

sock.close()