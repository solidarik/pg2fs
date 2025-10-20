# PostgreSQL Structure Exporter

This script connects to a PostgreSQL database and exports its structure (schemas, tables, views, and functions) into a directory structure on the local filesystem.

## Features

-   Connects to a PostgreSQL database using credentials from a `.env` file.
-   Exports schemas, tables, views, and functions.
-   Organizes the exported files into a clean directory structure.

## Setup

### 1. Prerequisites

-   Python 3.6+
-   A running PostgreSQL instance.

### 2. Installation

1.  **Clone the repository or download the script.**

2.  **Create and activate a virtual environment:**

    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install the required dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

### 3. Configuration

1.  **Create a `.env` file** by copying the example file:

    ```bash
    cp .env.example .env
    ```

2.  **Edit the `.env` file** with your database connection details:

    ```
    DB_HOST=your_database_host
    DB_PORT=your_database_port
    DB_NAME=your_database_name
    DB_USER=your_database_user
    DB_PASSWORD=your_database_password
    OUTPUT_DIR=db_export
    ```

## Usage

Run the `main.py` script from your terminal:

```bash
python main.py
```

The script will connect to the database and export the structure to the directory specified by `OUTPUT_DIR` in your `.env` file.

## Output Structure

The exported files will be organized as follows:

```
<OUTPUT_DIR>/
└── <schema_name>/
    ├── functions/
    │   ├── <function_name_1>.sql
    │   └── <function_name_2>.sql
    ├── tables/
    │   ├── <table_name_1>.sql
    │   └── <table_name_2>.sql
    └── views/
        ├── <view_name_1>.sql
        └── <view_name_2>.sql
```
