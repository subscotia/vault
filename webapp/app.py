import os
import json
import time
import uuid
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
# Assuming config.py is now the source of truth for paths
from config import VAULT_FILE_PATH
from utils import save_vault_with_backup

# --- ENVIRONMENT MODE DETECTION ---
# VAULT_MODE will be 'prod' when set in the systemd service file,
# otherwise it defaults to 'dev' for local testing/debugging.
VAULT_MODE = os.environ.get('VAULT_MODE', 'dev')

app = Flask(__name__)
CORS(app)

# --- Diagnostic Code to Print Routes on Startup ---\
# This will confirm the application is running and the routes are loaded.
with app.app_context():
    print(f"\n--- VAULT APPLICATION STARTUP ({VAULT_MODE.upper()} MODE) ---")
    rules = []
    for rule in app.url_map.iter_rules():
        methods = ','.join(sorted(rule.methods))
        rules.append((rule.endpoint, methods, rule.rule))

    rules.sort(key=lambda item: item[2])
    for endpoint, methods, url in rules:
        print(f"{endpoint:35s} {methods:35s} {url}")
    print("---------------------------------\n")


# --- End Diagnostic Block ---

def get_plugins_data_internal():
    """
    Internal helper function to load and return plugin data from the JSON file.
    Throws an exception if the file is not found or is invalid.
    """
    try:
        with open(VAULT_FILE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        # If the file doesn't exist, return an empty list.
        # This is a safe default for a new setup.
        return []
    except json.JSONDecodeError:
        # Handle cases where the JSON file is empty or malformed.
        print(f"WARNING: Could not decode JSON from {VAULT_FILE_PATH}. File might be empty or corrupt.")
        return []

# ... rest of your routes start here ...

@app.route('/')
def index():
    """Renders the main HTML page. Data will be fetched by JavaScript."""
    return render_template('index.html')


# --- API Routes for Plugins ---

# FIX: Path is now plural: /api/plugins
@app.route('/api/plugins', methods=['POST'])
def add_plugin():
    """Adds a new plugin to the vault. Requires all fields."""
    try:
        new_plugin = request.get_json()

        # Validation checks (Simplified for brevity)
        required_keys = ['product', 'name', 'type', 'developer']
        if not all(key in new_plugin for key in required_keys):
            return jsonify({'status': 'error', 'message': 'Missing required plugin fields.'}), 400

        # Generate a unique ID
        new_plugin['id'] = str(uuid.uuid4())[:8].upper()

        # Load existing data
        existing_data = get_plugins_data(return_json=False)

        # Add the new plugin
        existing_data.append(new_plugin)

        # Save the updated list with a backup
        if save_vault_with_backup(existing_data):
            return jsonify({'status': 'success', 'message': 'Plugin added successfully.', 'plugin': new_plugin}), 201
        else:
            return jsonify({'status': 'error', 'message': 'Failed to save data after adding plugin.'}), 500

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Server error: {e}'}), 500


@app.route('/api/plugins', methods=['GET'])
def get_plugins():
    """Returns the complete list of plugins from the JSON file."""
    try:
        data = get_plugins_data_internal()
        return jsonify(data)
    except Exception as e:
        print(f"ERROR in get_plugins: {e}")
        return jsonify({"message": f"An error occurred while reading plugin data: {e}"}), 500


def get_plugins_data(return_json=True):
    """Internal function to read data, avoiding redundancy."""
    try:
        with open(VAULT_FILE_PATH, 'r', encoding='utf-8') as f:
            vault_data = json.load(f)

        if return_json:
            return jsonify(vault_data)
        else:
            return vault_data

    except (FileNotFoundError, json.JSONDecodeError):
        # If the file doesn't exist or is empty, return an empty list
        if return_json:
            return jsonify([])
        else:
            return []


@app.route('/api/plugins', methods=['DELETE'])
def delete_plugins():
    """Deletes one or more plugins based on a list of IDs."""
    try:
        data = request.get_json()
        ids_to_delete = data.get('ids')

        if not ids_to_delete or not isinstance(ids_to_delete, list):
            return jsonify({'status': 'error', 'message': 'Invalid request. Body must contain a list of "ids".'}), 400

        existing_data = get_plugins_data(return_json=False)

        ids_to_delete_set = set(ids_to_delete)
        updated_data = [plugin for plugin in existing_data if plugin.get('id') not in ids_to_delete_set]
        deleted_count = len(existing_data) - len(updated_data)

        if save_vault_with_backup(updated_data):
            return jsonify({'status': 'success', 'message': f'Successfully deleted {deleted_count} plugin(s).'}), 200
        else:
            return jsonify({'status': 'error', 'message': 'Failed to save data after deleting plugins.'}), 500

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Server error: {e}'}), 500


@app.route('/api/plugins/<string:plugin_id>', methods=['PUT'])
def update_plugin(plugin_id):
    try:
        updated_data = request.get_json()
        if not updated_data:
            return jsonify({'status': 'error', 'message': 'No update data provided.'}), 400

        existing_data = get_plugins_data_internal()  # This call will now work
        found = False
        plugin_to_return = None

        for i, plugin in enumerate(existing_data):
            if plugin.get('id') == plugin_id:
                existing_data[i].update(updated_data)
                plugin_to_return = existing_data[i]
                found = True
                break

        if not found:
            return jsonify({'status': 'error', 'message': f'Plugin with ID {plugin_id} not found.'}), 404

        if save_vault_with_backup(existing_data):
            return jsonify({
                'status': 'success',
                'message': f'Plugin {plugin_id} updated successfully.',
                'updated_plugin': plugin_to_return
            }), 200
        else:
            return jsonify({'status': 'error', 'message': 'Failed to save data after updating plugin.'}), 500

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Server error: {e}'}), 500

# =========================================================================
# === CRITICAL DEPLOYMENT SWITCH ===
# =========================================================================

# Gunicorn (Production) imports the 'app' variable directly, ignoring this block.
# When run directly (i.e., 'python app.py' or 'flask run'), this block executes.
if __name__ == '__main__':
    if VAULT_MODE == 'prod':
        # Should not happen if service is set up correctly, but useful guard.
        print("WARNING: Attempting to run Flask development server in PROD mode. Use Gunicorn/systemd.")

    # Run in development mode with debug features enabled
    # This provides the necessary auto-reloading and traceback display for development.
    print(f"Running in Flask Development Mode (VAULT_MODE={VAULT_MODE})")
    app.run(host='0.0.0.0', port=5000, debug=True)