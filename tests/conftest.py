import os
import tempfile

# Set before database.py is imported, so tests never touch a real academy.db.
os.environ["MARKETMIND_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
