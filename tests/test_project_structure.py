from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_required_project_directories_exist():
    required_directories = [
        "src/agents",
        "src/environment",
        "src/tools",
        "src/evaluation",
        "src/training",
        "src/benchmarking",
        "src/reporting",
        "src/api",
        "data/scenarios",
        "data/policies",
        "data/records",
        "tests",
    ]

    for directory in required_directories:
        assert (PROJECT_ROOT / directory).is_dir(), (
            f"Missing required directory: {directory}"
        )
