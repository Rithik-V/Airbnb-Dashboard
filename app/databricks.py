from collections.abc import Sequence
from typing import Any

from databricks.sql import connect
from databricks.sql.exc import Error as DatabricksError
from urllib3.exceptions import HTTPError as Urllib3HTTPError

from app.config import get_databricks_settings

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass


class DatabricksQueryError(RuntimeError):
    pass


def fetch_all(statement: str, parameters: Sequence[Any] = ()) -> list[dict[str, Any]]:
    settings = get_databricks_settings()
    hostname = settings.host.removeprefix("https://").removeprefix("http://").rstrip("/")
    connection_options: dict[str, Any] = {
        "_socket_timeout": 30,
        "_retry_stop_after_attempts_count": 2,
    }
    if settings.ca_bundle:
        connection_options["_tls_trusted_ca_file"] = settings.ca_bundle

    try:
        with connect(
            server_hostname=hostname,
            http_path=settings.http_path,
            access_token=settings.token,
            **connection_options,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, parameters)
                column_names = [description[0] for description in cursor.description or ()]
                return [dict(zip(column_names, row)) for row in cursor.fetchall()]
    except (DatabricksError, Urllib3HTTPError, OSError) as exc:
        raise DatabricksQueryError("Databricks SQL request failed.") from exc

