#!/bin/bash

# Trap Ctrl+C (SIGINT) and send the kill signal to the entire process group
trap 'echo -e "\nCaught Ctrl+C! Stopping all services..."; kill 0' SIGINT SIGTERM

python3 Factory.py &
sleep 60 
python3 Stock.py &

# Wait blocks the script, keeping it in the foreground until processes exit
wait