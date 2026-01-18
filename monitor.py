import socket
import threading
import time
import sys
from datetime import datetime
import json
import os

class DeviceMonitor:
    def __init__(self, device_name, listen_port=5000, remote_host=None, remote_port=5000, 
                 check_interval=3, timeout_threshold=3):
        """
        Device monitoring system with clear down/up notifications
        
        Args:
            device_name: Name of this device for identification
            listen_port: Port to listen on
            remote_host: Tailscale IP of remote device (None for listen-only)
            remote_port: Remote device port
            check_interval: Seconds between heartbeats
            timeout_threshold: Number of missed heartbeats before declaring device down
        """
        self.device_name = device_name
        self.listen_port = listen_port
        self.remote_host = remote_host
        self.remote_port = remote_port
        self.check_interval = check_interval
        self.timeout_threshold = timeout_threshold
        
        # Device status tracking
        self.remote_status = "UNKNOWN"  # UNKNOWN, UP, DOWN
        self.last_heartbeat_time = None
        self.missed_beats = 0
        self.total_beats_sent = 0
        self.total_beats_received = 0
        self.is_running = True
        
        # Lock for thread safety
        self.status_lock = threading.Lock()
        
        # Status file for persistence
        self.status_file = "device_status.json"
        
        # Print startup information
        self.print_startup_info()
    
    def print_startup_info(self):
        """Display startup information"""
        print("\n" + "="*60)
        print(f"DEVICE MONITOR - {self.device_name}")
        print("="*60)
        
        # Try to get network info
        try:
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            print(f"Local Device: {self.device_name}")
            print(f"Hostname: {hostname}")
            print(f"Local IP: {local_ip}")
            print(f"Listening on port: {self.listen_port}")
            
            if self.remote_host:
                print(f"\nMonitoring Remote Device:")
                print(f"  Address: {self.remote_host}:{self.remote_port}")
                print(f"  Heartbeat interval: {self.check_interval}s")
                print(f"  Timeout threshold: {self.check_interval * self.timeout_threshold}s")
            else:
                print("\nRunning in passive mode (waiting for connections)")
            
            print("\nStatus Legend:")
            print("  ✅  - Device is UP and responding")
            print("  ❌  - Device is DOWN or not responding")
            print("  ⚠️   - Connection unstable")
            print("="*60 + "\n")
        except Exception as e:
            print(f"Could not determine network info: {e}")
    
    def save_status(self, status, last_seen):
        """Save device status to file"""
        try:
            status_data = {
                "device_name": self.device_name,
                "remote_device": self.remote_host,
                "status": status,
                "last_seen": last_seen,
                "timestamp": datetime.now().isoformat()
            }
            with open(self.status_file, 'w') as f:
                json.dump(status_data, f, indent=2)
        except:
            pass
    
    def start_heartbeat_server(self):
        """Start UDP server to listen for heartbeats"""
        def server_thread():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(('0.0.0.0', self.listen_port))
                sock.settimeout(1.0)
                
                print(f"📡 Heartbeat server started on port {self.listen_port}")
                
                while self.is_running:
                    try:
                        data, addr = sock.recvfrom(1024)
                        
                        if data.startswith(b"HEARTBEAT"):
                            with self.status_lock:
                                self.last_heartbeat_time = time.time()
                                self.total_beats_received += 1
                            
                            # Extract device name from heartbeat
                            parts = data.decode().split("|")
                            remote_name = parts[1] if len(parts) > 1 else addr[0]
                            
                            timestamp = datetime.now().strftime("%H:%M:%S")
                            print(f"[{timestamp}] 💓 Heartbeat from {remote_name} ({addr[0]})")
                            
                            # Send acknowledgment with our name
                            ack_msg = f"ACK|{self.device_name}"
                            sock.sendto(ack_msg.encode(), addr)
                            
                    except socket.timeout:
                        continue
                    except Exception as e:
                        if self.is_running:
                            print(f"Server error: {e}")
        
        threading.Thread(target=server_thread, daemon=True).start()
    
    def start_heartbeat_client(self):
        """Start client to send heartbeats to remote device"""
        if not self.remote_host:
            return
        
        def client_thread():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(2.0)
                
                while self.is_running:
                    try:
                        # Send heartbeat with our device name
                        heartbeat_msg = f"HEARTBEAT|{self.device_name}"
                        sock.sendto(heartbeat_msg.encode(), (self.remote_host, self.remote_port))
                        
                        with self.status_lock:
                            self.total_beats_sent += 1
                        
                        # Try to receive acknowledgment
                        try:
                            data, addr = sock.recvfrom(1024)
                            if data.startswith(b"ACK"):
                                parts = data.decode().split("|")
                                remote_name = parts[1] if len(parts) > 1 else "Unknown"
                                self.update_device_status("UP", remote_name)
                        except socket.timeout:
                            # No acknowledgment received
                            self.check_device_status()
                        
                        # Display current status
                        self.display_status()
                        
                    except Exception as e:
                        print(f"⚠️  Send error: {e}")
                        self.update_device_status("DOWN")
                    
                    time.sleep(self.check_interval)
        
        threading.Thread(target=client_thread, daemon=True).start()
    
    def update_device_status(self, new_status, remote_name=""):
        """Update device status with change detection"""
        with self.status_lock:
            old_status = self.remote_status
            
            if new_status == "UP":
                self.missed_beats = 0
                self.remote_status = "UP"
                last_seen = datetime.now().strftime("%H:%M:%S")
                
                if old_status != "UP":
                    self.notify_status_change("UP", remote_name)
                    self.save_status("UP", last_seen)
                    
            elif new_status == "DOWN":
                self.missed_beats += 1
                
                # Only declare DOWN after threshold is exceeded
                if self.missed_beats >= self.timeout_threshold:
                    if old_status != "DOWN":
                        self.remote_status = "DOWN"
                        self.notify_status_change("DOWN", remote_name)
                        last_seen = datetime.now().strftime("%H:%M:%S")
                        self.save_status("DOWN", last_seen)
                elif old_status == "UP":
                    # Device is starting to miss heartbeats
                    self.remote_status = "UNSTABLE"
                    print(f"⚠️  Warning: {self.missed_beats} consecutive heartbeats missed")
    
    def check_device_status(self):
        """Check if device should be marked as down based on time"""
        if self.last_heartbeat_time:
            time_since = time.time() - self.last_heartbeat_time
            threshold = self.check_interval * self.timeout_threshold
            
            if time_since > threshold:
                self.update_device_status("DOWN")
    
    def notify_status_change(self, status, remote_name=""):
        """Send notification when device status changes"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        if status == "UP":
            print(f"\n{'='*60}")
            print(f"[{timestamp}] 🎉 DEVICE IS UP: {remote_name or self.remote_host}")
            print(f"{'='*60}\n")
            
        elif status == "DOWN":
            print(f"\n{'='*60}")
            print(f"[{timestamp}] 🚨 DEVICE IS DOWN: {remote_name or self.remote_host}")
            print(f"  Last seen: {self.get_last_seen_time()}")
            print(f"  Time since last heartbeat: {self.get_time_since_last()} seconds")
            print(f"{'='*60}\n")
    
    def get_last_seen_time(self):
        """Format last seen time"""
        if self.last_heartbeat_time:
            return datetime.fromtimestamp(self.last_heartbeat_time).strftime("%H:%M:%S")
        return "Never"
    
    def get_time_since_last(self):
        """Get seconds since last heartbeat"""
        if self.last_heartbeat_time:
            return int(time.time() - self.last_heartbeat_time)
        return "N/A"
    
    def display_status(self):
        """Display current status on a single line"""
        with self.status_lock:
            if self.remote_status == "UP":
                status_icon = "✅"
                status_text = "UP"
            elif self.remote_status == "DOWN":
                status_icon = "❌"
                status_text = "DOWN"
            elif self.remote_status == "UNSTABLE":
                status_icon = "⚠️"
                status_text = "UNSTABLE"
            else:
                status_icon = "❓"
                status_text = "UNKNOWN"
            
            # Clear line and print status
            sys.stdout.write('\r' + ' ' * 80 + '\r')
            sys.stdout.write(f"[{datetime.now().strftime('%H:%M:%S')}] ")
            sys.stdout.write(f"{status_icon} Remote Device: {status_text} ")
            sys.stdout.write(f"| Sent: {self.total_beats_sent} ")
            sys.stdout.write(f"| Received: {self.total_beats_received} ")
            sys.stdout.write(f"| Last: {self.get_last_seen_time()}")
            sys.stdout.flush()
    
    def start_status_monitor(self):
        """Start periodic status checking"""
        def monitor_thread():
            while self.is_running:
                self.check_device_status()
                time.sleep(self.check_interval)
        
        threading.Thread(target=monitor_thread, daemon=True).start()
    
    def run(self):
        """Start all monitoring services"""
        print("Starting Device Monitoring System...")
        print("Press Ctrl+C to stop\n")
        
        # Start all threads
        self.start_heartbeat_server()
        self.start_heartbeat_client()
        self.start_status_monitor()
        
        # Initial delay to allow connections
        time.sleep(2)
        
        try:
            # Main loop
            while self.is_running:
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n\n" + "="*60)
            print("Shutting down Device Monitor...")
            print(f"Final Status: Remote device is {self.remote_status}")
            print(f"Total heartbeats sent: {self.total_beats_sent}")
            print(f"Total heartbeats received: {self.total_beats_received}")
            print("="*60)
            self.is_running = False
            sys.exit(0)


def get_tailscale_info():
    """Try to get Tailscale information"""
    try:
        import subprocess
        
        # Get Tailscale IP
        result = subprocess.run(['tailscale', 'ip'], 
                              capture_output=True, text=True, timeout=2)
        if result.returncode == 0:
            ips = [ip.strip() for ip in result.stdout.split('\n') if ip.strip()]
            return ips
    except:
        pass
    return None


def main():
    """Main function with user-friendly setup"""
    print("\n" + "="*60)
    print("DEVICE HEARTBEAT MONITOR")
    print("="*60)
    
    # Get device name
    device_name = input("Enter name for this device: ").strip()
    if not device_name:
        device_name = socket.gethostname()
    
    # Try to get Tailscale IPs
    tailscale_ips = get_tailscale_info()
    if tailscale_ips:
        print(f"\nDetected Tailscale IPs:")
        for i, ip in enumerate(tailscale_ips, 1):
            print(f"  {i}. {ip}")
        print()
    
    # Get remote device info
    remote_host = input("Enter remote device Tailscale IP (press Enter for listen-only): ").strip()
    if not remote_host:
        remote_host = None
    
    # Port configuration
    try:
        listen_port = int(input("Enter port to listen on (default 5000): ") or "5000")
        remote_port = int(input("Enter remote device port (default 5000): ") or "5000")
    except ValueError:
        print("Invalid port number, using default 5000")
        listen_port = 5000
        remote_port = 5000
    
    # Create and start monitor
    monitor = DeviceMonitor(
        device_name=device_name,
        listen_port=listen_port,
        remote_host=remote_host,
        remote_port=remote_port,
        check_interval=3,  # 3 seconds between heartbeats
        timeout_threshold=3  # 3 missed heartbeats = 9 seconds timeout
    )
    
    monitor.run()


if __name__ == "__main__":
    main()
