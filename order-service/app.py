import os
import csv
import io
import json
import uuid

from datetime import datetime, timezone
from flask import Flask, request, jsonify
from pymongo import MongoClient
from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.storage.blob import BlobServiceClient

app = Flask(__name__)

mongo = MongoClient(os.environ["MONGODB_URI"])

orders = mongo[
    os.getenv("MONGODB_DATABASE", "bestbuy")
][
    os.getenv("MONGODB_COLLECTION", "orders")
]

PRODUCTS = {
    1: {"name": "Gaming Laptop", "price": 1200},
    2: {"name": "PlayStation 5", "price": 750},
    3: {"name": "Smart TV", "price": 1200},
    4: {"name": "Headphones", "price": 150},
    5: {"name": "Gaming Mouse", "price": 80},
    6: {"name": "Keyboard", "price": 120}
}


@app.get("/health")
def health():
    return jsonify({"status": "healthy"})


@app.post("/orders")
def create_order():
    data = request.get_json(silent=True) or {}

    customer = data.get("customerName", "")
    items = data.get("items", [])

    if not isinstance(customer, str) or not customer.strip():
        return jsonify({"error": "Customer name required"}), 400

    if not isinstance(items, list) or not items:
        return jsonify({"error": "Items required"}), 400

    order_items = []
    total = 0

    try:
        for item in items:
            product_id = int(item["productId"])
            quantity = item["quantity"]

            if type(quantity) is not int or quantity <= 0:
                raise ValueError("Invalid quantity")

            product = PRODUCTS[product_id]

            order_items.append({
                "productId": product_id,
                "name": product["name"],
                "price": product["price"],
                "quantity": quantity
            })

            total += product["price"] * quantity

    except (KeyError, ValueError, TypeError):
        return jsonify({"error": "Invalid product or quantity"}), 400

    order_id = str(uuid.uuid4())

    order = {
        "_id": order_id,
        "customerName": customer,
        "items": order_items,
        "total": total,
        "status": "pending",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "fulfilledAt": None
    }

    try:
        orders.insert_one(order)

        with ServiceBusClient.from_connection_string(
            os.environ["SERVICE_BUS_CONNECTION_STRING"]
        ) as client:

            with client.get_queue_sender(
                queue_name=os.getenv(
                    "SERVICE_BUS_QUEUE_NAME",
                    "order-queue"
                )
            ) as sender:

                message = ServiceBusMessage(
                    json.dumps({"orderId": order_id}),
                    message_id=order_id
                )

                sender.send_messages(message)

        print(f"Order {order_id} published to Service Bus", flush=True)

        return jsonify({
            "orderId": order_id,
            "status": "pending"
        }), 201

    except Exception:
        app.logger.exception("Order submission failed")

        return jsonify({
            "error": "Order submission failed. Check service logs.",
            "orderId": order_id
        }), 500


@app.post("/export")
def export_orders():
    try:
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "order_id",
            "product_name",
            "quantity",
            "unit_price",
            "status"
        ])

        for order in orders.find({}):
            for item in order["items"]:
                writer.writerow([
                    order["_id"],
                    item["name"],
                    item["quantity"],
                    item["price"],
                    order["status"]
                ])

        blob_service = BlobServiceClient.from_connection_string(
            os.environ["AZURE_STORAGE_CONNECTION_STRING"]
        )

        blob = blob_service.get_blob_client(
            container=os.getenv("STORAGE_CONTAINER", "analytics"),
            blob="orders.csv"
        )

        blob.upload_blob(
            output.getvalue().encode("utf-8"),
            overwrite=True
        )

        return jsonify({"message": "Orders exported successfully"})

    except Exception:
        app.logger.exception("Export failed")
        return jsonify({"error": "Export failed"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)