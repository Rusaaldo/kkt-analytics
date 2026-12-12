import os

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    from_json,
    to_date,
    sum as spark_sum,
    count,
    countDistinct,
    avg,
    min as spark_min,
    explode,
    round as spark_round,
)
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    IntegerType,
    DecimalType,
    ArrayType,
    TimestampType,
)


# ============================================================
# 1. НАСТРОЙКИ
# ============================================================

KAFKA_BOOTSTRAP_SERVERS = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "kafka:29092",
)

KAFKA_TOPIC = os.getenv(
    "KAFKA_TOPIC",
    "receipts-topic",
)

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "kkt_analytics")
POSTGRES_USER = os.getenv("POSTGRES_USER", "kkt_user")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

if not POSTGRES_PASSWORD:
    raise RuntimeError(
        "Переменная POSTGRES_PASSWORD не задана в окружении контейнера Spark"
    )

JDBC_URL = (
    f"jdbc:postgresql://{POSTGRES_HOST}:"
    f"{POSTGRES_PORT}/{POSTGRES_DB}"
)

JDBC_PROPERTIES = {
    "user": POSTGRES_USER,
    "password": POSTGRES_PASSWORD,
    "driver": "org.postgresql.Driver",
}


# ============================================================
# 2. СХЕМА JSON ЧЕКА
# ============================================================

ITEM_SCHEMA = StructType([
    StructField("Id", IntegerType(), True),
    StructField("Name", StringType(), True),
    StructField("Price", DecimalType(10, 2), True),
    StructField("Type", IntegerType(), True),
    StructField("Quantity", DecimalType(8, 3), True),
    StructField("Sum", DecimalType(10, 2), True),
])

RECEIPT_SCHEMA = StructType([
    StructField("Id", IntegerType(), True),
    StructField("CreatedAt", TimestampType(), True),
    StructField("User", IntegerType(), True),
    StructField("OrganizationId", IntegerType(), True),
    StructField("InvoiceId", IntegerType(), True),
    StructField("CheckSum", DecimalType(10, 2), True),
    StructField("PaymentType", StringType(), True),
    StructField("Items", ArrayType(ITEM_SCHEMA), True),
])


# ============================================================
# 3. ПОДКЛЮЧЕНИЕ К POSTGRESQL ДЛЯ UPSERT
# ============================================================

def get_postgres_connection(spark):
    """
    Создаёт JDBC-соединение с PostgreSQL.
    Драйвер загружается через ClassLoader Spark.
    """

    jvm = spark.sparkContext._jvm

    class_loader = (
        jvm.java.lang.Thread.currentThread()
        .getContextClassLoader()
    )

    driver_class = class_loader.loadClass("org.postgresql.Driver")
    driver = driver_class.newInstance()

    properties = jvm.java.util.Properties()
    properties.setProperty("user", POSTGRES_USER)
    properties.setProperty("password", POSTGRES_PASSWORD)

    connection = driver.connect(JDBC_URL, properties)

    if connection is None:
        raise RuntimeError(
            "Не удалось создать JDBC-соединение с PostgreSQL"
        )

    return connection


# ============================================================
# 4. ЗАПИСЬ DATAFRAME В ПРОМЕЖУТОЧНУЮ ТАБЛИЦУ
# ============================================================

def write_to_staging(dataframe, table_name):
    """
    Записывает результат Spark в staging-таблицу PostgreSQL.
    Таблица перезаписывается при каждом запуске ETL.
    """

    print(f"Запись данных в staging-таблицу {table_name}...")

    (
        dataframe.write
        .format("jdbc")
        .option("url", JDBC_URL)
        .option("dbtable", table_name)
        .option("user", POSTGRES_USER)
        .option("password", POSTGRES_PASSWORD)
        .option("driver", "org.postgresql.Driver")
        .mode("overwrite")
        .save()
    )

    print(f"Данные успешно записаны: {table_name}")


# ============================================================
# 5. ПЕРЕНОС ДАННЫХ ИЗ STAGING В ОСНОВНЫЕ ВИТРИНЫ
# ============================================================

