"""
SparkSession manager for JobMarket Lakehouse.
Configures local Spark runtime with Apache Iceberg extensions and catalog.
"""
import os
import sys
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Ensure JAVA_HOME and Python executables are set for Windows local execution
CORRETTO_JAVA_HOME = r"C:\Users\dell\.corretto\jdk17"
if os.path.exists(os.path.join(CORRETTO_JAVA_HOME, "bin", "java.exe")):
    if "JAVA_HOME" not in os.environ:
        os.environ["JAVA_HOME"] = CORRETTO_JAVA_HOME
    java_bin = os.path.join(CORRETTO_JAVA_HOME, "bin")
    if java_bin not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{java_bin};{os.environ.get('PATH', '')}"

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable


def get_spark_session(
    app_name: str = "JobMarketLakehouseETL",
    warehouse_dir: str = "data/iceberg/warehouse",
    enable_iceberg: bool = True,
    master: str = "local[*]"
):
    """
    Build and return a configured PySpark SparkSession.

    Args:
        app_name: Name of the Spark application.
        warehouse_dir: Local directory for Hadoop-based Iceberg warehouse.
        enable_iceberg: Whether to configure Iceberg extensions and catalog.
        master: Spark master URL (default local[*]).
    """
    try:
        from pyspark.sql import SparkSession
    except ImportError as e:
        logger.error(f"PySpark not installed in current environment: {e}")
        raise

    builder = (
        SparkSession.builder
        .appName(app_name)
        .master(master)
        .config("spark.driver.memory", "2g")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
    )

    if enable_iceberg:
        # Configure Apache Iceberg Hadoop Catalog for local testing
        abs_warehouse = os.path.abspath(warehouse_dir).replace("\\", "/")
        builder = (
            builder
            .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")
            .config("spark.sql.catalog.jobmarket", "org.apache.iceberg.spark.SparkCatalog")
            .config("spark.sql.catalog.jobmarket.type", "hadoop")
            .config("spark.sql.catalog.jobmarket.warehouse", abs_warehouse)
            .config("spark.sql.defaultCatalog", "jobmarket")
        )

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    logger.info(f"Initialized SparkSession: {app_name} (Spark version: {spark.version})")
    return spark
