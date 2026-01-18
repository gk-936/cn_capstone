import socket
import threading
import time
import sys
from datetime import datetime

class HeartbeatPeer:
    def __init__(self, listen_port=5000, remote_host=None, remote_port=5000, check_interval=5):
        """
        Create a heartbeat peer that both sends and receives heartbeats
        
        Args:
            listen_port: Port to listen for incoming heartbeats
            remote_host: Tailscale IP of the other device (None for listen-only)
            remote_port: Port of the other device
            check_interval: Seconds between heartbeats and checks
        """
        self.listen_port = listen_port
        self.remote_host = remote_host
        self.remote_port = remote_port
        self.check_interval = check_interval
        
        self.last_heartbeat_time = None
        self.is_running = True
        
        # Print Tailscale IP info
        self.print_network_info()
    
    def print_network_info(self):
        """Print network information to help with setup"""
        try:
            # Get local IP addresses
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            print(f"Hostname: {hostname}")
            print(f"Local IP: {local_ip}")
            print(f"Listening on port: {self.listen_port}")
            
            if self.remote_host:
                print(f"Sending heartbeats to: {self.remote_host}:{self.remote_port}")
            else:
                print("Running in listen-only mode (no remote host specified)")
            print("-" * 40)
        except:
            print("Note: Could not determine network info automatically")
    
    def start_server(self):
        """Start listening for heartbeats"""
        def server_thread():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(('0.0.0.0', self.listen_port))
                sock.settimeout(1.0)  # 1 second timeout
                
                print(f"Heartbeat server started on port {self.listen_port}")
                
                while self.is_running:
                    try:
                        data, addr = sock.recvfrom(1024)
                        if data == b"HEARTBEAT":
                            self.last_heartbeat_time = time.time()
                            timestamp = datetime.now().strftime("%H:%M:%S")
                            print(f"[{timestamp}] Heartbeat received from {addr[0]}:{addr[1]}")
                            
                            # Send acknowledgment
                            sock.sendto(b"ACK", addr)
                    except socket.timeout:
                        continue
                    except Exception as e:
                        if self.is_running:
                            print(f"Server error: {e}")
        
        threading.Thread(target=server_thread, daemon=True).start()
    
    def start_client(self):
        """Start sending heartbeats to remote host"""
        if not self.remote_host:
            return
        
        def client_thread():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(2.0)
                
                while self.is_running:
                    try:
                        # Send heartbeat
                        sock.sendto(b"HEARTBEAT", (self.remote_host, self.remote_port))
                        timestamp = datetime.now().strftime("%H:%M:%S")
                        print(f"[{timestamp}] Heartbeat sent to {self.remote_host}:{self.remote_port}")
                        
                        # Try to receive acknowledgment
                        try:
                            data, addr = sock.recvfrom(1024)
                            if data == b"ACK":
                                print(f"  ↳ Acknowledged by {addr[0]}")
                        except socket.timeout:
                            print("  ↳ No acknowledgment received")
                        
                    except Exception as e:
                        print(f"Client error: {e}")
                    
                    time.sleep(self.check_interval)
        
        threading.Thread(target=client_thread, daemon=True).start()
    
    def start_monitor(self):
        """Monitor connection status"""
        def monitor_thread():
            while self.is_running:
                time.sleep(self.check_interval)
                
                if self.last_heartbeat_time:
                    time_since = time.time() - self.last_heartbeat_time
                    if time_since > self.check_interval * 3:
                        print(f"⚠️  WARNING: No heartbeat for {time_since:.1f} seconds!")
                    elif time_since > self.check_interval * 5:
                        print(f"❌ ALERT: Connection may be lost! {time_since:.1f} seconds since last heartbeat")
        
        threading.Thread(target=monitor_thread, daemon=True).start()
    
    def run(self):
        """Start all services"""
        print("Starting Heartbeat System...")
        print("Press Ctrl+C to stop\n")
        
        self.start_server()
        self.start_client()
        self.start_monitor()
        
        try:
            while self.is_running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            self.is_running = False
            sys.exit(0)


def get_tailscale_ip():
    """Try to get Tailscale IP (optional helper function)"""
    try:
        import subprocess
        result = subprocess.run(['tailscale', 'ip'], 
                              capture_output=True, text=True, timeout=2)
        if result.returncode == 0:
            ips = result.stdout.strip().split('\n')
            print("Tailscale IPs found:")
            for ip in ips:
                print(f"  - {ip}")
            return ips[0] if ips else None
    except:
        pass
    return None


if __name__ == "__main__":
    # Configuration
    LISTEN_PORT = 5000
    CHECK_INTERVAL = 5  # seconds
    
    # Try to detect Tailscale IP
    tailscale_ip = get_tailscale_ip()
    
    # Ask for remote host if not provided
    if len(sys.argv) > 1:
        REMOTE_HOST = sys.argv[1]
    else:
        REMOTE_HOST = input(f"Enter remote Tailscale IP (or press Enter for listen-only): ").strip()
        if not REMOTE_HOST:
            REMOTE_HOST = None
    
    # Create and run the heartbeat peer
    peer = HeartbeatPeer(
        listen_port=LISTEN_PORT,
        remote_host=REMOTE_HOST,
        remote_port=LISTEN_PORT,
        check_interval=CHECK_INTERVAL
    )
    
    peer.run()
