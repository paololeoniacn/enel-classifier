# Enel Requests Classifier

This project processes and classifies request/quote monitoring data based on a dynamic knowledge base.

## Security Notice

The configuration in `config/knowledge_base.yaml` contains critical business rules and private knowledge. **DO NOT COMMIT THIS FILE.**

Use `config/knowledge_base.sample.yaml` as a template for new environments.

## Setup

1. Copy the sample config:
   ```bash
   cp config/knowledge_base.sample.yaml config/knowledge_base.yaml
   ```
2. Edit `config/knowledge_base.yaml` with actual rules.
3. Run the setup:
   ```bash
   ./handle_project.sh setup
   ```

## Usage

Start the web interface:
```bash
./handle_project.sh app
```

