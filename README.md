# Local AI File Organizer

A local-first AI agent that organizes files on your computer using a locally running Large Language Model (LLM).

The project uses **Python, Ollama, and Pydantic** to classify files, generate organization plans, and move files safely with human approval.

No cloud-based AI API is required.

## Features

- **AI-powered file classification:** Uses a locally running LLM to categorize files based on their metadata.
- **Automatic organization planning:** Generates destination paths based on predicted categories and subcategories.
- **Human-in-the-loop approval:** Requires explicit user approval before moving any file.
- **File validation:** Checks source and destination paths before executing operations.
- **Safe file movement:** Supports hard-link-based moves and copy-and-delete fallback.
- **Operation history:** Records successful and failed operations in a JSON Lines file.
- **Undo operations:** Allows previously successful moves to be reversed.
- **Progress reporting:** Displays file-processing progress in the terminal.
- **Recursive scanning:** Supports scanning nested directories.
- **Local LLM integration:** Uses Ollama, keeping model inference on your machine.

## How It Works

The application follows a sequential agent workflow:

```mermaid
flowchart TD
    A["User selects directory"] --> B["Scan files"]
    B --> C["Classify file using local LLM"]
    C --> D["Generate organization plan"]
    D --> E["Validate proposed operation"]
    E --> F["Request human approval"]
    F -->|Approved| G["Validate again and execute move"]
    F -->|Rejected| H["Keep original file"]
    G --> I["Record operation in history"]
    H --> J["Process next file"]
    I --> J
    J --> K["Generate final summary"]
```

### Workflow explanation

1. **Scanning:** The application scans the selected directory and collects file metadata such as filename, extension, size, and modification time.
2. **Classification:** The local LLM predicts the file category and subcategory.
3. **Planning:** The planner generates a destination path for the file.
4. **Validation:** The application checks that the proposed operation is valid and stays within the selected directory.
5. **Approval:** The user reviews the proposed move and decides whether to approve it.
6. **Execution:** Approved operations are executed by the file executor.
7. **Logging:** The operation manager records the result for future history and undo operations.

Each file is processed independently, so a failure on one file does not necessarily stop the entire run.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11+ | Main programming language |
| Ollama | Local LLM inference |
| Pydantic | Data validation and structured outputs |
| HTTPX | HTTP communication with Ollama |
| Rich | Terminal interface and progress reporting |
| pytest | Automated testing |

## Requirements

Before installing the project, make sure you have:

