@echo off
echo Starting GridWatch Cluster (Nodes A, B, C)...

start "GridWatch Node A" cmd /k "cd .. && python run_node.py A"
start "GridWatch Node B" cmd /k "cd .. && python run_node.py B"
start "GridWatch Node C" cmd /k "cd .. && python run_node.py C"

echo All nodes launched in separate windows!