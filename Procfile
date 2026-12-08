web: sh -c 'python -m nexus_ai.server & SERVER_PID=$! && sleep 2 && python deploy_proxy.py; wait $SERVER_PID'
worker: python -m nexus_ai.server
