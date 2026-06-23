import os
import sys
import django

# Project root = fraud_detection/ (one level up from playground/)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fraud_detection.settings')
django.setup()

from seeder.seeder import run

run()