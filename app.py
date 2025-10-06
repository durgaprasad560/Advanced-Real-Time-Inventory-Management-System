from flask import Flask, jsonify, request, session
from inventory_manager import InventoryManager
import datetime
from flask_cors import CORS
import time


app = Flask(__name__)
app.secret_key = 'supersecretkey'

# Enable CORS with credentials so React can access sessions
CORS(app, origins="http://localhost:3000", supports_credentials=True)

manager = InventoryManager()


# ------------------ Jinja Filter ------------------
@app.template_filter('datetimeformat')
def datetimeformat(value):
    return datetime.datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')


# ------------------ Authentication ------------------
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    success, msg = manager.authenticate(username, password)
    if success:
        session['username'] = username
        return jsonify({'success': True, 'message': msg})
    return jsonify({'success': False, 'message': msg}), 401

    
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    success, msg = manager.register_user(username, password)
    if success:
        return jsonify({"message": "User registered successfully"}), 200
    return jsonify({"message": msg}), 400


@app.route('/api/check_login', methods=['GET'])
def check_login():
    if 'username' in session:
        return jsonify({'loggedIn': True, 'username': session['username']})
    return jsonify({'loggedIn': False}), 401


@app.route('/api/logout', methods=['POST'])
def api_logout():
    username = session.get('username')
    if username:
        if username in manager.users:
            manager.users[username]['is_logged_in'] = manager.users[username].get('is_logged_in', False)
            manager.logs[str(time.time())] = f"User {username} logged out."
            manager.save_json('users.json', manager.users)
            manager.save_json('logs.json', manager.logs)
        session.pop('username', None)
    return jsonify({'success': True, 'message': 'Logged out successfully'})



# ------------------ Inventory ------------------
@app.route('/api/inventory', methods=['GET'])
def api_inventory():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    inventory = manager.get_inventory()
    return jsonify(inventory)


# ------------------ Low Stock ------------------
@app.route('/api/low_stock', methods=['GET'])
def api_low_stock():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    inventory = manager.get_inventory()
    threshold = 20
    low_items = [
        {
            'item_id': item_id,
            'name': item['name'],
            'quantity': item['quantity'],
            'image_url': item.get('image_url', '')
        }
        for item_id, item in inventory.items()
        if item['quantity'] <= threshold
    ]
    return jsonify(low_items)


# ------------------ Orders ------------------
@app.route('/api/orders', methods=['GET'])
def api_orders():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    orders = manager.orders  # dictionary of orders {order_id: {...}}

    # Ensure all orders have status
    for order in orders.values():
        if 'status' not in order:
            order['status'] = 'Pending'

    # Add item name + image_url lookup from inventory
    inventory = manager.get_inventory()  # {item_id: {name, quantity, image_url}}

    enriched_orders = {}
    for order_id, order in orders.items():
        item_id = order.get('item_id')
        item = inventory.get(item_id, {})
        item_name = item.get('name', 'Unknown Item')
        image_url = item.get('image_url', '')

        enriched_orders[order_id] = {
            **order,
            'item_name': item_name,
            'image_url': image_url
        }

    total_orders = len(enriched_orders)
    total_items = sum(order.get('quantity', 0) for order in enriched_orders.values())

    response = {
        'orders': enriched_orders,
        'summary': {
            'total_orders': total_orders,
            'total_items': total_items
        }
    }
    return jsonify(response)


@app.route('/api/update_order_status', methods=['POST'])
def api_update_order_status():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    order_id = data.get('order_id')
    status = data.get('status')

    if order_id not in manager.orders:
        return jsonify({'success': False, 'message': 'Order not found'}), 404

    manager.orders[order_id]['status'] = status
    return jsonify({'success': True, 'message': 'Status updated'})


@app.route('/api/delete_order', methods=['POST'])
def api_delete_order():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    order_id = data.get('order_id')

    if order_id not in manager.orders:
        return jsonify({'success': False, 'message': 'Order not found'}), 404

    manager.orders.pop(order_id)
    return jsonify({'success': True, 'message': 'Order deleted'})


# ------------------ Add Item ------------------
@app.route('/api/add_item', methods=['POST'])
def api_add_item():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    item_id = data['item_id']
    name = data['name']
    quantity = int(data['quantity'])
    image_url = data.get('image_url', '')
    result, msg = manager.add_item(item_id, name, quantity, image_url)
    return jsonify({'success': result, 'message': msg})


# ------------------ Update Item ------------------
@app.route('/api/update_item', methods=['POST'])
def api_update_item():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    item_id = data['item_id']
    quantity = int(data['quantity'])
    image_url = data.get('image_url', None)
    result, msg = manager.update_item(item_id, quantity, image_url)
    return jsonify({'success': result, 'message': msg})


# ------------------ Delete Item ------------------
@app.route('/api/delete_item', methods=['POST'])
def api_delete_item():
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    item_id = data['item_id']
    result, msg = manager.delete_item(item_id)
    return jsonify({'success': result, 'message': msg})


# # ------------------ Cart / Orders ------------------
# @app.route('/api/add_to_cart', methods=['POST'])
# def api_add_to_cart():
#     if 'username' not in session:
#         return jsonify({'error': 'Unauthorized'}), 401
#     data = request.get_json()
#     item_id = data['item_id']
#     quantity = int(data['quantity'])
#     username = session['username']
#     result, msg = manager.add_to_cart(username, item_id, quantity)
#     return jsonify({'success': result, 'message': msg})


# @app.route('/api/view_cart', methods=['GET'])
# def api_view_cart():
#     if 'username' not in session:
#         return jsonify({'error': 'Unauthorized'}), 401
#     username = session['username']
#     cart = manager.view_cart(username)
#     return jsonify(cart)


# @app.route('/api/checkout_cart', methods=['POST'])
# def api_checkout_cart():
#     if 'username' not in session:
#         return jsonify({'error': 'Unauthorized'}), 401
#     username = session['username']
#     result, msg = manager.checkout_cart(username)
#     return jsonify({'success': result, 'message': msg})




if __name__ == '__main__':
    app.run(debug=True)
