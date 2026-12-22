import os

# Use PyMySQL as MySQLdb driver when running against MySQL 8.4.
# This avoids requiring native C build tools on Windows.
if os.getenv("DB_ENGINE", "sqlite").lower() == "mysql":
    import pymysql

    pymysql.install_as_MySQLdb()