def merge_staging_to_marts(spark):
    """
    Переносит данные из промежуточных таблиц в основные витрины.
    Агрегаты разделяются по дате и организации.
    Используется INSERT ... ON CONFLICT DO UPDATE.
    """

    connection = None
    statement = None

    sql_queries = [
        """
        INSERT INTO mart_daily_sales (
            report_date,
            org_id,
            revenue,
            checks_count,
            average_check,
            unique_customers
        )
        SELECT
            report_date,
            org_id,
            revenue,
            checks_count,
            average_check,
            unique_customers
        FROM stg_spark_mart_daily_sales
        ON CONFLICT (report_date, org_id)
        DO UPDATE SET
            revenue = EXCLUDED.revenue,
            checks_count = EXCLUDED.checks_count,
            average_check = EXCLUDED.average_check,
            unique_customers = EXCLUDED.unique_customers;
        """,

        """
        INSERT INTO mart_categories (
            report_date,
            org_id,
            item_type,
            items_count,
            revenue
        )
        SELECT
            report_date,
            org_id,
            item_type,
            items_count,
            revenue
        FROM stg_spark_mart_categories
        ON CONFLICT (report_date, org_id, item_type)
        DO UPDATE SET
            items_count = EXCLUDED.items_count,
            revenue = EXCLUDED.revenue;
        """,

        """
        INSERT INTO mart_payments (
            report_date,
            org_id,
            payment_type,
            revenue
        )
        SELECT
            report_date,
            org_id,
            payment_type,
            revenue
        FROM stg_spark_mart_payments
        ON CONFLICT (report_date, org_id, payment_type)
        DO UPDATE SET
            revenue = EXCLUDED.revenue;
        """,
    ]

    try:
        connection = get_postgres_connection(spark)
        connection.setAutoCommit(False)

        statement = connection.createStatement()

        for query in sql_queries:
            statement.executeUpdate(query)

        connection.commit()

        print("Основные витрины PostgreSQL успешно обновлены.")

    except Exception:
        if connection is not None:
            connection.rollback()
        raise

    finally:
        if statement is not None:
            statement.close()

        if connection is not None:
            connection.close()


# ============================================================
# 6. ОСНОВНАЯ ETL-ОБРАБОТКА
# ============================================================

