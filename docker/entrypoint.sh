#!/bin/sh

export PYTHONPATH=/opt/fraudulent-domain-monitoring # used for module discovery
cd $PYTHONPATH || exit
if [ "${TYPE}" = "SERVER" ]; then
    su pyrunner -c "/usr/bin/python3 -m server.logic.server"
elif [ "${TYPE}" = "WORKER" ]; then
    while [ -z "$WORKER_ID" ]; do
        sleep 1
        export WORKER_ID=$(docker -H unix:///var/run/docker.sock ps --format "{{if eq .ID \"$(hostname)\"}}{{.Names}}{{end}}" | grep -o '[0-9]\+')
    done

    echo "Running worker with id ${WORKER_ID}"

    su pyrunner -c "/usr/bin/python3 -m worker.logic.worker"
else
    echo "Entrypoint error: ${TYPE} is unknown"
fi
