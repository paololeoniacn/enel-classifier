# Enel Classifier Project

This project implements a classification system for request/quote monitoring.

## Project Structure

- `src/classifier/`: Source code package
  - `constants.py`: Enums, thresholds, and mappings
  - `models.py`: Data models (dataclasses)
  - `analyzer.py`: Core classification logic
  - `reporting.py`: Reporting utilities
- `scripts/`: Executable scripts
  - `run_classification.py`: Command-line interface to run the classifier
- `data/`: Data storage
  - `input/`: Place input CSV files here
  - `output/`: Generated reports and CSV files
- `tests/`: Unit tests
- `handle_project.sh`: Project management script

## Getting Started

Use the `handle_project.sh` script to manage the project lifecycle.

### Setup

To set up the environment (create virtual environment and install dependencies):

```bash
./handle_project.sh setup
```

### Running the Classifier

To run the classifier on a default input file (`classificazione_richieste.csv`):

```bash
./handle_project.sh run
```

To specify input and output files:

```bash
./handle_project.sh run path/to/input.csv path/to/output.csv
```

### Cleanup

To clean up the environment (remove virtual environment and temporary files):

```bash
./handle_project.sh clean
```

### Testing

To run the test suite:

```bash
./handle_project.sh test
```

## Documentation

See [DOCUMENTAZIONE_CLASSIFICATORE.md](DOCUMENTAZIONE_CLASSIFICATORE.md) for detailed documentation on the classification rules and logic.
