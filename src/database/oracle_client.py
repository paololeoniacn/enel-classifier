
import os
import json
import logging
import pandas as pd
import oracledb
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

def get_connection():
    """
    Establishes a connection to the Oracle Database.
    Handles Thick/Thin mode based on configuration.
    """
    user = os.getenv('ORACLE_USER')
    password = os.getenv('ORACLE_PASSWORD')
    dsn = os.getenv('ORACLE_DSN')
    lib_dir = os.getenv('ORACLE_LIB_DIR')
    
    if not all([user, password, dsn]):
        raise ValueError("Missing database configuration. Please check your .env file.")

    try:
        # Initialize Thick Check if needed for Oracle 11g
        # otacledb defaults to Thin mode (pure python) which supports Oracle 12c+
        # For Oracle 11g, we MUST use Thick mode.
        is_thick = os.getenv('ORACLE_THICK_MODE', 'false').lower() == 'true'
        config_dir = os.getenv('ORACLE_CONFIG_DIR') # Path to tnsnames.ora directory
        
        if is_thick or lib_dir:
            try:
                # If lib_dir is None, it searches system paths.
                # If config_dir is None, it searches default TNS paths.
                oracledb.init_oracle_client(lib_dir=lib_dir, config_dir=config_dir)
                logger.info(f"Initialized Oracle Client (Thick mode). Lib: {lib_dir}, Config: {config_dir}")
            except Exception as e:
                 # If already initialized, it throws an error, which is fine to ignore usually, but let's log
                if "already initialized" not in str(e):
                    logger.warning(f"Could not initialize Oracle Client: {e}")
                    raise e

        connection = oracledb.connect(
            user=user,
            password=password,
            dsn=dsn,
            config_dir=config_dir if not is_thick else None # config_dir in connect is for Thin mode mostly? No, usually init_oracle_client handles it for Thick.
        )
        logger.info("Successfully connected to Oracle Database")
        return connection
    except oracledb.Error as e:
        logger.error(f"Oracle Connection Error: {e}")
        raise

def load_query_from_json(file_path: str, params: dict = None) -> str:
    """
    Loads an SQL query from a JSON file and formats it with parameters.
    Example JSON structure:
    {
        "name": "Extraction 1",
        "query_sql": "SELECT * FROM TABLE WHERE DATE >= SYSDATE - {days}",
        "description": "..."
    }
    """
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
            query_sql = data.get('query_sql')
            if not query_sql:
                raise ValueError("JSON file does not contain 'query_sql' field.")
            
            # Merge JSON defaults with provided params
            default_params = data.get('query_params', {})
            merged_params = default_params.copy()
            if params:
                merged_params.update(params)
            
            # Apply parameters
            for key, value in merged_params.items():
                # Prevent replacing parts of other keys if names are subsets? No, {key} is explicit.
                query_sql = query_sql.replace(f"{{{key}}}", str(value))
                
            return query_sql
    except Exception as e:
        logger.error(f"Error loading query from {file_path}: {e}")
        raise

def validate_query_safety(query: str):
    """
    Ensures the query is a read-only SELECT statement.
    """
    q = query.strip().upper()
    # Allow only SELECT or WITH (CTE) queries
    if not (q.startswith("SELECT") or q.startswith("WITH")):
        raise ValueError("SECURITY VIOLATION: Only SELECT or WITH queries are allowed. Destructive commands are blocked.")
    
    # Additional safety check for obvious DDL/DML keywords at start of lines or statements
    # (Note: SET TRANSACTION READ ONLY is the real enforcement, this is just a pre-check)

import time

# ... (imports)

def extract_data(query_file: str, output_csv: str, params: dict = None) -> float:
    """
    Executes the query and saves the result to a CSV file.
    Returns the execution time in seconds.
    """
    conn = None
    start_time = time.time()
    try:
        # 1. Prepare Parameters
        final_params = params.copy() if params else {}
        
        # Handle ROWNUM logic
        max_r = 0
        try:
            max_r = int(final_params.get('max_rows', 0))
        except:
            pass
        
        if max_r > 0:
            final_params['rownum_clause'] = f"AND ROWNUM <= {max_r}"
        else:
            final_params['rownum_clause'] = "" # Remove clause if 0
            
        # 2. Get Query and Apply Params
        # We also want the query name for logging
        query_name = "Unknown"
        try:
            with open(query_file, 'r') as f:
                q_data = json.load(f)
                query_name = q_data.get('name', os.path.basename(query_file))
        except:
            query_name = os.path.basename(query_file)

        sql_query = load_query_from_json(query_file, final_params)
        
        validate_query_safety(sql_query)
        logger.info(f"Loaded query '{query_name}' from {query_file}")
        if params:
            logger.info(f"Query parameters applied: {params}")

        # 2. Connect
        conn = get_connection()

        # 3. Enforce Read-Only Mode
        try:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
            logger.info("Session set to READ ONLY mode.")
        except Exception as e:
            logger.error(f"Failed to set READ ONLY mode: {e}")
            raise e

        # 4. Execute and Fetch
        logger.info(f"Executing query: '{query_name}'...")
        
        # Measure query execution specifically, or total time? 
        # User asked "tempo impiegato da ogni query", so let's stick to total function time or just query + fetch
        # Let's keep start_time at function entry to capture everything including connect/setup which is relevant for UX
        
        with conn.cursor() as cursor:
            cursor.execute(sql_query)
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                data = cursor.fetchall()
                df = pd.DataFrame(data, columns=columns)
            else:
                df = pd.DataFrame()
        
        # 5. Save to CSV
        if not df.empty:
            df.to_csv(output_csv, index=False, sep=';', encoding='utf-8')
            elapsed_time = time.time() - start_time
            logger.info(f"Data extracted successfully! ({len(df)} rows) in {elapsed_time:.2f} seconds")
            logger.info(f"Saved to: {output_csv}")
            return elapsed_time
        else:
            logger.warning("Query returned no results.")
            # We raise an error so the UI knows no file was created
            raise ValueError("Query returned no results (empty dataset).")

    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise e # Re-raise to let caller (Streamlit) handle it
    finally:
        if conn:
            # Explicit rollback just in case, though Read Only shouldn't allow changes
            try:
                conn.rollback()
            except:
                pass
            conn.close()

if __name__ == "__main__":
    # Default paths
    QUERY_FILE = "config/extraction_query.json"
    OUTPUT_FILE = "data/input/extracted_data.csv"
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    
    extract_data(QUERY_FILE, OUTPUT_FILE)
