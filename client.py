import socket

SERVER_IP = "127.0.0.1"
PORT = 5053

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((SERVER_IP, PORT))
print("Connected to server")

client.sendall("LOGIN|staff1|staff\n".encode())
reply = client.recv(1024).decode()
print("Server says:", reply)

client.close()