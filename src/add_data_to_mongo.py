import logging
from connection.mongoDB import MongoDBConnection

# setup logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("insert_queries")

def add_keywords_to_db():
    mongo_db = MongoDBConnection()
    client = mongo_db.get_client()

    collection = client["threads_crawler"]["keywords"]

    queries = [
        "VietNam",
        "China",
        "America",
        "Rome",
        "japan",
        "python"
    ]

    # Insert vào collection
    for q in queries:
        collection.insert_one({
            "query": q
        })
        logger.info(f"Inserted query: {q}")

    mongo_db.close()

def add_accounts_to_db():
    mongo_db = MongoDBConnection()
    client = mongo_db.get_client()

    collection = client["threads_crawler"]["accounts"]

    queries = [
        "teamtrump",
        "realmichaelsolakiewicz",
        "curiositydeepspace",
        "vincedmonroy",
        "amay.a100"
    ]

    # Insert vào collection
    for q in queries:
        collection.insert_one({
            "query": q
        })
        logger.info(f"Inserted query: {q}")

    mongo_db.close()


def clear_queries_keywords():
    mongo_db = MongoDBConnection()
    client = mongo_db.get_client()
    collection = client["threads_crawler"]["keywords"]

    # Xóa tất cả documents trong collection
    result = collection.delete_many({})
    print(f"Deleted {result.deleted_count} documents.")
    mongo_db.close()


def clear_queries_accounts():
    mongo_db = MongoDBConnection()
    client = mongo_db.get_client()
    collection = client["threads_crawler"]["accounts"]

    # Xóa tất cả documents trong collection
    result = collection.delete_many({})
    print(f"Deleted {result.deleted_count} documents.")
    mongo_db.close()

if __name__ == "__main__":
    #add_accounts_to_db()
    add_keywords_to_db()
    #clear_queries_keywords()
    #clear_queries_accounts()