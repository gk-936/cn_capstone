# 🐳 Docker Cluster Management System

A distributed Docker container management system with master-worker architecture for managing containers across multiple nodes.

## 🚀 Features

### Core Architecture
- **Master-Worker Architecture**: Centralized control with distributed execution
- **Real-time Heartbeat Monitoring**: Automatic worker health detection
- **Thread-safe Operations**: Concurrent worker management with proper locking
- **Auto-discovery**: Workers automatically register with master node

### Dashboard & Interface
- **Interactive Dashboard**: Real-time grid view of all workers and containers
- **Command Interface**: Dedicated CLI for container operations
- **Live Status Updates**: Real-time worker and container status monitoring
- **Clean Terminal UI**: Clear, formatted output with status icons

### Container Management
- **Bulk Installation**: Deploy containers to all workers simultaneously
- **Individual Control**: Start, stop, restart containers on specific workers
- **Container Listing**: View all containers across the entire cluster
- **Status Monitoring**: Check container status on individual workers

### Worker Management
- **Dynamic Registration**: Workers join/leave cluster automatically
- **Health Monitoring**: Track worker connectivity and last seen timestamps
- **Status Tracking**: Online/offline status with visual indicators
- **Worker Details**: Hostname, IP address, and connection information

## 📋 Available Commands

### Dashboard Navigation
- `c` - Enter command interface
- `r` - Refresh dashboard
- `q` - Quit application

### Container Operations
```bash
install <image> [name]     # Install container on all workers
start <ip> <container>     # Start container on specific worker
stop <ip> <container>      # Stop container on specific worker
restart <ip> <container>   # Restart container on specific worker
status <ip>                # Show containers on specific worker
list                       # List all containers on all workers
workers                    # Show detailed worker status
```

## 🛠️ Setup & Usage

### Prerequisites
- Python 3.6+
- Docker installed on all nodes
- Network connectivity between master and workers

### Quick Start

1. **Start Master Node**:
   ```bash
   python master.py
   ```

2. **Start Worker Nodes**:
   ```bash
   python worker.py <master_ip>
   ```

3. **Access Dashboard**: The master will automatically display the interactive dashboard

### Example Usage
```bash
# Install nginx on all workers
install nginx web-server

# Start a container on specific worker
start 192.168.1.100 web-server

# Check status of a worker
status 192.168.1.100

# List all containers in cluster
list
```

## 🔧 Technical Details

### Network Communication
- **Heartbeat Server**: TCP server on port 8080 for worker registration
- **Command Execution**: HTTP-based communication for Docker commands
- **Automatic Cleanup**: Offline worker detection and removal

### Supported Docker Operations
- Container installation (pull + run)
- Container lifecycle management (start/stop/restart)
- Container status monitoring
- Container listing and inspection

### Error Handling
- Connection timeout handling
- Worker failure detection
- Command execution error reporting
- Graceful shutdown procedures

## 📊 Dashboard Features

### Main Dashboard
- Worker hostname and IP address
- Online/offline status with visual indicators
- Running container summary (up to 3 containers shown)
- Real-time updates

### Command Interface
- Dedicated command execution environment
- Command history and validation
- Error reporting and success confirmation
- Easy navigation back to dashboard

### Worker Status View
- Detailed worker information
- Last heartbeat timestamps
- Connection history
- Health monitoring data

## 🎯 Use Cases

- **Development Environments**: Manage containers across multiple dev machines
- **Testing Clusters**: Deploy and test applications on distributed infrastructure
- **Container Orchestration**: Simple alternative to complex orchestration tools
- **Learning Platform**: Understand distributed systems and container management

## 🔒 Security Notes

- Ensure proper network security between master and workers
- Consider implementing authentication for production use
- Monitor network traffic for sensitive operations
- Use secure Docker configurations

## 📈 Monitoring & Maintenance

- Workers automatically reconnect after network issues
- Master tracks worker health with configurable timeouts
- Container status is monitored in real-time
- Failed operations are logged and reported

---

**Note**: This system is designed for educational and development purposes. For production environments, consider using established orchestration platforms like Kubernetes or Docker Swarm.