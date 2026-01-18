# Configuration file for master-worker system

# Network Configuration
HEARTBEAT_PORT = 5000
COMMAND_PORT = 5001
DATA_PORT = 5002

# Heartbeat Configuration
HEARTBEAT_INTERVAL = 3  # seconds
HEARTBEAT_TIMEOUT = 10  # seconds before marking worker as down

# Docker Configuration
ALLOWED_DOCKER_COMMANDS = [
    'start', 'stop', 'restart', 'pause', 'unpause',
    'logs', 'stats', 'ps', 'inspect', 'run'
]

# Security
SECRET_KEY = "tailscale-master-worker-secret-2024"  # Change this in production
MAX_COMMAND_LENGTH = 4096

# Worker Registration
WORKER_REGISTRATION_TIMEOUT = 30  # seconds for worker to register

# Logging
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_FILE = 'master_worker.log'