- Python 3.11 or newer
- [Ollama](https://ollama.com/) installed and running
- Git
- A locally available Ollama model that supports structured JSON output

The project does not require a powerful GPU, but model performance depends on your hardware and the model you choose.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/local-ai-file-organizer.git

cd local-ai-file-organizer
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -m venv .venv

.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### 3. Install dependencies

Install the project and development dependencies:

```bash
py -m pip install -e ".[dev]"
```

On Linux/macOS, use:

```bash
python -m pip install -e ".[dev]"
```

### 4. Download an Ollama model

For example:

```bash
ollama pull qwen3.5:2b
```

Make sure Ollama is running:

```bash
ollama list
```

The default Ollama API endpoint is:

```text
http://localhost:11434
```

## Configuration

The project supports environment-based configuration.

Create your `.env` file from the example:

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**

```bash
cp .env.example .env
```

Example configuration:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:2b
OLLAMA_TIMEOUT_SECONDS=120
OLLAMA_THINK=false
```

| Variable | Description | Example |
|---|---|---|
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Model used for classification | `qwen3.5:2b` |
| `OLLAMA_TIMEOUT_SECONDS` | Request timeout | `120` |
| `OLLAMA_THINK` | Whether model thinking is enabled | `false` |

Make sure your application loads `.env` using `python-dotenv` if you want these values to be read automatically. Alternatively, configure the environment variables directly in your terminal.

## Usage

The project provides three main CLI commands.

### 1. Organize a directory

```bash
local-organizer organize "D:\TestPath"
```

The application scans the directory, classifies files, and asks for approval before each move.

To include subdirectories:

```bash
local-organizer organize "D:\TestPath" --recursive
```

Example approval prompt:

```text
============================================================
FILE ORGANIZATION APPROVAL
============================================================
Source:      D:\TestPath\report.pdf
Destination: D:\TestPath\documents\pdf\report.pdf
Category:    documents
Subcategory: pdf
Confidence:  95.00%
Reason:      The file is a PDF document.
------------------------------------------------------------
Do you approve this move? [y/n]:
```

Enter `y` to approve or `n` to reject.

### 2. View operation history

```bash
local-organizer history
```

The application displays recorded operations, including their source, destination, timestamp, and undo status.

### 3. Undo an operation

First, retrieve the operation ID:

```bash
local-organizer history
```

Then execute:

```bash
local-organizer undo YOUR_OPERATION_ID --directory "D:\TestPath"
```

The application checks the operation history and asks for approval before reversing the move.

### 4. Specify a custom operation log

All commands support a custom log file.

For example:

```bash
local-organizer organize "D:\TestPath" --log-file "D:\Logs\operations.jsonl"
```

The default location is:

```text
data/operations.jsonl
```

## Project Structure

```text
local-ai-file-organizer/
│
├── .env.example
├── .gitignore
├── LICENSE
├── pyproject.toml
├── README.md
│
├── docs/
│   ├── architecture.md
│   ├── development.md
│   ├── roadmap.md
│   └── safety.md
│
├── examples/
│   └── sample_requests.md
│
├── src/
│   └── local_file_organizer/
│       │
│       ├── __init__.py
│       ├── cli.py
│       ├── main.py
│       │
│       ├── agent/
│       │   ├── __init__.py
│       │   ├── models.py
│       │   ├── prompts.py
│       │   ├── runtime.py
│       │   └── state.py
│       │
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   └── ollama_client.py
│       │
│       ├── safety/
│       │   ├── __init__.py
│       │   ├── approval.py
│       │   └── validation.py
│       │
│       ├── services/
│       │   ├── __init__.py
│       │   ├── classifier.py
│       │   ├── executor.py
│       │   ├── operation_manager.py
│       │   ├── planner.py
│       │   └── scanner.py
│       │
│       ├── storage/
│       │   ├── __init__.py
│       │   └── operation_log.py
│       │
│       └── tools/
│           ├── __init__.py
│           ├── filesystem.py
│           ├── organization.py
│           └── registry.py
│
└── tests/
    ├── fixtures/
    │   └── sample_files/
    │
    ├── integration/
    │
    └── unit/
```

## Architecture

The project separates agent reasoning, business logic, infrastructure, and safety responsibilities.

| Component | Responsibility |
|---|---|
| `agent/` | Coordinates the agent workflow and maintains processing results. |
| `llm/` | Handles Ollama configuration and communication. |
| `safety/` | Provides approval and filesystem operation validation. |
| `services/` | Implements scanning, classification, planning, execution, and operation management. |
| `storage/` | Stores operation history. |
| `tools/` | Contains reusable filesystem and organization tools. |
| `cli.py` | Provides the command-line interface. |

### Important design decisions

**1. Separation of responsibilities**

The LLM does not directly manipulate the filesystem. It classifies files, while dedicated services handle planning, validation, and execution.

**2. Human approval**

The user remains in control of filesystem changes. The application does not move files without explicit approval.

**3. Independent file processing**

Each file is processed independently. Classification, planning, or execution failures are captured in the corresponding file result.

**4. Reusable architecture**

The runtime is independent of Rich and the terminal interface. This makes it possible to introduce another interface, such as a desktop application or web API, without rewriting the agent workflow.

## Safety Considerations

This application performs filesystem operations. Although it includes validation and human approval, it should initially be used with test directories.

Current safeguards include:

- Restricting operations to the selected root directory.
- Rejecting invalid source and destination paths.
- Checking whether destination files already exist.
- Revalidating operations before execution.
- Requiring human approval before moving files.
- Recording operation results for auditing and undo.

**Important limitations:**

- Filesystem changes can occur between validation and execution. This creates potential race conditions.
- An interruption or system crash during a move or log write can leave incomplete operation history.
- Undo operations may fail if files have been modified, moved, or deleted since the original operation.
- The operation log is not a transactional filesystem journal.

Do not use the project on important directories without backups.

## Development

### Run tests

Execute the complete test suite:

```bash
py -m pytest -v
```

Run unit tests:

```bash
py -m pytest tests/unit -v
```

Run integration tests:

```bash
py -m pytest tests/integration -v
```

### Run the application from source

```bash
py -m local_file_organizer.cli organize "D:\TestPath"
```

### Code quality

The project uses automated tests to verify individual components and their interactions.

When contributing, please include tests for new functionality and safety-related behavior.

## Roadmap

The project is being developed incrementally. Planned improvements include:

- [ ] Improve classification accuracy and confidence handling.
- [ ] Add configurable file organization rules.
- [ ] Support more advanced undo and recovery scenarios.
- [ ] Improve operation logging and crash recovery.
- [ ] Add dry-run mode to preview proposed changes.
- [ ] Add batch approval options.
- [ ] Introduce a reusable tool registry.
- [ ] Add more filesystem tools.
- [ ] Support additional local LLM providers.
- [ ] Build a graphical user interface.
- [ ] Expand the agent to support more general file-management tasks.

## Contributing

Contributions, suggestions, and bug reports are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement your changes.
4. Add or update tests.
5. Run the test suite.
6. Submit a pull request.

Please avoid committing `.env` files, local operation logs, or personal files.

## License

This project is licensed under the Apache License 2.0.

See [LICENSE](LICENSE) for details.

---

**Built with Python and local AI.**

The goal is to develop a practical, extensible, local-first AI agent that can interact with the filesystem safely and progressively support more complex tasks.