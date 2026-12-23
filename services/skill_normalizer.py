
import re
import unicodedata

from functools import lru_cache


SKILL_ALIASES = {

    # Programming languages
    "Python": ["python"],
    "SQL": ["sql", "structured query language"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript"],
    "C++": ["c++"],
    "C#": ["c#", "c sharp"],
    "Go": ["golang", "go programming"],
    "Rust": ["rust"],
    "Scala": ["scala"],
    "R": ["r programming", "r language"],
    "Bash": ["bash", "shell scripting"],

    # Data engineering
    "Airflow": [
        "airflow", "apache airflow"
    ],
    "Spark": [
        "spark", "apache spark"
    ],
    "PySpark": ["pyspark"],
    "Kafka": ["kafka", "apache kafka"],
    "dbt": ["dbt", "data build tool"],
    "Flink": ["flink", "apache flink"],
    "Databricks": ["databricks"],
    "ETL": ["etl", "extract transform load"],
    "ELT": ["elt", "extract load transform"],
    "Data Modeling": [
        "data modeling", "data modelling",
        "dimensional modeling",
        "dimensional modelling"
    ],
    "Data Warehousing": [
        "data warehousing", "data warehouse",
        "data warehouses"
    ],
    "Data Quality": [
        "data quality", "data validation"
    ],
    "Data Pipelines": [
        "data pipelines", "data pipeline"
    ],
    "Parquet": ["parquet", "apache parquet"],
    "Delta Lake": ["delta lake"],
    "Iceberg": ["apache iceberg", "iceberg"],
    "Hadoop": ["hadoop", "apache hadoop"],

    # Databases
    "BigQuery": [
        "bigquery", "google bigquery"
    ],
    "Snowflake": ["snowflake"],
    "PostgreSQL": [
        "postgresql", "postgres"
    ],
    "MySQL": ["mysql"],
    "SQLite": ["sqlite"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "DynamoDB": ["dynamodb"],
    "Redshift": [
        "redshift", "amazon redshift"
    ],
    "Oracle": [
        "oracle database", "oracle db"
    ],
    "SQL Server": [
        "sql server", "mssql"
    ],
    "Elasticsearch": ["elasticsearch"],

    # Cloud
    "GCP": [
        "gcp", "google cloud",
        "google cloud platform"
    ],
    "AWS": [
        "aws", "amazon web services"
    ],
    "Azure": [
        "azure", "microsoft azure"
    ],
    "Amazon S3": [
        "amazon s3", "aws s3", "s3"
    ],
    "Amazon SQS": [
        "amazon sqs", "aws sqs", "sqs"
    ],
    "GCS": [
        "gcs", "google cloud storage"
    ],
    "Cloud Composer": ["cloud composer"],
    "Pub/Sub": [
        "pub/sub", "google pub/sub"
    ],
    "Cloud Run": ["cloud run"],
    "Lambda": [
        "aws lambda", "amazon lambda"
    ],

    # Backend and software engineering
    "Django": ["django"],
    "FastAPI": ["fastapi", "fast api"],
    "Flask": ["flask"],
    "Node.js": ["node.js", "nodejs"],
    "React": ["react", "react.js", "reactjs"],
    "Spring Boot": ["spring boot"],
    "REST API": [
        "rest api", "rest apis",
        "restful api", "restful apis"
    ],
    "GraphQL": ["graphql"],
    "gRPC": ["grpc"],
    "Microservices": ["microservices"],
    "System Design": ["system design"],
    "Distributed Systems": [
        "distributed systems"
    ],

    # DevOps
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Git": ["git"],
    "GitHub Actions": ["github actions"],
    "Jenkins": ["jenkins"],
    "CI/CD": [
        "ci/cd", "cicd",
        "continuous integration",
        "continuous delivery",
        "continuous deployment"
    ],
    "Linux": ["linux"],
    "Prometheus": ["prometheus"],
    "Grafana": ["grafana"],

    # AI and machine learning
    "Machine Learning": [
        "machine learning"
    ],
    "Deep Learning": ["deep learning"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": [
        "scikit-learn", "sklearn"
    ],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "OpenCV": ["opencv"],
    "NLP": [
        "nlp", "natural language processing"
    ],
    "LLM": [
        "llm", "llms",
        "large language model",
        "large language models"
    ],
    "RAG": [
        "rag", "retrieval augmented generation",
        "retrieval-augmented generation"
    ],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "MLOps": ["mlops"],
    "MLflow": ["mlflow"],
    "XGBoost": ["xgboost"],
    "OCR": [
        "ocr", "optical character recognition"
    ],
    "Vector Databases": [
        "vector database", "vector databases"
    ],

    # Analytics
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Looker": ["looker"],
    "Looker Studio": [
        "looker studio", "google data studio"
    ],
    "Excel": ["excel", "microsoft excel"],
    "Statistics": [
        "statistics", "statistical analysis"
    ],
    "A/B Testing": [
        "a/b testing", "ab testing"
    ],
}


def clean_text(text: str) -> str:

    text = unicodedata.normalize(
        "NFKC", text
    )

    text = text.casefold()

    return re.sub(r"\s+", " ", text).strip()


ALIAS_LOOKUP = {
    clean_text(alias): canonical
    for canonical, aliases in SKILL_ALIASES.items()
    for alias in [canonical, *aliases]
}


def normalize_skill(skill: str) -> str:

    cleaned = clean_text(skill)

    return ALIAS_LOOKUP.get(
        cleaned,
        skill.strip()
    )


def normalize_skills(
    skills: list[str]
) -> list[str]:

    result = {}

    for skill in skills:

        if not skill.strip():
            continue

        canonical = normalize_skill(skill)

        result[canonical.casefold()] = canonical

    return sorted(
        result.values(),
        key=str.casefold
    )


@lru_cache(maxsize=1)
def get_skill_pattern():

    aliases = sorted(
        {
            clean_text(alias)
            for canonical, values in SKILL_ALIASES.items()
            for alias in [canonical, *values]
            if clean_text(alias) not in {"r", "go"}
        },
        key=len,
        reverse=True
    )

    return re.compile(
        r"(?<![\w])(?:"
        + "|".join(
            re.escape(alias)
            for alias in aliases
        )
        + r")(?![\w])"
    )


def extract_skills(text: str) -> list[str]:

    cleaned = clean_text(text)

    pattern = get_skill_pattern()

    extracted = {
        normalize_skill(match.group())
        for match in pattern.finditer(cleaned)
    }

    return sorted(
        extracted,
        key=str.casefold
    )


def compare_skills(
    candidate_skills: list[str],
    required_skills: list[str]
) -> dict:

    candidate = {
        skill.casefold(): skill
        for skill in normalize_skills(
            candidate_skills
        )
    }

    required = {
        skill.casefold(): skill
        for skill in normalize_skills(
            required_skills
        )
    }

    matched = candidate.keys() & required.keys()

    missing = required.keys() - candidate.keys()

    coverage = (
        len(matched) / len(required)
        if required else None
    )

    return {
        "matched_skills": sorted(
            required[key] for key in matched
        ),
        "missing_skills": sorted(
            required[key] for key in missing
        ),
        "required_skill_count": len(required),
        "matched_skill_count": len(matched),
        "skill_coverage": coverage
    }
