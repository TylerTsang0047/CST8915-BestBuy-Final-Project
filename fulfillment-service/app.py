import os
import json
import time
import threading

from datetime import datetime, timezone
from flask import Flask, jsonify
from pymongo import MongoClient
from azure.servicebus import ServiceBusClient

app = Flask(__name__)

mongo = MongoClient(os.environ["MONGODB_URI"])

orders = mongo[
    os.getenv("MONGODB_DATABASE", "bestbuy")
][
    os.getenv("MONGODB_COLLECTION", "orders")
]


def consume_messages():
    while True:
        try:
            with ServiceBusClient.from_connection_string(
                os.environ["SERVICE_BUS_CONNECTION_STRING"]
            ) as client:

                with client.get_queue_receiver(
                    queue_name=os.getenv(
                        "SERVICE_BUS_QUEUE_NAME",
                        "order-queue"
                    ),
                    max_wait_time=10
                ) as receiver:

                    for message in receiver:
                        try:
                            data = json.loads(
                                b"".join(message.body).decode("utf-8")
                            )

                            order_id = data["orderId"]

                            result = orders.update_one(
                                {
                                    "_id": order_id,
                                    "status": "pending"
                                },
                                {
                                    "$set": {
                                        "status": "processing"
                                    }
                                }
                            )

                            if result.matched_count == 0:
                                existing = orders.find_one(
                                    {"_id": order_id}
                                )

                                if not existing:
                                    receiver.dead_letter_message(
                                        message,
                                        reason="OrderNotFound"
                                    )
                                    continue

                            receiver.complete_message(message)

                            print(
                                f"Processed order {order_id}",
                                flush=True
                            )

                        except Exception:
                            app.logger.exception("Message processing failed")
                            receiver.abandon_message(message)

        except Exception:
            app.logger.exception("Service Bus receiver error")
            time.sleep(5)


@app.get("/health")
def health():
    return jsonify({"status": "healthy"})


@app.get("/orders")
def get_orders():
    result = list(
        orders.find({}).sort("createdAt", -1)
    )

    return jsonify(result)


@app.patch("/orders/<order_id>/fulfill")
def fulfill_order(order_id):
    result = orders.update_one(
        {
            "_id": order_id,
            "status": "processing"
        },
        {
            "$set": {
                "status": "fulfilled",
                "fulfilledAt": datetime.now(
                    timezone.utc
                ).isoformat()
            }
        }
    )

    if result.matched_count == 0:
        return jsonify({
            "error": "Order not found or not ready"
        }), 409

    return jsonify({
        "orderId": order_id,
        "status": "fulfilled"
    })


if __name__ == "__main__":
    worker = threading.Thread(
        target=consume_messages,
        daemon=True
    )

    worker.start()

    app.run(host="0.0.0.0", port=5000)