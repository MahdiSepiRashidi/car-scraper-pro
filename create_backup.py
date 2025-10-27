#!/usr/bin/env python3
"""
Create Django JSON backup of the database
"""
import os
import sys
import subprocess
from datetime import datetime

# Create backups directory
os.makedirs('backups', exist_ok=True)

# Generate timestamp
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
backup_file = f'backups/django_backup_{timestamp}.json'

print('=' * 80)
print('CREATING DATABASE BACKUP')
print('=' * 80)
print(f'Backup file: {backup_file}')
print('=' * 80)

# Run Django dumpdata command
try:
    result = subprocess.run([
        'uv', 'run', 'python', 'manage.py', 'dumpdata',
        '--natural-foreign',
        '--natural-primary',
        '--indent', '2',
        '--exclude', 'contenttypes',
        '--exclude', 'auth.permission',
        '--exclude', 'admin.logentry',
        '--exclude', 'sessions.session',
        '-o', backup_file
    ], check=True, capture_output=True, text=True)
    
    print('\n✓ Backup created successfully!')
    
    # Get file size
    size = os.path.getsize(backup_file)
    size_mb = size / (1024 * 1024)
    print(f'✓ File size: {size_mb:.2f} MB')
    
    # Count records
    import json
    with open(backup_file, 'r') as f:
        data = json.load(f)
    print(f'✓ Total records: {len(data):,}')
    
    # Count by model
    model_counts = {}
    for item in data:
        model = item.get('model', 'unknown')
        model_counts[model] = model_counts.get(model, 0) + 1
    
    print('\nRecords by model:')
    for model, count in sorted(model_counts.items()):
        if 'cars.' in model:
            print(f'  {model:30} - {count:6,} records')
    
    print('\n' + '=' * 80)
    print('BACKUP COMPLETED')
    print('=' * 80)
    
except subprocess.CalledProcessError as e:
    print(f'\n✗ Backup failed: {e}')
    print(e.stderr)
    sys.exit(1)
