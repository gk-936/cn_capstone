# Docker Cluster Setup Guide

## Fix Docker Permissions

The error "permission denied while trying to connect to the Docker daemon socket" occurs because your user doesn't have permission to access Docker.

### Option 1: Add user to docker group (Recommended)
```bash
# Run the fix script
./fix_docker_permissions.sh

# Then logout and login again, or restart your system
```

### Option 2: Run with sudo (Quick fix)
```bash
# Run worker with sudo
sudo python worker.py <master_ip>

# Run master with sudo  
sudo python master.py
```

### Option 3: Manual fix
```bash
# Add current user to docker group
sudo usermod -aG docker $USER

# Apply group changes (logout/login or restart)
newgrp docker

# Verify Docker works
docker ps
```

## Running the Cluster

1. **Start Master Node:**
   ```bash
   python master.py
   ```

2. **Start Worker Nodes:**
   ```bash
   python worker.py <master_ip>
   ```

3. **Test Docker Access:**
   ```bash
   docker ps
   ```

## Troubleshooting

- If you still get permission errors, restart your terminal/system after adding user to docker group
- Check Docker service is running: `sudo systemctl status docker`
- Verify user is in docker group: `groups $USER`