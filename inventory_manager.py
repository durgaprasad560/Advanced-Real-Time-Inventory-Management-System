# inventory_manager.py
import json
import threading
import time
from werkzeug.security import generate_password_hash, check_password_hash
import uuid
import os
from collections import defaultdict
import datetime

class InventoryManager:
    def __init__(self):
        self.inventory = self.load_json('inventory.json')
        self.users = self.load_json('users.json')
        self.orders = self.load_json('orders.json')
        self.logs = self.load_json('logs.json')
        self.carts = self.load_json('cart.json')
        self.sales = self.load_json('sales.json') 
        self.lock = threading.RLock()

    def load_json(self, filename):
        if not os.path.exists(filename):
            return {}
        try:
            with open(filename, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}

    def save_json(self, filename, data):
        with self.lock:
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)

    # Registration
    def register_user(self, username, password):
        if not username.strip():
            return False, 'Invalid username.'
        if username in self.users:
            return False, 'User already exists.'
        hashed_password = generate_password_hash(password)
        self.users[username] = {'password': hashed_password}
        self.logs[str(time.time())] = f"User {username} registered."
        self.save_json('users.json', self.users)
        self.save_json('logs.json', self.logs)
        return True, 'User registered.'

    # Login
    def authenticate(self, username, password):
        user = self.users.get(username)
        if not user:
            return False, 'User not found.'
        if not check_password_hash(user['password'], password):
            return False, 'Incorrect password.'
        self.users[username]['is_logged_in'] = True
        self.users[username]['last_login'] = time.ctime()
        self.save_json('users.json', self.users)
        self.logs[str(time.time())] = f"User {username} logged in."
        self.save_json('logs.json', self.logs)
        return True, 'Login successful.'

    # Delete user
    def delete_user(self, username):
        if username in self.users:
            del self.users[username]
            self.save_json('users.json', self.users)
            self.logs[str(time.time())] = f"User {username} deleted."
            self.save_json('logs.json', self.logs)
            return True, 'User deleted.'
        return False, 'User not found.'

    # Inventory CRUD
    def add_item(self, item_id, name, quantity, image_url=''):
        if item_id in self.inventory:
            return False, 'Item already exists.'
        self.inventory[item_id] = {'name': name, 'quantity': quantity, 'image_url': image_url}
        self.save_json('inventory.json', self.inventory)
        self.logs[str(time.time())] = f"Item {item_id} added to inventory."
        self.save_json('logs.json', self.logs)
        return True, 'Item added.'

    def update_item(self, item_id, quantity=None, image_url=None):
        if item_id not in self.inventory:
            return False, 'Item not found.'

        # Update quantity if provided
        if quantity is not None:
            self.inventory[item_id]['quantity'] = quantity
            self.logs[str(time.time())] = f"Item {item_id} quantity updated to {quantity}."

        # Update image_url if provided
        if image_url is not None:
            self.inventory[item_id]['image_url'] = image_url
            self.logs[str(time.time())] = f"Item {item_id} image updated."

        # Save inventory and logs
        self.save_json('inventory.json', self.inventory)
        self.save_json('logs.json', self.logs)

        return True, 'Item updated.'


    def delete_item(self, item_id):
        if item_id in self.inventory:
            del self.inventory[item_id]
            self.save_json('inventory.json', self.inventory)
            self.logs[str(time.time())] = f"Item {item_id} deleted from inventory."
            self.save_json('logs.json', self.logs)
            return True, 'Item deleted.'
        return False, 'Item not found.'

    def get_inventory(self):
        return self.inventory

    # Cart Management
    def add_to_cart(self, username, item_id, quantity):
        if username not in self.users:
            return False, 'User not found.'
        if item_id not in self.inventory:
            return False, 'Item not found.'
        if quantity <= 0:
            return False, 'Invalid quantity.'
        if username not in self.carts:
            self.carts[username] = []
        self.carts[username].append({
            "item_id": item_id,
            "quantity": quantity,
            "timestamp": time.time()
        })
        self.save_json('cart.json', self.carts)
        return True, 'Item added to cart.'

    def view_cart(self, username):
        return self.carts.get(username, [])

    def remove_from_cart(self, username, item_id):
        if username not in self.carts:
            return False, "Cart not found"
        updated_cart = [item for item in self.carts[username] if item["item_id"] != item_id]
        self.carts[username] = updated_cart
        self.save_json("cart.json", self.carts)
        return True, f"{item_id} removed from {username}'s cart."

    def checkout_cart(self, username):
        if username not in self.carts or not self.carts[username]:
            return False, "Cart is empty"
        for item in self.carts[username]:
            item_id = item["item_id"]
            qty = item["quantity"]
            success, msg = self.place_order(username, item_id, qty)
            if not success:
                return False, f"Failed checkout for {item_id}: {msg}"
        self.carts[username] = []
        self.save_json("cart.json", self.carts)
        return True, "Checkout successful, orders placed."

    # Place Order
    def place_order(self, username, item_id, quantity):
        with self.lock:
            if username not in self.users:
                return False, 'User not found.'
            if item_id not in self.inventory:
                return False, 'Item not found.'
            if quantity <= 0:
                return False, 'Invalid quantity.'
            if self.inventory[item_id]['quantity'] < quantity:
                return False, 'Insufficient stock.'
            self.inventory[item_id]['quantity'] -= quantity
            order_id = str(uuid.uuid4())
            self.orders[order_id] = {
                'username': username,
                'item_id': item_id,
                'quantity': quantity,
                'timestamp': time.time()
            }
            self.sales.setdefault(item_id, []).append({
                'order_id': order_id,
                'quantity': quantity,
                'timestamp': time.time()
            })
            self.save_json('sales.json', self.sales)
            self.logs[str(time.time())] = f"Order {order_id} placed by {username} for {quantity} of {item_id}"
            self.save_json('inventory.json', self.inventory)
            self.save_json('orders.json', self.orders)
            self.save_json('logs.json', self.logs)
        return True, f"Order {order_id} placed successfully."

    # Stock trends
    def log_stock(self, item_id):
        if item_id not in self.inventory:
            return False, 'Item not found.'
        current_qty = self.inventory[item_id]['quantity']
        self.logs[str(time.time())] = f"Stock check for {item_id}: {current_qty} units available."
        self.save_json('logs.json', self.logs)
        return True, f"Current stock for {item_id}: {current_qty}"

    # Order summary
    def order_summary(self, period="day"):
        summary = defaultdict(int)
        for order_list in self.sales.values():
            for record in order_list:
                ts = datetime.datetime.fromtimestamp(record["timestamp"])
                if period == "day":
                    key = ts.strftime("%Y-%m-%d")
                elif period == "month":
                    key = ts.strftime("%Y-%m")
                else:
                    key = ts.strftime("%Y-%W")
                summary[key] += record["quantity"]
        return dict(summary)

    # Low stock alert
    def low_stock_prediction(self, item_id):
        if item_id not in self.sales or item_id not in self.inventory:
            return "Not enough data."
        sales = self.sales[item_id]
        if not sales:
            return "No sales yet."
        sales_per_day = defaultdict(int)
        for record in sales:
            day = datetime.datetime.fromtimestamp(record["timestamp"]).strftime("%Y-%m-%d")
            sales_per_day[day] += record["quantity"]
        avg_daily_sales = sum(sales_per_day.values()) / len(sales_per_day)
        current_stock = self.inventory[item_id]["quantity"]
        if avg_daily_sales == 0:
            return "No sales trend."
        days_left = current_stock / avg_daily_sales
        return f"Item {item_id} may run out in {days_left:.1f} days."

    # Cancel order
    def cancel_order(self, order_id):
        with self.lock:
            if order_id not in self.orders:
                return False, 'Order not found'
            order_to_cancel = self.orders[order_id]
            item_id = order_to_cancel['item_id']
            self.inventory[item_id]['quantity'] += order_to_cancel['quantity']
            del self.orders[order_id]
            if item_id in self.sales:
                self.sales[item_id] = [r for r in self.sales[item_id] if r['order_id'] != order_id]
                self.save_json('sales.json', self.sales)
            self.logs[str(time.time())] = f"Order {order_id} (Item {item_id}) cancelled."
            self.save_json('inventory.json', self.inventory)
            self.save_json('orders.json', self.orders)
            self.save_json('logs.json', self.logs)
            return True, f"Order {order_id} cancelled successfully."

    # Analytics
    def top_selling_items(self):
        sales_count = defaultdict(int)
        for order in self.orders.values():
            sales_count[order['item_id']] += order['quantity']
        sorted_items = sorted(sales_count.items(), key=lambda x: x[1], reverse=True)
        return sorted_items[:3]

    # Logging
    def log_event(self, event):
        self.logs[str(time.time())] = event