def main():

    print("=" * 65)
    print("ЗАПУСК SPARK ETL ДЛЯ KKT-ANALYTICS")
    print("=" * 65)

    spark = (
        SparkSession.builder
        .appName("KKT-Analytics-ETL")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    receipts_df = None

    try:
        # ----------------------------------------------------
        # 6.1. Чтение сообщений из Kafka
        # ----------------------------------------------------

        print("\n1. Чтение сообщений из Kafka...")

        kafka_df = (
            spark.read
            .format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS)
            .option("subscribe", KAFKA_TOPIC)
            .option("startingOffsets", "earliest")
            .option("endingOffsets", "latest")
            .option("failOnDataLoss", "false")
            .load()
        )

        messages_count = kafka_df.count()

        print(f"Получено сообщений Kafka: {messages_count}")

        if messages_count == 0:
            print("В Kafka нет сообщений. Обработка завершена.")
            return

        # ----------------------------------------------------
        # 6.2. Разбор JSON
        # ----------------------------------------------------

        print("\n2. Разбор JSON-сообщений...")

        parsed_df = (
            kafka_df
            .select(
                col("value").cast("string").alias("json_data"),
                col("offset"),
            )
            .withColumn(
                "receipt",
                from_json(col("json_data"), RECEIPT_SCHEMA),
            )
            .filter(col("receipt").isNotNull())
            .select(
                col("receipt.*"),
                col("offset"),
            )
        )

        parsed_count = parsed_df.count()

        print(f"Успешно разобрано чеков: {parsed_count}")

        # ----------------------------------------------------
        # 6.3. Удаление дубликатов
        # ----------------------------------------------------

        print("\n3. Удаление дубликатов чеков...")

        parsed_alias = parsed_df.alias("p")

        min_offsets = (
            parsed_df
            .groupBy("Id")
            .agg(
                spark_min(col("offset")).alias("min_offset")
            )
            .alias("m")
        )

        receipts_df = (
            parsed_alias
            .join(
                min_offsets,
                (col("p.Id") == col("m.Id"))
                & (col("p.offset") == col("m.min_offset")),
                "inner",
            )
            .select("p.*")
            .drop("offset")
        )

        receipts_count = receipts_df.count()

        print(f"Уникальных чеков: {receipts_count}")

        if receipts_count == 0:
            print("После удаления дубликатов чеков не осталось.")
            return

        # ----------------------------------------------------
        # 6.4. Подготовка данных чеков
        # ----------------------------------------------------

        print("\n4. Подготовка данных чеков...")

        receipts_df = (
            receipts_df
            .withColumn(
                "report_date",
                to_date(col("CreatedAt")),
            )
            .filter(
                col("report_date").isNotNull()
                & col("CheckSum").isNotNull()
                & col("User").isNotNull()
                & col("OrganizationId").isNotNull()
            )
        )

        receipts_df.cache()

        prepared_count = receipts_df.count()

        print(f"Чеков для аналитики: {prepared_count}")

        if prepared_count == 0:
            print("Нет чеков с необходимыми данными для аналитики.")
            return

        # ----------------------------------------------------
        # 6.5. Витрина ежедневных продаж по организациям
        # ----------------------------------------------------

        print("\n5. Расчёт ежедневных продаж по организациям...")

        daily_sales_df = (
            receipts_df
            .groupBy("report_date", "OrganizationId")
            .agg(
                spark_round(
                    spark_sum(col("CheckSum")),
                    2,
                ).alias("revenue"),

                count("*").alias("checks_count"),

                spark_round(
                    avg(col("CheckSum")),
                    2,
                ).alias("average_check"),

                countDistinct(col("User")).alias(
                    "unique_customers"
                ),
            )
            .withColumnRenamed(
                "OrganizationId",
                "org_id",
            )
        )

        daily_sales_df.show(truncate=False)

        # ----------------------------------------------------
        # 6.6. Витрина продаж по категориям и организациям
        # ----------------------------------------------------

        print("\n6. Расчёт продаж по категориям...")

        print("\n--- ДИАГНОСТИКА ТОВАРОВ ---")

        print("Схема Items:")
        receipts_df.select("Id", "Items").printSchema()

        print("Товары внутри чеков:")
        receipts_df.select("Id", "Items").show(
            10,
            truncate=False,
        )

        debug_items_df = (
            receipts_df
            .select(
                col("Id"),
                explode(col("Items")).alias("item"),
            )
        )

        print("Результат раскрытия массива Items:")
        debug_items_df.show(
            20,
            truncate=False,
        )

        print("Схема раскрытых товаров:")
        debug_items_df.printSchema()

        print("--- КОНЕЦ ДИАГНОСТИКИ ---")

        items_df = (
            receipts_df
            .select(
                col("report_date"),
                col("OrganizationId"),
                explode(col("Items")).alias("item"),
            )
            .select(
                col("report_date"),
                col("OrganizationId"),
                col("item.Type").alias("item_type"),
                col("item.Quantity").alias("quantity"),
                col("item.Sum").alias("item_sum"),
            )
            .filter(
                col("item_type").isNotNull()
                & col("quantity").isNotNull()
                & col("item_sum").isNotNull()
            )
        )

        categories_df = (
            items_df
            .groupBy(
                "report_date",
                "OrganizationId",
                "item_type",
            )
            .agg(
                spark_round(
                    spark_sum(col("quantity")),
                    3,
                ).alias("items_count"),

                spark_round(
                    spark_sum(col("item_sum")),
                    2,
                ).alias("revenue"),
            )
            .withColumnRenamed(
                "OrganizationId",
                "org_id",
            )
        )

        categories_df.show(truncate=False)

        # ----------------------------------------------------
        # 6.7. Витрина по типам оплаты и организациям
        # ----------------------------------------------------

        print("\n7. Расчёт оборота по типам оплаты...")

        payments_df = (
            receipts_df
            .groupBy(
                "report_date",
                "OrganizationId",
                "PaymentType",
            )
            .agg(
                spark_round(
                    spark_sum(col("CheckSum")),
                    2,
                ).alias("revenue"),
            )
            .withColumnRenamed(
                "OrganizationId",
                "org_id",
            )
            .withColumnRenamed(
                "PaymentType",
                "payment_type",
            )
        )

        payments_df.show(truncate=False)

        # ----------------------------------------------------
        # 6.8. Запись результатов в staging
        # ----------------------------------------------------

        print("\n8. Запись результатов в PostgreSQL staging...")

        write_to_staging(
            daily_sales_df,
            "stg_spark_mart_daily_sales",
        )

        write_to_staging(
            categories_df,
            "stg_spark_mart_categories",
        )

        write_to_staging(
            payments_df,
            "stg_spark_mart_payments",
        )

        # ----------------------------------------------------
        # 6.9. Обновление основных витрин
        # ----------------------------------------------------

        print("\n9. Обновление основных витрин PostgreSQL...")

        merge_staging_to_marts(spark)

        print("\n" + "=" * 65)
        print("SPARK ETL УСПЕШНО ЗАВЕРШЁН")
        print("=" * 65)

    except Exception as error:
        print("\nОШИБКА ВО ВРЕМЯ ВЫПОЛНЕНИЯ SPARK ETL:")
        print(str(error))
        raise

    finally:
        if receipts_df is not None:
            receipts_df.unpersist()

        spark.stop()


# ============================================================
# 7. ТОЧКА ВХОДА
# ============================================================

if __name__ == "__main__":
    main()
