import socket
import threading
import json
import sys

class SemaphoreServer:
    def __init__(self, host='0.0.0.0', port=5000):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        # Starea sistemului
        # Structura: { 'nume_semafor': {'owner': conn, 'waiters': [conn1, conn2, ...]} }
        self.semaphores = {}
        self.state_lock = threading.Lock()
        
    def start(self):
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        print(f"[*] Server pornit pe {self.host}:{self.port}")
        
        try:
            while True:
                conn, addr = self.server_socket.accept()
                print(f"[+] Client conectat: {addr}")
                client_thread = threading.Thread(target=self.handle_client, args=(conn, addr))
                client_thread.daemon = True
                client_thread.start()
        except KeyboardInterrupt:
            print("\n[*] Oprire server...")
            self.server_socket.close()
            sys.exit(0)

    def send_msg(self, conn, msg_dict):
        try:
            msg = json.dumps(msg_dict) + "\n"
            conn.sendall(msg.encode('utf-8'))
        except Exception as e:
            pass # Va fi prins și tratat de mecanismul de deconectare

    def handle_client(self, conn, addr):
        f = conn.makefile('rw', encoding='utf-8')
        try:
            for line in f:
                if not line.strip():
                    continue
                req = json.loads(line)
                action = req.get("action")
                sema_name = req.get("sema")
                
                if action == "ACQUIRE":
                    self.handle_acquire(conn, addr, sema_name)
                elif action == "RELEASE":
                    self.handle_release(conn, addr, sema_name)
                else:
                    self.send_msg(conn, {"status": "ERROR", "msg": "Actiune invalida"})
        except Exception as e:
            print(f"[-] Eroare sau deconectare client {addr}")
        finally:
            self.cleanup_client(conn, addr)
            conn.close()

    def handle_acquire(self, conn, addr, sema_name):
        with self.state_lock: # Sectiune critica
            if sema_name not in self.semaphores:
                self.semaphores[sema_name] = {'owner': None, 'waiters': []}
            
            sema = self.semaphores[sema_name]
            
            if sema['owner'] is None:
                sema['owner'] = conn
                print(f"[*] ACQUIRE: {addr} a primit '{sema_name}'")
                self.send_msg(conn, {"status": "GRANTED", "sema": sema_name})
            else:
                sema['waiters'].append(conn)
                print(f"[*] ACQUIRE: {addr} pus in asteptare pentru '{sema_name}'")
                self.send_msg(conn, {"status": "WAITING", "sema": sema_name})

    def handle_release(self, conn, addr, sema_name):
        with self.state_lock:
            self._release_logic(conn, addr, sema_name, manual=True)

    def cleanup_client(self, conn, addr):
        print(f"[-] Curatare resurse pentru clientul {addr}...")
        with self.state_lock:
            for sema_name, sema in self.semaphores.items():
                # Daca detinea semaforul, il eliberam
                if sema['owner'] == conn:
                    print(f"[*] AUTO-RELEASE: Clientul {addr} detinea '{sema_name}'. Se elibereaza automat.")
                    self._release_logic(conn, addr, sema_name, manual=False)
                # Daca era in asteptare, il stergem din coada
                elif conn in sema['waiters']:
                    sema['waiters'].remove(conn)
                    print(f"[*] AUTO-REMOVE: Clientul {addr} eliminat din lista de asteptare pentru '{sema_name}'.")

    def _release_logic(self, conn, addr, sema_name, manual=True):
        # ATENTIE: Aceasta functie trebuie apelata doar in interiorul unui block `with self.state_lock`
        sema = self.semaphores.get(sema_name)
        if not sema:
            if manual: self.send_msg(conn, {"status": "ERROR", "msg": "Semafor inexistent"})
            return
            
        if sema['owner'] == conn:
            sema['owner'] = None
            if manual:
                self.send_msg(conn, {"status": "RELEASED", "sema": sema_name})
                print(f"[*] RELEASE: {addr} a eliberat '{sema_name}'")
            
            # Acordam semaforul urmatorului din lista (FIFO)
            if sema['waiters']:
                next_conn = sema['waiters'].pop(0)
                sema['owner'] = next_conn
                print(f"[*] TRANSFER: '{sema_name}' acordat automat urmatorului in asteptare.")
                self.send_msg(next_conn, {"status": "GRANTED", "sema": sema_name})
        else:
            if manual:
                self.send_msg(conn, {"status": "ERROR", "msg": "Nu detii acest semafor"})

if __name__ == "__main__":
    server = SemaphoreServer()
    server.start()