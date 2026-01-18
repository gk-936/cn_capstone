#!/bin/bash
# deploy_workers.sh - Deploy multiple workers automatically

MASTER_IP="100.114.86.91"  # Replace with your master's Tailscale IP
WORKER_COUNT=10
START_PORT=5100

echo "🚀 Deploying $WORKER_COUNT workers to master at $MASTER_IP"

for i in $(seq 1 $WORKER_COUNT); do
    WORKER_NAME="worker-$i"
    WORKER_PORT=$((START_PORT + i))
    
    echo "Starting $WORKER_NAME on port $WORKER_PORT..."
    
    # Run worker in background
    python scalable_worker.py $MASTER_IP --name $WORKER_NAME --command-port $WORKER_PORT &
    
    # Store PID
    WORKER_PIDS[$i]=$!
    
    echo "  ✅ $WORKER_NAME started (PID: ${WORKER_PIDS[$i]})"
    
    # Small delay between starting workers
    sleep 0.5
done

echo ""
echo "✅ All $WORKER_COUNT workers deployed!"
echo ""
echo "📋 Worker PIDs:"
for i in $(seq 1 $WORKER_COUNT); do
    echo "  worker-$i: ${WORKER_PIDS[$i]}"
done
echo ""
echo "To stop all workers:"
echo "  kill ${WORKER_PIDS[@]}"
echo ""
echo "To check if workers are connected:"
echo "  On master, type 'list' to see all workers"