from database import initialize_database


if __name__ == "__main__":
    if initialize_database():
        print("Initialized database with fictional sample data.")
    else:
        print("Database already initialized; leaving existing data unchanged.")
