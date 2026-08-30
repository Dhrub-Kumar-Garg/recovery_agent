import os
import sys

# Ensure app is importable
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.db.database import Base, engine
from app.executors import SUPPORT_QUEUE

def reset():
    print("Dropping all tables...")
    Base.metadata.drop_all(bind=engine)
    print("Creating all tables...")
    Base.metadata.create_all(bind=engine)
    SUPPORT_QUEUE.clear()
    print("Database reset successfully.")

if __name__ == "__main__":
    reset()
