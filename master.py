#!/usr/bin/env python3
"""
Fixed Master Node - No registration confirmation needed
"""

import socket
import json
import threading
import time
from datetime import datetime

class FixedMaster:
    def __init__(self):
        self.workers = {}
        self.worker_lock = threading.Lock()
        self.running = True
        
        # Ports
        self.heartbeat_port = 5000
        self.command_port = 5001
        
        print("\n" + "="*60)
        print("🐳 FIXED MASTER NODE")
        print("="*60)
        print(f"Listening for workers on port {self.heartbeat_port}")
        print("Workers will auto-register when they send first heartbeat")
        print("="*60 + "\n")
    
    def start_heartbeat_server(self):
        """Simple UDP server for heartbeats"""
        def server():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('0.0.0.0', self.heartbeat_port))
            
            print(f"✅ Master heartbeat server started on port {self.heartbeat_port}")
            print("Waiting for workers to connect...\n")
            
            while self.running:
                try:
                    data, addr = sock.recvfrom(1024)
                    message = json.loads(data.decode())
                    
                    if message.get('type') == 'heartbeat':
                        worker_ip = addr[0]  # Use IP as worker ID
                        hostname = message.get('hostname', f'worker-{addr[0]}')
                        
                        with self.worker_lock:
                            if worker_ip not in self.workers:
                                # New worker
                                self.workers[worker_ip] = {
                                    'hostname': hostname,
                                    'ip': addr[0],
                                    'last_heartbeat': time.time(),
                                    'status': 'online',
                                    'first_seen': datetime.now().strftime('%H:%M:%S'),
                                    'command_port': message.get('command_port', self.command_port)
                                }
                                print(f"✅ NEW WORKER REGISTERED: {hostname} ({addr[0]})")
                            else:
                                # Update existing worker
                                self.workers[worker_ip]['last_heartbeat'] = time.time()
                                self.workers[worker_ip]['status'] = 'online'
                        
                        # Send simple acknowledgment back (optional)
                        ack = json.dumps({'status': 'received', 'time': time.time()})
                        sock.sendto(ack.encode(), addr)
                        
                except json.JSONDecodeError:
                    print(f"⚠️  Invalid JSON from {addr}")
                except Exception as e:
                    print(f"❌ Error: {e}")
        
        threading.Thread(target=server, daemon=True).start()
    
    def monitor_workers(self):
        """Check if workers are still alive"""
        def monitor():
            while self.running:
                time.sleep(3)  # Check every 3 seconds
                
                current_time = time.time()
                
                with self.worker_lock:
                    for worker_ip, worker in self.workers.items():
                        time_since = current_time - worker['last_heartbeat']
                        
                        if time_since > 10:  # 10 seconds timeout
                            if worker['status'] != 'offline':
                                worker['status'] = 'offline'
                                print(f"⚠️  WORKER OFFLINE: {worker['hostname']} ({worker['ip']})")
                        elif time_since > 5 and worker['status'] == 'offline':
                            worker['status'] = 'online'
                            print(f"✅ WORKER BACK ONLINE: {worker['hostname']} ({worker['ip']})")
                    
                    # Remove very old workers (optional)
                    to_remove = []
                    for worker_ip, worker in self.workers.items():
                        if current_time - worker['last_heartbeat'] > 60:  # 1 minute
                            to_remove.append(worker_ip)
                    
                    for worker_ip in to_remove:
                        del self.workers[worker_ip]
                        print(f"🧹 Removed old worker: {worker_ip}")
        
        threading.Thread(target=monitor, daemon=True).start()
    
    def send_docker_command(self, worker_ip, command, container=None):
        """Send a Docker command to a worker"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            
            cmd_msg = {
                'command': command,
                'container': container,
                'timestamp': time.time()
            }
            
            sock.connect((worker_ip, self.command_port))
            sock.send(json.dumps(cmd_msg).encode())
            
            # Wait for response
            response = sock.recv(8192).decode()
            sock.close()
            
            return json.loads(response)
            
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def install_container_all_workers(self, image_name, container_name=None):
        """Install container on all online workers"""
        if not container_name:
            container_name = image_name.split('/')[-1].split(':')[0]
        
        online_workers = []
        with self.worker_lock:
            online_workers = [(w['ip'], w['hostname']) for w in self.workers.values() if w['status'] == 'online']
        
        if not online_workers:
            print("❌ No online workers available")
            return
        
        print(f"Installing {image_name} as {container_name} on {len(online_workers)} workers...")
        
        results = []
        for worker_ip, hostname in online_workers:
            print(f"  Installing on {hostname} ({worker_ip})...")
            result = self.send_docker_command(worker_ip, 'run', f"-d --name {container_name} {image_name}")
            results.append((hostname, worker_ip, result))
        
        # Show results
        print("\nInstallation Results:")
        for hostname, ip, result in results:
            status = "✅" if result.get('status') == 'success' else "❌"
            print(f"  {status} {hostname} ({ip}): {result.get('error', 'Success')}")
    
    def list_all_containers(self):
        """List containers on all workers"""
        online_workers = []
        with self.worker_lock:
            online_workers = [(w['ip'], w['hostname']) for w in self.workers.values() if w['status'] == 'online']
        
        if not online_workers:
            print("❌ No online workers available")
            return
        
        print(f"\nContainers on {len(online_workers)} workers:")
        print("=" * 80)
        
        for worker_ip, hostname in online_workers:
            print(f"\n📦 {hostname} ({worker_ip}):")
            result = self.send_docker_command(worker_ip, 'ps')
            
            if result.get('status') == 'success':
                output = result.get('output', '').strip()
                if output:
                    lines = output.split('\n')
                    for line in lines:
                        if line.strip():
                            print(f"  {line}")
                else:
                    print("  No containers running")
            else:
                print(f"  ❌ Error: {result.get('error', 'Unknown error')}")
    
    def get_worker_containers(self, worker_ip):
        """Get container names for a worker"""
        result = self.send_docker_command(worker_ip, 'ps')
        containers = []
        
        if result.get('status') == 'success':
            output = result.get('output', '').strip()
            if output:
                lines = output.split('\n')
                for line in lines[1:]:  # Skip header
                    if line.strip():
                        parts = line.split()
                        if parts:
                            containers.append(parts[0])  # Container name
        
        return containers[:3]  # Limit to 3 containers for display
    
    def show_dashboard(self):
        """Display grid dashboard"""
        import os
        
        while self.running:
            os.system('clear' if os.name == 'posix' else 'cls')
            
            print("\n" + "="*120)
            print("🐳 DOCKER CLUSTER DASHBOARD")
            print("="*120)
            
            with self.worker_lock:
                if not self.workers:
                    print("\nNo workers connected yet...")
                    print("Make sure workers are running with: python worker.py <master_ip>")
                else:
                    # Header
                    print(f"{'WORKER':<25} {'STATUS':<10} {'IP ADDRESS':<15} {'CONTAINERS':<50}")
                    print("-" * 120)
                    
                    # Worker rows
                    for worker_ip, worker in self.workers.items():
                        status_icon = "🟢 ONLINE" if worker['status'] == 'online' else "🔴 OFFLINE"
                        hostname = worker['hostname'][:20]  # Truncate long hostnames
                        
                        # Get containers for online workers
                        if worker['status'] == 'online':
                            containers = self.get_worker_containers(worker_ip)
                            container_str = ", ".join(containers) if containers else "No containers"
                        else:
                            container_str = "Offline"
                        
                        print(f"{hostname:<25} {status_icon:<10} {worker_ip:<15} {container_str:<50}")
            
            print("\n" + "="*120)
            print("Press 'c' for commands | 'r' to refresh | 'q' to quit")
            print("="*120)
            
            try:
                choice = input("\n> ").strip().lower()
                
                if choice == 'q':
                    print("Shutting down master...")
                    self.running = False
                    break
                elif choice == 'c':
                    self.show_command_interface()
                elif choice == 'r':
                    continue
                else:
                    print("❌ Invalid choice. Use 'c', 'r', or 'q'")
                    time.sleep(1)
                    
            except KeyboardInterrupt:
                self.running = False
                break
    
    def show_command_interface(self):
        """Separate command interface"""
        import os
        
        while self.running:
            os.system('clear' if os.name == 'posix' else 'cls')
            
            print("\n" + "="*80)
            print("💻 COMMAND INTERFACE")
            print("="*80)
            print("Available Commands:")
            print("  install <image> [name]     - Install container on all workers")
            print("  start <ip> <container>     - Start container on specific worker")
            print("  stop <ip> <container>      - Stop container on specific worker")
            print("  restart <ip> <container>   - Restart container on specific worker")
            print("  status <ip>                - Show containers on specific worker")
            print("  list                       - List all containers on all workers")
            print("  workers                    - Show worker status")
            print("  exit                       - Exit command interface")
            print("="*80)
            
            try:
                cmd = input("\ncommand> ").strip()
                
                if cmd == 'exit':
                    break
                elif cmd == 'workers':
                    self.show_worker_status()
                elif cmd.startswith('install '):
                    self.execute_install_command(cmd)
                elif cmd.startswith(('start ', 'stop ', 'restart ')):
                    self.execute_container_command(cmd)
                elif cmd.startswith('status '):
                    self.execute_status_command(cmd)
                elif cmd == 'list':
                    self.execute_list_command()
                else:
                    print("❌ Unknown command. Type 'exit' to return to dashboard.")
                    input("Press Enter to continue...")
                    
            except KeyboardInterrupt:
                break
    
    def show_worker_status(self):
        """Show detailed worker status"""
        print("\n" + "="*80)
        print("WORKER STATUS")
        print("="*80)
        
        with self.worker_lock:
            if not self.workers:
                print("No workers connected.")
            else:
                for worker_ip, worker in self.workers.items():
                    status = "🟢 ONLINE" if worker['status'] == 'online' else "🔴 OFFLINE"
                    last_seen = int(time.time() - worker['last_heartbeat'])
                    
                    print(f"\n{status} {worker['hostname']} ({worker_ip})")
                    print(f"  Last heartbeat: {last_seen}s ago")
                    print(f"  First seen: {worker['first_seen']}")
        
        input("\nPress Enter to continue...")
    
    def execute_install_command(self, cmd):
        """Execute install command"""
        parts = cmd.split()
        if len(parts) < 2:
            print("❌ Usage: install <image> [container_name]")
        else:
            image = parts[1]
            container_name = parts[2] if len(parts) > 2 else None
            print(f"\nInstalling {image}...")
            self.install_container_all_workers(image, container_name)
        
        input("\nPress Enter to continue...")
    
    def execute_container_command(self, cmd):
        """Execute container start/stop/restart command"""
        parts = cmd.split()
        if len(parts) < 3:
            print("❌ Usage: <command> <worker_ip> <container_name>")
        else:
            action = parts[0]
            worker_ip = parts[1]
            container = ' '.join(parts[2:])
            
            print(f"\nExecuting {action} on {worker_ip} for container {container}...")
            result = self.send_docker_command(worker_ip, action, container)
            
            if result.get('status') == 'success':
                print(f"✅ Command successful!")
                if result.get('output'):
                    print(f"Output: {result.get('output')}")
            else:
                print(f"❌ Command failed: {result.get('error', 'Unknown error')}")
        
        input("\nPress Enter to continue...")
    
    def execute_status_command(self, cmd):
        """Execute status command"""
        parts = cmd.split()
        if len(parts) < 2:
            print("❌ Usage: status <worker_ip>")
        else:
            worker_ip = parts[1]
            print(f"\nContainers on {worker_ip}:")
            result = self.send_docker_command(worker_ip, 'ps')
            
            if result.get('status') == 'success':
                output = result.get('output', '').strip()
                if output:
                    print(output)
                else:
                    print("No containers running")
            else:
                print(f"❌ Error: {result.get('error')}")
        
        input("\nPress Enter to continue...")
    
    def execute_list_command(self):
        """Execute list command"""
        print("\nListing all containers...")
        self.list_all_containers()
        input("\nPress Enter to continue...")
    
    def run(self):
        """Run the master"""
        self.start_heartbeat_server()
        self.monitor_workers()
        time.sleep(1)  # Give server time to start
        self.show_dashboard()

if __name__ == "__main__":
    master = FixedMaster()
    master.run()