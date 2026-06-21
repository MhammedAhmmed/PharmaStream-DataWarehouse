#!/bin/bash

CONTAINER="Graduation_project_kafka"

TOPICS=(
    "medicine_production"
    "factory_transfers"
    "stock_orders"
    "pharmacy_orders"
    "stock_transfers"
    "patient-prescription-generation"
    "patient-prescription-dispensing"
)

for TOPIC in "${TOPICS[@]}"
do
    echo "Deleting topic: $TOPIC"

    docker exec -it $CONTAINER \
    /opt/bitnami/kafka/bin/kafka-topics.sh \
    --bootstrap-server localhost:9092 \
    --delete \
    --topic "$TOPIC"

    echo "----------------------------------------"
done

echo "Finished deleting topics."