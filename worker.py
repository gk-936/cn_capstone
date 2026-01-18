#!/usr/bin/env python3
"""
Fixed Worker Node - No registration confirmation needed
Just send heartbeats and wait for commands
"""

import socket
import json
import threading
import time
import subprocess
import sys
import os

class FixedWorker:
    def __init__(self, master_ip):
        self.master_ip = master_ip
        self.worker_id = f"worker-{socket.gethostname()}-{os.getpid()}"
        self.hostname = socket.gethostname()
        self.running = True
        
        # Ports
        self.heartbeat_port = 5000
        self.command_port = 5001
        
        # Stats
        self.last_heartbeat_sent = 0
        self.commands_received = 0
        
        print("\n" + "="*60)
        print("👷 FIXED WORKER NODE")
        print("="*60)
        print(f"Worker ID: {self.worker_id}")
        print(f"Master IP: {master_ip}")
        print(f"Command Port: {self.command_port}")
        print("="*60 + "\n")
        
        # Check Docker
        self.docker_available = self.check_docker()
        if self.docker_available:
            print("✅ Docker is available")
        else:
            print("⚠️  Docker not available - container commands will fail")
    
    def check_docker(self):
        """Check if Docker is installed"""
        try:
            result = subprocess.run(['docker', '--version'], 
                                  capture_output=True, text=True, timeout=2)
            return result.returncode == 0
        except:
            return False
    
    def send_heartbeat(self):
        """Send heartbeat to master (no registration needed)"""
        heartbeat_msg = {
            'type': 'heartbeat',
            'worker_id': self.worker_id,
            'hostname': self.hostname,
            'docker_available': self.docker_available,
            'command_port': self.command_port,
            'timestamp': time.time()
        }
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.sendto(json.dumps(heartbeat_msg).encode(), 
                   (self.master_ip, self.heartbeat_port))
        sock.close()
        
        self.last_heartbeat_sent = time.time()
    
    def start_heartbeat_loop(self):
        """Continuously send heartbeats"""
        print("Starting heartbeat loop...")
        print("Worker will auto-register with master on first heartbeat\n")
        
        # Send first heartbeat immediately
        self.send_heartbeat()
        print("✅ First heartbeat sent to master")
        
        # Start regular heartbeats
        def heartbeat_thread():
            while self.running:
                try:
                    self.send_heartbeat()
                    # Print heartbeat status every 10 heartbeats
                    if int(time.time()) % 30 == 0:  # Every 30 seconds
                        print(f"💓 Heartbeat sent to {self.master_ip}")
                except Exception as e:
                    print(f"❌ Failed to send heartbeat: {e}")
                
                time.sleep(3)  # Send heartbeat every 3 seconds
        
        threading.Thread(target=heartbeat_thread, daemon=True).start()
    
    def start_command_server(self):
        """Start TCP server to receive commands"""
        def command_server():
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('0.0.0.0', self.command_port))
            sock.listen(5)
            
            print(f"✅ Command server started on port {self.command_port}")
            print("Ready to receive Docker commands from master...\n")
            
            while self.running:
                try:
                    client_sock, addr = sock.accept()
                    
                    # Handle command in separate thread
                    threading.Thread(target=self.handle_command, 
                                   args=(client_sock, addr), 
                                   daemon=True).start()
                    
                except Exception as e:
                    if self.running:
                        print(f"❌ Command server error: {e}")
            
            sock.close()
        
        threading.Thread(target=command_server, daemon=True).start()
    
    def handle_command(self, client_sock, addr):
        """Handle incoming Docker command"""
        try:
            data = client_sock.recv(4096)
            if not data:
                client_sock.close()
                return
            
            command = json.loads(data.decode())
            cmd_type = command.get('command')
            container = command.get('container')
            
            self.commands_received += 1
            
            print(f"📥 Received command from {addr[0]}: {cmd_type} {container or ''}")
            
            # Execute Docker command
            result = self.execute_docker_command(cmd_type, container)
            
            # Send response
            client_sock.send(json.dumps(result).encode())
            client_sock.close()
            
            if result.get('status') == 'success':
                print(f"✅ Command executed successfully")
            else:
                print(f"❌ Command failed: {result.get('error')}")
            
        except Exception as e:
            print(f"❌ Command handling error: {e}")
            try:
                error_response = {'status': 'error', 'error': str(e)}
                client_sock.send(json.dumps(error_response).encode())
                client_sock.close()
            except:
                pass
    
    def execute_docker_command(self, command, container=None):
        """Execute Docker command with permission handling"""
        if not self.docker_available:
            return {'status': 'error', 'error': 'Docker not available on this worker'}
        
        allowed_commands = ['start', 'stop', 'restart', 'ps', 'logs', 'stats', 'run']
        
        if command not in allowed_commands:
            return {'status': 'error', 'error': f'Command {command} not allowed'}
        
        try:
            # Try regular docker command first
            docker_cmd = self._build_docker_command(command, container)
            result = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=30)
            
            # If permission denied, try with sudo
            if result.returncode != 0 and 'permission denied' in result.stderr.lower():
                print("⚠️  Docker permission denied, trying with sudo...")
                docker_cmd = ['sudo'] + docker_cmd
                result = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=30)
            
            # Handle permission errors with helpful message
            if result.returncode != 0 and 'permission denied' in result.stderr.lower():
                error_msg = ("Docker permission denied. Fix with:\n"
                           "1. sudo usermod -aG docker $USER (then logout/login)\n"
                           "2. Or run worker with: sudo python worker.py <master_ip>")
                return {'status': 'error', 'error': error_msg}
            
            return {
                'status': 'success' if result.returncode == 0 else 'error',
                'command': command,
                'output': result.stdout,
                'error': result.stderr,
                'return_code': result.returncode,
                'worker_id': self.worker_id,
                'timestamp': time.time()
            }
            
        except subprocess.TimeoutExpired:
            return {'status': 'error', 'error': 'Command timed out'}
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def _build_docker_command(self, command, container=None):
        """Build Docker command array"""
        if command == 'ps':
            return ['docker', 'ps', '-a', '--format', 'table {{.Names}}\t{{.Status}}\t{{.Ports}}']
        elif command == 'stats':
            return ['docker', 'stats', '--no-stream']
        elif command in ['start', 'stop', 'restart']:
            if not container:
                raise ValueError('Container name required')
            return ['docker', command, container]
        elif command == 'logs':
            if not container:
                raise ValueError('Container name required')
            return ['docker', 'logs', '--tail', '20', container]
        elif command == 'run':
            if not container:
                raise ValueError('Container run parameters required')
            return ['docker', 'run'] + container.split()
        else:
            raise ValueError(f'Unknown command: {command}')
    
    def show_status(self):
        """Display worker status"""
        while self.running:
            time_since_heartbeat = int(time.time() - self.last_heartbeat_sent)
            
            print("\n" + "="*40)
            print("WORKER STATUS")
            print("="*40)
            print(f"Worker ID: {self.worker_id}")
            print(f"Master: {self.master_ip}")
            print(f"Docker: {'✅' if self.docker_available else '❌'}")
            print(f"Heartbeats: {time_since_heartbeat}s ago")
            print(f"Commands received: {self.commands_received}")
            print("="*40)
            print("Press Ctrl+C to stop")
            
            time.sleep(10)  # Update every 10 seconds
    
    def run(self):
        """Run the worker"""
        # Start command server first
        self.start_command_server()
        time.sleep(1)  # Give server time to start
        
        # Start heartbeat loop
        self.start_heartbeat_loop()
        
        # Start status display
        threading.Thread(target=self.show_status, daemon=True).start()
        
        # Keep running
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\nShutting down worker...")
            self.running = False

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python fixed_worker.py <master_ip>")
        print("Example: python fixed_worker.py 100.64.0.1")
        sys.exit(1)
    
    master_ip = sys.argv[1]
    worker = FixedWorker(master_ip)
    worker.run()