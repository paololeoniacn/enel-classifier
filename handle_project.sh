#!/bin/bash

# Configuration
VENV_DIR="venv"
PYTHON="${VENV_DIR}/bin/python"
PIP="${VENV_DIR}/bin/pip"
STREAMLIT="${VENV_DIR}/bin/streamlit"
REQUIREMENTS="requirements.txt"
MAIN_SCRIPT="scripts/run_classification.py"
DATA_INPUT="data/input/sample_data.csv" # Default input file
DATA_OUTPUT="data/output/classificazione_richieste_processed_$(date +%Y%m%d_%H%M%S).csv"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        log_error "Virtual environment not found. Please run './handle_project.sh setup' first."
        exit 1
    fi
}

setup() {
    log_info "Setting up the project..."
    if [ ! -d "$VENV_DIR" ]; then
        log_info "Creating virtual environment..."
        python3 -m venv "$VENV_DIR"
    else
        log_info "Virtual environment already exists."
    fi

    log_info "Upgrading pip..."
    "$PIP" install --upgrade pip

    if [ -f "$REQUIREMENTS" ]; then
        log_info "Installing dependencies from $REQUIREMENTS..."
        "$PIP" install -r "$REQUIREMENTS"
    else
        log_error "$REQUIREMENTS not found!"
        exit 1
    fi
    
    log_info "Setup complete."
}

run_analysis() {
    check_venv
    
    local input_file="${1:-$DATA_INPUT}"
    local output_file="${2:-$DATA_OUTPUT}"
    
    if [ ! -f "$input_file" ]; then
        log_error "Input file '$input_file' not found."
        exit 1
    fi
    
    log_info "Running classification on '$input_file'..."
    "$PYTHON" "$MAIN_SCRIPT" "$input_file" --output "$output_file"
}

generate_sample() {
    check_venv
    log_info "Generating sample data..."
    "$PYTHON" scripts/generate_sample.py
}

run_app() {
    check_venv
    log_info "Starting Streamlit app..."
    "$STREAMLIT" run scripts/app.py
}

clean() {
    log_info "Cleaning up..."
    rm -rf "$VENV_DIR"
    find . -type d -name "__pycache__" -exec rm -rf {} +
    find . -type d -name "*.egg-info" -exec rm -rf {} +
    find . -type d -name ".pytest_cache" -exec rm -rf {} +
    log_info "Cleanup complete."
}

run_tests() {
    check_venv
    log_info "Running tests suite (Guardrails & Business Rules)..."
    "$PYTHON" -m pytest tests/ -v
}

help() {
    echo "Usage: ./handle_project.sh [command]"
    echo ""
    echo "Commands:"
    echo "  setup           Create virtual environment and install dependencies"
    echo "  run [input] [output] Run the classifier (defaults to $DATA_INPUT)"
    echo "  app             Run the Streamlit web interface"
    echo "  generate-sample Generate sample data for testing"
    echo "  clean           Remove virtual environment and temporary files"
    echo "  test            Run unit tests"
    echo "  help            Show this help message"
}

# Main execution
case "$1" in
    setup)
        setup
        ;;
    run)
        run_analysis "$2" "$3"
        ;;
    generate-sample)
        generate_sample
        ;;
    app)
        run_app
        ;;
    clean)
        clean
        ;;
    test)
        run_tests
        ;;
    *)
        help
        exit 1
        ;;
esac
