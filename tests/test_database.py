import unittest
from unittest.mock import patch

from src.database import get_connection


class DatabaseTests(unittest.TestCase):

    @patch("src.database.psycopg.connect")
    @patch("src.database.load_local_env")
    @patch.dict("os.environ", {
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": "15432",
        "POSTGRES_DB": "test_db",
        "POSTGRES_USER": "test_user",
        "POSTGRES_PASSWORD": "test_password",
    })
    def test_get_connection(self, mock_env, mock_connect):
        mock_env.return_value = {}

        connection = get_connection()

        mock_connect.assert_called_once_with(
            host="127.0.0.1",
            port=15432,
            dbname="test_db",
            user="test_user",
            password="test_password",
            connect_timeout=5,
        )

        self.assertIs(connection, mock_connect.return_value)


if __name__ == "__main__":
    unittest.main()
