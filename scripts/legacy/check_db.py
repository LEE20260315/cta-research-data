import sqlite3
db_path = r"C:\Users\强\.openakita\workspaces\default\data\market\database\futures.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(products)")
print("products表结构:")
for row in cursor.fetchall():
    print(row)
conn.close()
