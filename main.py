import psycopg2
from pathlib import Path
from typing import Dict, List
import os
from dotenv import load_dotenv


print("Starting script")
class DatabaseExporter:
    """Exports the structure of a PostgreSQL database to the file system"""
    def __init__(self, host: str, port: int, database: str, user: str, password: str, output_dir: str = "db_export"):
        self.connection_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.output_dir = Path(output_dir)
        self.conn = None
        self.cursor = None

    def connect(self):
        """Connects to the database"""
        try:
            self.conn = psycopg2.connect(**self.connection_params)
            self.cursor = self.conn.cursor()
            print(f"✓ Successfully connected to DB '{self.connection_params['database']}'")
        except Exception as e:
            print(f"✗ Error connecting to DB: {e}")
            raise

    def disconnect(self):
        """Closes the connection to the DB"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
            print("✓ Connection closed")

    def get_schemas(self, db_scheme: str = None) -> List[str]:
        """Gets a list of all schemas in the DB (except system ones)"""
        if db_scheme:
            query = "SELECT nspname AS schema_name FROM pg_namespace WHERE nspname = %s ORDER BY nspname;"
            self.cursor.execute(query, (db_scheme,))
        else:
            query = """
                SELECT nspname AS schema_name
                FROM pg_namespace
                WHERE nspname NOT LIKE 'pg_%'
                  AND nspname <> 'information_schema'
                ORDER BY nspname;
            """
            self.cursor.execute(query)
        
        return [row[0] for row in self.cursor.fetchall()]

    def get_tables(self, schema: str) -> List[str]:
        """Gets a list of tables in the schema"""
        query = """
            SELECT c.relname AS table_name
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = %s
              AND c.relkind IN ('r', 'p', 'f')  -- r = ordinary, p = partitioned, f = foreign
            ORDER BY c.relname;
        """
        try:
            self.cursor.execute(query, (schema,))
            return [row[0] for row in self.cursor.fetchall()]
        except Exception as e:
            print(f"  ✗ Error getting list of tables in schema {schema}: {e}")
            return []

    def get_table_structure(self, schema: str, table: str) -> str:
        """Gets the structure of a table with columns, types, and comments"""
        query = """
            SELECT
                n.nspname AS schema_name,
                c.relname AS table_name,
                a.attnum AS ordinal_position,
                a.attname AS column_name,
                pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
                CASE WHEN a.attnotnull THEN 'NO' ELSE 'YES' END AS is_nullable,
                pg_catalog.pg_get_expr(ad.adbin, ad.adrelid) AS column_default,
                d.description AS column_comment
            FROM pg_catalog.pg_attribute a
            JOIN pg_catalog.pg_class c ON a.attrelid = c.oid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            LEFT JOIN pg_catalog.pg_attrdef ad ON a.attrelid = ad.adrelid AND a.attnum = ad.adnum
            LEFT JOIN pg_catalog.pg_description d ON d.objoid = a.attrelid AND d.objsubid = a.attnum
            WHERE a.attnum > 0
              AND NOT a.attisdropped
              AND c.relkind IN ('r', 'p', 'f')   -- r = table, p = partitioned table, f = foreign table
              AND n.nspname = %s
              AND c.relname = %s
            ORDER BY a.attnum;
        """
        try:
            self.cursor.execute(query, (schema, table))

            result = f"-- Table: {schema}.{table}\n\n"

            for row in self.cursor.fetchall():
                _, _, _, col_name, data_type, is_nullable, default, description = row

                # Forming the column string
                result += f"Column: {col_name}\n"
                result += f"  Type: {data_type}\n"
                result += f"  NULL: {is_nullable}\n"
                if default:
                    result += f"  Default: {default}\n"
                if description:
                    result += f"  Description: {description}\n"
                result += "\n"

            return result
        except Exception as e:
            print(f"  ✗ Error getting table structure for {schema}.{table}: {e}")
            return f"-- Error getting table structure for {schema}.{table}: {e}\n"

    def get_views(self, schema: str) -> List[str]:
        """Gets a list of views in the schema"""
        query = """
            SELECT
                c.relname AS view_name
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            LEFT JOIN pg_catalog.pg_description d ON d.objoid = c.oid AND d.objsubid = 0
            WHERE c.relkind IN ('v', 'm')  -- v = view, m = materialized view
              AND n.nspname = %s
            ORDER BY c.relname;
        """
        try:
            self.cursor.execute(query, (schema,))
            return [row[0] for row in self.cursor.fetchall()]
        except Exception as e:
            print(f"  ✗ Error getting list of views in schema {schema}: {e}")
            return []

    def get_view_definition(self, schema: str, view: str) -> str:
        """Gets the definition of a view"""
        query = """
            SELECT
                pg_catalog.pg_get_viewdef(c.oid, true) AS definition,
                pg_catalog.obj_description(c.oid, 'pg_class') AS comment
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = %s
              AND c.relname = %s
              AND c.relkind IN ('v', 'm');  -- include materialized views
        """
        try:
            self.cursor.execute(query, (schema, view))
            result = self.cursor.fetchone()

            if result:
                return f"-- View: {schema}.{view}\n\nCREATE OR REPLACE VIEW {schema}.{view} AS {result[0]}"
            return ""
        except Exception as e:
            print(f"  ✗ Error getting view definition for {schema}.{view}: {e}")
            return f"-- Error getting view definition for {schema}.{view}: {e}\n"


    def get_functions(self, schema: str) -> List[Dict]:
        """Gets a list of functions in the schema"""
        query = """
            SELECT
                p.proname AS function_name,
                pg_get_functiondef(p.oid) AS definition
            FROM pg_catalog.pg_proc p
            JOIN pg_catalog.pg_namespace n ON p.pronamespace = n.oid
            WHERE n.nspname = %s
            ORDER BY p.proname;
        """
        try:
            self.cursor.execute(query, (schema,))
            return [{'name': row[0], 'definition': row[1]} for row in self.cursor.fetchall()]
        except Exception as e:
            print(f"  ✗ Error getting list of functions in schema {schema}: {e}")
            return []

    def create_directory_structure(self):
        """Creates the base directory structure"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_tables(self, schema: str):
        """Exports the tables of a schema"""
        tables = self.get_tables(schema)
        if not tables:
            return

        tables_dir = self.output_dir / schema / "tables"
        tables_dir.mkdir(parents=True, exist_ok=True)

        for table in tables:
            try:
                structure = self.get_table_structure(schema, table)
                file_path = tables_dir / f"{table}.sql"

                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(structure)

                print(f"  ✓ Table: {table}")
            except Exception as e:
                print(f"  ✗ Error exporting table {schema}.{table}: {e}")
                continue

    def export_views(self, schema: str):
        """Exports the views of a schema"""
        views = self.get_views(schema)
        if not views:
            return

        views_dir = self.output_dir / schema / "views"
        views_dir.mkdir(parents=True, exist_ok=True)

        for view in views:
            try:
                definition = self.get_view_definition(schema, view)
                file_path = views_dir / f"{view}.sql"

                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(definition)

                print(f"  ✓ View: {view}")
            except Exception as e:
                print(f"  ✗ Error exporting view {schema}.{view}: {e}")
                continue

    def export_functions(self, schema: str):
        """Exports the functions of a schema"""
        functions = self.get_functions(schema)
        if not functions:
            return

        functions_dir = self.output_dir / schema / "functions"
        functions_dir.mkdir(parents=True, exist_ok=True)

        for func in functions:
            try:
                file_path = functions_dir / f"{func['name']}.sql"

                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(func['definition'])

                print(f"  ✓ Function: {func['name']}")
            except Exception as e:
                print(f"  ✗ Error exporting function {schema}.{func['name']}: {e}")
                continue

    def export_all(self):
        """Exports the entire DB structure"""
        try:
            self.connect()
            self.create_directory_structure()

            db_scheme = os.getenv('DB_SCHEME')
            db_scheme_from = os.getenv('DB_SCHEME_FROM')

            schemas = []
            if db_scheme:
                schemas = self.get_schemas(db_scheme)
                print(f"\nFound schemas: {len(schemas)} (filtered by DB_SCHEME)")
            else:
                all_schemas = self.get_schemas()
                if db_scheme_from:
                    try:
                        start_index = all_schemas.index(db_scheme_from)
                        schemas = all_schemas[start_index:]
                        print(f"\nFound schemas: {len(schemas)} (filtered by DB_SCHEME_FROM)")
                    except ValueError:
                        print(f"\n⚠️ Warning: Schema '{db_scheme_from}' not found. Processing all schemas.")
                        schemas = all_schemas
                else:
                    schemas = all_schemas
                
                if not db_scheme_from:
                    print(f"\nFound schemas: {len(schemas)}")

            for schema in schemas:
                print(f"\n📁 Schema: {schema}")

                # Create schema directory
                schema_dir = self.output_dir / schema
                schema_dir.mkdir(parents=True, exist_ok=True)

                # Export tables
                self.export_tables(schema)

                # Export views
                self.export_views(schema)

                # Export functions
                self.export_functions(schema)

            print(f"\n✓ Export complete! Files saved in: {self.output_dir.absolute()}")

        except Exception as e:
            print(f"\n✗ Error during export: {e}")
            raise
        finally:
            self.disconnect()


def main():
    load_dotenv()

    exporter = DatabaseExporter(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        output_dir=os.getenv("OUTPUT_DIR")
    )

    exporter.export_all()


if __name__ == '__main__':
    main()
