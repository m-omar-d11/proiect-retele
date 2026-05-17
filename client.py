import socket
import threading
import json
import sys

class Client:
    def __init__(self, host='127.0.0.1', port=5000):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.sock.connect((host, port))
            print(f"Conectat la serverul {host}:{port}")
        except Exception as e:
            print(f"Nu s-a putut conecta la server: {e}")
            sys.exit(1)

    def listen_server(self):
        f = self.sock.makefile('rw', encoding='utf-8')
        try:
            for line in f:
                if not line.strip():
                    continue
                resp = json.loads(line)
                status = resp.get("status")
                sema = resp.get("sema", "")
                msg = resp.get("msg", "")
                
                if status == "GRANTED":
                    print(f"\n[SERVER] -> Acces ACORDAT pentru semaforul '{sema}'!")
                elif status == "WAITING":
                    print(f"\n[SERVER] -> In asteptare pentru semaforul '{sema}'...")
                elif status == "RELEASED":
                    print(f"\n[SERVER] -> Semaforul '{sema}' a fost eliberat.")
                elif status == "ERROR":
                    print(f"\n[SERVER EROARE] -> {msg}")
                print("> ", end="", flush=True) # Reprinteaza promptul
        except Exception as e:
            print("\nConexiunea cu serverul s-a inchis.")
            sys.exit(0)

    def start(self):
        # Pornim un thread care asculta constant raspunsurile serverului
        t = threading.Thread(target=self.listen_server)
        t.daemon = True
        t.start()

        print("Comenzi disponibile:")
        print("  acquire <nume_semafor>")
        print("  release <nume_semafor>")
        print("  exit")
        
        while True:
            try:
                cmd = input("> ").strip().split()
                if not cmd:
                    continue
                
                action = cmd[0].lower()
                
                if action == "exit":
                    break
                    
                if len(cmd) < 2:
                    print("Eroare: Specifica numele semaforului.")
                    continue
                    
                sema_name = cmd[1]
                
                if action == "acquire":
                    req = {"action": "ACQUIRE", "sema": sema_name}
                elif action == "release":
                    req = {"action": "RELEASE", "sema": sema_name}
                else:
                    print("Comanda necunoscuta.")
                    continue
                    
                self.sock.sendall((json.dumps(req) + "\n").encode('utf-8'))
                
            except KeyboardInterrupt:
                break

        self.sock.close()

if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'
    client = Client(host=host)
    client.start()