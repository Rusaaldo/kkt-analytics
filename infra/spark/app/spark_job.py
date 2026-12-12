from pyspark.sql import SparkSession

KAFKA_BOOTSTRAP_SERVERS = "kafka:29092"
KAFKA_TOPIC = "receipts-topic"

def main():
    spark = (
        SparkSession.builder
        .appName("KKT-Analytics-Kafka")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    print("=" * 50)
    print("KKT-Analytics: проверка подключения к Kafka")
    print("Версия Spark:", spark.version)

    try:
        kafka_df = (
            spark.read
            .format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS)
            .option("subscribe", KAFKA_TOPIC)
            .option("startingOffsets", "earliest")
            .option("endingOffsets", "latest")
            .load()
        )

        print("Подключение к Kafka успешно!")
        print("Количество полученных сообщений:", kafka_df.count())

        kafka_df.selectExpr(
            "CAST(key AS STRING) AS key",
            "CAST(value AS STRING) AS value"
        ).show(truncate=False)

    except Exception as error:
        print("Ошибка подключения к Kafka:")
        print(error)
        raise

    finally:
        spark.stop()

if __name__ == "__main__":
    main()