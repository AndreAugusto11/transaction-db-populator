import os
import requests
from dotenv import load_dotenv
from web3 import Web3
from sqlalchemy import (
    create_engine, Column, String, Integer, BigInteger, Numeric
)
from sqlalchemy.orm import declarative_base, sessionmaker

# -----------------------------
# Load .env file
# -----------------------------
load_dotenv()

RPC_URL = os.getenv("RPC_URL")
RPC_AUTH = os.getenv("RPC_AUTH_TOKEN")
DB_URL = os.getenv("DB_URL")
BLOCKCHAIN_NAME = os.getenv("BLOCKCHAIN_NAME", "ethereum")
TX_FILE = os.getenv("TX_FILE", "tx_hashes.txt")

# -----------------------------
# SQLAlchemy setup
# -----------------------------
Base = declarative_base()

class Transaction(Base):
    __tablename__ = "across_blockchain_transactions"

    blockchain = Column(String(10), nullable=False)
    transaction_hash = Column(String(88), primary_key=True)
    block_number = Column(Integer, nullable=False)
    timestamp = Column(BigInteger, nullable=False)
    from_address = Column(String(44))
    to_address = Column(String(44))
    status = Column(Integer, nullable=False)
    value = Column(Numeric(30, 0))
    input_data = Column(String(35000))
    fee = Column(Numeric(30, 0), nullable=False)


engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

# Create tables if not already present
Base.metadata.create_all(engine)

# -----------------------------
# Web3 initialization w/ headers
# -----------------------------
s = requests.Session()
s.headers.update({'Authorization': f'Bearer {RPC_AUTH}'})

print(RPC_URL)

w3 = Web3(Web3.HTTPProvider(
    RPC_URL,
    session=s
))


# -----------------------------
# Fetch transaction data
# -----------------------------
def fetch_transaction_data(tx_hash):
    try:
        tx = w3.eth.get_transaction(tx_hash)
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        block = w3.eth.get_block(tx["blockNumber"])

        gas_used = receipt["gasUsed"]
        gas_price = tx["gasPrice"]
        fee = gas_used * gas_price

        return Transaction(
            blockchain=BLOCKCHAIN_NAME,
            transaction_hash=tx_hash,
            block_number=tx["blockNumber"],
            timestamp=block["timestamp"],
            from_address=tx["from"],
            to_address=tx["to"],
            status=receipt["status"],
            value=tx["value"],
            input_data=tx["input"],
            fee=fee
        )
    except Exception as e:
        print(f"Error fetching {tx_hash}: {e}")
        return None


# -----------------------------
# Main process
# -----------------------------
def main():
    # Load hashes
    with open(TX_FILE, "r") as f:
        tx_hashes = [line.strip() for line in f if line.strip()]

    session = Session()

    to_insert = []

    for tx_hash in tx_hashes:
        print(f"Fetching {tx_hash} ...")
        row = fetch_transaction_data(tx_hash)

        exists = session.query(Transaction).filter_by(transaction_hash=tx_hash).first()
        if exists:
            print(f"Transaction {tx_hash} already exists in DB. Skipping.")
            row = None

        if row:
            to_insert.append(row)

    if to_insert:
        try:
            session.bulk_save_objects(to_insert)
            session.commit()
            print(f"Inserted {len(to_insert)} transactions.")
        except Exception as e:
            session.rollback()
            print("Insert error:", e)
        finally:
            session.close()
    else:
        print("No valid transactions to insert.")


if __name__ == "__main__":
    main()
