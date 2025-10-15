# /vault-project/src/config.py

import os

# --- Static Path Configuration ---
# Since the application runs directly on the production server,
# these paths are static and do not need environment detection.

# The absolute path to the directory containing the JSON data file.
DATA_ROOT = '/opt/vault-data'

# The absolute path to the directory for storing backups.
BACKUPS_ROOT = '/opt/vault-backups'

# The full path to the master vault data file.
VAULT_FILE_PATH = os.path.join(DATA_ROOT, 'vault_master.json')

# For convenience, we can also define this constant if other modules need it.
BACKUPS_DIR = BACKUPS_ROOT

print(f"INFO: Vault application configured. Data path: {VAULT_FILE_PATH}")